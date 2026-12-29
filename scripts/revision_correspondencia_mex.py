"""
México 2008, 2012, 2013 y 2018 — reglas oficiales de correspondencia inventario ↔ MIP. Las ejecuta scripts/ambiental_vectores.py.

Fuentes nuevas frente a `ambiental_mex.py`:
 · SENER, Balance Nacional de Energía 2018: Cuadro 16 (p. 36, transporte), Cuadro 18 (p. 38) y Figura 20 (p. 40), por rama.
 · SEMARNAT-INECC, Informe del INEGYCEI 1990-2022 (2025): qué contiene cada categoría.
 · INEGI, MIP 2018 a nivel clase SCIAN (producto × producto, 834 clases): filas propias de lubricantes, fertilizantes, etc.
 · INEGI, SCIAN 2018: definición de cada clase. IPCC 2006 Vol. 5 Cuadro 6.9: agua residual y DQO por industria.

Las cifras físicas del BNE sólo reparten DENTRO de una categoría: el total de cada categoría sigue siendo el del inventario.
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from ambiental_mex import COMB, DERIV, _regla, grupos, inegycei  # noqa: E402
from src.ambiental_reparto import PARTES, Reparto  # noqa: E402
from src import ambiental_hfc as hfc  # noqa: E402
from src import ambiental_cierre as cierre  # noqa: E402
from src import energia_mex as em  # noqa: E402
from src.parsers import mexico_mip  # noqa: E402

ANIO = 2018
SALIDA = ROOT / "reports" / "revision_correspondencia"
ZIP_MIP = [ROOT / "data" / "raw" / "mexico" / "mip_2018_csv.zip",
           Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\mexico\mip_2018_csv.zip")]

# ─────────────────────────────── Balance Nacional de Energía, por año ───────────────────────────────
# src/energia_mex.py lee los cuadros de SENER: BNE 2018 Cuadro 42 (2013, 2018) y BNE 2011 Cuadro 49 (2008); autotransporte, BNE 2018 Cuadro 41.
_RAMAS = {
    "Industria básica del hierro y del acero (sin gas a proceso)": "Industria básica del hierro",
    "Cemento y productos a base de cemento en plantas integradas": "Fabricación de cemento",
    "Industria química": "Industria química",
    "Minería de minerales metálicos y no metálicos": "Minería de minerales",
    "Pemex Petroquímica": "Pemex Petroquímica",
    "Pulpa, papel y cartón": "Fabricación de pulpa",
    "Vidrio y productos de vidrio": "Fabricación de vidrio",
    "Azúcares": "Elaboración de azúcares",
    "Cerveza": "Elaboración de cerveza",
    "Automóviles y camiones": "Fabricación de automóviles",
    "Construcción": "Construcción",
    "Refrescos, hielo, otras bebidas no alcohólicas y agua": "Elaboración de refrescos",
    "Productos de hule": "Fabricación de productos de hule",
    "Fertilizantes": "Fabricación de fertilizantes",
    "Productos de tabaco": "Elaboración de productos de tabaco",
}
CONCILIA = {        # categoría del inventario ← ramas del BNE
    "1A2a": ["Industria básica del hierro y del acero (sin gas a proceso)"],
    "1A2c": ["Industria química", "Pemex Petroquímica", "Fertilizantes"],
    "1A2d": ["Pulpa, papel y cartón"],
    "1A2e": ["Azúcares", "Cerveza", "Refrescos, hielo, otras bebidas no alcohólicas y agua", "Productos de tabaco"],
    "1A2g": ["Automóviles y camiones"],
    "1A2i": ["Cemento y productos a base de cemento en plantas integradas", "Minería de minerales metálicos y no metálicos"],
    "1A2k": ["Construcción"],
}


def bne(anio: int) -> dict:
    """Devuelve B (Mt CO2 por rama), BNE ((PJ, composición %) por rama), ROAD ((PJ, t/TJ) por combustible) y PHI_N."""
    tabla = em.industria(anio)
    B_, BNE_ = {}, {}
    for k, pref in _RAMAS.items():
        c = next(v for n, v in tabla.items() if n.startswith(pref))
        B_[k] = em.co2_rama(c, sin_gas=k.startswith("Industria básica"))
        tot = c.get("Total", sum(c.values()))
        BNE_[k] = (tot, {f: round(c[f] / tot * 100, 1) for f in em.FE if c.get(f) and tot})
    r = em.autotransporte(anio)
    road = {"Gasolinas y naftas": (r["Gasolinas y naftas"], em.FE["Gasolinas y naftas"]), "Diésel": (r["Diesel"], em.FE["Diesel"]),
            "Gas licuado": (r["Gas licuado"], em.FE["Gas licuado"]), "Gas seco": (r["Gas seco"], em.FE["Gas seco"])}
    return dict(B=B_, BNE=BNE_, ROAD=road, PHI_N=r["Diesel"] / r["Autotransporte"])


_b18 = bne(ANIO)
B, BNE, ROAD, PHI_N = _b18["B"], _b18["BNE"], _b18["ROAD"], _b18["PHI_N"]     # 2018: los usa el libro del piloto
FE = {"gas": em.FE["Gas seco"], "diesel": em.FE["Diesel"], "lpg": em.FE["Gas licuado"], "gasolina": em.FE["Gasolinas y naftas"]}

# DQO por tonelada (kg/t) = W (m³/t, IPCC 2006 Cuadro 6.9) × DQO (kg/m³, informe INEGYCEI Tabla 54 o IPCC).
# Donde W no se publica se usa 7 m³/t («alimenticio», el W de lácteos) o el punto medio del rango del IPCC.
DQO = [("311221", 9 * 10.0), ("3112", 3.1 * 0.85), ("3113", 11 * 2.1), ("3114", 20 * 5.0), ("3115", 7 * 2.7),
       ("3116", 13 * 4.1), ("3117", 13 * 2.5), ("31192", 7 * 6.2), ("3111", 7 * 3.3), ("3118", 7 * 3.3), ("3119", 7 * 3.3),
       ("312120", 6.3 * 3.7), ("312142", 24 * 32.8), ("31213", 24 * 25.6), ("31214", 24 * 25.6), ("3121", 7 * 3.3),
       ("3221", 162 * 0.98), ("324110", 0.6 * 1.0), ("325110", 67 * 2.9), ("325190", 67 * 2.9),
       ("32521", 0.6 * 3.7), ("3256", 3 * 0.9)]


def _dqo(clase: str) -> float:
    for p, v in sorted(DQO, key=lambda t: -len(t[0])):
        if clase.startswith(p):
            return v
    return 0.0


def mip_clase(anio: int = ANIO) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Uso total (doméstico + importado) a nivel clase; filas = clase, columnas = clase compradora.
    Devuelve (matriz, consumo privado por clase, producción doméstica por clase)."""
    raw = ZIP_MIP[1].parent
    if anio == 2012:
        # La actualización de la MIP 2012 (año base 2008) se publica solo hasta rama. Los pesos por clase (compras de
        # combustibles, fertilizantes y lubricantes; consumo privado; producción por clase para la carga orgánica) se toman
        # de la MIP 2008 por clase: mismo año base y misma clasificación (SCIAN 2007). Solo reparten dentro de cada
        # categoría del inventario; los totales son los del INEGyCEI 2012.
        return mip_clase(2008)
    if anio == 2008:
        z = zipfile.ZipFile(raw / "MEX_MIP_2008.zip")

        def lee8(n: str) -> pd.DataFrame:
            return pd.read_excel(io.BytesIO(z.read(f"MEX_MIP_2008_814 x814_PxP_{n}_CLASE.XLSX")), header=None)
        T = lee8("TOTAL")
        D = lee8("DOMESTICA")
        cods = T.iloc[10:, 1].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
        ok = cods.str.fullmatch(r"\d{6}")
        cols = T.iloc[8, 4:820].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
        U = T.iloc[10:, 4:820][ok].apply(pd.to_numeric, errors="coerce").fillna(0.0)
        U.index, U.columns = cods[ok].values, cols.values
        cj = next(j for j in range(815, 830) if "CONSUMO PRIVADO" in str(T.iloc[7, j]))
        cp = pd.to_numeric(T.iloc[10:, cj][ok], errors="coerce").fillna(0.0)
        cp.index = cods[ok].values
        cd = D.iloc[10:, 1].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
        okd = cd.str.fullmatch(r"\d{6}")
        q = pd.to_numeric(D.iloc[10:, 3][okd], errors="coerce").fillna(0.0)
        q.index = cd[okd].values
        return U, cp, q
    if anio == 2013:
        z = zipfile.ZipFile(raw / "mip_2013_csv.zip")
        nom = lambda n: f"conjunto_de_datos/mip_{n}_pb_pxp_4.csv"
    else:
        z = zipfile.ZipFile(next(p for p in ZIP_MIP if p.exists()))
        nom = lambda n: f"conjunto de datos/conjunto_de_datos_mip_{n}_pb_pxp_42018.csv"

    def lee(n: str) -> pd.DataFrame:
        t = pd.read_csv(io.BytesIO(z.read(nom(n))), encoding="utf-8-sig")
        t = t.set_index(t.columns[0])
        t.index = [str(i).split("---")[0].strip() for i in t.index]
        return t
    T, D = lee("t"), lee("d")
    di = [c for c in T.columns if c.startswith("DI---") and "|Total" not in c]
    U = T[di].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    U.columns = [c.split("|")[1].split("---")[0] for c in di]
    cp = pd.to_numeric(T[next(c for c in T.columns if "|CP---" in c)], errors="coerce").fillna(0.0)
    q = pd.to_numeric(D[D.columns[0]], errors="coerce").fillna(0.0)
    return U, cp, q


