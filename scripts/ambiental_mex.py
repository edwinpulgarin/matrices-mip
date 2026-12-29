"""
México — emisiones de GEI por rama de la MIP oficial de INEGI (262 ramas SCIAN en 2008 y 2013, 263 en 2018) desde el
inventario oficial.

 · Emisiones: Inventario Nacional de Emisiones de Gases y Compuestos de Efecto Invernadero (INEGyCEI 1990-2019, INECC,
   IPCC 2006, `data/ambiental/inventarios/mex/INEGyCEI_1990-2019_IPCC_2006_IIN.xlsx`), una hoja por año, en Gg CO2e
   (PCG del AR5: CH4 28, N2O 265). Se usan las subcategorías hoja: 1.A.2 por rama, fugitivas, procesos 2.A-2.H,
   ganado por especie, suelos, residuos y aguas residuales. Sin 3.B y 3.D (uso de la tierra, productos de madera) ni la
   quema de biomasa en tierras forestales, praderas y otras (3.C.1.a/c/d), igual que en los demás países.
 · Este módulo lee el inventario, define los grupos de ramas y hace la triangulación; las reglas de cada categoría están
   en `scripts/revision_correspondencia_mex.py`.
 · Una categoría → una rama de la MIP: valor oficial, sin reparto. Una categoría → varias ramas: el Balance Nacional de
   Energía de SENER donde nombra la rama; si no, compras de combustibles en la MIP por clase (doméstica + importada).
 · Autotransporte: dos fondos por combustible del BNE (gasolina y diésel), con hogares, carga y pasajeros, taxis y flotas.
 · El cemento está en 1.A.2.i, no en 1.A.2.m: lo confirma la conciliación con el BNE.
 · Triangulación: INEGyCEI frente a EDGAR (CO2 fósil de combustión por bloque y GEI total por sector).
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


ANIOS = [2008, 2012, 2013, 2018]          # 2012: MIP actualizada del INEGI (año base 2008)
INEGYCEI = ROOT / "data" / "ambiental" / "inventarios" / "mex" / "INEGyCEI_1990-2019_IPCC_2006_IIN.xlsx"
AR5 = ROOT / "data" / "ambiental" / "edgar" / "ar5" / "x" / "EDGAR_AR5_GHG_1970_2024.xlsx"
CO2F = ROOT / "data" / "ambiental" / "edgar" / "co2" / "x" / "IEA_EDGAR_CO2_1970_2024.xlsx"

META = {
    "Institución": "Instituto Nacional de Ecología y Cambio Climático — INECC (Gobierno de México)",
    "Documento": "Inventario Nacional de Emisiones de Gases y Compuestos de Efecto Invernadero (INEGyCEI) 1990-2019, IPCC 2006",
    "URL": "https://www.gob.mx/inecc/acciones-y-programas/inventario-nacional-de-emisiones-de-gases-y-compuestos-de-efecto-invernadero",
    "Archivo en el repositorio": "data/ambiental/inventarios/mex/INEGyCEI_1990-2019_IPCC_2006_IIN.xlsx (entregado por el equipo)",
    "Unidades": "Gg CO2e, PCG del AR5 (CH4 28, N2O 265), como en la hoja",
    "Qué se muestra": "La hoja del año completa, celda por celda (columnas A, B, C… = las del archivo del INECC)",
    "Columna usada": "«EMISIONES NETAS» de cada subcategoría (total de gases); combustión separada en CO2 y el resto",
}
COMB = ["2111", "2121", "2212", "2222", "3241"]          # ramas cuyo producto es combustible fósil (2222 = gas en SCIAN 2007)
DERIV = "3241"


def _n(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


# ─────────────────────────────── grupos de ramas (por código SCIAN, sirven para 2007 y 2013) ───────────────────────────────
def grupos(keys: list[str]) -> dict:
    def p(*pref, menos=()):
        return [k for k in keys if k.startswith(pref) and not k.startswith(menos or ("#",))]

    G = {
        "ELEC": p("2211"), "OILGAS": p("2111"), "CARBON": p("2121"), "REFIN": p("3241"),
        "GASDUCTO": p("2111", "4862", "2212", "2222"),
        "MINERIA": p("2121", "2122", "2123", "2131"),
        "STEEL": p("3311", "3312"), "STEEL_BAS": p("3311"), "ALUM": p("3313"), "NONFE_X": p("3314"),
        "NONFE": p("3313", "3314"),
        "CHEM": p("325"), "CHEM_BAS": p("3251"), "PETROQ": p("3251", "3252"), "ABONOS": p("3253"),
        "PAPER": p("3221", "3222", "3231"), "PULP": p("3221"),
        "FOOD": p("311", "312"), "MINNM": p("327"), "CEMENTO": p("3273"), "CAL": p("3274"), "VIDRIO": p("3272"),
        "TEQ": p("336"), "MAQ": p("332", "333", "334", "335"), "ELECTRON": p("3344"),
        "WOOD": p("321"), "TEXT": p("313", "314", "315", "316"),
        "CONSTR": p("236", "237", "238"),
        "MANUF": p("31", "32", "33", menos=("3241",)),
        "AIR": p("4811", "4812"), "ROAD": p("4841", "485", "4871"), "RAIL": p("4821"),
        "WATER": p("4831", "4832", "4872"), "PIPE": p("4862", "4869"),
        "SERV": p("4", "5", "6", "7", "8", "9", menos=("481", "482", "483", "484", "485", "486", "4871", "4872")),
        "AGRO": p("11"), "CULT": p("111"),
        "BOVINO": p("1121"), "PORCINO": p("1122"), "AVES": p("1123"), "OVICAPRINO": p("1124"), "OTROS_ANIM": p("1129"),
        "CRIA": p("1121", "1122", "1123", "1124", "1129"), "RUMIANTES": p("1121", "1124"),
        "ARROZ": p("1111"),
        "RESIDUOS": p("562"), "AGUA": p("2213", "2221"),
    }
    G["INDUSTRIA"] = G["MANUF"] + G["MINERIA"]
    G["SUELOS"] = G["CULT"] + G["RUMIANTES"]
    G["AGUAS_IND"] = G["FOOD"] + G["PULP"] + G["CHEM"] + G["REFIN"]
    G["TODAS"] = keys
    vacios = [g for g, v in G.items() if not v]
    assert not vacios, f"grupos sin ramas: {vacios}"
    return G


# subcategoría INEGyCEI (prefijo más largo gana) → (grupo, clave de reparto). None = fuera del vector; "EXCL" = no se cuenta
MAPA = [
    ("1A1a", "ELEC", "comb"), ("1A1b", "REFIN", "comb"), ("1A1c", "OILGAS", "comb"),
    ("1A2a", "STEEL", "comb"), ("1A2b", "NONFE", "comb"), ("1A2c", "CHEM", "comb"), ("1A2d", "PAPER", "comb"),
    ("1A2e", "FOOD", "comb"), ("1A2f", "MINNM", "comb"), ("1A2g", "TEQ", "comb"), ("1A2h", "MAQ", "comb"),
    ("1A2i", "MINERIA", "comb"), ("1A2j", "WOOD", "comb"), ("1A2k", "CONSTR", "comb"), ("1A2l", "TEXT", "comb"),
    ("1A2m", "INDUSTRIA", "comb"),
    ("1A3a", "AIR", "comb"), ("1A3b", "RUTA", "comb"), ("1A3c", "RAIL", "comb"), ("1A3d", "WATER", "comb"),
    ("1A3e", "PIPE", "comb"), ("1A4a", "SERV", "comb"), ("1A4b", "HOGARES", None), ("1A4c", "AGRO", "comb"),
    ("1B1", "CARBON", "x"), ("1B2biii", "GASDUCTO", "x"), ("1B2", "OILGAS", "x"),
    ("2A1", "CEMENTO", "x"), ("2A2", "CAL", "x"), ("2A3", "VIDRIO", "x"), ("2A", "MINNM", "x"),
    ("2B1", "ABONOS", "x"), ("2B2", "ABONOS", "x"), ("2B8", "PETROQ", "x"), ("2B9", "CHEM_BAS", "x"), ("2B", "CHEM", "x"),
    ("2C1", "STEEL_BAS", "x"), ("2C2", "STEEL_BAS", "x"), ("2C3", "ALUM", "x"), ("2C", "NONFE_X", "x"),
    ("2D", "TODAS", "comb"), ("2E", "ELECTRON", "x"), ("2F", None, None), ("2G1", "ELEC", "x"), ("2G", None, None),
    ("2H1", "PULP", "x"), ("2H", "FOOD", "x"),
    ("3A1a", "BOVINO", "x"), ("3A1b", "BOVINO", "x"), ("3A1c", "OVICAPRINO", "x"), ("3A1d", "OVICAPRINO", "x"),
    ("3A1h", "PORCINO", "x"), ("3A1", "OTROS_ANIM", "x"),
    ("3A2a", "BOVINO", "x"), ("3A2b", "BOVINO", "x"), ("3A2c", "OVICAPRINO", "x"), ("3A2d", "OVICAPRINO", "x"),
    ("3A2h", "PORCINO", "x"), ("3A2i", "AVES", "x"), ("3A2", "OTROS_ANIM", "x"),
    ("3B", "EXCL", None), ("3D", "EXCL", None),
    ("3C1b", "CULT", "x"), ("3C1", "EXCL", None),                       # sólo la quema de residuos agrícolas es actividad
    ("3C2", "CULT", "x"), ("3C3", "CULT", "x"), ("3C4", "SUELOS", "x"), ("3C5", "SUELOS", "x"),
    ("3C6", "CRIA", "x"), ("3C7", "ARROZ", "x"),
    ("4D1", "AGUA", "x"), ("4D2", "AGUAS_IND", "x"), ("4", "RESIDUOS", "x"),
]


def _prefijo(code: str, p: str) -> bool:
    """Prefijo IPCC que no corta un número: «1B2ai» no es prefijo de «1B2aii», ni «2B1» de «2B10»."""
    if not code.startswith(p):
        return False
    if len(code) == len(p):
        return True
    a, b = p[-1], code[len(p)]
    return not ((a in "ivx" and b in "ivx") or (a.isdigit() and b.isdigit()))


def _regla(code: str):
    for p, g, k in sorted(MAPA, key=lambda t: -len(t[0])):
        if _prefijo(code, p):
            return g, k
    raise KeyError(code)


# ───────────────────────────────────────────── fuentes de emisiones ─────────────────────────────────────────────
def hoja_fuente(anio: int) -> pd.DataFrame:
    """La hoja del año del INEGyCEI tal como viene: una fila por fila de Excel, columnas A, B, C…"""
    from openpyxl.utils import get_column_letter
    ws = openpyxl.load_workbook(INEGYCEI, read_only=True, data_only=True)[str(anio)]
    filas = list(ws.iter_rows(values_only=True))
    n = max(len(r) for r in filas)
    return pd.DataFrame([list(r) + [None] * (n - len(r)) for r in filas],
                        columns=[get_column_letter(j + 1) for j in range(n)])


def inegycei(anio: int) -> pd.DataFrame:
    """Subcategorías hoja del año, en Mt CO2e: code, categoria, CO2, CH4N2O, total (sin bunkers), fila y columna
    de la hoja oficial donde está el total."""
    from openpyxl.utils import get_column_letter
    ws = openpyxl.load_workbook(INEGYCEI, read_only=True, data_only=True)[str(anio)]
    filas = list(ws.iter_rows(values_only=True))
    enc = filas[3]
    j_co2, j_ch4, j_n2o = 1, 2, 3
    j_tot = next(j for j, v in enumerate(enc) if v and str(v).startswith("EMISIONES NETAS"))
    num = lambda v: float(v) if isinstance(v, (int, float)) else 0.0
    reg = []
    for i, r in enumerate(filas[8:], start=8):
        m = re.match(r"\s*\[?\s*(\d[0-9A-Za-z]*)\s*\]?\s*(.*)", str(r[0] or ""))
        if not m:
            if str(r[0] or "").startswith("EMISIONES NETAS") and reg:
                break                                                    # segundo total: fin del cuadro
            continue
        reg.append((m.group(1), m.group(2).strip(), num(r[j_co2]), num(r[j_ch4]) + num(r[j_n2o]), num(r[j_tot]), i))
    d = pd.DataFrame(reg, columns=["code", "categoria", "CO2", "CH4N2O", "total", "fila"])
    d["col_total"] = get_column_letter(j_tot + 1)
    # hojas: ninguna otra subcategoría la tiene como prefijo (3A2g aparece dos veces: «mulas y asnos» y «otros»)
    codes = list(d.code)
    hoja = [not any(o != c and _prefijo(o, c) for o in codes) for c in codes]
    tope = d.set_index("code").total.groupby(level=0).first()
    d = d[hoja].copy()
    # control: las hojas suman los totales de los cuatro sectores
    for s in "1234":
        dif = d.loc[d.code.str.startswith(s), "total"].sum() - tope[s]
        assert abs(dif) < 1e-3 * max(1.0, abs(tope[s])), (anio, s, dif)
    d[["CO2", "CH4N2O", "total"]] /= 1e3                                 # Gg → Mt
    rep = d.groupby("code").cumcount()                                   # 3A2g repetido: «·2» en la segunda
    d["code"] = [c if k == 0 else f"{c}·{k + 1}" for c, k in zip(d.code, rep)]
    return d


def edgar() -> tuple[pd.DataFrame, pd.DataFrame]:
    a = pd.read_excel(AR5, "IPCC 2006", header=9)
    c = pd.read_excel(CO2F, "IPCC 2006", header=9)
    f = lambda t: t[(t.Country_code_A3 == "MEX") & (t.fossil_bio == "fossil")].set_index(
        "ipcc_code_2006_for_standard_report").filter(like="Y_").fillna(0) / 1e3
    return f(a), f(c)


# ─────────────────────────────────────────────────── cálculo ───────────────────────────────────────────────────
def triangulacion(anio: int, A: pd.DataFrame, C: pd.DataFrame) -> pd.DataFrame:
    """INEGyCEI frente a EDGAR: CO2 fósil de combustión por bloque; GEI total por sector (EDGAR sin LULUCF)."""
    E = inegycei(anio)
    ing = E.set_index("code")
    ic = lambda *p: float(ing.loc[[i for i in ing.index if i.startswith(p)], "CO2"].sum())
    it = lambda *p: float(ing.loc[[i for i in ing.index if i.startswith(p)], "total"].sum())
    cc, aa = C[f"Y_{anio}"], A[f"Y_{anio}"]
    eg = lambda s, *p: float(s[[i for i in s.index if str(i).startswith(p)]].sum())
    tri = pd.DataFrame([
        ("CO2 · Electricidad (1A1a)", ic("1A1a"), eg(cc, "1.A.1.a")),
        ("CO2 · Refinación y otras energéticas (1A1b-c)", ic("1A1b", "1A1c"), eg(cc, "1.A.1.bc")),
        ("CO2 · Industria (1A2)", ic("1A2"), eg(cc, "1.A.2")),
        ("CO2 · Transporte (1A3)", ic("1A3"), eg(cc, "1.A.3")),
        ("CO2 · Otros sectores (1A4)", ic("1A4"), eg(cc, "1.A.4", "1.A.5")),
        ("CO2 · Total combustión (1A)", ic("1A"), eg(cc, "1.A")),
        ("GEI · Fugitivas (1B)", it("1B"), eg(aa, "1.B")),
        ("GEI · Procesos (2)", it("2"), eg(aa, "2.")),
        ("GEI · Agro sin LULUCF (3A, 3C)", it("3A", "3C1b", "3C2", "3C3", "3C4", "3C5", "3C6", "3C7"), eg(aa, "3.")),
        ("GEI · Residuos (4)", it("4"), eg(aa, "4.")),
    ], columns=["bloque", "INEGyCEI_Mt", "EDGAR_Mt"]).set_index("bloque")
    tri["EDGAR/INEGyCEI"] = tri.EDGAR_Mt / tri.INEGyCEI_Mt

    return tri


def main() -> None:
    from ambiental_vectores import generar
    anios = ANIOS if len(sys.argv) < 2 else [int(v) for v in sys.argv[1:]]
    A, C = edgar()
    tris = []
    for y in anios:
        t = triangulacion(y, A, C).reset_index()
        t.insert(0, "anio", y)
        tris.append(t)
        print(f"\n── {y} ──")
        print(t.round(2).to_string())
    if len(anios) > 1:
        pd.concat(tris).to_csv(ROOT / "data" / "ambiental" / "triangulacion_inegycei_edgar_mexico.csv", index=False)
    generar(["mexico"], anios)


if __name__ == "__main__":
    main()
