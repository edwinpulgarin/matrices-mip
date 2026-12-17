"""
MIP ampliada: remuneraciones abiertas por sexo y área, consumo de los hogares abierto por grupo de ingreso (balanceado
con RAS) y modelo tipo II con los hogares endógenos (Miyazawa 1976).

    py -3 scripts/aperturas.py [pais ...]          → reports/aperturas/_aperturas.pkl

Piezas (millones de moneda corriente, MIP industria × industria, precios básicos, doméstica):
    d1_j            remuneración de asalariados de la actividad j (cuentas nacionales)
    W_kj = d1_j·s_jk  remuneraciones abiertas por grupo de trabajador k (s_jk de la encuesta de empleo)
    h_j             consumo final de los HOGARES de producción doméstica de j (el P.3 del libro incluye gobierno e
                    ISFLSH; la parte de los hogares sale del COU por producto, llevada a industrias con D)
    C⁰_jg = h_j·σ_{c(j),g}  consumo inicial por grupo de ingreso g: σ = participación del grupo g en el gasto de la
                    categoría de la encuesta a la que corresponde j (si no hay categoría, la del gasto total)
    C = RAS(C⁰; filas h_j, columnas T_g)   con T_g = Σh · (gasto total del grupo g / gasto total) — la encuesta fija cuánto
                    consume cada grupo; cuentas nacionales, cuánto se consume de cada actividad.
    Y_g = (T_g / δ) / apc_g   ingreso del grupo g en escala de cuentas nacionales: δ = parte doméstica a precios básicos del
                    consumo de los hogares, apc_g = gasto / ingreso del grupo en la encuesta.
    V_gj = Σ_k P_gk · W_kj / x_j   ingreso laboral que recibe el grupo g por unidad producida por j (P_gk: parte del ingreso
                    laboral del grupo k que va a hogares del grupo g, de la encuesta de empleo)
    c_jg = C_jg / Y_g        propensión a consumir producción doméstica de j por unidad de ingreso del grupo g

    A* = [ A  c ]     L* = (I − A*)⁻¹
         [ V  0 ]
Multiplicadores por actividad j:
    tipo I   Σ_i L_ij        tipo II  Σ_i L*_ij (i ≤ n)        efecto inducido = II − I
    ingreso laboral  tipo I  (w'L)_j con w = d1/x;  tipo II  Σ_g L*_{n+g, j};  por grupo k (sexo/área) y por grupo g
    empleo tipo II   (l'L*)_j
Por grupo de ingreso g (Miyazawa): producción que genera una unidad de ingreso del grupo g (Σ_i L*_{i, n+g}) y matriz
multiplicadora del ingreso entre grupos K = L*[n:, n:].
"""

from __future__ import annotations

import pickle
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import aperturas_encuestas as AE  # noqa: E402
import empleo_multiplicadores as em  # noqa: E402
import estructural as E  # noqa: E402
from ambiental_oecd import _hoja  # noqa: E402

RAW = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw")
OUT = ROOT / "reports" / "aperturas"
CACHE = OUT / "_aperturas.pkl"


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).lower()
    return "".join(c for c in s if not unicodedata.combining(c))


# ─────────────────────────────── lectura de hojas del libro ───────────────────────────────

def _matriz_libro(ruta: Path, patron: str) -> pd.DataFrame:
    """Hoja con encabezado «Código» (fila de códigos) y filas código, nombre, valores."""
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    ws = _hoja(wb, patron)
    filas = list(ws.iter_rows(values_only=True))
    wb.close()
    h = next(i for i, r in enumerate(filas) if r[0] == "Código")
    cols = [str(c) if c is not None else None for c in filas[h][2:]]
    datos, idx = [], []
    for r in filas[h + 1:]:
        if r[0] is None or str(r[0]).startswith(("Fuente", "Total", "Σ", "Suma")):
            if idx:
                break
            continue
        idx.append(str(r[0]))
        datos.append([float(v) if isinstance(v, (int, float)) else 0.0 for v in r[2:2 + len(cols)]])
    df = pd.DataFrame(datos, index=idx, columns=cols)
    return df.loc[:, [c for c in df.columns if c and c != "None"]]