def por_rama(U: pd.DataFrame, filas: list[str], keys: list[str]) -> pd.Series:
    """Compras de las clases-fila `filas`, por rama compradora (primeros 4 dígitos)."""
    s = U.loc[[f for f in filas if f in U.index]].sum(axis=0)
    return s.groupby(s.index.str[:4]).sum().reindex(keys).fillna(0.0)


def poda(w: pd.Series, cubre: float = 0.98) -> pd.Series:
    """Ramas mínimas que cubren `cubre` de la clave. Sin esto, un reparto por compras llega a ramas con 0,0001 Gg:
    cifras sin contenido físico que no se pueden defender una por una."""
    w = w[w > 0].sort_values(ascending=False)
    n = int((w.cumsum() / w.sum() < cubre).sum()) + 1
    return w.iloc[:n]


# ─────────────────────────────────────────── cálculo ───────────────────────────────────────────
def calcular(anio: int = ANIO) -> dict:
    b_ = bne(anio)
    B, ROAD, PHI_N = b_["B"], b_["ROAD"], b_["PHI_N"]
    d = mexico_mip.parse(anio)
    keys = list(d["ind_code"])
    x = d["x"].astype(float).reindex(keys).fillna(0.0)
    G = grupos(keys)
    nombres = {k: " ".join(str(d["ind_name"][k]).split()) for k in keys}
    U, cp, q = mip_clase(anio)
    E = inegycei(anio)
    by = E.set_index("code")["total"]

    F_GAS = ["221210", "222210"]
    combustibles = por_rama(U, ["211110", "211111", "212110", *F_GAS, "324110", "324199"], keys)
    sin_feedstock = por_rama(U, ["212110", *F_GAS, "324110", "324199"], keys)     # sin la fila de petróleo y gas
    fert = por_rama(U, ["325310"], keys)
    lub = por_rama(U, ["324191"], keys)
    refin = por_rama(U, ["324110"], keys)

    # 1A2m: ramas sin rama propia en el BNE
    quim_bne = G["CHEM"] + [k for k in keys if k == "3261"]          # BNE 2011, p. 149: «Industria química» incluye plásticos (3261)
    nombradas = set(["3311", "3273", "3221", "3272", "3113", "3121", "3122", "3361", "3262", "3241"] + quim_bne)
    resto_m = [k for k in G["MANUF"] if k not in nombradas]

    # Autotransporte: dos fondos por combustible
    pesado = [k for k in ("4841", "4851", "4852", "4854", "4855", "4859", "4871") if k in keys]
    taxis = "4853"
    no_flota = set(G["AIR"] + G["WATER"] + G["RAIL"] + G["PIPE"] + pesado + [taxis] + G["ELEC"] + G["OILGAS"])
    flota = list(poda(refin[[k for k in G["SERV"] if k not in no_flota and not k.startswith("531")]]).index)   # 531: rentas inmobiliarias, no operan flotas
    gas_co2 = sum(pj * f / 1e3 for n, (pj, f) in ROAD.items() if n != "Diésel")
    die_co2 = ROAD["Diésel"][0] * ROAD["Diésel"][1] / 1e3
    tot_ruta = gas_co2 + die_co2
    h = float(cp["324110"])
    vN = refin[flota]
    fondo_gas = h + refin[taxis] + vN.sum() * (1 - PHI_N)
    fondo_die = refin[pesado].sum() + vN.sum() * PHI_N
    s_hog = (gas_co2 / tot_ruta) * h / fondo_gas
    w_ruta = pd.concat([
        refin[pesado] * (die_co2 / tot_ruta) / fondo_die,
        pd.Series({taxis: refin[taxis] * (gas_co2 / tot_ruta) / fondo_gas}),
        vN * ((gas_co2 / tot_ruta) * (1 - PHI_N) / fondo_gas + (die_co2 / tot_ruta) * PHI_N / fondo_die),
    ])

    # 3C4/3C5: fuentes de nitrógeno leídas de la Figura 38 del informe (año 2018, aprox.)
    S_FSN, S_FPRP, S_FCR = 0.53, 0.175, 0.295
    enterica = pd.Series({"1121": by.get("3A1a", 0) + by.get("3A1b", 0), "1124": by.get("3A1c", 0) + by.get("3A1d", 0),
                          "1129": sum(by.get(c, 0) for c in ("3A1e", "3A1f", "3A1g", "3A1i"))})
    cult_cr = ["1111", "1112", "1113", "1119"]
    # 3C6: según el estiércol gestionado (3A2) por especie, del mismo inventario
    gest = pd.Series({"1121": by.get("3A2a", 0) + by.get("3A2b", 0), "1122": by.get("3A2h", 0), "1123": by.get("3A2i", 0),
                      "1124": by.get("3A2c", 0) + by.get("3A2d", 0),
                      "1129": sum(by.get(c, 0) for c in ("3A2e", "3A2f", "3A2g"))})
    # 4D2: carga orgánica = producción de cada clase × kg DQO por tonelada
    carga = pd.Series({c: q[c] * _dqo(c) for c in q.index if len(c) == 6})
    carga = carga[carga > 0]
    carga_r = carga.groupby(carga.index.str[:4]).sum().reindex(keys).fillna(0.0)

    R = Reparto(keys, nombres)
    pend_2f = []
    frac_12i = B["Cemento y productos a base de cemento en plantas integradas"] / sum(B[k] for k in CONCILIA["1A2i"])
    t12c = sum(B[k] for k in CONCILIA["1A2c"])
    t12e = sum(B[k] for k in CONCILIA["1A2e"])
    m_total = float(by["1A2m"])
    # El 1A2m se reparte en CO2 + resto; las fracciones de vidrio y hule se calculan sobre el CO2 del BNE / CO2 oficial
    co2_m = float(E.set_index("code").loc["1A2m", "CO2"])
    f_vid, f_hul = B["Vidrio y productos de vidrio"] / co2_m, B["Productos de hule"] / co2_m

    for _, r in E.iterrows():
        c = r["code"]
        partes = ({"comb_CO2_Mt": r["CO2"], "comb_CH4N2O_Mt": r["total"] - r["CO2"]} if c.startswith("1A")
                  else {"no_comb_Mt": r["total"]})
        R.categoria(c, r["categoria"], partes, ref=[(int(r["fila"]), r["col_total"], 1.0)])
        if abs(r["total"]) < 1e-12:
            continue                                                 # sin emisión en 2018: no genera ninguna fila
        g, _k = _regla(c)
        if g == "EXCL":
            R.excluida(c, "uso de la tierra y quema de biomasa en tierras, fuera del alcance")
        elif c.startswith("2F"):
            pend_2f.append(c)                                        # gases fluorados: al final, cuando 1A3b ya está repartido
        elif c.startswith(("2G2", "2G3", "2G4")):
            cierre.n2o_productos(R, "mexico", anio, c) if c.startswith("2G3") else R.no_asignada(c, "sin actividad generadora única (equipos y productos en uso)")
        elif c == "1A2a":
            R.asignar(c, ["3311"], regla="BNE: Industria básica del hierro y del acero")
        elif c == "1A2b":
            R.asignar(c, G["NONFE"], combustibles[G["NONFE"]], regla="compras de combustibles (clases 2111, 2121, 2212, 324110, 324199)")
        elif c == "1A2c":
            R.asignar(c, ["3251"], frac=B["Pemex Petroquímica"] / t12c, regla="BNE: Pemex Petroquímica")
            R.asignar(c, ["3253"], frac=B["Fertilizantes"] / t12c, regla="BNE: Fertilizantes")
            R.asignar(c, quim_bne, combustibles[quim_bne], frac=B["Industria química"] / t12c,
                      regla="BNE: Industria química, entre ramas por compras de combustibles")
        elif c == "1A2d":
            R.asignar(c, ["3221"], regla="BNE: Pulpa, papel y cartón")
        elif c == "1A2e":
            R.asignar(c, ["3113"], frac=B["Azúcares"] / t12e, regla="BNE: Azúcares (combustible fósil; el bagazo es biogénico)")
            R.asignar(c, ["3121"], frac=(B["Cerveza"] + B["Refrescos, hielo, otras bebidas no alcohólicas y agua"]) / t12e,
                      regla="BNE: Cerveza + refrescos y agua")
            R.asignar(c, ["3122"], frac=B["Productos de tabaco"] / t12e, regla="BNE: Tabaco")
        elif c == "1A2g":
            R.asignar(c, ["3361"], regla="BNE: Automóviles y camiones")
        elif c == "1A2i":
            R.asignar(c, ["3273"], frac=frac_12i, regla="BNE: Cemento (el inventario lo reporta en esta categoría; conciliado)")
            acts = ["2122", "2123"]
            R.asignar(c, acts, combustibles[acts], frac=1 - frac_12i, regla="BNE: Minería, entre ramas por compras de combustibles")
        elif c == "1A2k":
            R.asignar(c, G["CONSTR"], combustibles[G["CONSTR"]], regla="BNE: Construcción, entre ramas por compras de combustibles")
        elif c == "1A2m":
            R.asignar(c, ["3272"], frac=f_vid, regla="BNE: Vidrio")
            R.asignar(c, ["3262"], frac=f_hul, regla="BNE: Productos de hule")
            w = poda(sin_feedstock[resto_m])
            R.asignar(c, list(w.index), w, frac=1 - f_vid - f_hul,
                      regla="BNE: Otras ramas, entre ramas sin rama propia en el BNE, por compras de combustibles")
        elif c == "1A3b":
            R.hogares(c, s_hog, f"BNE por combustible + consumo privado de la clase 324110 ({s_hog:.1%})")
            R.asignar(c, list(w_ruta.index), w_ruta, frac=1 - s_hog,
                      regla="BNE: diésel a carga y pasajeros; gasolina a taxis; flotas propias de comercio y servicios en ambos")
        elif c == "1A4a":
            acts = [k for k in G["SERV"] if not k.startswith(("488", "491", "492", "493"))]
            w = poda(refin[acts] + por_rama(U, F_GAS, keys)[acts])
            R.asignar(c, list(w.index), w, regla="compras de la clase 324110 y gas por ducto, sin servicios de transporte y almacenamiento")
        elif c == "1A4c":
            R.asignar(c, G["AGRO"], refin[G["AGRO"]], regla="compras de la clase 324110 (el inventario: diésel y gas licuado)")
        elif c == "2A4":
            cierre.carbonatos(R, "mexico", anio, c)
        elif c in ("2B1", "2B2", "2B4", "2B6", "2B7", "2B8", "2B9"):
            R.asignar(c, ["3251"], regla="SCIAN: la clase de este producto está en la rama 3251")
        elif c == "2D1":
            # Uso industrial y de transporte (IPCC 2006, Vol. 3, Cap. 5): sin finanzas ni demás servicios. Sin la propia refinación,
            # que compra lubricantes como insumo de mezcla.
            usos = [k for k in keys if k.startswith(("11", "21", "23", "31", "32", "33", "48", "49")) and k != "3241"]
            comp = poda(lub[usos])
            s_h = float(cp["324191"]) / (comp.sum() + float(cp["324191"]))
            R.hogares(c, s_h, f"consumo privado de la clase 324191 ({s_h:.1%})")
            R.asignar(c, list(comp.index), comp, frac=1 - s_h,
                      regla="compras de la clase 324191 Aceites y grasas lubricantes, en industria y transporte")
        elif c == "2D2":
            cierre.parafina(R, c)
        elif c == "3C1b":
            R.asignar(c, ["1111", "1119"], pd.Series({"1111": 1 - 0.5327, "1119": 0.5327}),
                      regla="cultivos del informe (Fig. 43, 2022): caña 53,3 %; cereales, oleaginosas y leguminosas 46,7 %")
        elif c in ("3C2", "3C3"):
            R.asignar(c, G["CULT"], fert[G["CULT"]], regla="compras de la clase 325310 Fertilizantes")
        elif c in ("3C4", "3C5"):
            R.asignar(c, G["CULT"], fert[G["CULT"]], frac=S_FSN, regla="fertilizante sintético: compras de la clase 325310")
            R.asignar(c, cult_cr, x[cult_cr], frac=S_FCR, regla="residuos de cultivo: producción de los cultivos de campo")
            R.asignar(c, list(enterica.index), enterica, frac=S_FPRP, regla="pastoreo: fermentación entérica (3A1) por especie, mismo inventario")
        elif c == "3C6":
            R.asignar(c, list(gest.index), gest, regla="gestión del estiércol (3A2) por especie, mismo inventario")
        elif c in ("4A1", "4A2", "4A3", "4B", "4C1"):
            rama_res = "5622" if "5622" in keys else "5621"          # MIP 2008: una sola rama de manejo de desechos
            R.asignar(c, [rama_res], regla="SCIAN 5622: tratamiento y disposición final (rellenos, incineración)")
        elif c == "4C2":
            R.hogares(c, 1.0, "quema en traspatio de viviendas (informe, p. 171)")
        elif c == "4D2":
            acts = list(carga_r[carga_r > 0].index)
            R.asignar(c, acts, carga_r[acts], regla="carga orgánica: producción por clase × kg DQO/t (IPCC Cuadro 6.9 + informe Tabla 54)")
        elif g == "HOGARES":
            R.hogares(c)
        else:                                                        # se mantiene como estaba
            acts = G[g]
            w = combustibles[acts] if _k == "comb" else x[acts]
            if len(acts) > 1 and w.sum() <= 0:
                w = x[acts]
            R.asignar(c, acts, w, regla="directo" if len(acts) == 1 else ("compras de combustibles" if _k == "comb" else "producción de la MIP"))
    hfc.repartir(R, "mexico", anio, pend_2f, hfc.gases_mexico(anio))
    R.verificar()
    aux = dict(s_hog=s_hog, fondo_gas=fondo_gas, fondo_die=fondo_die, gas_co2=gas_co2, die_co2=die_co2, refin=refin, flota=flota,
               pesado=pesado, h=h, resto_m=resto_m, m_total=m_total, f_vid=f_vid, f_hul=f_hul, frac_12i=frac_12i, carga_r=carga_r, cp=cp,
               comb=combustibles, sinf=sin_feedstock, U=U, q=q)
    return dict(d=d, keys=keys, x=x, G=G, E=E, R=R, nombres=nombres, aux=aux)


