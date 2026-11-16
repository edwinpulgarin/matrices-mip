"""
Argentina — emisiones de GEI por actividad de la MIP (107/108 actividades; 162 en 2004) desde el inventario oficial.

 · Emisiones: Inventario Nacional de GEI (INGEI, serie 1990-2022, inventariogei.ambiente.gob.ar), por categoría IPCC
   fina (1A2 por rama, procesos, ganadería por especie, aguas residuales industriales por rama), en MtCO2e (CO2+CH4+N2O+
   gases F). Sin el sector 4 (uso de la tierra y quema de biomasa), igual que en los demás países.
 · Este módulo lee las fuentes, define los grupos y hace la triangulación; las reglas de cada categoría están en
   `scripts/revision_correspondencia_arg.py`.
 · Una categoría → una actividad de la MIP: valor oficial, sin reparto. Una categoría → varias actividades: combustión
   por las compras de combustibles fósiles en la MIP, ponderadas por el CO2 por peso de cada combustible.
 · Transporte carretero: dos fondos por combustible (gasolina y gasoil), más GNC a vehículos livianos.
 · 2023: el INGEI llega a 2022. No se genera vector para 2023: no hay dato oficial (antes se extrapolaba con EDGAR).
 · Triangulación: INGEI 1A frente al CO2 de combustión del balance energético (src/energia_arg.py) y frente a EDGAR.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src import energia_arg as ea
from src.parsers.argentina import parse

RAW = Path(r"c:/Users/edwin/Documents/MIP V2/data/raw/argentina")
ANIOS = {2004: "cou_2004.xls", 2018: "cou_2018.xls", 2019: "cou_2019.xls", 2020: "cou_2020.xls",
         2021: "cou_2021.xls", 2022: "cou_2022.xls"}      # 2023: el INGEI llega a 2022, no hay dato oficial
META = {
    "Institución": "Ministerio de Ambiente de la Nación / Dirección Nacional de Cambio Climático — Inventario Nacional de GEI (Argentina)",
    "Documento": "Serie del Inventario Nacional de Gases de Efecto Invernadero 1990-2022 (emisiones por categoría IPCC y gas)",
    "URL": "https://inventariogei.ambiente.gob.ar/files/",
    "Archivo en el repositorio": "data/ambiental/inventarios/arg/ingei_emisiones_hasta_2022.xlsx (hoja «Serie INGEI 1990-2022»)",
    "Unidades": "MtCO2e (PCG del AR5), como en la hoja; el puente lo pasa a Gg (× 1000)",
    "Qué se muestra": "Todas las filas del año de la hoja «Serie INGEI 1990-2022», todas las columnas, tal como vienen",
    "Columna usada": "«Valor», sumado por «ID Consolidado IBT» (una fila por gas); el sector 4 (uso de la tierra) se muestra y se excluye",
}
INGEI = ROOT / "data" / "ambiental" / "inventarios" / "arg" / "ingei_emisiones_hasta_2022.xlsx"
AR5 = ROOT / "data" / "ambiental" / "edgar" / "ar5" / "x" / "EDGAR_AR5_GHG_1970_2024.xlsx"
CO2F = ROOT / "data" / "ambiental" / "edgar" / "co2" / "x" / "IEA_EDGAR_CO2_1970_2024.xlsx"

# producto combustible del COU (inicio del código normalizado) → combustibles del balance energético
COMB = {
    "gas": ("g gas natural", ["gas distribuido", "gas de pozo"]),
    "derivados": ("aceites de petroleo o aceites", ["motonafta", "kerosene", "gasoil", "fueloil", "otras naftas",
                                                    "gasolina natural", "carbón residual"]),
    "glp": ("gases de petroleo y otros", ["gas licuado"]),
    "coque": ("coque y semicoque", ["coque"]),
    "carbon": ("hulla y lignito", ["carbón mineral"]),
}


def _n(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


# ───────────────────────── grupos de actividades (por nombre, sirven para 162, 108 y 107 ramas) ─────────────────────────
def grupos(nombres: dict) -> dict:
    keys = list(nombres)
    nm = [_n(nombres[k]) for k in keys]

    def rx(p):
        return [k for k, n in zip(keys, nm) if re.search(p, n)]

    def tramo(ini, fin):
        i = next(j for j, n in enumerate(nm) if re.search(ini, n))
        f = next(j for j, n in enumerate(nm) if j >= i and re.search(fin, n))
        return keys[i:f + 1]

    G = {
        "CULT": rx(r"^cultivos agricolas"),                       # el proceso ocurre en el campo del productor, no en el contratista
        "ARROZ": rx(r"^cultivos agricolas"),
        "CRIA": rx(r"^cria de animales"),
        "AGRO": rx(r"^(cultivos agricolas|cria de animales|servicios agricolas|caza|silvicultura|pesca)"),
        "CARBON": rx(r"^extraccion y aglomeracion de carbon"),
        "OILGAS": rx(r"^extraccion de petroleo"),
        "MINERIA": rx(r"^extraccion de (minerales|piedra)"),
        "FOOD": tramo(r"carne", r"tabaco"),
        "TEXT": tramo(r"^(hilatura|preparacion de fibras textiles)", r"calzado"),
        "WOOD": rx(r"^aserrado|productos de madera"),                 # INGEI 1A2giv: sólo la división 20 (muebles = div. 36, en 1A2gviii)
        "PAPER": rx(r"papel|^edicion|^actividades de edicion|^impresion"),
        "PULP": rx(r"^fabricacion de (papel|pasta)"),
        "REFIN": rx(r"refinacion del petroleo"),
        "CHEM": tramo(r"^fabricacion de (gases comprimidos|sustancias quimicas basicas)",
                      r"productos quimicos n\.?c\.?p|otros productos quimicos"),
        "ABONOS": rx(r"abonos"),
        "PLASTPRIM": rx(r"plasticos en formas primarias"),
        "MINNM": rx(r"vidrio|ceramica|cemento|mosaicos|productos minerales"),
        "STEEL": rx(r"^industrias basicas de hierro|^fundicion"),
        "STEEL_BAS": rx(r"^industrias basicas de hierro"),
        "NONFE": rx(r"aluminio|metales preciosos y metales no ferros"),
        "TEQ": [k for k in rx(r"^fabricacion de vehiculos|carrocerias|^fabricacion de partes|buques|locomotoras|equipo de transporte")
                if not _n(nombres[k]).startswith("alquiler")],                 # INGEI 1A2gii: divisiones 34 y 35, no el alquiler (711)
        "MANUF": tramo(r"carne", r"reciclad|reciclamiento|^reparacion, mantenimiento e instalacion"),
        "ELEC": rx(r"^generacion"),
        "GASDIST": rx(r"^fabricacion de gas"),
        "CONSTR": rx(r"^construccion$"),
        "RAIL": rx(r"transporte ferroviario"),
        "ROAD": rx(r"transporte automotor"),
        "PIPE": rx(r"tuberias|oleoductos|gasoductos"),
        "WATER": rx(r"via acuatica|transporte maritimo|transporte fluvial"),
        "AIR": rx(r"aere"),
        "WASTE": rx(r"^eliminacion de desperdicios"),
    }
    G["MANUF"] = [k for k in G["MANUF"] if k not in G["REFIN"]]
    G["INDUSTRIA"] = G["MANUF"] + G["MINERIA"] + G["CARBON"] + G["CONSTR"]
    transp = set(G["RAIL"] + G["ROAD"] + G["PIPE"] + G["WATER"] + G["AIR"])
    G["SERV"] = [k for k in tramo(r"^(captacion|comercio|mantenimiento y reparacion de vehiculos)", r"^servicios de hogares")
                 if k not in transp and k not in G["CONSTR"]]
    G["TODAS"] = keys
    vacios = [g for g, v in G.items() if not v]
    assert not vacios, f"grupos sin actividades: {vacios}"
    return G


# categoría INGEI (prefijo más largo gana) → (grupo, clave de reparto)
MAPA = [
    ("1A1a", "ELEC", "comb"), ("1A1b", "REFIN", "comb"), ("1A1c", "OILGAS", "comb"),
    ("1A2a", "STEEL", "comb"), ("1A2b", "NONFE", "comb"), ("1A2c", "CHEM", "comb"), ("1A2d", "PAPER", "comb"),
    ("1A2e", "FOOD", "comb"), ("1A2f", "MINNM", "comb"), ("1A2gii", "TEQ", "comb"), ("1A2giii", "MINERIA", "comb"),
    ("1A2giv", "WOOD", "comb"), ("1A2gv", "CONSTR", "comb"), ("1A2gvi", "TEXT", "comb"), ("1A2g", "INDUSTRIA", "comb"),
    ("1A3a", "AIR", "comb"), ("1A3b", "RUTA", "comb"), ("1A3c", "RAIL", "comb"), ("1A3d", "WATER", "comb"),
    ("1A3e", "PIPE", "comb"), ("1A4a", "SERV", "comb"), ("1A4b", "HOGARES", None), ("1A4c", "AGRO", "comb"),
    ("1A5", None, None),
    ("1B1a", "CARBON", "x"), ("1B1b", "STEEL_BAS", "x"), ("1B2aiv", "REFIN", "x"), ("1B2biv", "PIPE", "x"),
    ("1B2bv", "GASDIST", "x"), ("1B2", "OILGAS", "x"),
    ("2A", "MINNM", "x"), ("2B1", "ABONOS", "x"), ("2B2", "ABONOS", "x"), ("2B8", "PLASTPRIM", "x"), ("2B", "CHEM", "x"),
    ("2C1", "STEEL_BAS", "x"), ("2C2", "STEEL_BAS", "x"), ("2C", "NONFE", "x"), ("2D", "TODAS", "comb"),
    ("2F", None, None), ("2G", None, None),
    ("3A", "CRIA", "x"), ("3B", "CRIA", "x"), ("3C", "ARROZ", "x"), ("3", "CULT", "x"),          # 3D con estiércol: ver _grupo_agro
    ("5D2a", "REFIN", "x"), ("5D2b", "STEEL_BAS", "x"), ("5D2c", "CHEM", "x"), ("5D2d", "PULP", "x"),
    ("5D2e", "FOOD", "x"), ("5", "WASTE", "x"),
]


def _prefijo(code: str, p: str) -> bool:
    """Prefijo IPCC que no corta un número romano: «1A2gvi» no es prefijo de «1A2gviii»."""
    if not code.startswith(p):
        return False
    return len(code) == len(p) or not (p[-1] in "ivx" and code[len(p)] in "ivx")


def _regla(code: str, categoria: str):
    for p, g, k in sorted(MAPA, key=lambda t: -len(t[0])):
        if _prefijo(code, p):
            if p == "3" and re.search(r"bovino|ganader", _n(categoria)):
                return "CRIA", "x"                                              # orina y estiércol en pasturas
            return g, k
    raise KeyError(code)


# ───────────────────────────────────────────── fuentes de emisiones ─────────────────────────────────────────────
def ingei_filas() -> pd.DataFrame:
    """La hoja «Serie INGEI 1990-2022» tal como viene (una fila por año, categoría y gas)."""
    return pd.read_excel(INGEI, "Serie INGEI 1990-2022", header=1)


def ingei(F: pd.DataFrame) -> pd.DataFrame:
    """Por año y categoría IPCC: CO2, resto de gases y total (MtCO2e), con el sector 4 (se excluye en el reparto)."""
    F = F.assign(code=F["ID Consolidado IBT"].astype(str).str.strip(),
                 CO2=F["Valor"].where(F["GEI"] == "CO2", 0.0))
    g = F.groupby(["Año", "code"], sort=False)
    return pd.DataFrame({"Categoria": g["Categoria"].first(), "CO2": g["CO2"].sum(), "Valor": g["Valor"].sum()}).reset_index()


def edgar() -> tuple[pd.DataFrame, pd.DataFrame]:
    a = pd.read_excel(AR5, "IPCC 2006", header=9)
    c = pd.read_excel(CO2F, "IPCC 2006", header=9)
    f = lambda t: t[(t.Country_code_A3 == "ARG") & (t.fossil_bio == "fossil")].set_index(
        "ipcc_code_2006_for_standard_report").filter(like="Y_").fillna(0) / 1e3
    return f(a), f(c)


# ─────────────────────────────────────────────────── cálculo ───────────────────────────────────────────────────
def triangulacion(anio: int, I: pd.DataFrame, C: pd.DataFrame) -> pd.DataFrame:
    """INGEI 1A frente al CO2 del balance energético y a EDGAR (CO2 fósil)."""
    ben = ea.co2(anio)
    E = I[I["Año"] == anio]
    ing = E.set_index("code")["Valor"]
    ig = lambda *p: float(ing[[i for i in ing.index if str(i).startswith(p)]].sum())
    b = ben.sum()
    cc = C[f"Y_{anio}"]
    eg = lambda *p: float(cc[[i for i in cc.index if str(i).startswith(p)]].sum())
    tri = pd.DataFrame([
        ("Electricidad (centrales)", ig("1A1a"), b["centrales_servicio_publico"] + b["autoproduccion"], eg("1.A.1.a")),
        ("Refinación y otras energéticas", ig("1A1b", "1A1c"), b["consumo_propio"], eg("1.A.1.bc")),
        ("Industria", ig("1A2"), b["industria"] + b["altos_hornos"], eg("1.A.2")),
        ("Transporte", ig("1A3"), b["transporte"], eg("1.A.3")),
        ("Residencial", ig("1A4b"), b["residencial"], None),
        ("Comercial y público", ig("1A4a"), b["comercial_publico"], None),
        ("Agropecuario", ig("1A4c"), b["agropecuario"], None),
        ("  Residencial+comercial+agro", ig("1A4"), b["residencial"] + b["comercial_publico"] + b["agropecuario"], eg("1.A.4", "1.A.5")),
    ], columns=["bloque", "INGEI_Mt", "BEN_CO2_Mt", "EDGAR_CO2_Mt"]).set_index("bloque")
    tri.loc["TOTAL 1A"] = [ig("1A"), float(b.sum()), eg("1.A")]
    tri["BEN/INGEI"] = tri.BEN_CO2_Mt / tri.INGEI_Mt
    tri["EDGAR/INGEI"] = tri.EDGAR_CO2_Mt / tri.INGEI_Mt

    return tri


def main() -> None:
    from ambiental_vectores import generar
    anios = list(ANIOS) if len(sys.argv) < 2 else [int(v) for v in sys.argv[1:]]
    I = ingei(ingei_filas())
    _, C = edgar()
    tris = []
    for y in anios:
        t = triangulacion(y, I, C).reset_index()
        t.insert(0, "anio", y)
        tris.append(t)
    T = pd.concat(tris)
    if len(anios) > 1:
        T.to_csv(ROOT / "data" / "ambiental" / "triangulacion_ingei_ben_edgar_argentina.csv", index=False)
        print("BEN/INGEI y EDGAR/INGEI por bloque (mín, mediana, máx):")
        print(T.groupby("bloque")[["BEN/INGEI", "EDGAR/INGEI"]].agg(["min", "median", "max"]).round(2).to_string())
    generar(["argentina"], anios)


if __name__ == "__main__":
    main()
