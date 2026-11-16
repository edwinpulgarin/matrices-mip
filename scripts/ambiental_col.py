"""
Colombia — emisiones de GEI por actividad de la MIP (61 actividades, 2014-2024) desde el inventario oficial del IDEAM.

 · Emisiones: «Series Históricas del Inventario Nacional de Gases Efecto Invernadero» (IDEAM, SINGEI, operación
   estadística, 1990-2024), datos abiertos en datos.gov.co (conjunto 6rff-a5ep), copiado a
   `data/ambiental/inventarios/col/ideam_ingei_series_1990_2024.csv`. Árbol IPCC completo, por gas, en Gg y en
   Gg CO2eq con PCG del AR5 (CH4 28, N2O 265). Se usan las categorías hoja: 1.A.2 por rama, transporte por tipo de
   vehículo, fugitivas por segmento, procesos, ganado, suelos, residuos y aguas residuales industriales por rama.
   Sin el sector 4 (uso de la tierra, quema de biomasa en tierras), igual que en los demás países.
 · Este módulo lee las fuentes y define los grupos de actividades; las reglas de cada categoría están en
   `scripts/revision_correspondencia_col.py`. Una categoría → una actividad: valor oficial, sin reparto. Una categoría →
   varias actividades: la combustión se reparte con el CO2 que el Balance Energético Colombiano de la UPME (BECO, oficial,
   por división CIIU y combustible) atribuye a cada actividad (`scripts/ambiental_hibrido_col.py`).
 · Transporte carretero: por la clase de vehículo del inventario (taxis, buses y tractocamiones a 072; particulares y
   motos a hogares y flotas), no por una fracción única.
 · 2024: el BECO llega a 2024; las compras de combustibles que reparten dentro de cada rubro del balance son las del
   COU 2023 (la MUPNI, y con ella el COU a seis dígitos cruzado, llega a 2023).
"""

from __future__ import annotations

import contextlib
import io
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import ambiental_hibrido_col as hb
from src import energia_col as ec
from src.parsers import colombia as co

ANIOS = list(range(2014, 2025))
IDEAM = ROOT / "data" / "ambiental" / "inventarios" / "col" / "ideam_ingei_series_1990_2024.csv"
META = {
    "Institución": "Instituto de Hidrología, Meteorología y Estudios Ambientales — IDEAM (Subdirección de Estudios Ambientales)",
    "Documento": "Series Históricas del Inventario Nacional de Gases Efecto Invernadero (SINGEI), 1990-2024",
    "Publicación": "Datos abiertos de Colombia, conjunto 6rff-a5ep (actualización bienal según la operación estadística del SINGEI)",
    "URL": "https://www.datos.gov.co/api/views/6rff-a5ep/rows.csv?accessType=DOWNLOAD",
    "Archivo en el repositorio": "data/ambiental/inventarios/col/ideam_ingei_series_1990_2024.csv",
    "Unidades": "Gg de cada gas (columnas sin sufijo) y Gg CO2eq (columnas _eq), PCG del AR5 (CH4 28, N2O 265)",
    "Qué se muestra": "Todas las filas del año, todas las columnas, tal como vienen en el archivo del IDEAM",
    "Columna usada": "«Emisiones brutas» (Gg CO2eq); la combustión se separa en CO2_eq y el resto (CH4_eq + N2O_eq)",
}

FOOD = ["023", "026", "027", "028", "029", "030", "033", "034", "036"]
SERV = ["062", "063+064+066", "065", "070", "071", "076", "077", "I", "J", "K", "089", "M", "N", "O", "100", "101",
        "Q", "R", "109"]
CULT = ["A0101-01", "A0101-02"]
AGRO = ["A0101-01", "A0101-02", "A0102", "A02", "A03"]
INDUSTRIA = ["017", "019", "020", "022", "023", "026", "027", "028", "029", "030", "033", "034", "036", "037", "039",
             "040", "041", "042", "045", "048", "049", "050", "052", "053", "054", "055", "056", "067", "068", "069"]
RESID = ["063+064+066"]