def multiplicadores(d: dict, keys: list[str], e: pd.Series) -> pd.Series:
    Z = d["Z"].astype(float).reindex(index=keys, columns=keys).fillna(0.0).values
    x = d["x"].astype(float).reindex(keys).fillna(0.0).values
    xi = np.divide(1.0, x, out=np.zeros_like(x), where=x > 0)
    L = np.linalg.inv(np.eye(len(keys)) - Z * xi)
    return pd.Series((e.reindex(keys).fillna(0.0).values * xi) @ L, index=keys)


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    r = calcular()
    R, keys, x, E = r["R"], r["keys"], r["x"], r["E"]
    a = r["aux"]
    tot = R.totales()
    print("Totales (Mt):", {k: round(v, 3) for k, v in tot.items()})
    print("Inventario sin excluidas:", round(float(E.total.sum()) - tot["excluida"], 3))

    print("\n── Conciliación 1A2 ──")
    co2 = E.set_index("code")["CO2"]
    for c, l in CONCILIA.items():
        b = sum(B[k] for k in l)
        print(f"{c}: inventario {co2[c]:.3f}  BNE {b:.3f}  razón {b / co2[c]:.3f}")
    print(f"1A2m: inventario {co2['1A2m']:.3f}; vidrio + hule {B['Vidrio y productos de vidrio'] + B['Productos de hule']:.3f}")

    print("\n── Autotransporte ──")
    print(f"CO2 BNE: gasolina+GLP+gas {a['gas_co2']:.2f}, diésel {a['die_co2']:.2f}; inventario CO2 {co2['1A3b']:.2f}")
    print(f"Consumo privado 324110: {a['h']:,.0f}; fondos gas {a['fondo_gas']:,.0f}, diésel {a['fondo_die']:,.0f}; flota propia {a['refin'][a['flota']].sum():,.0f}")
    print(f"Hogares {a['s_hog']:.1%}")
    man = [k for k in r["G"]["MANUF"]]
    print(f"Compras de 324110: manufactura {a['refin'][man].sum():,.0f} (excl. química/acero/min: {a['refin'][[k for k in man if k not in r['G']['CHEM'] + r['G']['STEEL'] + r['G']['MINNM']]].sum():,.0f})")

    rn = R.reparto()
    rn["mt"] = rn[list(PARTES)].sum(axis=1)
    nuevo = rn.groupby("codigo_mip").mt.sum()
    ov = pd.read_csv(ROOT / "data" / "ambiental" / "_anteriores" / "entrega_2026-10-23" / f"completo_mexico_{ANIO}.csv", dtype={"codigo": str}).set_index("codigo")
    viejo = ov.total_Mt
    comp = pd.DataFrame({"antes": viejo, "ahora": nuevo}).fillna(0.0).drop(index=["NO_ASIGNADA"], errors="ignore")
    comp["dif"] = comp.ahora - comp.antes
    comp["nombre"] = pd.Series(r["nombres"])
    print("\n── Mayores cambios (Mt) ──")
    print(comp.reindex(comp.dif.abs().sort_values(ascending=False).index).head(25).round(2).to_string())
    print("\nNo asignada: antes", round(float(ov.loc["NO_ASIGNADA", "total_Mt"]), 2), "ahora", round(tot["no_asignada"], 2))
    print("Hogares: antes", round(float(viejo["HOGARES"]), 2), "ahora", round(float(nuevo["HOGARES"]), 2))
    m0, m1 = multiplicadores(r["d"], keys, viejo), multiplicadores(r["d"], keys, nuevo)
    print("\nCorrelación de rangos de multiplicadores:", round(m0.rank().corr(m1.rank()), 3))
    print("Filas: antes", len(pd.read_csv(ROOT / "data" / "ambiental" / "_anteriores" / "entrega_2026-10-23" / "trazas" / f"reparto_mexico_{ANIO}.csv")), "ahora", len(rn))
    for code in ("1A2m", "1A3b", "1A4a", "1A2c", "4D2", "3C4", "2D1"):
        g = rn[rn.code == code].groupby(["codigo_mip", "actividad"]).mt.sum().sort_values(ascending=False)
        print(f"\n{code} ({g.sum():.2f} Mt, {len(g)} destinos):")
        print((g.head(8).round(3)).to_string())


def corrida(anios=(2008, 2012, 2013, 2018)):
    import revision_comun as rc
    est, ctrl = [], []
    for y in anios:
        r = calcular(y)
        R = r["R"]
        ctrl.append(rc.controles("mexico", y, R, float(R.puente().total_Mt.sum())))
        print(f"── {y}: hogares en 1A3b {r['aux']['s_hog']:.1%}")
        if (rc.TRAZAS / f"reparto_mexico_{y}.csv").exists():          # 2012 no estaba en la entrega anterior
            est.append(rc.estado("mexico", y, R))
            print(rc.cambios("mexico", y, R, 10).to_string())
        co2 = r["E"].set_index("code")["CO2"]
        b = bne(y)
        print({c: round(sum(b["B"][k] for k in l) / float(co2[c]), 3) for c, l in CONCILIA.items()}, "1A2m", round(float(co2["1A2m"]), 2),
              "ruta BNE/inv", round(sum(pj * f / 1e3 for pj, f in b["ROAD"].values()) / float(co2["1A3b"]), 3))
    return pd.concat(est), pd.DataFrame(ctrl)


if __name__ == "__main__":
    e, c = corrida()
    print(c.round(3).to_string())
    print(e.groupby(["anio", "estado"]).size().unstack().to_string())
