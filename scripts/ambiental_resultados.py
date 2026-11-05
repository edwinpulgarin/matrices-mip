"""
Datos para el informe HTML de resultados ambientales (output/informes_html/resultados_ambientales.html).

Para cada país-año con libro ambiental: lee el vector oficial (data/ambiental/completo_*), las trazas (puente) y la
MIP publicada; recalcula ε, m y la huella por componente de la demanda final con el mismo motor que los libros
(`src/ambiental.py`) y agrega por:
  · fuente IPCC (energía por subcategoría, fugitivas, procesos, agro, residuos) — desde el puente;
  · macrosector de la MIP (9 grupos comunes a los cinco países) — desde el vector, para poder comparar.

Salida: output/datos/ambiental_resultados.json (lo embebe el HTML) y ambiental_resultados_actividades.csv.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import ambiental_arg as aa
import ambiental_arg97 as a97
from ambiental_libros import FUENTES, PAISES, libro, vector
from ambiental_oecd import leer_libro
from src.ambiental import extender
from src.ambiental_reparto import leer_trazas

SALIDA = ROOT / "output" / "datos"
MACRO = ["Agropecuario", "Minería e hidrocarburos", "Refinación", "Manufactura y construcción", "Electricidad y gas",
         "Agua y residuos", "Transporte", "Comercio y servicios"]
MONEDA = {"Argentina": "pesos", "Brasil": "reales", "Colombia": "pesos colombianos", "Mexico": "pesos mexicanos",
          "Uruguay": "pesos uruguayos"}


def _n(s) -> str:
    return " ".join(unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().split())


# ─────────────────────────────── macrosectores por país ───────────────────────────────
def macro_colombia(c, nombre):
    if c.startswith("A"):
        return "Agropecuario"
    t = {"017": 1, "018": 1, "019": 1, "020": 1, "022": 1, "043": 2, "058": 4, "061": 4, "062": 5, "063+064+066": 5,
         "065": 5, "067": 3, "068": 3, "069": 3, "072": 6, "073": 6, "075": 6, "076": 6, "077": 6}
    if c in t:
        return MACRO[t[c]]
    return "Manufactura y construcción" if c.isdigit() and 23 <= int(c) <= 56 else "Comercio y servicios"


def macro_brasil(c, nombre):
    d = int(c[:2])
    if c == "1991":
        return "Refinación"
    for (a, b), g in {(1, 3): 0, (5, 9): 1, (10, 33): 3, (35, 35): 4, (36, 39): 5, (41, 43): 3, (49, 53): 6}.items():
        if a <= d <= b:
            return MACRO[g]
    return "Comercio y servicios"


def macro_mexico(c, nombre):
    if c.startswith("3241"):
        return "Refinación"
    if c.startswith(("2211", "2212", "2222")):
        return "Electricidad y gas"
    if c.startswith(("2213", "2221", "562")):
        return "Agua y residuos"
    for p, g in (("11", 0), ("21", 1), ("31", 3), ("32", 3), ("33", 3), ("23", 3), ("48", 6), ("49", 6)):
        if c.startswith(p):
            return MACRO[g]
    return "Comercio y servicios"


def macro_uruguay(c, nombre):
    s = c.split(".")[0]
    if re.search(r"refinacion de petroleo", _n(nombre)):
        return "Refinación"
    return {"A": "Agropecuario", "B": "Minería e hidrocarburos", "C": "Manufactura y construcción",
            "D": "Electricidad y gas", "E": "Agua y residuos", "F": "Manufactura y construcción", "H": "Transporte"}.get(s, "Comercio y servicios")


def macro_argentina(anio, codes, names):
    if anio == 1997:
        G = a97.G
        dic = {c: "Comercio y servicios" for c in codes}
        for g, m in (("AGRO", 0), ("MINERIA", 1), ("OILGAS", 1), ("MANUF", 3), ("REFIN", 2), ("ELEC", 4), ("GASDIST", 4),
                     ("WASTE", 5), ("CONSTR", 3), ("ROAD", 6), ("PIPE", 6), ("WATER", 6), ("AIR", 6)):
            for c in G[g]:
                dic[c] = MACRO[m]
        dic["95"] = "Agua y residuos"
        dic["106"] = "Transporte"
        return dic
    G = aa.grupos(dict(zip(codes, [names[c] for c in codes])))
    dic = {c: "Comercio y servicios" for c in codes}
    for g, m in (("AGRO", 0), ("MINERIA", 1), ("CARBON", 1), ("OILGAS", 1), ("MANUF", 3), ("REFIN", 2), ("ELEC", 4),
                 ("GASDIST", 4), ("WASTE", 5), ("CONSTR", 3), ("RAIL", 6), ("ROAD", 6), ("PIPE", 6), ("WATER", 6),
                 ("AIR", 6)):
        for c in G[g]:
            dic[c] = MACRO[m]
    for c in codes:
        if re.search(r"^captacion|agua", _n(names[c])) and dic[c] == "Comercio y servicios":
            dic[c] = "Agua y residuos"
    return dic


# ─────────────────────────────── fuente IPCC ───────────────────────────────
FUENTE_IPCC = ["Industrias de la energía (1A1)", "Combustión en manufactura y construcción (1A2)", "Transporte (1A3)",
               "Combustión residencial, comercial y agro (1A4-1A5)", "Fugitivas (1B)", "Procesos industriales (2)",
               "Agropecuario (3)", "Residuos"]


def ipcc_grupo(pais: str, code: str) -> str:
    c = code.replace(".", "")
    if c.startswith("1A1"):
        return FUENTE_IPCC[0]
    if c.startswith("1A2"):
        return FUENTE_IPCC[1]
    if c.startswith("1A3"):
        return FUENTE_IPCC[2]
    if c.startswith(("1A4", "1A5")):
        return FUENTE_IPCC[3]
    if c.startswith(("1B", "1C")):
        return FUENTE_IPCC[4]
    if c.startswith("2"):
        return FUENTE_IPCC[5]
    if c.startswith("3"):
        return FUENTE_IPCC[6]
    return FUENTE_IPCC[7]                               # 5 (AR, BR, CO) o 4 (MX, UY): la uso de la tierra ya está excluida


def procesar(pais: str, anio: int) -> dict:
    P = PAISES[pais]
    m = leer_libro(libro(P, anio))
    cod = m["codes"]
    E, hog, no_asig, det = vector(pais, anio, cod)
    e = E["total_Mt"].fillna(0.0)                       # Gg (vector() ya pasó de Mt a Gg)
    A = m["Z"].to_numpy() / m["x"].replace(0, np.nan).to_numpy()[None, :]
    L = pd.DataFrame(np.linalg.inv(np.eye(len(cod)) - np.nan_to_num(A)), index=cod, columns=cod)
    ext = extender(m["x"], m["f"], m["Y"], L, e, float(hog["total_Mt"]))
    k = 1000.0 / m["x_en_millones"]                     # Gg / unidad de x → t por millón
    tz = leer_trazas(pais, anio)
    pu = tz["puente"]
    pu = pu[pu.excluida_Mt == 0].copy()

    if P == "Argentina":
        mc = macro_argentina(anio, cod, m["names"])
    else:
        f = {"Colombia": macro_colombia, "Brasil": macro_brasil, "Mexico": macro_mexico, "Uruguay": macro_uruguay}[P]
        mc = {c: f(c, m["names"][c]) for c in cod}

    ycols = list(m["Y"].columns)
    comp = {"P.3": [c for c in ycols if c.startswith("P.3")], "P.5": [c for c in ycols if c.startswith("P.5")],
            "P.6": [c for c in ycols if c.startswith("P.6")]}
    comp["Otros"] = [c for c in ycols if c not in sum(comp.values(), [])]
    hc = {g: ext.h_comp[cs].sum(axis=1) if cs else pd.Series(0.0, index=cod) for g, cs in comp.items()}

    act = []
    for c in cod:
        act.append([c, " ".join(str(m["names"][c]).split()), mc[c], round(float(e[c]), 3), round(float(m["x"][c]), 3),
                    round(float(ext.eps[c] * k), 4), round(float(ext.m[c] * k), 4), round(float(ext.directo_pct[c]), 4),
                    round(float(ext.h[c]), 3), *[round(float(hc[g][c]), 3) for g in ("P.3", "P.5", "P.6", "Otros")],
                    round(float(E.loc[c, "comb_CO2_Mt"]), 3), round(float(E.loc[c, "comb_CH4N2O_Mt"]), 3),
                    round(float(E.loc[c, "no_comb_Mt"]), 3)])

    # flujo fuente IPCC → macrosector (para el Sankey), desde el reparto
    rp = tz["reparto"]
    rp["Gg"] = rp[["comb_CO2_Mt", "comb_CH4N2O_Mt", "no_comb_Mt"]].sum(axis=1) * 1e3
    rp["fuente"] = [ipcc_grupo(P, c) for c in rp.code]
    rp["macro"] = [("Hogares" if a == "HOGARES" else mc[a]) for a in rp.codigo_mip]
    flujo = rp.groupby(["fuente", "macro"]).Gg.sum()
    pu["fuente"] = [ipcc_grupo(P, c) for c in pu.code]
    na = pu.groupby("fuente").no_asignada_Mt.sum() * 1e3
    flujos = [[a, b, round(float(v), 2)] for (a, b), v in flujo.items() if v > 0]
    flujos += [[a, "No asignada", round(float(v), 2)] for a, v in na.items() if v > 0]
    por_fuente = (pu.groupby("fuente").total_Mt.sum() * 1e3).reindex(FUENTE_IPCC).fillna(0.0)

    tot_h = float(ext.h.sum())
    return {
        "anio": anio, "n": len(cod), "unidad": m["unidad"], "moneda": MONEDA[P], "x_en_millones": m["x_en_millones"],
        "sectores": round(float(e.sum()), 2), "hogares": round(float(hog["total_Mt"]), 2), "no_asignada": round(no_asig, 2),
        "excluida_lulucf": round(float(tz["puente"].excluida_Mt.sum() * 1e3), 2),
        "gases": {"CO2 de combustión": round(float(E["comb_CO2_Mt"].sum() + hog["comb_CO2_Mt"]), 2),
                  "CH4 y N2O de combustión": round(float(E["comb_CH4N2O_Mt"].sum() + hog["comb_CH4N2O_Mt"]), 2),
                  "Fuentes sin combustión": round(float(E["no_comb_Mt"].sum() + hog["no_comb_Mt"] + no_asig), 2)},
        "fuente_ipcc": {k_: round(float(v), 2) for k_, v in por_fuente.items()},
        "macro": {g: round(float(e[[c for c in cod if mc[c] == g]].sum()), 2) for g in MACRO},
        "huella": {g: round(float(hc[g].sum()), 2) for g in ("P.3", "P.5", "P.6", "Otros")},
        "huella_macro": {g: round(float(ext.h[[c for c in cod if mc[c] == g]].sum()), 2) for g in MACRO},
        "x_total": round(float(m["x"].sum()), 2),
        "intensidad_media": round(float(e.sum() / m["x"].sum() * k), 4),
        "m_medio": round(float(ext.m.mean() * k), 4),
        "indirecta_media": round(float(1 - ext.directo_pct[ext.m > 0].mean()), 4),
        "cierre": float(ext.cierre), "suma_h": round(tot_h, 2),
        "act": act, "flujos": flujos,
    }


ISO = {"Argentina": "ARG", "Brasil": "BRA", "Colombia": "COL", "Mexico": "MEX", "Uruguay": "URY"}
BLOQUES = ["Energía", "Procesos industriales", "Agropecuario", "Residuos"]
WRI_BLOQUE = {"Energy": "Energía", "Industrial Processes": "Procesos industriales", "Agriculture": "Agropecuario",
              "Waste": "Residuos"}
EDGAR_BLOQUE = {"Power Industry": "Energía", "Industrial Combustion": "Energía", "Buildings": "Energía",
                "Transport": "Energía", "Fuel Exploitation": "Energía", "Processes": "Procesos industriales",
                "Agriculture": "Agropecuario", "Waste": "Residuos"}


def contraste(paises: dict) -> list:
    """Inventario oficial (el mismo del libro, sin uso de la tierra) frente a EDGAR, WRI-Climate Watch y OCDE, por
    país, año y bloque IPCC, en Mt CO2eq. La OCDE (alcance S1) no incluye a los hogares: se compara con el oficial
    sin hogares (sectores + no asignada)."""
    from src import ambiental_edgar, ambiental_wri
    ed = ambiental_edgar.leer()
    ed["bloque"] = ed.Sector.map(EDGAR_BLOQUE)
    ed = ed.groupby(["pais", "anio", "bloque"]).Mt_CO2eq.sum()
    wr = ambiental_wri.leer()
    wr_tot = wr[wr.sector == "Total excluding LULUCF"].set_index(["pais", "anio"]).Mt_CO2eq
    wr = wr[wr.sector.isin(WRI_BLOQUE)].assign(bloque=lambda t: t.sector.map(WRI_BLOQUE)).set_index(
        ["pais", "anio", "bloque"]).Mt_CO2eq
    oc = pd.read_csv(ROOT / "data" / "ambiental" / "oecd_ghg_s1.csv").groupby(["pais", "anio"]).Mt_CO2eq.sum()
    g = lambda s, k: round(float(s[k]), 2) if k in s.index else None
    filas = []
    for P, ys in paises.items():
        iso = ISO[P]
        pais = next(k for k, v in PAISES.items() if v == P)
        for y, r in ys.items():
            a = int(y)
            pu = leer_trazas(pais, a)["puente"]
            pu = pu[pu.excluida_Mt == 0]
            blo = pu.code.str[0].map({"1": "Energía", "2": "Procesos industriales", "3": "Agropecuario"}).fillna("Residuos")
            of = pu.groupby(blo).total_Mt.sum()
            for b in BLOQUES:
                filas.append([P, a, b, round(float(of.get(b, 0.0)), 2), g(ed, (iso, a, b)), g(wr, (iso, a, b)), None])
            tot = r["sectores"] + r["hogares"] + r["no_asignada"]
            filas.append([P, a, "Total sin LULUCF", round(tot / 1e3, 2),
                          round(float(sum(ed.get((iso, a, b), 0.0) for b in BLOQUES)), 2) if (iso, a, "Energía") in ed.index else None,
                          g(wr_tot, (iso, a)), None])
            filas.append([P, a, "Sin hogares (alcance OCDE)", round((r["sectores"] + r["no_asignada"]) / 1e3, 2), None, None,
                          g(oc, (iso, a))])
    return filas


def main() -> None:
    qa = pd.read_csv(ROOT / "data" / "ambiental" / "libros_completo_qa.csv")
    out = {"macro": MACRO, "fuente_ipcc": FUENTE_IPCC,
           "act_cols": ["codigo", "actividad", "macro", "e", "x", "eps", "m", "directa", "h", "h_P3", "h_P5", "h_P6",
                        "h_otros", "comb_CO2", "comb_CH4N2O", "no_comb"],
           "fuentes": FUENTES, "paises": {}}
    filas = []
    for f in sorted((ROOT / "data" / "ambiental").glob("completo_*_*.csv")):
        pais, anio = re.match(r"completo_(\w+)_(\d{4})", f.stem).groups()
        if pais not in PAISES or leer_trazas(pais, int(anio)) is None:
            continue
        r = procesar(pais, int(anio))
        q = qa[(qa.pais == PAISES[pais]) & (qa.anio == int(anio))]
        r["excel_ok"] = bool(q.excel_ok.iloc[0]) if len(q) else None
        out["paises"].setdefault(PAISES[pais], {})[str(anio)] = r
        print(f"{PAISES[pais]} {anio}: {r['sectores'] + r['hogares'] + r['no_asignada']:,.0f} Gg · cierre {r['cierre']:.1e}",
              flush=True)
        for a in r["act"]:
            filas.append([PAISES[pais], int(anio)] + a)
    out["contraste_cols"] = ["pais", "anio", "bloque", "oficial", "EDGAR", "WRI", "OCDE"]
    out["contraste"] = contraste(out["paises"])
    SALIDA.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(out["contraste"], columns=out["contraste_cols"]).to_csv(
        SALIDA / "ambiental_contraste_fuentes.csv", index=False, encoding="utf-8")
    (SALIDA / "ambiental_resultados.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")),
                                                      encoding="utf-8")
    pd.DataFrame(filas, columns=["pais", "anio"] + out["act_cols"]).to_csv(
        SALIDA / "ambiental_resultados_actividades.csv", index=False, encoding="utf-8")
    plantilla = (Path(__file__).resolve().parent / "ambiental_resultados_plantilla.html").read_text(encoding="utf-8")
    datos = json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = ROOT / "output" / "informes_html" / "resultados_ambientales.html"
    # autocontenido: la librería de gráficos va embebida (abre sin internet); las fuentes tipográficas caen al sistema
    lib = (ROOT / "assets" / "vendor" / "echarts-5.4.3.min.js").read_text(encoding="utf-8")
    plantilla = plantilla.replace(
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/echarts/5.4.3/echarts.min.js"></script>',
        "<script>/* ECharts 5.4.3 (Apache-2.0), embebido */\n" + lib + "\n</script>")
    html.write_text(plantilla.replace("/*__DATOS__*/null", datos), encoding="utf-8")
    print(f"→ {html.relative_to(ROOT)} ({html.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