def _hogares_por_D(r, ruta, col_hog: str, col_cons: list[str], df_nativa: pd.DataFrame | None = None) -> pd.Series:
    """Parte de los hogares en el consumo final de cada industria: Σ_p D_jp h_p / Σ_p D_jp c_p (precios de comprador del COU
    por producto; supuesto: misma valoración y mismo contenido importado para hogares y gobierno dentro de un producto)."""
    D = _matriz_libro(ruta, r"D participaciones")
    Y = df_nativa if df_nativa is not None else _matriz_libro(ruta, r"COU demanda final")
    Y = Y.reindex(D.columns).fillna(0.0)
    h = Y[col_hog].clip(lower=0)
    c = Y[col_cons].sum(1).clip(lower=0)
    s = (D.values @ h.values) / np.where(D.values @ c.values > 0, D.values @ c.values, np.nan)
    return pd.Series(np.nan_to_num(s, nan=0.0), index=D.index).reindex(r["codes"]).fillna(0.0), float(h.sum())


# ─────────────────────────────── datos de cuentas nacionales por país ───────────────────────────────

def cn_mexico(r):
    from src.parsers import mexico_mip
    d = mexico_mip.parse(2018, nivel="RAMA")
    cods = [str(c) for c in d["ind_code"]]
    d1 = pd.Series(d["extra"]["remuneraciones"].values, index=d["extra"]["remuneraciones"].index.map(str)).reindex(r["codes"])
    hh = pd.Series(d["Y"]["Consumo privado"].values, index=cods).reindex(r["codes"]).fillna(0.0)
    imp = float(d["Y_imp"]["Consumo Privado"].sum())
    total = float(hh.sum()) + imp
    fuente = ("INEGI, MIP 2018 (rama): fila D.1 «remuneración de asalariados» y columna «consumo privado» de la matriz "
              "doméstica; el consumo privado importado sale de la matriz de importaciones.")
    return d1.fillna(0.0), hh, total, fuente


def cn_colombia(r):
    from src.crudo import a_xlsx  # noqa: F401
    wb = openpyxl.load_workbook(RAW / "colombia" / "DANE_COU_2014_2024_corrientes.xlsx", read_only=True, data_only=True)
    # 2017: Cuadro 8 (2 dígitos) para las filas del valor agregado; Cuadro 30 (detalle, 6 dígitos) para hogares
    f8 = list(wb["Cuadro 8"].iter_rows(values_only=True))
    hdr = f8[10]
    cod = {j: str(v).split("\n")[0].strip() for j, v in enumerate(hdr) if v and j >= 5 and j < 68}
    fila = next(rw for rw in f8 if rw[1] and str(rw[1]).startswith("Remuneración de los asalariados"))
    d1 = pd.Series({cod[j]: float(fila[j] or 0) for j in cod}).reindex(r["codes"]).fillna(0.0) * 1000.0
    f30 = list(wb["Cuadro 30"].iter_rows(values_only=True))
    wb.close()
    h30 = f30[10]
    j_h = next(j for j, v in enumerate(h30) if v and str(v).strip().startswith("Hogares"))
    j_t = next(j for j, v in enumerate(h30) if v and str(v).strip().startswith("Total gasto de consumo"))
    nat = {}
    for rw in f30[11:]:
        if rw[0] and str(rw[0]).strip().isdigit():
            nat[str(rw[0]).strip().zfill(6)] = (float(rw[j_h] or 0), float(rw[j_t] or 0))
    Yn = pd.DataFrame(nat, index=["hog", "cons"]).T
    ruta = E.ROOT / "matrices" / r["P"]["pais"] / r["P"]["libro"]
    s, tot = _hogares_por_D(r, ruta, "hog", ["cons"], df_nativa=Yn)
    p3 = _p3(r)
    hh = s * p3
    fuente = ("DANE, COU 2017 a precios corrientes: Cuadro 8 fila «Remuneración de los asalariados» (61 actividades, miles "
              "de millones → millones) y Cuadro 30 (6 dígitos CPC) columnas «Hogares» y «Total gasto de consumo final» "
              "para separar los hogares del consumo final del libro.")
    return d1, hh, tot * 1000.0, fuente


def _p3(r) -> pd.Series:
    m = E.leer_libro(E.ROOT / "matrices" / r["P"]["pais"] / r["P"]["libro"])
    col = next(c for c in m["Y"].columns if "Consumo final" in c)
    return (m["Y"][col] * m["x_en_millones"]).reindex(r["codes"]).fillna(0.0)


