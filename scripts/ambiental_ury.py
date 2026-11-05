"""
Uruguay — emisiones de GEI por actividad de la MIP (107 actividades en 2012; 95 en 2016 y 2017) desde el inventario oficial.

 · Emisiones: INGEI (Ministerio de Ambiente, datos abiertos, serie 1990-2022; `data/ambiental/uruguay_ingei.xlsx`), por
   subcategoría IPCC, gases directos, Gg CO2-eq GWP. Sin 3.B (uso de la tierra), igual que en los demás países.
 · El INGEI trae la combustión sólo a tres dígitos (1.A.1 … 1.A.5). Los repartos internos salen del Balance Energético
   Nacional del MIEM (catalogodatos.gub.uy, `data/ambiental/energia/ury/`):
     1.A.1 → generación eléctrica / refinería según el CO2 del MIEM por sector (CE_SP, CP);
     1.A.3 → carretero / aéreo y fluvial según el consumo de combustibles del transporte; carretero por dos fondos de
             combustible (gasolina y diésel), con hogares, transporte y flotas;
     1.A.4 → residencial (hogares) / comercial y servicios / actividades primarias según el CO2 del MIEM (R, C_S_SP, AP).
   Dentro de cada grupo de varias actividades, combustión por las compras de combustibles fósiles en la MIP ponderadas
   por el CO2 por peso de cada combustible.
 · Este módulo lee las fuentes, define los grupos y hace la triangulación; las reglas de cada categoría están en
   `scripts/revision_correspondencia_ury.py`.
"""

from __future__ import annotations

import csv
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

from scripts.uruguay_libros import FUENTES
from src.parsers.uruguay import parse

INGEI = ROOT / "data" / "ambiental" / "uruguay_ingei.xlsx"
ENER = ROOT / "data" / "ambiental" / "energia" / "ury"
AR5 = ROOT / "data" / "ambiental" / "edgar" / "ar5" / "x" / "EDGAR_AR5_GHG_1970_2024.xlsx"
TJ_POR_KTEP = 41.868

# combustible del MIEM → (t CO2/TJ IPCC 2006, producto del COU por nombre normalizado). Biomasa y electricidad: fuera.
EF = {"GN": (56.1, "gas natural"), "GLP": (63.1, "coque, carbon"), "Ga": (69.3, "gasolina para motores"),
      "GAv": (70.0, "combustibles y querosenos"), "Q": (71.5, "combustibles y querosenos"),
      "T": (71.5, "combustibles y querosenos"), "Do": (74.1, "combustibles para calderas"),
      "Go": (74.1, "combustibles para calderas"), "Fo": (77.4, "combustibles para calderas"),
      "CP": (97.5, "coque, carbon"), "CM": (94.6, "coque, carbon"), "CC": (107.0, "coque, carbon")}
META = {
    "Institución": "Ministerio de Ambiente de Uruguay — Inventario Nacional de Gases de Efecto Invernadero (INGEI)",
    "Documento": "INGEI, serie 1990-2022, datos abiertos (por sector, categoría, subcategoría y gas)",
    "URL": "https://catalogodatos.gub.uy/ (conjunto «Inventario Nacional de Gases de Efecto Invernadero»)",
    "Archivo en el repositorio": "data/ambiental/uruguay_ingei.xlsx (hoja «Datos»)",
    "Unidades": "Gg de cada gas y Gg CO2-eq con PCG del AR5 (CH4 28, N2O 265) y con GTP; se usa la columna GWP",
    "Qué se muestra": "Todas las filas del año de la hoja «Datos», todas las columnas tal como vienen; la última columna es la "
                      "de GWP pasada a número (el archivo la trae como texto con coma decimal)",
    "Columna usada": "«Gg CO2 - eq (GWP)», gases directos, sumada por subcategoría",
    "Repartos internos de 1.A": "Balance Energético Nacional del MIEM (catalogodatos.gub.uy): CO2 por sector (generación, "
                                "refinería, residencial, comercial, primarias) y consumo del transporte por combustible",
}
SECTORES = ["industrial", "primarias", "comercial", "residencial", "transporte"]