# categoría IDEAM (prefijo, el más largo gana) → (actividades, clave de reparto)
#   "comb" = CO2 del balance energético (UPME) por actividad; "x" = producción de la MIP
#   "HOGARES", "RUTA" (carretero: privado → hogares), None = no asignada, "EXCL" = fuera del alcance
MAPA = [
    ("1.A.1.a", ["058"], "comb"), ("1.A.1.b", ["043"], "comb"), ("1.A.1.c.i", ["043"], "comb"),
    ("1.A.1.c.ii", ["018"], "comb"), ("1.A.1.c.iii", ["017", "018", "061"], "comb"),
    ("1.A.2.a", ["050"], "comb"), ("1.A.2.b", ["050"], "comb"), ("1.A.2.c", ["045"], "comb"),
    ("1.A.2.d", ["041", "042"], "comb"), ("1.A.2.e", FOOD, "comb"), ("1.A.2.f", ["049"], "comb"),
    ("1.A.2.g.i", ["052", "053"], "comb"), ("1.A.2.g.ii", ["054"], "comb"),
    ("1.A.2.g.iii", ["019", "020", "022"], "comb"), ("1.A.2.g.iv", ["040"], "comb"),
    ("1.A.2.g.v", ["067", "068", "069"], "comb"), ("1.A.2.g.vi", ["037", "039"], "comb"),
    ("1.A.2.g.vii", INDUSTRIA, "comb"), ("1.A.2.g.viii", ["048", "055", "056"], "comb"),
    ("1.A.3.a", ["075"], "comb"), ("1.A.3.b", "RUTA", None), ("1.A.3.c", ["072"], "comb"),
    ("1.A.3.d", ["073"], "comb"), ("1.A.3.e", ["072"], "comb"),
    ("1.A.4.a", SERV, "comb"), ("1.A.4.b", "HOGARES", None), ("1.A.4.c", AGRO, "comb"),
    ("1.A.5", None, None),
    ("1.B.1", ["017"], "x"),
    ("1.B.2.a.ii", ["018"], "x"), ("1.B.2.a.iii", ["072"], "x"), ("1.B.2.a.iv", ["043"], "x"),
    ("1.B.2.b.ii", ["018"], "x"), ("1.B.2.b.iii", ["018"], "x"), ("1.B.2.b.iv", ["072"], "x"),
    ("1.B.2.b.v", ["061"], "x"), ("1.B.2.c", ["018"], "x"), ("1.B.2", ["018"], "x"),
    ("2.A", ["049"], "x"), ("2.B", ["045"], "x"), ("2.C", ["050"], "x"), ("2.D", "TODAS", "comb"),
    ("2.E", ["052"], "x"), ("2.F", None, None), ("2.G.1", ["058"], "x"), ("2.G", None, None), ("2.H", FOOD, "x"),
    ("3.A", ["A0102"], "x"), ("3.B", ["A0102"], "x"), ("3.C", ["A0101-01"], "x"),
    ("3.D.1.a", CULT, "x"), ("3.D.1.b", ["A0102"], "x"), ("3.D.1.c", ["A0102"], "x"), ("3.D.1", CULT, "x"),
    ("3.D.2.a.ii", ["A0102"], "x"), ("3.D.2.b.ii", ["A0102"], "x"), ("3.D.2", CULT, "x"),
    ("3.F", ["A0101-01"], "x"), ("3.G", CULT, "x"), ("3.H", CULT, "x"),
    ("4", "EXCL", None),
    ("5.D.2.a", ["026"], "x"), ("5.D.2.b", ["028"], "x"), ("5.D.2.c", ["029"], "x"), ("5.D.2.d", ["023"], "x"),
    ("5.D.2.e", ["045"], "x"), ("5.D.2.f", ["045"], "x"), ("5.D.2.g", ["036"], "x"), ("5.D.2.h", ["050"], "x"),
    ("5.D.2.i", ["045"], "x"), ("5.D.2.j", ["028", "033", "034"], "x"), ("5.D.2.k", ["036"], "x"),
    ("5.D.2.l", ["045"], "x"), ("5.D.2.m", ["045"], "x"), ("5.D.2.n", ["023"], "x"), ("5.D.2.o", ["028"], "x"),
    ("5.D.2.p", ["027"], "x"), ("5.D.2.q", ["041"], "x"), ("5.D.2.r", ["030"], "x"), ("5.D.2.s", ["036"], "x"),
    ("5.D.2.t", ["043"], "x"), ("5.D.2.u", ["045"], "x"), ("5.D.2.v", ["037"], "x"), ("5.D.2.w", ["034"], "x"), ("5.D.2.x", ["036"], "x"),
    ("5.D.2", FOOD + ["041", "045"], "x"), ("5", RESID, "x"),
]
_COD = re.compile(r"^\s*(\d(?:\.?\([IVX]+\))?(?:\.[A-Za-z0-9]+)*)\.?(?:\s|$)")