def cn_brasil(r):
    from src.crudo import a_xlsx
    wb = openpyxl.load_workbook(a_xlsx(RAW / "brasil" / "68_tab2_2018.xls"), read_only=True, data_only=True)
    filas = list(wb["VA"].iter_rows(values_only=True))
    wb.close()
    cab = next(rw for rw in filas if rw[1] and str(rw[1])[:4].isdigit())
    rem = next(rw for rw in filas if rw[0] and _norm(rw[0]).strip().startswith("remuneracoes"))
    d1 = pd.Series({str(c)[:4]: float(v or 0) for c, v in zip(cab[1:], rem[1:]) if c and str(c)[:4].isdigit()})
    ruta = E.ROOT / "matrices" / r["P"]["pais"] / r["P"]["libro"]
    s, tot = _hogares_por_D(r, ruta, "Consumo das famílias", ["Consumo das famílias", "Consumo do governo",
                                                               "Consumo das ISFLSF"])
    hh = s * _p3(r)
    fuente = ("IBGE, TRU 2018, Tabela 2 hoja «VA», fila «Remunerações» (68 actividades); hogares = «Consumo das famílias» "
              "del COU por producto, llevado a actividades con D.")
    return d1.reindex(r["codes"]).fillna(0.0), hh, tot, fuente


def cn_argentina(r):
    from src.crudo import a_xlsx
    wb = openpyxl.load_workbook(a_xlsx(em.EMP / "argentina" / "serie_cgi_10_26.xls"), read_only=True, data_only=True)
    filas = list(wb["RTA"].iter_rows(values_only=True))
    wb.close()
    anios, actual = [], None
    for v in filas[2]:
        actual = str(v)[:4] if v and str(v)[:4].isdigit() else actual
        anios.append(actual)
    col = next(j for j, (a, t) in enumerate(zip(anios, filas[3])) if a == "2018" and str(t).strip().startswith("Total"))
    sec, ultima = {}, None
    for rw in filas[5:]:
        if rw[0] and re.fullmatch(r"[A-P]", str(rw[0]).strip()):
            ultima = str(rw[0]).strip()
            sec[ultima] = float(rw[col])
        elif ultima in ("M", "N") and (rw[0] or rw[1]) and isinstance(rw[col], (int, float)):
            t = str(rw[0] or rw[1]).lower()
            sec[f"{ultima}_{'PU' if 'públic' in t or 'public' in t else 'PR'}"] = float(rw[col])
    for s_ in ("M", "N"):
        sec.pop(s_, None)
    T = r["T"].set_index("codigo")
    manuf = [c for c in r["codes"] if c not in {a for _, acts in em._AR_SECCION for a in acts}]
    grupos = dict(em._AR_SECCION) | {"D": tuple(manuf)}
    d1 = pd.Series(0.0, index=r["codes"])
    for s_, acts in grupos.items():
        acts = [a for a in acts if a in r["codes"] and a != "701 A"]
        va = T.loc[acts, "va"].clip(lower=0)
        d1[acts] = sec.get(s_, 0.0) * va / va.sum()
    ruta = E.ROOT / "matrices" / r["P"]["pais"] / r["P"]["libro"]
    s, tot = _hogares_por_D(r, ruta, "consumo_hogares", ["consumo_hogares", "consumo_gobierno"])
    hh = s * _p3(r)
    fuente = ("INDEC, Cuenta de generación del ingreso (serie_cgi_10_26.xls, hoja «RTA»): remuneración del trabajo "
              "asalariado 2018 por sección CIIU Rev. 3 (enseñanza y salud pública/privada), repartida dentro de cada sección "
              "en proporción al VAB de cada actividad de la MIP (supuesto: misma participación salarial dentro de la "
              "sección). Propiedad de la vivienda sin remuneraciones. Hogares: «consumo_hogares» del COU por producto, "
              "llevado a actividades con D.")
    return d1, hh, tot, fuente


UY_GRUPOS = {"A, B": "AB", "C": "C", "D, E": "DE", "F": "F", "G, I": "GI", "H, J": "HJ", "K": "K", "L": "L", "M, N": "MN",
             "O": "O", "P, Q, R, S, T": "PQRST"}