def _n(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def _csv(nombre: str) -> pd.DataFrame:
    with open(ENER / f"{nombre}.csv", encoding="latin-1") as fh:
        filas = list(csv.reader(fh, delimiter=";"))
    df = pd.DataFrame(filas[1:], columns=[c.strip() for c in filas[0]])
    df = df.set_index(df.columns[0]).apply(lambda s: pd.to_numeric(s.str.replace(",", "."), errors="coerce")).fillna(0.0)
    df.index = df.index.astype(int)
    return df


def co2_miem(anio: int) -> pd.DataFrame:
    """Gg CO2 por sector de consumo y combustible fósil (consumo del MIEM en ktep × factor IPCC)."""
    out = {}
    for s in SECTORES:
        d = _csv(s).loc[anio]
        out[s] = {f: float(d.get(f, 0.0)) * ef * TJ_POR_KTEP / 1000 for f, (ef, _) in EF.items()}
    return pd.DataFrame(out)


# ───────────────────────── grupos de actividades (por nombre: 2012 y 2016-17 tienen códigos distintos) ─────────────────────────
def grupos(nombres: dict) -> dict:
    keys = list(nombres)
    nm = [_n(nombres[k]) for k in keys]
    code = {k: str(k).split(".")[0] for k in keys}

    def rx(p):
        return [k for k, n in zip(keys, nm) if re.search(p, n)]

    def sec(*letras):
        return [k for k in keys if code[k] in letras]

    G = {
        "CULT": [k for k in sec("A") if re.search(r"^cultivo", _n(nombres[k]))],
        "GANADO": rx(r"^produccion de leche|^cria de"),
        "RUMIANTES": rx(r"^produccion de leche|^cria de ganado vacuno"),    # entérico y estiércol: bovinos y ovinos
        "AGRO": sec("A"),
        "ARROZ": rx(r"^cultivo de arroz"),
        "MANUF": [k for k in sec("C") if not re.search(r"refinacion de petroleo", _n(nombres[k]))],
        "REFIN": rx(r"refinacion de petroleo"),
        "CEMENTO": rx(r"cemento, cal"),
        "VIDRIO": rx(r"vidrio"),
        "QUIM": rx(r"abonos|sustancias quimicas basicas|limpieza y tocador|pinturas|farmac"),
        "METAL": rx(r"^fabricacion de metales comunes"),
        "ALIM_PAPEL": [k for k in sec("C") if re.search(r"^elaboracion|papel", _n(nombres[k]))],
        "ELEC": rx(r"^generacion, transmision"),
        "RESID": rx(r"^evacuacion de aguas residuales"),
        "RUTA": rx(r"transporte de (pasajeros|carga) por via terrestre"),
        "NORUTA": rx(r"transporte por via no terrestre"),
        "SERV": [k for k in keys if code[k] in tuple("DEGHIJKLMNOPQRSTU") and k not in rx(r"^generacion, transmision")],
        "TODAS": keys,
    }
    G["INDUSTRIA"] = G["MANUF"] + sec("B") + sec("F")
    G["MINNM"] = rx(r"cemento|vidrio|refractarios|hormigon")
    vacios = [g for g, v in G.items() if not v]
    assert not vacios, f"grupos sin actividades: {vacios}"
    return G


# subcategoría INGEI (prefijo del código) → (grupo, clave). Las de combustión de varios usuarios se resuelven aparte.
MAPA = [
    ("1.A.1", "ESP_1A1", None), ("1.A.2", "INDUSTRIA", "comb"), ("1.A.3", "ESP_1A3", None), ("1.A.4", "ESP_1A4", None),
    ("1.A.5", None, None), ("1.B", "REFIN", "x"),
    ("2.A.1", "CEMENTO", "x"), ("2.A.2", "CEMENTO", "x"), ("2.A.3", "VIDRIO", "x"), ("2.A.4", "MINNM", "x"),
    ("2.B", "QUIM", "x"), ("2.C", "METAL", "x"), ("2.D", "TODAS", "comb"), ("2.F", None, None), ("2.G", None, None),
    ("2.H", None, None),
    ("3.A", "RUMIANTES", "x"), ("3.C.1", "CULT", "x"), ("3.C.3", "CULT", "x"), ("3.C.4", "AGRO_SUELO", "x"),
    ("3.C.5", "AGRO_SUELO", "x"), ("3.C.6", "RUMIANTES", "x"), ("3.C.7", "ARROZ", "x"),
    ("4.D.2", "ALIM_PAPEL", "x"), ("4", "RESID", "x"),
]


def _regla(code: str):
    for p, g, k in sorted(MAPA, key=lambda t: -len(t[0])):
        if code == p or code.startswith(p + ".") or (code.startswith(p) and not code[len(p):len(p) + 1].isdigit()):
            return g, k
    raise KeyError(code)


def ingei_filas(anio: int) -> pd.DataFrame:
    """Las filas del año de la hoja «Datos» tal como vienen, más el valor en número (el archivo lo trae como texto
    con coma decimal)."""
    d = pd.read_excel(INGEI, "Datos")
    d = d[d["Año"] == anio].reset_index(drop=True)
    d["Gg CO2-eq (GWP) [número]"] = pd.to_numeric(d["Gg CO2 - eq (GWP)"].astype(str).str.replace(",", "."),
                                                  errors="coerce").fillna(0.0)
    return d


def ingei(F: pd.DataFrame) -> pd.DataFrame:
    """Subcategorías (gases directos): CO2, total en Mt CO2eq y texto exacto de la subcategoría (para el SUMIFS)."""
    d = F[F["Tipo de GEI"].astype(str).str.startswith("Directo")]
    v = d["Gg CO2-eq (GWP) [número]"]
    g = pd.DataFrame({"sub": d["Subcategoría"].astype(str), "v": v, "co2": v.where(d["GEI"] == "CO2", 0.0)})
    t = g.groupby("sub", sort=False).sum()
    t.index.name = "sub"
    t = t.reset_index()
    t["code"] = t["sub"].str.split(" - ").str[0].str.strip()
    t["nombre"] = t["sub"].str.split(" - ", n=1).str[1].fillna("").str.strip()
    t[["v", "co2"]] /= 1e3                                                        # Gg → Mt
    return t


def triangulacion(anio: int) -> pd.DataFrame:
    """INGEI 1.A frente al CO2 del MIEM y frente al CO2 de los consumos × factor IPCC."""
    M = co2_miem(anio)
    me = _csv("emisiones_co2_sector").loc[anio]
    E = ingei(ingei_filas(anio))
    E = E[~E.code.str.startswith("3.B")].set_index("code")["v"]
    ing = lambda p: float(E[[i for i in E.index if i.startswith(p)]].sum())
    tri = pd.DataFrame([
        ("Industrias de la energía", ing("1.A.1"), me["I_E"] / 1e3, None),
        ("Industria", ing("1.A.2"), me["I"] / 1e3, M["industrial"].sum() / 1e3),
        ("Transporte", ing("1.A.3"), me["T"] / 1e3, M["transporte"].sum() / 1e3),
        ("Otros sectores (res+com+primarias)", ing("1.A.4"), (me["R"] + me["C_S_SP"] + me["AP"]) / 1e3,
         M[["residencial", "comercial", "primarias"]].values.sum() / 1e3),
    ], columns=["bloque", "INGEI_Mt", "MIEM_CO2_Mt", "consumo_x_FE_Mt"]).set_index("bloque")
    tri.loc["TOTAL 1.A"] = [ing("1.A"), (me["I_E"] + me["S_C"]) / 1e3, None]
    tri["MIEM/INGEI"] = tri.MIEM_CO2_Mt / tri.INGEI_Mt

    return tri


def main() -> None:
    from ambiental_vectores import generar
    anios = list(FUENTES) if len(sys.argv) < 2 else [int(v) for v in sys.argv[1:]]
    tris = []
    for y in anios:
        t = triangulacion(y).reset_index()
        t.insert(0, "anio", y)
        tris.append(t)
    pd.concat(tris).to_csv(ROOT / "data" / "ambiental" / "triangulacion_ingei_miem_uruguay.csv", index=False)
    generar(["uruguay"], anios)


if __name__ == "__main__":
    main()
