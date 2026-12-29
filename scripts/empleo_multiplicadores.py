"""
Multiplicadores de empleo y sectores prioritarios, a partir de las MIP publicadas y del empleo por actividad de cuentas
nacionales.

    py -3 scripts/empleo_multiplicadores.py [pais ...]

Para cada país (año foco):
    E_j   empleo de la actividad j (puestos de trabajo de cuentas nacionales, misma clasificación que la MIP)
    x_j   producción bruta (MIP publicada, moneda corriente)
    l_j = E_j / x_j                    vector de requerimientos directos de empleo (puestos por millón)
    L   = (I − A)⁻¹                    matriz de Leontief de la MIP (doméstica)
    e_j = Σ_i l_i · L_ij               requerimiento total: puestos en toda la economía por millón de demanda final de j
    m_j = e_j / l_j                    multiplicador de empleo tipo I (directo + indirecto, sin efecto ingreso)
    indirecto_j = e_j − l_j
    empleo sostenido por la demanda final de j = e_j · f_j

Sectores prioritarios (criterio de la MIP, decisión de Edwin 2026-11-16): con peso ≥ 0,2 % de la producción, los
sectores clave de Rasmussen (BL > 1 y FL > 1) más los diez de mayor requerimiento total de empleo e_j.

Salida: reports/empleo/Multiplicadores_empleo_{Pais}_{anio}.xlsx y reports/empleo/resumen.csv
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from ambiental_oecd import leer_libro  # noqa: E402

OUT = ROOT / "reports" / "empleo"
UMBRAL_PESO = 0.002
TOP_EMPLEO = 10


# ───────────────────────────── empleo por actividad, por país ─────────────────────────────

def empleo_mexico(anio: int, codes: list[str]) -> tuple[pd.Series, str]:
    from src.parsers import mexico_mip
    pt = mexico_mip.parse(anio, nivel="RAMA")["extra"]["puestos_trabajo"]
    pt.index = pt.index.map(str)
    nombre = ("Actualización de la Matriz de insumo-producto 2012 (año base 2008)" if anio == 2012
              else f"Matriz de insumo-producto {anio}")
    nota = (" En 2012 el INEGI publica sólo puestos remunerados y no dependientes (propietarios y familiares no "
            "remunerados = 0), un concepto más estrecho que el de 2013 y 2018." if anio == 2012 else "")
    return pt.reindex(codes), (f"INEGI, {nombre} (simétrica, rama SCIAN): fila «total de puestos de trabajo» por rama. "
                               f"Misma tabla que la MIP, misma clasificación.{nota}")


def empleo_mexico_estimada(anio: int, codes: list[str]) -> tuple[pd.Series, str]:
    from src.parsers import mexico_mcsm
    pt = mexico_mcsm.puestos(anio, codes)["total"]
    return pt, ("INEGI, Cuenta de Bienes y Servicios, año base 2013 (tabulados CBS_243 «Puestos de trabajo ocupados "
                "remunerados, dependientes de la razón social» y CBS_249 «Puestos de trabajo no dependientes de la razón "
                f"social»), {anio}, por rama SCIAN. Concepto: puestos remunerados + no dependientes, sin propietarios ni "
                "familiares no remunerados (el mismo que la MIP 2012, más estrecho que el de las MIP 2013 y 2018). "
                "Los «ND» del INEGI cuentan como 0: en cada grupo, las ramas con dato ya suman el total publicado.")


RAW = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw")


def empleo_brasil(anio: int, codes: list[str]) -> tuple[pd.Series, str]:
    """TRU del IBGE, Tabela 2 (hoja VA), fila «Fator trabalho (ocupações)», 68 actividades. En los años con 67 (MIP nivel 67)
    el comercio va junto: 4580 = 4500 + 4680."""
    import openpyxl
    from src.crudo import a_xlsx
    wb = openpyxl.load_workbook(a_xlsx(RAW / "brasil" / f"68_tab2_{anio}.xls"), read_only=True, data_only=True)
    filas = list(wb["VA"].iter_rows(values_only=True))
    wb.close()
    cab = next(r for r in filas if r[1] and str(r[1])[:4].isdigit())
    occ = next(r for r in filas if r[0] and str(r[0]).startswith("Fator trabalho"))
    s = pd.Series({str(c)[:4]: float(v) for c, v in zip(cab[1:], occ[1:]) if c and str(c)[:4].isdigit()})
    if "4580" in codes and "4580" not in s.index:
        s["4580"] = s.pop("4500") + s.pop("4680")
    return s.reindex(codes), (f"IBGE, Tabela de Recursos e Usos {anio}, Tabela 2 (hoja «VA»), fila «Fator trabalho (ocupações)» "
                              "por actividad (nivel 68; en el libro de nivel 67 el comercio 4500 + 4680 va como 4580).")


# ── Argentina: puestos de trabajo del INDEC por sección (CIIU Rev. 3) repartidos dentro de cada sección con la EPH ──
EMP = RAW / "empleo"
# actividad de la MIP (ClaNAE 2004) → sección de la cuenta de generación del ingreso (CIIU Rev. 3)
_AR_SECCION = [("A", ("011/014", "012", "015", "016", "020")), ("B", ("050",)), ("C", ("101", "111", "112", "132", "141/142")),
               ("E", ("401", "402", "41")), ("F", ("45",)), ("G", ("502", "51", "521/5", "526")), ("H", ("551", "552")),
               ("I", ("601", "602", "603", "61", "62", "63", "641", "642", "643", "644")),
               ("J", ("651 2", "659", "66", "67")), ("K", ("701 A", "701 B", "702", "71", "72", "73 PR", "73 PU", "74")),
               ("L", ("75",)), ("M_PU", ("80 PU",)), ("M_PR", ("80 PR",)), ("N_PU", ("85 PU",)), ("N_PR", ("85 PR",)),
               ("O", ("900", "919", "92", "930")), ("P", ("950",))]
FOOD = ["1511", "15120", "15130", "15140", "15200", "1531/2", "15330", "1541", "15420", "15430", "1544", "1549"]
def caes_norm(s: pd.Series) -> pd.Series:
    """PP04B_COD de la EPH viene sin el cero inicial: «101» es la clase 0101 (cultivos agrícolas), no la división 10.
    3 dígitos → 4 con cero a la izquierda; 1-2 dígitos → división de 2."""
    s = s.fillna("").astype(str).str.strip().str.split(".").str[0]
    return s.where(s.str.len() != 3, s.str.zfill(4)).str.zfill(2)


# CAES-MERCOSUR 1.0 (EPH, PP04B_COD) → actividades ClaNAE de la MIP. Prefijo de 2 dígitos; las claves de 4 dígitos mandan.
# «PU/PR»: se resuelve con PP04A (1 estatal, 2 privada). Varias actividades: insumo de trabajo (empleo_puente.py).
_CAES = {
    "01": ["011/014", "012", "015"], "0101": ["011/014"], "0102": ["012"], "0103": ["011/014", "012"], "0104": ["011/014"],
    "0105": ["015"], "02": ["020"], "03": ["050"], "05": ["101"], "06": ["111"], "07": ["132"], "08": ["141/142"],
    "09": ["112"], "10": FOOD, "1001": ["1511", "15120"], "1002": ["15130", "15140"], "1003": ["15200"],
    "1009": ["1531/2", "15330", "1541", "15420", "15430", "1544", "1549"], "11": ["15510", "1552", "15530", "1554"],
    "12": ["160"], "13": ["171/2"], "14": ["18"], "15": ["191", "192"], "1501": ["191"], "1502": ["192"], "16": ["201/2"],
    "17": ["210"], "18": ["222"], "19": ["23"], "20": ["2411", "2412/2421", "24130", "242"], "2001": ["242"], "2002": ["242"],
    "21": ["242"], "22": ["251", "252"], "2201": ["251"], "2202": ["252"], "23": ["261", "269"], "2301": ["261"],
    "2309": ["269"], "24": ["27100", "272", "273"], "25": ["281", "289"], "26": ["32100/32200", "30000", "32300", "331/332"],
    "2601": ["32100/32200"], "2602": ["30000"], "2603": ["32100/32200", "32300"], "2604": ["331/332"],
    "27": ["29300", "311/12", "31300", "314/15/19"], "2701": ["29300"], "2709": ["311/12", "31300", "314/15/19"],
    "28": ["291", "292"], "29": ["341/2", "34300"], "30": ["351/2/3/9"], "31": ["361/9"], "32": ["361/9"], "33": ["37/38"],
    "35": ["401", "402"], "3501": ["401"], "3502": ["402"], "36": ["41"], "37": ["900"], "38": ["900", "37/38"],
    "39": ["900"], "40": ["45"], "45": ["502"], "48": ["51", "521/5"], "4801": ["51"], "4802": ["51"], "49": ["602"],
    "4901": ["601"], "4902": ["601"], "4905": ["603"], "50": ["61"], "51": ["62"], "52": ["63"], "53": ["641"],
    "55": ["551"], "56": ["552"], "58": ["221"], "59": ["92"], "60": ["642"], "61": ["643", "644"], "62": ["72"],
    "63": ["72"], "64": ["651 2", "659"], "65": ["66"], "66": ["67"], "68": ["701 B", "702"], "69": ["74"], "70": ["74"],
    "71": ["74"], "72": ["73 PU/PR"], "73": ["74"], "74": ["74"], "75": ["85 PR"], "77": ["71"], "78": ["74"],
    "79": ["63"], "80": ["74"], "81": ["74"], "82": ["74"], "84": ["75"], "85": ["80 PU/PR"], "86": ["85 PU/PR"],
    "87": ["85 PU/PR"], "88": ["85 PU/PR"], "90": ["92"], "91": ["92"], "92": ["92"], "93": ["92"], "94": ["919"],
    "95": ["526"], "96": ["930"], "97": ["950"], "98": ["950"],
}


def _cgi_secciones(anio: int) -> pd.Series:
    """Puestos de trabajo (miles → unidades) por sección, promedio anual («Total») del año, hoja «Puestos»."""
    import openpyxl
    from src.crudo import a_xlsx
    wb = openpyxl.load_workbook(a_xlsx(EMP / "argentina" / "serie_cgi_10_26.xls"), read_only=True, data_only=True)
    filas = list(wb["Puestos"].iter_rows(values_only=True))
    wb.close()
    anios, actual = [], None
    for v in filas[2]:
        actual = str(v)[:4] if v and str(v)[:4].isdigit() else actual
        anios.append(actual)
    col = next(j for j, (a, t) in enumerate(zip(anios, filas[3])) if a == str(anio) and str(t).strip().startswith("Total"))
    out, ultima = {}, None
    for r in filas[5:]:
        if r[0] and re.fullmatch(r"[A-P]", str(r[0]).strip()):
            ultima = str(r[0]).strip()
            out[ultima] = float(r[col])
        elif ultima in ("M", "N") and (r[0] or r[1]) and isinstance(r[col], (int, float)):
            t = str(r[0] or r[1]).lower()                                    # el rótulo de la subfila va en la 2.ª columna
            out[f"{ultima}_{'PU' if 'públic' in t or 'public' in t else 'PR'}"] = float(r[col])
    for s in ("M", "N"):
        out.pop(s, None)
    return pd.Series(out) * 1000.0


def _eph(anio: int) -> pd.DataFrame:
    import io
    import zipfile
    partes = []
    for t in (1, 2, 3, 4):
        z = zipfile.ZipFile(EMP / "argentina" / f"EPH_usu_{t}_Trim_{anio}_txt.zip")
        n = next(x for x in z.namelist() if "individual" in x.lower() or "personas" in x.lower())   # T4 2020: «personas»
        d = pd.read_csv(io.BytesIO(z.read(n)), sep=";", low_memory=False, dtype=str)
        d = d[d.ESTADO.str.strip() == "1"]
        partes.append(pd.DataFrame({"caes": caes_norm(d.PP04B_COD), "estatal": d.PP04A.str.strip() == "1",
                                    "w": d.PONDERA.astype(float) / 4.0}))
    return pd.concat(partes, ignore_index=True)


def empleo_argentina(anio: int, codes: list[str], x: pd.Series) -> tuple[pd.Series, str]:
    import empleo_puente as pu
    sec = _cgi_secciones(anio)
    eph = _eph(anio)
    pt, desc_pt = pu.peso("argentina", anio, codes)            # insumo de trabajo: puestos por sección × VAB
    D, res = pu.asignar(eph.rename(columns={"caes": "codigo", "estatal": "publico"}), "argentina", codes, pt)
    cuenta = D.groupby("codigo_mip").w.sum().reindex(codes).fillna(0.0)
    sin_mapa = res.get(pu.SIN, 0.0) * eph.w.sum()
    xs = pt.reindex(codes).fillna(0.0)                          # imputación de actividades sin casos: mismo indicador
    manuf = [c for c in codes if c not in {a for _, acts in _AR_SECCION for a in acts}]
    grupos = dict(_AR_SECCION) | {"D": tuple(manuf)}
    E = pd.Series(0.0, index=codes)
    for s, acts in grupos.items():
        acts = [a for a in acts if a in codes and a != "701 A"]               # propiedad de la vivienda: sin empleo
        tot = sec.get(s, 0.0)
        c = cuenta[acts].copy()
        if c.sum() <= 0:
            c = xs[acts]
        else:                                                                 # actividades sin casos en la EPH
            r = c.sum() / xs[acts][c > 0].sum()
            c[(c <= 0) & (xs[acts] > 0)] = xs[acts][(c <= 0) & (xs[acts] > 0)] * r
        E[acts] = tot * c / c.sum()
    fuente = (f"INDEC, Cuenta de generación del ingreso e insumo de mano de obra (serie_cgi_10_26.xls, hoja «Puestos»): puestos "
              f"de trabajo {anio}, promedio anual, por sección CIIU Rev. 3 (enseñanza y salud, pública y privada). Dentro de cada "
              f"sección, reparto según ocupados de la EPH {anio} (4 trimestres, PONDERA/4, rama CAES-MERCOSUR 1.0 → ClaNAE de la "
              f"MIP con el puente común; código que abarca varias actividades: por insumo de trabajo = {desc_pt}; código sólo a "
              f"nivel de división: como las personas de la división con clase completa; actividades sin casos: por el mismo "
              f"insumo de trabajo). EPH sin rama mapeable: {sin_mapa:,.0f} ocupados "
              f"({sin_mapa / eph.w.sum():.1%}), fuera del reparto. Propiedad de la vivienda (701 A): sin empleo.")
    return E, fuente


# ── Colombia: Matriz de Trabajo del DANE (25 agrupaciones) repartida con la GEIH (CIIU Rev. 4 A.C., 4 dígitos) ──
_CO_GRUPO = {"A": ["A0101-01", "A0101-02", "A0102", "A02", "A03"], "B": ["017", "018", "019", "020", "022"],
             "C01": ["023", "026", "027", "028", "029", "030", "033", "034", "036"], "C02": ["037", "039"],
             "C03": ["040", "041", "042"], "C04": ["043", "045", "048", "049"], "C05": ["050", "052", "053", "054"],
             "C06": ["055", "056"], "D": ["058", "061"], "E": ["062", "063+064+066", "065"], "F01": ["067"], "F02": ["068"],
             "F03": ["069"], "G": ["070", "071"], "H": ["072", "073", "075", "076", "077"], "I": ["I"], "J": ["J"],
             "K": ["K"], "L": ["089"], "M + N": ["M", "N"], "O": ["O"], "P": ["100", "101"], "Q": ["Q"], "R + S": ["R"],
             "T": ["109"]}


def ciiu4_a_mip_col(clase: str, gobierno: bool) -> str | None:
    """Clase CIIU Rev. 4 A.C. (4 dígitos) → actividad de la MIP de Colombia (61). Educación: no de mercado si es
    empleado del gobierno."""
    c = str(clase).strip().split(".")[0].zfill(4)
    if not c.isdigit():
        return None
    d2, d3, n = c[:2], c[:3], int(c)
    if c == "0123":
        return "A0101-02"
    if d3 == "014":                                    # correlativa oficial DANE: 0162 y 0170 van con la agricultura
        return "A0102"
    if d2 == "01":
        return "A0101-01"
    tabla2 = {"02": "A02", "03": "A03", "05": "017", "06": "018", "07": "019", "08": "020", "11": "036", "12": "036",
              "13": "037", "14": "037", "15": "039", "16": "040", "17": "041", "18": "042", "19": "043", "20": "045",
              "21": "045", "22": "048", "23": "049", "24": "050", "25": "050", "26": "052", "27": "052", "28": "053",
              "33": "053", "29": "054", "30": "054", "31": "055", "32": "056", "36": "062", "37": "063+064+066",
              "39": "063+064+066", "41": "067", "42": "068", "43": "069", "49": "072", "50": "073", "51": "075",
              "52": "076", "53": "077", "55": "I", "56": "I", "68": "089", "84": "O", "97": "109", "98": "109"}
    if d3 == "091":
        return "018"
    if d3 == "099":
        return "022"
    if d2 == "10":
        return {"1011": "023", "1012": "023", "1020": "034", "1030": "026", "1040": "027", "1061": "029", "1062": "029",
                "1063": "029", "1071": "030", "1072": "030", "1082": "033", "1084": "034", "1089": "034",
                "1031": "026", "1032": "026", "1033": "026"}.get(c, "028")
    if d2 == "35":
        return "058" if d3 == "351" else "061"
    if d2 == "38":
        return "065" if d3 == "383" else "063+064+066"
    if d2 in ("45", "46", "47"):
        return "071" if c in ("4520", "4542") else "070"
    if d2 in tabla2:
        return tabla2[d2]
    if 58 <= n // 100 <= 63:
        return "J"
    if 64 <= n // 100 <= 66:
        return "K"
    if 69 <= n // 100 <= 75:
        return "M"
    if 77 <= n // 100 <= 82:
        return "N"
    if n // 100 == 85:
        return "101" if gobierno else "100"
    if 86 <= n // 100 <= 88:
        return "Q"
    if 90 <= n // 100 <= 96:
        return "R"
    return None


def _mt_colombia_detalle(anio: int) -> pd.DataFrame:
    """Matriz de Trabajo del DANE, trabajo principal, 25 agrupaciones: trabajo equivalente a tiempo completo por categoría
    ocupacional y sexo (columnas asal_H, asal_M, indep_H, indep_M). 2021+: anex-MT-2025p; 2015-2020: retroproyecciones
    base 2015 (mismo cuadro, otra disposición de columnas: se ubican por los rótulos «Hombres»/«Mujeres»)."""
    import openpyxl
    if anio >= 2021:
        archivo, hoja = "anex-MT-2025p.xlsx", f"Cuadro {2 * (anio - 2020)}"
    else:
        archivo, hoja = "anex-MT-Retroproyecciones-2015-2021.xlsx", f"Cuadro {2 * (anio - 2014)}"
    wb = openpyxl.load_workbook(EMP / "colombia" / archivo, read_only=True, data_only=True)
    filas = list(wb[hoja].iter_rows(min_row=1, max_row=50, values_only=True))
    wb.close()
    cab = " ".join(str(v) for r in filas[:7] for v in r if v)
    assert f"Año {anio}" in cab, f"{archivo} {hoja} no es el año {anio}"
    fila_sexo = next(r for r in filas if any(str(v).strip() == "Hombres" for v in r if v))
    cols = [k for k, v in enumerate(fila_sexo) if v and str(v).strip() in ("Hombres", "Mujeres")][:4]
    assert [str(fila_sexo[k]).strip() for k in cols] == ["Hombres", "Mujeres", "Hombres", "Mujeres"], cols
    out = {}
    for r in filas:                       # sólo el primer bloque: la hoja trae más abajo otro cuadro con los mismos códigos
        c = str(r[0]).strip() if r[0] else ""
        if c in _CO_GRUPO and c not in out:
            out[c] = [float(r[k] or 0) for k in cols]
    assert len(out) == len(_CO_GRUPO), f"{archivo} {hoja}: {len(out)} agrupaciones"
    return pd.DataFrame.from_dict(out, orient="index", columns=["asal_H", "asal_M", "indep_H", "indep_M"])


def _mt_colombia(anio: int) -> pd.Series:
    """Trabajo equivalente a tiempo completo por agrupación (25): asalariados + independientes, trabajo principal."""
    return _mt_colombia_detalle(anio).sum(axis=1)


def _geih(anio: int) -> tuple[pd.DataFrame, int]:
    import io
    import zipfile
    carpeta = EMP / "colombia" / f"geih{anio}"
    partes = []
    for z in sorted(carpeta.glob("*.zip")):
        try:
            zf = zipfile.ZipFile(z)
        except zipfile.BadZipFile:
            continue
        base = lambda x: x.replace("\\", "/").rsplit("/", 1)[-1].strip().lower()
        interno = next((x for x in zf.namelist() if base(x).startswith("csv") and base(x).endswith(".zip")), None)
        if interno:                                                          # algunos meses: zip dentro del zip
            zf = zipfile.ZipFile(io.BytesIO(zf.read(interno)))
        n = next((x for x in zf.namelist() if base(x).startswith("ocupados") and base(x).endswith(".csv")), None)
        if n is None:
            print(f"   GEIH {z.name}: sin archivo de ocupados en CSV ({[base(x) for x in zf.namelist()][:6]}), se omite")
            continue
        d = pd.read_csv(io.BytesIO(zf.read(n)), sep=";", dtype=str, encoding="latin-1", low_memory=False)
        partes.append(d)
    return pd.concat(partes, ignore_index=True), len(partes)


def empleo_colombia(anio: int, codes: list[str], x: pd.Series) -> tuple[pd.Series, str]:
    mt = _mt_colombia(anio)
    anio_g = anio if (EMP / "colombia" / f"geih{anio}").exists() else 2023      # sin GEIH del año: reparto de 2023
    g, meses = _geih(anio_g)
    w = g.FEX_C18.str.replace(",", ".").astype(float) / meses
    gob = g.get("P6430", pd.Series("", index=g.index)).str.strip() == "2"
    act = [ciiu4_a_mip_col(c, b) for c, b in zip(g.RAMA4D_R4, gob)]
    cuenta = pd.Series(w.values, index=act).groupby(level=0).sum().reindex(codes).fillna(0.0)
    sin = float(w[[a is None for a in act]].sum())
    xs = x.reindex(codes).fillna(0.0)
    E = pd.Series(0.0, index=codes)
    for grp, acts in _CO_GRUPO.items():
        c = cuenta[acts].copy()
        c = c if c.sum() > 0 else xs[acts]
        E[acts] = mt[grp] * c / c.sum()
    fuente = (f"DANE, Matriz de Trabajo ({'anex-MT-2025p.xlsx' if anio >= 2021 else 'anex-MT-Retroproyecciones-2015-2021.xlsx'}, año {anio}): trabajo equivalente a tiempo completo "
              f"(asalariados + independientes, trabajo principal) por 25 agrupaciones. Dentro de cada agrupación, reparto "
              f"según ocupados de la GEIH {anio_g}{'' if anio_g == anio else ' (aproximación: estructura interna de 2023)'} "
              f"({meses} meses, FEX_C18/{meses}; RAMA4D_R4 CIIU Rev. 4 A.C. → 61 actividades; "
              f"educación de no mercado = empleados del gobierno, P6430 = 2). Ocupados sin rama mapeable: {sin:,.0f} "
              f"({sin / w.sum():.1%}). OJO: la unidad es trabajo equivalente a tiempo completo, no puestos.")
    return E, fuente


# ── Uruguay: no hay empleo por actividad en cuentas nacionales ⇒ ocupados de la ECH (encuesta de hogares) ──
ECH_DIR = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\encuestas\uruguay")
BCU_CIIU = ROOT / "data" / "empleo" / "uruguay_bcu_ciiu4.csv"


def ech_uruguay(anio: int) -> pd.DataFrame:
    """Personas de la ECH del INE (archivo .sav, .dta o .csv de microdatos en encuestas/uruguay/). Variables del INE:
    pobpcoac (2 = ocupado), f72_2 (CIIU Rev. 4, ocupación principal), f71_2 (CIUO-08), e26 (sexo), f73 (categoría
    ocupacional), pesoano (ponderador anual), region_4 (4 = rural), PT2 (ingreso de la
    ocupación principal)."""
    arch = sorted(p for p in ECH_DIR.glob(f"*{anio}*") if p.suffix.lower() in (".sav", ".dta", ".csv")) if ECH_DIR.exists() else []
    if not arch:
        raise SystemExit(f"Uruguay {anio}: falta la ECH. Bajarla de https://www4.ine.gub.uy/anda/index.php/catalog/720 "
                         f"(requiere registro) y dejar el archivo de personas (.sav) en {ECH_DIR}")
    p = arch[0]
    cols = ["pobpcoac", "f72_2", "f71_2", "e26", "f73", "pesoano", "region_4", "pt2"]
    if p.suffix.lower() == ".sav":
        import pyreadstat
        meta = pyreadstat.read_sav(str(p), metadataonly=True)[1]
        uc = [c for c in meta.column_names if c.lower() in cols]
        d, _ = pyreadstat.read_sav(str(p), usecols=uc)
    elif p.suffix.lower() == ".dta":
        d = pd.read_stata(p, columns=None, convert_categoricals=False)
    else:
        d = pd.read_csv(p, low_memory=False)
    d.columns = [c.lower() for c in d.columns]
    d = d[pd.to_numeric(d.pobpcoac, errors="coerce") == 2].copy()
    d["ciiu4"] = pd.to_numeric(d.f72_2, errors="coerce").astype("Int64").astype(str).str.zfill(4)
    d["w"] = pd.to_numeric(d.pesoano, errors="coerce")
    d.attrs["archivo"] = p.name
    return d


def _ciiu_a_bcu() -> dict:
    """Clase CIIU Rev. 4 (4 dígitos) → actividades del BCU, según el anexo escaneado del COU (OCR)."""
    t = pd.read_csv(BCU_CIIU, dtype=str)
    t["c4"] = t.ciiu5.str[:4]
    return t.groupby("c4").bcu.apply(lambda s: sorted(set(s))).to_dict()


def empleo_uruguay(anio: int, codes: list[str], x: pd.Series) -> tuple[pd.Series, str]:
    import empleo_puente as pu
    d = ech_uruguay(anio)
    pt, _ = pu.peso("uruguay", anio, codes)
    D, res = pu.asignar(pd.DataFrame({"codigo": d.ciiu4, "publico": False, "w": d.w}), "uruguay", codes, pt)
    E = D.groupby("codigo_mip").w.sum().reindex(codes).fillna(0.0)
    sin = res.get(pu.SIN, 0.0) * d.w.sum()
    fuente = (f"INE, Encuesta Continua de Hogares {anio} ({d.attrs['archivo']}): ocupados (pobpcoac = 2) en su ocupación "
              f"principal, ponderador anual pesoano; rama f72_2 (CIIU Rev. 4) → actividad del BCU con la correspondencia del "
              f"anexo del COU (BCU_COU_2016_CIIU4.pdf, leída por OCR: data/empleo/uruguay_bcu_ciiu4.csv"
              f"{' y llevada a las 107 actividades del COU 2012 por clase CIIU (empleo_puente.uruguay_2012)' if 'C.45' in codes else ''}); clase sin "
              f"correspondencia: como las clases de su grupo; varias actividades por clase: reparto por el VAB. Ocupados "
              f"sin rama mapeable: {sin:,.0f} ({sin / d.w.sum():.1%}). OJO: Uruguay no publica empleo por actividad en "
              f"cuentas nacionales; el vector es de PERSONAS ocupadas (no puestos) y sale sólo de la encuesta.")
    return E, fuente


FUENTES = {
    "uruguay": dict(pais="Uruguay", nombre="Uruguay", anio=2017, libro="MIP_Uruguay_{anio}_LIBRO.xlsx",
                    empleo=empleo_uruguay, usa_x=True, anios=[2012, 2016, 2017]),
    "mexico": dict(pais="Mexico", nombre="México", anio=2018, libro="MIP_Mexico_{anio}_LIBRO_OFICIAL.xlsx", empleo=empleo_mexico,
                   anios=[2008, 2012, 2013, 2018]),
    # Serie aparte: MIP estimadas por el INEGI (SUT-RAS, estadística experimental). No se mezcla con las oficiales.
    "mexico_estimada": dict(pais="Mexico_estimada_INEGI", carpeta="Mexico/Estimadas_INEGI",
                            nombre="México (MIP estimada por el INEGI)", anio=2018,
                            libro="MIP_Mexico_{anio}_LIBRO_ESTIMADA_INEGI.xlsx", empleo=empleo_mexico_estimada,
                            anios=list(range(2003, 2019)), estimada=True),
    "brasil": dict(pais="Brasil", nombre="Brasil", anio=2015, libro="MIP_Brasil_{anio}_LIBRO.xlsx", empleo=empleo_brasil,
                   anios=list(range(2010, 2021))),
    "argentina": dict(pais="Argentina", nombre="Argentina", anio=2023, libro="MIP_Argentina_{anio}_LIBRO.xlsx",
                      empleo=empleo_argentina, usa_x=True, anios=[2018, 2019, 2020, 2021, 2022, 2023]),
    "colombia": dict(pais="Colombia", nombre="Colombia", anio=2023, libro="MIP_Colombia_{anio}_LIBRO.xlsx",
                     empleo=empleo_colombia, usa_x=True, anios=[2021, 2022, 2023, 2024]),
}
# Actividades que no son sectores de política (hogares como empleadores): fuera de los prioritarios
NO_PRIORIZABLE = re.compile(r"hogares con empleados|servicio doméstico|serviços domésticos|actividades de los hogares|"
                            r"hogares en calidad de empleadores|hogares como empleadores", re.I)
# Advertencias por actividad que se anotan en el libro
AVISOS = {
    ("mexico", "5613"): "Subcontratación de personal (outsourcing) antes de la reforma de 2021: el empleo de otras ramas "
                        "figura aquí, lo que infla su empleo directo y su encadenamiento hacia adelante.",
}
AVISOS[("mexico_estimada", "5613")] = AVISOS[("mexico", "5613")]


# ───────────────────────────── cálculo ─────────────────────────────

def calcular(pais: str, anio: int | None = None) -> dict:
    F = dict(FUENTES[pais])
    F["anio"] = anio or F["anio"]
    F["libro"] = F["libro"].format(anio=F["anio"])
    m = leer_libro(ROOT / "matrices" / F.get("carpeta", F["pais"]) / F["libro"])
    codes = m["codes"]
    x = m["x"].reindex(codes).astype(float) * m["x_en_millones"]           # millones de moneda corriente
    f = m["f"].reindex(codes).astype(float) * m["x_en_millones"]
    Z = m["Z"].loc[codes, codes].to_numpy(float) * m["x_en_millones"]
    E, fuente = F["empleo"](F["anio"], codes, x) if F.get("usa_x") else F["empleo"](F["anio"], codes)
    if E.isna().any():
        raise SystemExit(f"{pais}: actividades sin empleo {list(E[E.isna()].index[:5])}")
    xs = x.replace(0, np.nan).to_numpy()
    A = np.nan_to_num(Z / xs[None, :])
    L = np.linalg.inv(np.eye(len(codes)) - A)
    l = (E / x.replace(0, np.nan)).fillna(0.0).to_numpy()
    e = l @ L
    n = len(codes)
    media = L.sum() / n ** 2
    bl = L.sum(axis=0) / n / media
    fl = L.sum(axis=1) / n / media
    T = pd.DataFrame({
        "codigo": codes, "actividad": [m["names"][c] for c in codes], "empleo": E.to_numpy(), "x": x.to_numpy(),
        "peso_x": x.to_numpy() / x.sum(), "l_directo": l, "e_total": e, "indirecto": e - l,
        "multiplicador": np.where(l > 0, e / np.where(l > 0, l, 1), np.nan),
        "mult_produccion": L.sum(axis=0), "BL": bl, "FL": fl, "f": f.to_numpy(),
        "empleo_sostenido": e * f.to_numpy(),
    })
    T["empleo_sostenido_pct"] = T.empleo_sostenido / T.empleo_sostenido.sum()
    # prioritarios
    elegibles = (T.peso_x >= UMBRAL_PESO) & ~T.actividad.str.contains(NO_PRIORIZABLE)
    T["aviso"] = [AVISOS.get((pais, c), "") for c in T.codigo]
    T["clave"] = elegibles & (T.BL > 1) & (T.FL > 1)
    top = T[elegibles].nlargest(TOP_EMPLEO, "e_total").index
    T["top_empleo"] = T.index.isin(top)
    T["prioritario"] = T.clave | T.top_empleo
    T["motivo"] = np.select([T.clave & T.top_empleo, T.clave, T.top_empleo],
                            ["sector clave y gran generador de empleo", "sector clave (BL > 1 y FL > 1)",
                             f"entre los {TOP_EMPLEO} mayores generadores de empleo"], "")
    # control: empleo total = Σ l·L·f = Σ E  (identidad de la MIP: L·f = x)
    cierre = float(T.empleo_sostenido.sum() / T.empleo.sum() - 1)
    Y = m["Y"].reindex(codes).fillna(0.0).astype(float) * m["x_en_millones"]
    por_comp = {str(k): float((e * Y[k].to_numpy()).sum()) for k in Y.columns}   # empleo sostenido por componente de f
    return dict(F=F, T=T, fuente=fuente, unidad=m["unidad"], cierre=cierre, por_comp=por_comp)


# ───────────────────────────── libro ─────────────────────────────

ENC = PatternFill("solid", fgColor="1F4E78")


def _tabla(ws, df: pd.DataFrame, cols: list[tuple[str, str, str, int]], fila0: int = 1):
    for j, (_, t, _, w) in enumerate(cols, 1):
        c = ws.cell(fila0, j, t)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = ENC
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(j)].width = w
    for i, (_, r) in enumerate(df.iterrows(), fila0 + 1):
        for j, (k, _, fmt, _) in enumerate(cols, 1):
            v = r[k]
            v = None if (isinstance(v, float) and np.isnan(v)) else (bool(v) if isinstance(v, np.bool_) else v)
            c = ws.cell(i, j, "sí" if v is True else ("" if v is False else v))
            if fmt:
                c.number_format = fmt
    ws.freeze_panes = ws.cell(fila0 + 1, 3)
    ws.auto_filter.ref = f"A{fila0}:{get_column_letter(len(cols))}{fila0 + len(df)}"


def escribir(R: dict) -> Path:
    F, T = R["F"], R["T"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Método"
    filas = [
        (f"{F['nombre']} {F['anio']} · Multiplicadores de empleo", ""),
        ("Fuente del empleo", R["fuente"]),
        ("Fuente de la MIP", f"{F['libro']} (repositorio), {len(T)} actividades, {R['unidad']}"),
        ("Vector de requerimientos directos", "l_j = E_j / x_j: puestos de trabajo por millón de producción de la actividad j."),
        ("Requerimiento total de empleo", "e_j = Σ_i l_i · L_ij: puestos en toda la economía por cada millón de demanda final de j "
                                          "(directos en j + indirectos en sus proveedores)."),
        ("Multiplicador de empleo (tipo I)", "m_j = e_j / l_j: por cada puesto directo en j, cuántos puestos hay en total. "
                                             "Modelo abierto: no incluye el efecto del gasto de los hogares (tipo II)."),
        ("Empleo sostenido por la demanda final", "e_j · f_j: puestos que existen en toda la economía para abastecer la demanda "
                                                  "final de j. Suma = empleo total (identidad L·f = x)."),
        ("Control", f"Σ empleo sostenido / Σ empleo − 1 = {R['cierre']:.2e}"),
        ("Sectores prioritarios", f"Con peso ≥ {UMBRAL_PESO:.1%} de la producción: sectores clave de Rasmussen (BL > 1 y FL > 1) "
                                  f"más los {TOP_EMPLEO} de mayor requerimiento total de empleo e_j. Se excluyen los hogares "
                                  "como empleadores (servicio doméstico), que no son un sector de política."),
        ("Cómo leer el multiplicador", "Para priorizar se usa e_j (puestos por millón de demanda final). El cociente m_j = e_j / l_j "
                                       "es alto en sectores que casi no emplean directamente (p. ej. alimentos para animales): "
                                       "indica dependencia del empleo de los proveedores, no capacidad de generar empleo."),
        ("BL / FL", "Encadenamiento hacia atrás (poder de dispersión) y hacia adelante (sensibilidad), normalizados a media 1, "
                    "sobre L."),
        ("Moneda corriente", "l y e dependen del nivel de precios: comparables entre sectores de un mismo país-año; entre países "
                             "se comparan los multiplicadores m_j (adimensionales), no l ni e."),
    ]
    for i, (k, v) in enumerate(filas, 1):
        ws.cell(i, 1, k).font = Font(bold=True, size=13 if i == 1 else 11)
        ws.cell(i, 2, v).alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 110
    cols = [("codigo", "Código", "", 10), ("actividad", "Actividad", "", 46), ("empleo", "Puestos de trabajo", "#,##0", 13),
            ("x", "Producción (millones)", "#,##0", 15), ("peso_x", "Peso en la producción", "0.00%", 10),
            ("l_directo", "l directo (puestos/millón)", "0.000", 12), ("indirecto", "Indirecto (puestos/millón)", "0.000", 12),
            ("e_total", "e total (puestos/millón)", "0.000", 12), ("multiplicador", "Multiplicador de empleo", "0.00", 11),
            ("mult_produccion", "Multiplicador de producción", "0.000", 11), ("BL", "BL", "0.00", 7), ("FL", "FL", "0.00", 7),
            ("empleo_sostenido", "Empleo sostenido por su demanda final", "#,##0", 14),
            ("empleo_sostenido_pct", "% del empleo total", "0.00%", 10), ("prioritario", "Prioritario", "", 10),
            ("motivo", "Motivo", "", 36), ("aviso", "Aviso", "", 50)]
    _tabla(wb.create_sheet("Multiplicadores"), T, cols)
    P = T[T.prioritario].sort_values("e_total", ascending=False)
    _tabla(wb.create_sheet("Sectores prioritarios"), P, cols)
    OUT.mkdir(parents=True, exist_ok=True)
    ruta = OUT / f"Multiplicadores_empleo_{F['pais']}_{F['anio']}.xlsx"
    wb.save(ruta)
    return ruta


def main() -> None:
    # el año foco es siempre una MIP oficial: la serie estimada (mexico_estimada) se pide aparte, si se quiere
    pedidos = [a.lower() for a in sys.argv[1:]] or [k for k in FUENTES if not FUENTES[k].get("estimada")]
    res = []
    for p in pedidos:
        try:
            R = calcular(p)
        except SystemExit as e:                   # p. ej. Uruguay sin la ECH descargada
            print(f"{p}: se omite — {e}")
            continue
        ruta = escribir(R)
        try:
            import empleo_ocupaciones as eo
            eo.agregar_hojas(ruta, p, R)
        except SystemExit as e:
            print(f"{p}: sin hojas de ocupaciones — {e}")
        T = R["T"]
        w = T.x / T.x.sum()
        res.append(dict(pais=R["F"]["nombre"], anio=R["F"]["anio"], actividades=len(T), empleo=T.empleo.sum(),
                        mult_medio=float((T.multiplicador * T.empleo / T.empleo.sum()).sum()),
                        mult_mediano=float(T.multiplicador.median()), prioritarios=int(T.prioritario.sum()),
                        cierre=R["cierre"], libro=ruta.name))
        print(f"{R['F']['nombre']} {R['F']['anio']}: {len(T)} act. · {T.empleo.sum():,.0f} puestos · "
              f"mult. mediano {T.multiplicador.median():.2f} · {int(T.prioritario.sum())} prioritarios · cierre {R['cierre']:.1e}")
        P = T[T.prioritario].sort_values("e_total", ascending=False)
        print(P[["codigo", "actividad", "peso_x", "l_directo", "e_total", "multiplicador", "BL", "FL", "motivo"]]
              .round(3).to_string(index=False, max_colwidth=45))
    pd.DataFrame(res).to_csv(OUT / "resumen.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