def cn_uruguay(r):
    wb = openpyxl.load_workbook(RAW / "uruguay" / "BCU_COU_2016_2022_agregada.xlsx", read_only=True, data_only=True)
    filas = list(wb["2017 CORRIENTE"].iter_rows(values_only=True))
    wb.close()
    i_rem = next(i for i, rw in enumerate(filas) if rw[1] and str(rw[1]).startswith("Remuneración de asalariados"))
    rem = filas[i_rem]
    cab = next(filas[i] for i in range(i_rem - 1, -1, -1)                 # encabezado propio del bloque de VA
               if sum(1 for v in filas[i] if v and str(v).strip() in UY_GRUPOS) >= 5)
    tot_g = {UY_GRUPOS[str(c).strip()]: float(v or 0) for c, v in zip(cab, rem) if c and str(c).strip() in UY_GRUPOS}
    letra = lambda c: c.split(".")[0].strip()
    grupo = {c: next((g for g in tot_g if letra(c) in g), None) for c in r["codes"]}
    T = r["T"].set_index("codigo")
    d1 = pd.Series(0.0, index=r["codes"])
    for g, tot in tot_g.items():
        acts = [c for c in r["codes"] if grupo[c] == g]
        va = T.loc[acts, "va"].clip(lower=0)
        d1[acts] = tot * va / va.sum()
    ruta = E.ROOT / "matrices" / r["P"]["pais"] / r["P"]["libro"]
    Yn = _matriz_libro(ruta, r"COU demanda final")
    ch = next(c for c in Yn.columns if "Hogares" in c)
    cg = next(c for c in Yn.columns if "Gob" in c)
    s, tot = _hogares_por_D(r, ruta, ch, [ch, cg], df_nativa=Yn)
    hh = s * _p3(r)
    fuente = ("BCU, COU 2016-2022 agregado (hoja «2017 CORRIENTE»), fila «Remuneración de asalariados» para 11 agrupaciones "
              "de actividad, repartida dentro de cada agrupación en proporción al VAB de las 95 actividades de la MIP. "
              "Hogares: «Gasto de Consumo Final Hogares» del COU por producto, llevado a actividades con D.")
    return d1, hh, tot, fuente


CN = {"mexico": cn_mexico, "colombia": cn_colombia, "brasil": cn_brasil, "argentina": cn_argentina, "uruguay": cn_uruguay}


# ─────────────────────────────── industria → categoría de gasto de la encuesta ───────────────────────────────

# (concepto, regex sobre el nombre normalizado de la actividad). El orden importa y cada alternativa sólo casa al INICIO de una
# palabra («cultur» no debe atrapar «agricultura», ni «vino» a «bovino», ni «cacao» a «fabricacao»). Colombia no lo usa: tiene su
# tabla actividad → clases de gasto en aperturas_enph.ACTIVIDAD.
CONCEPTOS = [
    # casos que las reglas generales de abajo clasificarían mal
    ("energia", r"generac[a-z]+[, ].*(electric|energ)|energia eletric|fabricacion de gas ;|produccion de gas|transporte de gas natural"),
    ("otros", r"fabricacion de (maquinaria y equipo agropec|fertiliz|tubos, valvulas|productos metalicos para uso)|fabricacao de (maquinas|defensivos|quimicos)|"
              r"construccion y reparacion de buques|alquiler de maquinaria|alugueis nao|edicao|elaboracion de alimentos (preparados )?para animales"),
    ("hogar", r"fabricacion de (aparatos (electricos )?de uso domestico|acumuladores|equipo de comunicacion|receptores de radio|envases plasticos)|fabricacao de (moveis|equipamentos de informatica)"),
    ("vestido", r"fabricacao de (calcados|produtos texteis)"),
    ("alimentos", r"elaboracion de (productos de molineria|soda y aguas)|fabricacao e refino de acucar|agricultura|producao florestal; pesca|conservacion de|cultivo"),
    ("restaurantes", r"alimentacao\b|alojamento|centros nocturnos|servicios de preparacion de alimentos"),
    ("personales", r"fabricacion de otros productos quimicos|salones y clinicas de belleza|fabricacao de produtos de limpeza|lavanderias"),
    ("transporte", r"servicio de transporte automotor|autotransporte|transporte escolar"),
    ("hogar_servicio", r"hogares (con|como|en calidad de) emplead|servicio domestic|servicos domestic|hogares privados"),
    ("comercio", r"comercio|comercial|compraventa|atacado|varejo|mayoris|minoris"),
    ("restaurantes", r"restaurant|comidas|alojamiento|hotel|alimentacao fora|servicios de alimentos|preparacion de alimentos y bebidas"),
    ("tabaco", r"tabac|fumo"),
    ("alcohol", r"vino|cervez|alcoh|destil|malta"),
    ("combustible", r"refin|coque|combustib|biocombust|derivados del petr|productos derivados"),
    ("vehiculos", r"automo|vehicul|motocic|autopec|carrocer"),
    ("transporte", r"transporte|aereo|ferrov|autotransporte|taxi|pasajer"),
    ("comunicaciones", r"telecom|comunicac|correo|internet|telefon"),
    ("energia", r"electric|energia|\bgas\b|gas natural|vapor"),
    ("agua", r"\bagua\b|saneamiento|esgoto|alcantarill"),
    ("alquiler", r"inmobil|alquiler|vivienda|imobil|aluguel|bienes raices"),
    ("salud", r"salud|hospital|consultorios|medic|farmac|odont|saude|clinic|atencion de la salud"),
    ("educacion", r"educa|ensen|escuela|ensino"),
    ("recreacion", r"recrea|cultur|deport|artistic|esparc|juego|apuesta|editorial|edicion|radio|televis|cine|audiovis|"
                   r"juguet|bibliot|museo"),
    ("vestido", r"textil|prenda|vestir|confecc|calzado|cuero|vestu|tejid|hilado|marroquin"),
    ("hogar", r"mueble|electrodom|enseres|limpieza|jabon|deterg|vidrio|ceramic|utensil|aparatos domest|colchon"),
    ("personales", r"cosmet|perfum|higien|peluquer|personales|aseo"),
    ("financiero", r"financ|seguro|banc|pension"),
    ("alimentos", r"alimen|carne|lact|leche|\bpan\b|panad|azucar|aceite|molin|cafe|cacao|frut|hortal|cereal|cultiv|"
                  r"agric|pesca|acuicul|avic|ganad|bovin|porcin|huevo|bebida|abate|laticin|conserv|confit|tortill|"
                  r"semilla|arroz|trigo|soja|maiz|legumbr|verdur|pecuari|lavoura|criacao|oleagin|caña|horticult|"
                  r"floricult|lacteo|pescado|fideo|pasta|galleta|chocolat|golosina|almidon|harina|matanza"),
]

