"""
MIP con cuenta satélite de empleo: un libro por país y año con la MIP doméstica (actividad × actividad) y, debajo del
valor agregado, las filas de empleo (total, por sexo, por categoría ocupacional y por calificación), los coeficientes
directos, los requerimientos totales y los multiplicadores, más el empleo contenido en la demanda final y la matriz
ocupación × actividad.

    py -3 scripts/empleo_mip.py [pais[:anio] ...]        p. ej.  colombia  ·  brasil:2018  ·  (sin argumentos: todo)

Salida: empleo/MIP_con_empleo/<País>/MIP_empleo_<País>_<año>.xlsx  y  empleo/MIP_con_empleo/resumen_panel.csv

Totales por actividad: los del vector de empleo de cuentas nacionales (scripts/empleo_multiplicadores.py). Las aperturas
(sexo, asalariados, calificación, ocupación) salen de la encuesta de hogares: participaciones dentro de cada actividad
aplicadas al total oficial, de modo que cada apertura suma exactamente el empleo de la actividad.
    México     ENIGH 2018 (para 2008, 2012 y 2013 también: no hay otra encuesta descargada)
    México, MIP estimadas por el INEGI (clave mexico_estimada, 2003-2018): serie aparte, ENIGH 2018; total por rama =
               puestos remunerados + no dependientes de la Cuenta de Bienes y Servicios (base 2013)
    Brasil     PNAD Contínua 2015 (todos los años)
    Argentina  EPH del mismo año (2018-2023)
    Colombia   GEIH 2023; sexo × categoría (asalariado / independiente) ajustados con RAS a la Matriz de Trabajo del DANE
               del año, que trae esa apertura oficial por agrupación
    Uruguay    ECH del mismo año (2012, 2016, 2017), que da también el total por actividad (el BCU no publica empleo)
Actividad con menos de 30 casos en la encuesta: participaciones de las actividades con el mismo prefijo de código
(3 y luego 2 caracteres; en Colombia, la agrupación del DANE) o, si tampoco alcanza, del total de ocupados.
Rama de la encuesta → sector de la MIP: scripts/empleo_puente.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import empleo_multiplicadores as em  # noqa: E402
import empleo_ocupaciones as eo  # noqa: E402
from ambiental_oecd import leer_libro  # noqa: E402
from estructural import _vectores  # noqa: E402

OUT = ROOT / "empleo" / "MIP_con_empleo"
MIN_CASOS = 30

ANIOS = {
    "mexico": [2008, 2012, 2013, 2018],
    "mexico_estimada": list(range(2003, 2019)),
    "brasil": list(range(2010, 2022)),
    "argentina": list(range(2018, 2024)),
    "colombia": list(range(2015, 2025)),
    "uruguay": [2012, 2016, 2017],
}
ENCUESTA = {  # año de la encuesta usada para las aperturas
    "mexico": lambda a: 2018, "brasil": lambda a: 2015, "argentina": lambda a: a, "colombia": lambda a: 2023,
    "uruguay": lambda a: a, "mexico_estimada": lambda a: 2018,
}
UNIDAD_EMPLEO = {"mexico": "puestos de trabajo", "brasil": "ocupaciones (puestos)", "argentina": "puestos de trabajo",
                 "colombia": "trabajo equivalente a tiempo completo", "uruguay": "personas ocupadas",
                 "mexico_estimada": "puestos de trabajo remunerados y no dependientes"}


# ─────────────────────────────── encuestas ───────────────────────────────

def _argentina(codes, anio):
    """EPH del año pedido (misma lógica que empleo_ocupaciones.argentina, que fija 2023)."""
    import io
    import zipfile
    cat, _ = eo._cno()
    partes = []
    for t in (1, 2, 3, 4):
        z = zipfile.ZipFile(em.EMP / "argentina" / f"EPH_usu_{t}_Trim_{anio}_txt.zip")
        n = next(a for a in z.namelist() if "individual" in a.lower() or "personas" in a.lower())
        d = pd.read_csv(io.BytesIO(z.read(n)), sep=";", low_memory=False, dtype=str)
        partes.append(d[d.ESTADO.str.strip() == "1"])
    d = pd.concat(partes, ignore_index=True)

    cno = d.PP04D_COD.fillna("").str.strip().str.zfill(5)
    return pd.DataFrame({"codigo": em.caes_norm(d.PP04B_COD), "publico": d.PP04A.fillna("").str.strip() == "1",
                         "w": pd.to_numeric(d.PONDERA, errors="coerce") / 4, "mujer": d.CH04.str.strip() == "2",
                         "asal": d.CAT_OCUP.str.strip() == "3", "ocup": cno.str[:2].where(cno.str[:2].isin(cat.keys())),
                         "nivel": cno.str[4].map({"1": "alta", "2": "alta", "3": "media", "4": "baja"})}), cat, \
        (f"EPH {anio} (INDEC), 4 trimestres, PONDERA/4, aglomerados urbanos; rama CAES → MIP; ocupación CNO-2001 (carácter "
         "ocupacional y calificación).")


_CACHE: dict = {}


def encuesta(clave: str, anio_enc: int, codes: list[str], anio_mip: int):
    """Casos de la encuesta asignados a las actividades de la MIP del año anio_mip (columna «codigo»), con el puente
    común (scripts/empleo_puente.py). Se guarda en caché la encuesta sin asignar; la asignación usa el insumo de trabajo
    de cuentas nacionales del año de la MIP."""
    import pickle
    k = (clave, anio_enc)
    disco = ROOT / "reports" / "empleo" / f"_enc_crudo_{clave}_{anio_enc}.pkl"
    if k not in _CACHE and disco.exists():
        _CACHE[k] = pickle.loads(disco.read_bytes())
    if k not in _CACHE:
        if clave == "argentina":
            df, nombres, fuente = _argentina(codes, anio_enc)
        else:
            df, nombres, fuente = eo.PAISES[clave](codes, anio_enc) if clave == "uruguay" else eo.PAISES[clave](codes)
        df = df[df.w > 0]
        _CACHE[k] = (df, nombres, fuente)
        disco.write_bytes(pickle.dumps(_CACHE[k]))
    df, nombres, fuente = _CACHE[k]
    D, res = eo.repartir(df, clave, anio_mip, codes)
    D["ocup"] = D.ocup.fillna("?")
    D = D[["codigo", "w", "mujer", "asal", "ocup", "nivel"]]
    return D, nombres, fuente, float(res.get("Sin sector MIP", 0.0)), res


def _grupos_respaldo(codes: list[str], clave: str | None) -> dict:
    """Grupos para el respaldo de las actividades con pocos casos. Colombia: los códigos de la MIP no son jerárquicos
    (022 no es «pariente» de 023), así que se usa la agrupación del DANE (25). Resto: prefijo de 3 y luego 2 caracteres."""
    if clave == "colombia":
        g = {a: [b for b in acts if b in codes] for _, acts in em._CO_GRUPO.items() for a in acts}
        return {c: [("agrupación DANE", g.get(c, [c]))] for c in codes}
    return {c: [(f"prefijo «{str(c)[:n]}»", [k for k in codes if str(k)[:n] == str(c)[:n]]) for n in (3, 2)] for c in codes}


def _shares(D: pd.DataFrame, col: str, codes: list[str], clave: str | None = None) -> tuple[pd.DataFrame, pd.Series]:
    """Participación de cada categoría de `col` dentro de cada actividad, con respaldo jerárquico cuando hay pocos casos.
    Devuelve (participaciones actividad × categoría, origen del reparto por actividad)."""
    tab = D.pivot_table(index="codigo", columns=col, values="w", aggfunc="sum").fillna(0.0)
    casos = D.groupby("codigo").size()
    nac = tab.sum() / tab.sum().sum()
    S, origen = {}, {}
    resp = _grupos_respaldo(codes, clave)
    for c in codes:
        if casos.get(c, 0) >= MIN_CASOS:
            S[c], origen[c] = tab.loc[c] / tab.loc[c].sum(), "actividad"
            continue
        for nombre, grupo in resp[c]:
            grupo = [k for k in grupo if k in tab.index]
            if casos.reindex(grupo).fillna(0).sum() >= MIN_CASOS:
                g = tab.loc[grupo].sum()
                S[c], origen[c] = g / g.sum(), nombre
                break
        else:
            S[c], origen[c] = nac, "total de ocupados"
    return pd.DataFrame(S).T.reindex(codes).fillna(0.0), pd.Series(origen)


def ras(M0: np.ndarray, r: np.ndarray, s: np.ndarray, it: int = 5000) -> np.ndarray:
    M = M0.copy()
    for _ in range(it):
        M *= np.divide(r, M.sum(1), out=np.zeros_like(r), where=M.sum(1) > 0)[:, None]
        M *= np.divide(s, M.sum(0), out=np.zeros_like(s), where=M.sum(0) > 0)[None, :]
        if np.abs(M.sum(1) - r).max() < 1e-10 * max(r.max(), 1):
            break
    return M


# ─────────────────────────────── cálculo ───────────────────────────────

CELDAS = ["asal_H", "asal_M", "indep_H", "indep_M"]


def calcular(clave: str, anio: int) -> dict:
    R = em.calcular(clave, anio)
    F, T = R["F"], R["T"].copy()
    codes = list(T.codigo)
    ruta = ROOT / "matrices" / F.get("carpeta", F["pais"]) / F["libro"]
    m = leer_libro(ruta)
    k = m["x_en_millones"]
    Z = m["Z"].loc[codes, codes] * k
    Y = m["Y"].reindex(codes).fillna(0.0) * k
    V = _vectores(ruta, codes) * k
    x = pd.Series(T.x.values, index=codes)
    E = pd.Series(T.empleo.values, index=codes)
    anio_enc = ENCUESTA[clave](anio)
    D, nombres, fuente_enc, sin_rama, puente = encuesta(clave, anio_enc, codes, anio)
    D = D.assign(celda=np.where(D.asal, "asal_", "indep_") + np.where(D.mujer, "M", "H"))
    Sc, origen = _shares(D, "celda", codes, clave)
    Sc = Sc.reindex(columns=CELDAS).fillna(0.0)
    Sc = Sc.div(Sc.sum(1).replace(0, np.nan), axis=0).fillna(0.25)
    Cel = Sc.mul(E, axis=0)
    nota_cel = "sexo × categoría ocupacional: participaciones de la encuesta aplicadas al total de cada actividad"
    if clave == "colombia":                                             # apertura oficial de la Matriz de Trabajo
        mt = em._mt_colombia_detalle(anio)
        for g, acts in em._CO_GRUPO.items():
            acts = [a for a in acts if a in codes]
            M = ras(Cel.loc[acts].to_numpy(), E[acts].to_numpy(), mt.loc[g, CELDAS].to_numpy(float))
            Cel.loc[acts] = M
        nota_cel = ("sexo × categoría ocupacional: participaciones de la GEIH ajustadas con RAS a la Matriz de Trabajo del "
                    f"DANE {anio} (filas = empleo de cada actividad, columnas = asalariados/independientes por sexo de su "
                    "agrupación)")
    Sn, _ = _shares(D[D.nivel.notna()], "nivel", codes, clave)
    Niv = Sn.reindex(columns=eo.NIVEL).fillna(0.0)
    Niv = Niv.div(Niv.sum(1).replace(0, np.nan), axis=0).fillna(1 / 3).mul(E, axis=0)
    So, _ = _shares(D, "ocup", codes, clave)
    Ocu = So.mul(E, axis=0)                                             # actividad × ocupación, escala de cuentas nacionales
    casos = D.groupby("codigo").size().reindex(codes).fillna(0).astype(int)
    # empleo contenido en cada componente de la demanda final: diag(l)·L·Y  (por actividad que emplea)
    xs = x.replace(0, np.nan).to_numpy()
    A = np.nan_to_num(Z.to_numpy() / xs[None, :])
    L = np.linalg.inv(np.eye(len(codes)) - A)
    l = T.l_directo.to_numpy()
    EY = pd.DataFrame(l[:, None] * (L @ Y.to_numpy()), index=codes, columns=Y.columns)
    # control de la MIP: Σ_i Z_ij + importado + impuestos + VAB = x_j  y  Σ_j Z_ij + f_i = x_i
    col = Z.sum(0) + V.zm + V.t + V.va - x
    fil = Z.sum(1) + Y.sum(1) - x
    ctrl = dict(columnas=float(col.abs().max() / x.max()), filas=float(fil.abs().max() / x.max()),
                empleo_demanda=float(EY.to_numpy().sum() / E.sum() - 1), cierre=R["cierre"],
                aperturas=float(max(abs(Cel.sum(1) - E).max(), abs(Niv.sum(1) - E).max(), abs(Ocu.sum(1) - E).max())))
    return dict(clave=clave, anio=anio, F=F, T=T, codes=codes, names=m["names"], Z=Z, Y=Y, V=V, x=x, E=E, A=A, L=L,
                Cel=Cel, Niv=Niv, Ocu=Ocu, EY=EY, casos=casos, origen=origen, nombres=nombres, fuente_enc=fuente_enc,
                fuente_emp=R["fuente"], sin_rama=sin_rama, puente=puente, anio_enc=anio_enc, nota_cel=nota_cel, unidad=m["unidad"],
                ctrl=ctrl)


# ─────────────────────────────── libro ───────────────────────────────

AZ = "1F4E78"
F_ENC = PatternFill("solid", fgColor=AZ)
F_VA = PatternFill("solid", fgColor="DDEBF7")
F_EMP = PatternFill("solid", fgColor="E2EFDA")
F_SUB = PatternFill("solid", fgColor="FFF2CC")
B = Font(bold=True)
BW = Font(bold=True, color="FFFFFF")
FINO = Side(style="thin", color="A6A6A6")


def _enc(ws, f, c, v, w=None):
    x = ws.cell(f, c, v)
    x.fill, x.font = F_ENC, BW
    x.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    if w:
        ws.column_dimensions[get_column_letter(c)].width = w
    return x


def _titulo(ws, t, sub):
    ws["A1"] = t
    ws["A1"].font = Font(bold=True, size=14, color=AZ)
    ws["A2"] = sub
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells("A2:L2")
    ws.row_dimensions[2].height = 60


def _v(v):
    if isinstance(v, np.generic):
        v = v.item()
    return None if isinstance(v, float) and np.isnan(v) else v


def escala(R) -> tuple[float, str]:
    """Factor para mostrar l y e con cifras legibles: por millón, por mil millones o por billón de moneda."""
    med = float(np.nanmedian(R["T"].l_directo[R["T"].l_directo > 0]))
    for k, t in ((1.0, "millón"), (1e3, "mil millones"), (1e6, "billón")):
        if med * k >= 1:
            return k, t
    return 1e6, "billón"


def unidad_txt(R) -> str:
    return f"Valores en millones de moneda nacional a precios corrientes (libro de origen: {R['unidad'].strip().rstrip('.')})"


def hoja_mip(wb, R):
    ws = wb.create_sheet("MIP con empleo")
    codes, names = R["codes"], R["names"]
    n = len(codes)
    ue = UNIDAD_EMPLEO[R["clave"]]
    _titulo(ws, f"MIP doméstica con cuenta satélite de empleo · {R['F']['nombre']} {R['anio']}",
            f"{unidad_txt(R)}. Cuadrante intermedio: insumos domésticos (actividad × actividad). Debajo del valor agregado, "
            f"filas satélite de empleo ({ue}), que suman por columna lo mismo que la fila «Empleo total». Coeficientes por "
            "{escala(R)[1]} de producción en moneda corriente del año.")
    h = 4
    _enc(ws, h, 1, "Código", 12)
    _enc(ws, h, 2, "Actividad", 44)
    for j, c in enumerate(codes, 3):
        _enc(ws, h, j, c, 12)
        ws.cell(h + 1, j, names[c]).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(h + 1, j).font = Font(size=8)
    ws.row_dimensions[h + 1].height = 70
    yc = list(R["Y"].columns)
    for k, c in enumerate(yc + ["Demanda final total", "Producción bruta"]):
        _enc(ws, h, 3 + n + k, c, 14)
    r0 = h + 2
    Zv, Yv = R["Z"].to_numpy(), R["Y"].to_numpy()
    for i, c in enumerate(codes):
        f = r0 + i
        ws.cell(f, 1, c).font = B
        ws.cell(f, 2, names[c])
        for j in range(n):
            ws.cell(f, 3 + j, float(Zv[i, j])).number_format = "#,##0"
        for k in range(len(yc)):
            ws.cell(f, 3 + n + k, float(Yv[i, k])).number_format = "#,##0"
        ws.cell(f, 3 + n + len(yc), float(Yv[i].sum())).number_format = "#,##0"
        ws.cell(f, 4 + n + len(yc), float(R["x"].iloc[i])).number_format = "#,##0"
    T = R["T"].set_index("codigo").loc[codes]
    V = R["V"]
    k_e, t_e = escala(R)
    filas = [
        ("Consumo intermedio doméstico", R["Z"].sum(0), F_VA, "#,##0"),
        ("Consumo intermedio importado", V.zm, F_VA, "#,##0"),
        ("Impuestos netos sobre productos", V.t, F_VA, "#,##0"),
        ("Valor agregado bruto", V.va, F_VA, "#,##0"),
        ("Producción bruta", R["x"], F_VA, "#,##0"),
        (None, None, None, None),
        (f"EMPLEO ({ue})", None, F_SUB, None),
        ("Empleo total", R["E"], F_EMP, "#,##0"),
        ("  Hombres", R["Cel"].asal_H + R["Cel"].indep_H, F_EMP, "#,##0"),
        ("  Mujeres", R["Cel"].asal_M + R["Cel"].indep_M, F_EMP, "#,##0"),
        ("  Asalariados", R["Cel"].asal_H + R["Cel"].asal_M, F_EMP, "#,##0"),
        ("    asalariados hombres", R["Cel"].asal_H, F_EMP, "#,##0"),
        ("    asalariadas mujeres", R["Cel"].asal_M, F_EMP, "#,##0"),
        ("  No asalariados (cuenta propia, patrones, familiares)", R["Cel"].indep_H + R["Cel"].indep_M, F_EMP, "#,##0"),
        ("    no asalariados hombres", R["Cel"].indep_H, F_EMP, "#,##0"),
        ("    no asalariadas mujeres", R["Cel"].indep_M, F_EMP, "#,##0"),
        ("  Calificación alta (directivos, profesionales, técnicos)", R["Niv"].alta, F_EMP, "#,##0"),
        ("  Calificación media", R["Niv"].media, F_EMP, "#,##0"),
        ("  Calificación baja (ocupaciones elementales)", R["Niv"].baja, F_EMP, "#,##0"),
        (None, None, None, None),
        ("INDICADORES DE EMPLEO", None, F_SUB, None),
        (f"l: empleo directo por {t_e} de producción", T.l_directo * k_e, None, "0.000"),
        (f"e: empleo directo + indirecto por {t_e} de demanda final", T.e_total * k_e, None, "0.000"),
        ("Multiplicador de empleo tipo I (e / l)", T.multiplicador, None, "0.00"),
        ("Empleo sostenido por la demanda final de la actividad", T.empleo_sostenido, None, "#,##0"),
        ("Multiplicador de producción (Σ columna de L)", T.mult_produccion, None, "0.000"),
        ("Encadenamiento hacia atrás (BL)", T.BL, None, "0.00"),
        ("Encadenamiento hacia adelante (FL)", T.FL, None, "0.00"),
        ("Sector prioritario (1 = sí)", T.prioritario.astype(int), None, "0"),
    ]
    f = r0 + n
    for etq, vals, fill, fmt in filas:
        if etq is None:
            f += 1
            continue
        c = ws.cell(f, 2, etq)
        c.font = B
        if fill:
            for j in range(1, 3 + n):
                ws.cell(f, j).fill = fill
        if vals is not None:
            vv = pd.Series(vals).reindex(codes) if isinstance(vals, pd.Series) else vals
            for j, v in enumerate(np.asarray(vv, dtype=float)):
                cc = ws.cell(f, 3 + j, _v(float(v)))
                cc.number_format = fmt
            tot = None
            if fmt == "#,##0":
                tot = float(np.nansum(np.asarray(vv, dtype=float)))
            if tot is not None:
                ws.cell(f, 3 + n + len(yc) + 1, tot).number_format = "#,##0"
        f += 1
    ws.freeze_panes = ws.cell(r0, 3)


def _tabla(ws, df, cols, fila0):
    for j, (_, t, _, w) in enumerate(cols, 1):
        _enc(ws, fila0, j, t, w)
    ws.row_dimensions[fila0].height = 45
    for i, r in enumerate(df.itertuples(index=False), fila0 + 1):
        d = r._asdict()
        for j, (k, _, fmt, _) in enumerate(cols, 1):
            c = ws.cell(i, j, _v(d[k]))
            if fmt:
                c.number_format = fmt
    ws.freeze_panes = ws.cell(fila0 + 1, 3)
    ws.auto_filter.ref = f"A{fila0}:{get_column_letter(len(cols))}{fila0 + len(df)}"


def hoja_actividades(wb, R):
    ws = wb.create_sheet("Empleo por actividad")
    T = R["T"].set_index("codigo").loc[R["codes"]]
    Cel, Niv, E = R["Cel"], R["Niv"], R["E"]
    k_e, t_e = escala(R)
    d = pd.DataFrame({
        "codigo": R["codes"], "actividad": T.actividad.values, "empleo": E.values,
        "mujeres": ((Cel.asal_M + Cel.indep_M) / E).values, "asal": ((Cel.asal_H + Cel.asal_M) / E).values,
        "alta": (Niv.alta / E).values, "media": (Niv.media / E).values, "baja": (Niv.baja / E).values,
        "x": T.x.values, "l": T.l_directo.values * k_e, "ind": T.indirecto.values * k_e, "e": T.e_total.values * k_e,
        "mult": T.multiplicador.values, "sost": T.empleo_sostenido.values, "sost_p": T.empleo_sostenido_pct.values,
        "BL": T.BL.values, "FL": T.FL.values, "prio": np.where(T.prioritario.values, "sí", ""), "motivo": T.motivo.values,
        "casos": R["casos"].values, "origen": R["origen"].reindex(R["codes"]).values, "aviso": T.aviso.values,
    })
    _titulo(ws, f"Empleo por actividad · {R['F']['nombre']} {R['anio']}",
            f"Empleo ({UNIDAD_EMPLEO[R['clave']]}) de cuentas nacionales; aperturas con {R['fuente_enc']} "
            f"«Origen del reparto»: si la actividad tiene menos de {MIN_CASOS} casos en la encuesta se usan las de su grupo.")
    cols = [("codigo", "Código", "", 10), ("actividad", "Actividad", "", 44), ("empleo", "Empleo", "#,##0", 13),
            ("mujeres", "% mujeres", "0.0%", 9), ("asal", "% asalariados", "0.0%", 10),
            ("alta", "% calificación alta", "0.0%", 10), ("media", "% media", "0.0%", 9), ("baja", "% baja", "0.0%", 9),
            ("x", "Producción (millones)", "#,##0", 14), ("l", f"l directo (por {t_e})", "0.000", 11),
            ("ind", f"Indirecto (por {t_e})", "0.000", 11), ("e", f"e total (por {t_e})", "0.000", 11),
            ("mult", "Multiplicador de empleo", "0.00", 10), ("sost", "Empleo sostenido por su demanda final", "#,##0", 14),
            ("sost_p", "% del empleo total", "0.00%", 9), ("BL", "BL", "0.00", 7), ("FL", "FL", "0.00", 7),
            ("prio", "Prioritario", "", 9), ("motivo", "Motivo", "", 34), ("casos", "Casos en la encuesta", "0", 9),
            ("origen", "Origen del reparto", "", 18), ("aviso", "Aviso", "", 40)]
    _tabla(ws, d, cols, 4)


def hoja_demanda(wb, R):
    ws = wb.create_sheet("Empleo y demanda final")
    EY = R["EY"]
    _titulo(ws, "Empleo contenido en la demanda final",
            "Puestos de cada actividad (filas) que existen para abastecer cada componente de la demanda final (columnas): "
            "diag(l) · L · Y. La suma de cada fila es el empleo de la actividad; la suma total, el empleo de la economía "
            f"(control: {R['ctrl']['empleo_demanda']:.1e}).")
    _enc(ws, 4, 1, "Código", 10)
    _enc(ws, 4, 2, "Actividad", 44)
    for k, c in enumerate(list(EY.columns) + ["Total"], 3):
        _enc(ws, 4, k, c, 15)
    ws.row_dimensions[4].height = 45
    for i, c in enumerate(R["codes"], 5):
        ws.cell(i, 1, c)
        ws.cell(i, 2, R["names"][c])
        for k, v in enumerate(list(EY.loc[c]) + [EY.loc[c].sum()], 3):
            ws.cell(i, k, float(v)).number_format = "#,##0"
    f = 5 + len(R["codes"])
    ws.cell(f, 2, "Total").font = B
    tot = list(EY.sum()) + [EY.to_numpy().sum()]
    for k, v in enumerate(tot, 3):
        ws.cell(f, k, float(v)).number_format = "#,##0"
        ws.cell(f, k).font = B
    ws.cell(f + 1, 2, "% del empleo total").font = B
    for k, v in enumerate(tot, 3):
        ws.cell(f + 1, k, float(v / tot[-1])).number_format = "0.0%"
    ws.freeze_panes = "C5"


def hoja_ocupacion(wb, R):
    ws = wb.create_sheet("Ocupación × actividad")
    O = R["Ocu"]
    nom = R["nombres"]
    ocs = sorted(O.columns, key=lambda c: (c == "?", c))
    _titulo(ws, "Matriz de empleo por ocupación y actividad (escala de cuentas nacionales)",
            "Filas: ocupaciones; columnas: actividades de la MIP. Empleo de la actividad × participación de la ocupación en "
            f"la encuesta. Cada columna suma el empleo de la actividad. {R['fuente_enc']}")
    _enc(ws, 4, 1, "Ocupación", 9)
    _enc(ws, 4, 2, "Nombre", 50)
    for j, c in enumerate(R["codes"], 3):
        _enc(ws, 4, j, c, 11)
    _enc(ws, 4, 3 + len(R["codes"]), "Total", 13)
    for i, oc in enumerate(ocs, 5):
        ws.cell(i, 1, oc)
        ws.cell(i, 2, nom.get(oc, "Sin dato / no clasificable"))
        for j, c in enumerate(R["codes"], 3):
            ws.cell(i, j, float(O.loc[c, oc])).number_format = "#,##0"
        ws.cell(i, 3 + len(R["codes"]), float(O[oc].sum())).number_format = "#,##0"
    f = 5 + len(ocs)
    ws.cell(f, 2, "Empleo total").font = B
    for j, c in enumerate(R["codes"], 3):
        ws.cell(f, j, float(O.loc[c].sum())).number_format = "#,##0"
    ws.cell(f, 3 + len(R["codes"]), float(O.to_numpy().sum())).number_format = "#,##0"
    ws.freeze_panes = "C5"


def hoja_prioritarios(wb, R):
    ws = wb.create_sheet("Prioritarios y ocupaciones")
    T = R["T"]
    P = T[T.prioritario].sort_values("e_total", ascending=False)
    O, nom, E, Cel, Niv = R["Ocu"], R["nombres"], R["E"], R["Cel"], R["Niv"]
    _titulo(ws, "Sectores prioritarios: empleo, perfil y ocupaciones principales",
            f"Prioritarios: con peso ≥ {em.UMBRAL_PESO:.1%} de la producción, sectores clave (BL > 1 y FL > 1) más los "
            f"{em.TOP_EMPLEO} de mayor requerimiento total de empleo e (sin servicio doméstico).")
    cols = ["Código", "Actividad", "Motivo", "Empleo", f"e total (por {escala(R)[1]})", "Multiplicador", "% mujeres", "% asalariados",
            "% calificación alta", "% baja", "Ocupación principal", "%", "Segunda", "%", "Tercera", "%"]
    for j, (c, w) in enumerate(zip(cols, [10, 40, 30, 12, 9, 9, 9, 9, 9, 9, 34, 7, 34, 7, 34, 7]), 1):
        _enc(ws, 4, j, c, w)
    ws.row_dimensions[4].height = 40
    for i, s in enumerate(P.itertuples(), 5):
        c = s.codigo
        top = O.loc[c].drop("?", errors="ignore").nlargest(3) / E[c]
        vals = [(c, None), (s.actividad, None), (s.motivo, None), (s.empleo, "#,##0"), (s.e_total * escala(R)[0], "0.000"),
                (s.multiplicador, "0.00"), ((Cel.loc[c, "asal_M"] + Cel.loc[c, "indep_M"]) / E[c], "0.0%"),
                ((Cel.loc[c, "asal_H"] + Cel.loc[c, "asal_M"]) / E[c], "0.0%"), (Niv.loc[c, "alta"] / E[c], "0.0%"),
                (Niv.loc[c, "baja"] / E[c], "0.0%")]
        for oc, p in top.items():
            vals += [(f"{oc} · {nom.get(oc, '?')}", None), (p, "0.0%")]
        for j, (v, fmt) in enumerate(vals, 1):
            cc = ws.cell(i, j, _v(v))
            if fmt:
                cc.number_format = fmt
    f = 6 + len(P)
    ws.cell(f, 1, "Perfil agregado").font = Font(bold=True, size=12, color=AZ)
    pr = T.set_index("codigo").prioritario.reindex(R["codes"]).to_numpy()
    for j, c in enumerate(["", "Indicador", "Prioritarios", "Resto"], 1):
        _enc(ws, f + 1, j, c)
    tot = lambda s, m: float(s[m].sum())
    filas = [("Empleo", tot(E, pr), tot(E, ~pr), "#,##0"),
             ("% mujeres", tot(Cel.asal_M + Cel.indep_M, pr) / tot(E, pr), tot(Cel.asal_M + Cel.indep_M, ~pr) / tot(E, ~pr), "0.0%"),
             ("% asalariados", tot(Cel.asal_H + Cel.asal_M, pr) / tot(E, pr), tot(Cel.asal_H + Cel.asal_M, ~pr) / tot(E, ~pr), "0.0%"),
             ("% calificación alta", tot(Niv.alta, pr) / tot(E, pr), tot(Niv.alta, ~pr) / tot(E, ~pr), "0.0%"),
             ("% calificación media", tot(Niv.media, pr) / tot(E, pr), tot(Niv.media, ~pr) / tot(E, ~pr), "0.0%"),
             ("% calificación baja", tot(Niv.baja, pr) / tot(E, pr), tot(Niv.baja, ~pr) / tot(E, ~pr), "0.0%")]
    for i, (k, a, b, fmt) in enumerate(filas, f + 2):
        ws.cell(i, 2, k)
        ws.cell(i, 3, a).number_format = fmt
        ws.cell(i, 4, b).number_format = fmt
    ws.freeze_panes = "C5"


def hoja_matriz(wb, nombre, M, R, titulo, fmt):
    ws = wb.create_sheet(nombre)
    _titulo(ws, titulo, "Actividad × actividad, MIP doméstica.")
    _enc(ws, 4, 1, "Código", 10)
    _enc(ws, 4, 2, "Actividad", 40)
    for j, c in enumerate(R["codes"], 3):
        _enc(ws, 4, j, c, 9)
    for i, c in enumerate(R["codes"]):
        ws.cell(5 + i, 1, c)
        ws.cell(5 + i, 2, R["names"][c])
        for j in range(len(R["codes"])):
            ws.cell(5 + i, 3 + j, float(M[i, j])).number_format = fmt
    ws.freeze_panes = "C5"


def hoja_indice(wb, R):
    ws = wb.active
    ws.title = "Índice y notas"
    T, E, Cel, Niv, c = R["T"], R["E"], R["Cel"], R["Niv"], R["ctrl"]
    ws["A1"] = f"{R['F']['nombre']} {R['anio']} · Matriz insumo-producto con cuenta satélite de empleo"
    ws["A1"].font = Font(bold=True, size=15, color=AZ)
    filas = [
        ("Hojas", ""),
        ("  MIP con empleo", "MIP doméstica actividad × actividad, demanda final, valor agregado y, debajo, las filas de empleo "
                             "(total, sexo, categoría ocupacional, calificación) e indicadores (l, e, multiplicadores, BL, FL)."),
        ("  Empleo por actividad", "Tabla larga con el empleo, sus aperturas en %, los coeficientes y los sectores prioritarios."),
        ("  Empleo y demanda final", "Empleo contenido en cada componente de la demanda final (consumo, inversión, exportaciones…)."),
        ("  Ocupación × actividad", "Matriz satélite de empleo por ocupación (filas) y actividad (columnas)."),
        ("  Prioritarios y ocupaciones", "Sectores prioritarios, su perfil laboral y sus tres ocupaciones principales."),
        ("  A coeficientes / L Leontief", "Coeficientes técnicos domésticos y matriz inversa de Leontief."),
        ("", ""),
        ("Resultados", ""),
        ("  Empleo total", f"{E.sum():,.0f} ({UNIDAD_EMPLEO[R['clave']]})"),
        ("  Mujeres", f"{(Cel.asal_M + Cel.indep_M).sum() / E.sum():.1%}"),
        ("  Asalariados", f"{(Cel.asal_H + Cel.asal_M).sum() / E.sum():.1%}"),
        ("  Calificación alta / media / baja", f"{Niv.alta.sum() / E.sum():.1%} / {Niv.media.sum() / E.sum():.1%} / "
                                              f"{Niv.baja.sum() / E.sum():.1%}"),
        ("  Multiplicador de empleo (media ponderada por empleo)",
         f"{float((T.multiplicador * T.empleo).sum() / T.empleo.sum()):.2f}"),
        ("  Sectores prioritarios", f"{int(T.prioritario.sum())} de {len(T)} actividades"),
        ("", ""),
        ("Fuentes", ""),
        ("  MIP", f"{R['F']['libro']} (repositorio, carpeta matrices/), {len(T)} actividades. {unidad_txt(R)}."),
        ("  Empleo por actividad", R["fuente_emp"]),
        ("  Aperturas y ocupaciones", R["fuente_enc"] + (f" Encuesta de {R['anio_enc']} aplicada a {R['anio']}: la "
                                                         "estructura interna de cada actividad se supone estable."
                                                         if R["anio_enc"] != R["anio"] else "")),
        ("  Sexo × categoría", R["nota_cel"] + "."),
        ("  Casos sin rama", f"{R['sin_rama']:.1%} de los ocupados de la encuesta no tienen rama asignable y quedan fuera del reparto."),
        ("", ""),
        ("Método", ""),
        ("  Coeficiente directo", f"l_j = E_j / x_j (en las hojas, empleo por {escala(R)[1]} de producción)."),
        ("  Requerimiento total", "e_j = Σ_i l_i · L_ij, con L = (I − A)⁻¹ de la MIP doméstica."),
        ("  Multiplicador tipo I", "m_j = e_j / l_j. Modelo abierto (sin efecto del gasto de los hogares). El tipo II, para los "
                                   "años del análisis estructural, está en reports/estructural/."),
        ("  Empleo y demanda final", "diag(l) · L · Y; suma = empleo total."),
        ("  Calificación", "alta = directivos, profesionales y técnicos (CIUO 1-3, SINCO 1-2, CNO profesional/técnica); "
                           "media = CIUO 4-8 y 0, SINCO 3-8, CNO operativa; baja = CIUO 9, SINCO 9, CNO no calificada."),
        ("  Moneda", "l y e están en moneda corriente del año: se comparan entre sectores; entre países o años, los "
                     "multiplicadores (adimensionales)."),
        ("", ""),
        ("Controles", ""),
        ("  MIP por columnas", f"máx |Σ insumos + importado + impuestos + VAB − x| / máx x = {c['columnas']:.1e}"),
        ("  MIP por filas", f"máx |Σ Z + f − x| / máx x = {c['filas']:.1e}"),
        ("  Empleo sostenido", f"Σ e·f / Σ E − 1 = {c['cierre']:.1e}"),
        ("  Empleo por demanda final", f"Σ diag(l)·L·Y / Σ E − 1 = {c['empleo_demanda']:.1e}"),
        ("  Aperturas", f"máx |Σ apertura − E| = {c['aperturas']:.1e}"),
    ]
    if R["clave"] == "uruguay":
        filas.append(("  Residuo por columnas", "El BCU publica una producción negativa de −378,77 millones (producto 11 en A.11). "
                      "La MIP la netea contra A.6, que es el mayor productor; el VAB se deja como lo publica el BCU. Por eso A.6 y "
                      "A.11 no cierran por columna (±379 millones). Efecto en los multiplicadores de empleo: menos de 0,5 % en "
                      "cualquier actividad."))
    for i, (k, v) in enumerate(filas, 3):
        a = ws.cell(i, 1, k)
        if k and not k.startswith("  "):
            a.font = Font(bold=True, size=12, color=AZ)
        elif k:
            a.font = B
        ws.cell(i, 2, v).alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 46
    ws.column_dimensions["B"].width = 120


def escribir(R) -> Path:
    wb = Workbook()
    hoja_indice(wb, R)
    hoja_mip(wb, R)
    hoja_actividades(wb, R)
    hoja_demanda(wb, R)
    hoja_ocupacion(wb, R)
    hoja_prioritarios(wb, R)
    hoja_matriz(wb, "A coeficientes", R["A"], R, "Coeficientes técnicos domésticos A = Z x̂⁻¹", "0.0000")
    hoja_matriz(wb, "L Leontief", R["L"], R, "Matriz inversa de Leontief L = (I − A)⁻¹", "0.0000")
    d = OUT / R["F"]["pais"]
    d.mkdir(parents=True, exist_ok=True)
    ruta = d / f"MIP_empleo_{R['F']['pais']}_{R['anio']}.xlsx"
    wb.save(ruta)
    return ruta


def fila_panel(R, ruta):
    T, E, Cel, Niv = R["T"], R["E"], R["Cel"], R["Niv"]
    yc = R["EY"].sum()
    exp = next((k for k in yc.index if "xport" in k), None)
    return dict(pais=R["F"]["nombre"], anio=R["anio"], actividades=len(T), unidad=UNIDAD_EMPLEO[R["clave"]],
                empleo=E.sum(), mujeres=(Cel.asal_M + Cel.indep_M).sum() / E.sum(),
                asalariados=(Cel.asal_H + Cel.asal_M).sum() / E.sum(), calif_alta=Niv.alta.sum() / E.sum(),
                calif_media=Niv.media.sum() / E.sum(), calif_baja=Niv.baja.sum() / E.sum(),
                mult_empleo=float((T.multiplicador * T.empleo).sum() / T.empleo.sum()),
                mult_mediano=float(T.multiplicador.median()), prioritarios=int(T.prioritario.sum()),
                empleo_exportaciones=float(yc[exp] / E.sum()) if exp else np.nan, encuesta=R["anio_enc"],
                ctrl_mip=max(R["ctrl"]["columnas"], R["ctrl"]["filas"]), ctrl_empleo=R["ctrl"]["empleo_demanda"],
                libro=str(ruta.relative_to(ROOT / "empleo")))


def main():
    pedidos = []
    for a in sys.argv[1:] or list(ANIOS):
        p, _, y = a.lower().partition(":")
        pedidos += [(p, int(y))] if y else [(p, yy) for yy in ANIOS[p]]
    # La serie de MIP estimadas por el INEGI va en su propio panel: los informes leen resumen_panel.csv y no deben
    # mezclarla con las MIP oficiales.
    archivo = {False: OUT / "resumen_panel.csv", True: OUT / "resumen_panel_mexico_estimada_INEGI.csv"}
    paneles = {k: (pd.read_csv(f) if f.exists() else pd.DataFrame()) for k, f in archivo.items()}
    usados = set()
    for p, y in pedidos:
        try:
            R = calcular(p, y)
        except SystemExit as e:
            print(f"{p} {y}: se omite — {e}")
            continue
        ruta = escribir(R)
        fila = fila_panel(R, ruta)
        est = bool(R["F"].get("estimada"))
        usados.add(est)
        panel = paneles[est]
        if len(panel):
            panel = panel[~((panel.pais == fila["pais"]) & (panel.anio == y))]
        paneles[est] = pd.concat([panel, pd.DataFrame([fila])], ignore_index=True)
        c = R["ctrl"]
        print(f"{R['F']['nombre']} {y}: {fila['empleo']:,.0f} · mujeres {fila['mujeres']:.1%} · asal. {fila['asalariados']:.1%}"
              f" · mult {fila['mult_empleo']:.2f} · ctrl MIP {c['columnas']:.0e}/{c['filas']:.0e} · empleo {c['empleo_demanda']:.0e}"
              f" · aperturas {c['aperturas']:.0e}", flush=True)
    orden = {k: i for i, k in enumerate(["México", "Brasil", "Argentina", "Colombia", "Uruguay"])}
    OUT.mkdir(parents=True, exist_ok=True)
    for est in usados:
        panel = paneles[est].sort_values(["pais", "anio"], key=lambda s: s.map(orden) if s.name == "pais" else s)
        panel.to_csv(archivo[est], index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