def _es_prefijo(code: str, p: str) -> bool:
    return code == p or code.startswith(p + ".")


def _regla(code: str):
    for p, g, k in sorted(MAPA, key=lambda t: -len(t[0])):
        if _es_prefijo(code, p) or (p == "4" and code.startswith("4")):
            return g, k
    raise KeyError(code)


def ideam_completo() -> pd.DataFrame:
    d = pd.read_csv(IDEAM, encoding="utf-8")                 # datos.gov.co publica en UTF-8 (en latin-1 salía «GeneraciÃ³n»)
    d.columns = ["AÑO"] + list(d.columns[1:])
    return d


def ideam(anio: int, D: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(filas del año tal como vienen, categorías hoja con code/categoria/CO2/resto/total en Mt y fila de origen)."""
    f = D[D["AÑO"] == anio].reset_index(drop=True)
    reg = []
    for i, r in f.iterrows():
        m = _COD.match(str(r["CLASIFICACION"]))
        if not m:
            continue
        code = m.group(1).replace(".(", "(")
        reg.append((code, str(r["CLASIFICACION"])[len(m.group(0)):].strip() or str(r["CLASIFICACION"]),
                    float(r["CO2_eq"]), float(r["Emisiones brutas"]), i))
    c = pd.DataFrame(reg, columns=["code", "categoria", "CO2", "total", "fila"])
    codes = list(c.code)
    hoja = [not any(o != k and _es_prefijo(o, k) for o in codes) for k in codes]
    sec = c.set_index("code").total
    c = c[hoja].copy()
    for s in "12345":
        dif = c.loc[c.code.str.startswith(s), "total"].sum() - sec[s]
        assert abs(dif) < 1e-3 * max(1.0, abs(sec[s])), (anio, s, dif)
    nac = float(f.loc[f["CLASIFICACION"].astype(str).str.strip() == "Nacional", "Emisiones brutas"].iloc[0])
    assert abs(c.total.sum() - nac) < 1e-3 * nac, (anio, c.total.sum(), nac)
    c[["CO2", "total"]] /= 1e3
    return f, c


def pesos_comb(anio: int) -> tuple[pd.Series, float]:
    """CO2 de combustión (Gg) que el BECO atribuye a cada actividad, y la parte privada del carretero."""
    anio_cou = min(anio, 2014 + co.MUPNI_K_MAX)
    orig = co.parse_detallado
    if anio_cou != anio:                                     # 2024: BECO del año, compras del COU 2023
        hb.co.parse_detallado = lambda carpeta, a, verbose=False: orig(carpeta, anio_cou, verbose)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            w = hb.main(anio)
    finally:
        hb.co.parse_detallado = orig
    B = ec.co2(anio)
    priv = float(B.loc[["tr_carretero_priv_inter", "tr_carretero_priv_urb"]].values.sum())
    tot = float(B.loc[[r for r in B.index if r.startswith("tr_carretero") or r.startswith("tr_carga")]].values.sum())
    return w, priv / tot


def main() -> None:
    from ambiental_vectores import generar
    generar(["colombia"], [int(v) for v in sys.argv[1:]] or None)


if __name__ == "__main__":
    main()