CAT = {
    "mexico": {"hogar_servicio": "Cuidados y artículos del hogar", "restaurantes": "Alimentos fuera del hogar",
               "tabaco": "Tabaco", "alcohol": "Alimentos en el hogar", "combustible": "Combustible para vehículos",
               "vehiculos": "Vehículos y mantenimiento", "transporte": "Transporte público",
               "comunicaciones": "Comunicaciones", "energia": "Energía y combustibles del hogar", "agua": "Agua",
               "alquiler": "Alquiler (incluye estimado)", "salud": "Salud", "educacion": "Educación y esparcimiento",
               "recreacion": "Educación y esparcimiento", "vestido": "Vestido y calzado",
               "hogar": "Cuidados y artículos del hogar", "personales": "Personales y otros",
               "financiero": "Personales y otros", "alimentos": "Alimentos en el hogar"},
    "argentina": {"hogar_servicio": "05 Equipamiento y mantenimiento del hogar", "restaurantes": "11 Restaurantes y hoteles",
                  "tabaco": "02 Bebidas alcohólicas y tabaco", "alcohol": "02 Bebidas alcohólicas y tabaco",
                  "combustible": "07 Transporte", "vehiculos": "07 Transporte", "transporte": "07 Transporte",
                  "comunicaciones": "08 Comunicaciones", "energia": "04 Vivienda, agua, electricidad, gas",
                  "agua": "04 Vivienda, agua, electricidad, gas", "alquiler": "04 Vivienda, agua, electricidad, gas",
                  "salud": "06 Salud", "educacion": "10 Educación", "recreacion": "09 Recreación y cultura",
                  "vestido": "03 Prendas de vestir y calzado", "hogar": "05 Equipamiento y mantenimiento del hogar",
                  "personales": "12 Bienes y servicios diversos", "financiero": "12 Bienes y servicios diversos",
                  "alimentos": "01 Alimentos y bebidas no alcohólicas"},
    "brasil": {"hogar_servicio": "Equipamiento y mantenimiento del hogar", "restaurantes": "Alimentación",
               "tabaco": "Tabaco", "alcohol": "Alimentación", "combustible": "Transporte", "vehiculos": "Transporte",
               "transporte": "Transporte", "comunicaciones": "Servicios del hogar (energía, agua, teléfono)",
               "energia": "Servicios del hogar (energía, agua, teléfono)",
               "agua": "Servicios del hogar (energía, agua, teléfono)", "alquiler": "Alquiler (incluye imputado)",
               "salud": "Salud", "educacion": "Educación", "recreacion": "Recreación y cultura", "vestido": "Vestuario",
               "hogar": "Equipamiento y mantenimiento del hogar", "personales": "Higiene y cuidados personales",
               "financiero": "Gastos diversos", "alimentos": "Alimentación"},
}


def concepto(nombre: str) -> str:
    n = _norm(nombre)
    return next((c for c, rx in CONCEPTOS if re.search(rf"\b(?:{rx})", n)), "otros")


# ─────────────────────────────── RAS ───────────────────────────────

def ras(M0: np.ndarray, u: np.ndarray, v: np.ndarray, tol=1e-12, itmax=5000):
    M = M0.astype(float).copy()
    for it in range(itmax):
        rs = M.sum(1)
        M *= np.where(rs > 0, u / np.where(rs > 0, rs, 1), 0.0)[:, None]
        cs = M.sum(0)
        M *= np.where(cs > 0, v / np.where(cs > 0, cs, 1), 0.0)[None, :]
        err = np.max(np.abs(M.sum(1) - u)) / max(u.max(), 1)
        if err < tol:
            return M, it + 1, err
    return M, itmax, err


# ─────────────────────────────── modelo ───────────────────────────────

def calcular(clave: str, ES: dict, ENC: dict) -> dict:
    r = ES[clave]
    codes, n = r["codes"], len(r["codes"])
    T = r["T"]
    x = T.x.to_numpy()
    xs = np.where(x > 0, x, np.nan)
    d1, hh, hh_total, fuente_cn = CN[clave](r)
    d1, hh = d1.reindex(codes).fillna(0.0).to_numpy(), hh.reindex(codes).fillna(0.0).clip(lower=0).to_numpy()
    enc = ENC.get(clave)
    if enc is None:                                           # sin encuesta: un solo hogar agregado, apc = 1
        enc = dict(lab=pd.DataFrame(1.0, index=codes, columns=["Total"]), P=pd.DataFrame([[1.0]], index=["Hogares"],
                   columns=["Total"]), gasto=pd.DataFrame({"Gasto total": [1.0]}, index=["Hogares"]),
                   ingreso=pd.Series([1.0], index=["Hogares"]), hogares=pd.Series([np.nan], index=["Hogares"]),
                   K=["Total"], G=["Hogares"], notas=["Sin encuestas de hogares: un solo hogar agregado, sin apertura "
                                                      "por sexo ni por grupo de ingreso; propensión media a consumir = 1."],
                   n_obs=pd.Series(0, index=codes))
        enc["lab"].attrs["nivel"] = pd.Series("—", index=codes)
    K, G = enc["K"], enc["G"]
    lab = enc["lab"].reindex(codes).to_numpy()
    W = d1[None, :] * lab.T                                   # K × n
    P = enc["P"].reindex(index=G, columns=K).to_numpy()       # G × K
    V = np.nan_to_num((P @ W) / xs[None, :])                  # G × n
    # consumo por grupo
    gasto = enc["gasto"].reindex(G)
    gtot = gasto.sum(1).to_numpy()
    sig_tot = gtot / gtot.sum()
    conceptos = [concepto(a) for a in T.actividad]
    mapa = CAT.get(clave, {})
    cats = [mapa.get(c) if mapa.get(c) in gasto.columns else None for c in conceptos]
    sigma = enc.get("sigma")                                  # Colombia: distribución propia de cada actividad
    C0 = np.zeros((n, len(G)))
    for j in range(n):
        if sigma is not None:
            s = sigma.loc[codes[j]].reindex(G).to_numpy() if codes[j] in sigma.index else sig_tot
            cats[j] = enc["rotulo"].get(codes[j])
            C0[j] = hh[j] * s
            continue
        s = gasto[cats[j]].to_numpy() / gasto[cats[j]].sum() if cats[j] else sig_tot
        C0[j] = hh[j] * s
    Tg = hh.sum() * sig_tot
    C, it, err = ras(C0, hh, Tg)
    delta = hh.sum() / hh_total
    apc = (gtot / enc["ingreso"].reindex(G).to_numpy())
    Y = (Tg / delta) / apc
    c = C / Y[None, :]
    lab_g = (P @ W).sum(1)                                    # ingreso laboral recibido por grupo
    # modelo ampliado
    A = r["A"]
    Ast = np.block([[A, c], [V, np.zeros((len(G), len(G)))]])
    Lst = np.linalg.inv(np.eye(n + len(G)) - Ast)
    L = r["L"]
    L2 = Lst[:n, :n]
    w = np.nan_to_num(d1 / xs)
    out = pd.DataFrame({"codigo": codes, "actividad": T.actividad.values, "tipo": T.tipo.values,
                        "relevante": T.relevante.values, "concepto": conceptos,
                        "categoria": [cc or "(gasto total)" for cc in cats],
                        "d1": d1, "hh": hh, "w": w,
                        "mult_I": L.sum(0), "mult_II": L2.sum(0)})
    out["inducido"] = out.mult_II - out.mult_I
    out["ratio_II_I"] = out.mult_II / out.mult_I
    out["ingreso_I"] = w @ L
    out["ingreso_II"] = Lst[n:, :n].sum(0)
    for i, k in enumerate(K):
        wk = np.nan_to_num(W[i] / xs)
        out[f"ingI_{k}"] = wk @ L
        out[f"ingII_{k}"] = wk @ L2
    for i, g in enumerate(G):
        out[f"ingII_{g}"] = Lst[n + i, :n]
    if "l_dir" in T:
        out["empleo_I"] = T.e_tot.values
        out["empleo_II"] = T.l_dir.to_numpy() @ L2
    grupos = pd.DataFrame({"grupo": G, "hogares": enc["hogares"].reindex(G).values, "gasto_encuesta": gtot,
                           "ingreso_encuesta": enc["ingreso"].reindex(G).values, "apc": apc, "consumo_dom": Tg,
                           "ingreso_cn": Y, "ingreso_laboral_cn": lab_g, "lab_sobre_ingreso": lab_g / Y,
                           "mult_prod_gasto": Lst[:n, n:].sum(0),
                           "mult_prod_ingreso": Lst[:n, n:].sum(0)})
    Kmiy = pd.DataFrame(Lst[n:, n:], index=G, columns=G)
    ctrl = {"RAS iteraciones": it, "RAS error": err, "Σ consumo = Σ h": float(C.sum() / hh.sum() - 1),
            "Σ W = Σ d1": float(W.sum() / d1.sum() - 1), "radio espectral A*": float(max(abs(np.linalg.eigvals(Ast))))}
    return dict(clave=clave, P=r["P"], out=out, K=K, G=G, W=pd.DataFrame(W.T, index=codes, columns=K),
                C=pd.DataFrame(C, index=codes, columns=G), C0=pd.DataFrame(C0, index=codes, columns=G),
                Pm=pd.DataFrame(P, index=G, columns=K), grupos=grupos, Kmiy=Kmiy, ctrl=ctrl, fuente_cn=fuente_cn,
                notas=enc["notas"], delta=delta, hh_total=hh_total, nivel_lab=enc["lab"].attrs.get("nivel"),
                Ast=Ast, d1_tot=float(d1.sum()), va_tot=float(T.va.sum()))


def calcular_todo(claves=None) -> dict:
    ES = E.calcular_todo()
    ENC = pickle.loads(AE.CACHE.read_bytes())
    R = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}
    for c in claves or list(E.PAISES):
        R[c] = calcular(c, ES, ENC)
        a = R[c]
        o = a["out"]
        rel = o[o.relevante]
        print(f"\n{E.PAISES[c]['nombre']}: D.1/VAB {a['d1_tot'] / a['va_tot']:.1%}  hogares dom./total {a['delta']:.1%}  "
              + "  ".join(f"{k}={v:.3g}" for k, v in a["ctrl"].items()))
        print(f"  mult. I medio {rel.mult_I.mean():.3f}  II medio {rel.mult_II.mean():.3f}  ingreso lab. I {rel.ingreso_I.mean():.3f}"
              f"  II {rel.ingreso_II.mean():.3f}")
        print("  grupos:", a["grupos"][["grupo", "apc", "lab_sobre_ingreso", "mult_prod_gasto"]].round(3).values.tolist())
        print("  remuneraciones por grupo:", (a["W"].sum() / a["W"].sum().sum()).round(3).to_dict())
        print("  categorías sin mapa:", (o.categoria == "(gasto total)").sum(), "de", len(o))
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps(R))
    return R


if __name__ == "__main__":
    calcular_todo([a for a in sys.argv[1:]] or None)
