"""
Colombia: bloque a bloque (Mt CO2eq, sin CO2 de biomasa), DANE CAEFM-EA vs EDGAR (IPCC 2006), WRI Climate Watch
y Climate TRACE. Es la prueba de resolución: ¿qué fuente reproduce el reparto sectorial del DANE?
"""
from __future__ import annotations

import sys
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
from src import ambiental_wri as wri, ambiental_climatetrace as ct

DANE = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\colombia\DANE_CAEFM-EA_2005-2023p.xlsx")
EDGAR = ROOT / "data" / "ambiental" / "edgar" / "ar5" / "x" / "EDGAR_AR5_GHG_1970_2024.xlsx"
ANIOS = [2015, 2018, 2021]


def dane_bloques(anio: int) -> dict:
    wb = openpyxl.load_workbook(DANE, data_only=True)
    rows = list(wb[f"Cuadro {anio - 2004}"].iter_rows(values_only=True))
    r0 = next(i for i, r in enumerate(rows) if str(r[0]).strip().startswith("Gases Efecto Invernadero"))
    r1 = next(i for i, r in enumerate(rows) if str(r[0]).strip().startswith("Gases Precursores"))
    b = {str(rows[i][0]).strip(): rows[i] for i in range(r0 + 1, r1) if rows[i][0]}
    tot, bio = b["Total emisiones de GEI en CO2eq"], b["Biomasa (CO2)"]
    cods = [str(rows[11][c]).strip().replace("\n", "") for c in range(2, 63)]
    v = {c: (float(tot[2 + i] or 0) - float(bio[2 + i] or 0)) / 1e3 for i, c in enumerate(cods)}
    g = lambda *cs: sum(v[c] for c in v if any(c.startswith(x) for x in cs))
    hog = (float(tot[75] or 0) - float(bio[75] or 0)) / 1e3
    return {"Agropecuario (A)": g("A0"), "Electricidad (058-060)": g("058"), "Carbón (017)": g("017"),
            "Petróleo y gas, extracción (018+021)": g("018"), "Refinación (043+044)": g("043"),
            "Gas por tuberías (061)": g("061"), "Transporte (072-074)": g("072"),
            "Hogares": hog, "Total": sum(v.values()) + hog}


def main() -> None:
    e = pd.read_excel(EDGAR, "IPCC 2006", header=9)
    e = e[(e.Country_code_A3 == "COL") & (e.fossil_bio == "fossil")].set_index("ipcc_code_2006_for_standard_report")
    w = wri.leer(); w = w[w.pais == "COL"].set_index(["sector", "anio"]).Mt_CO2eq
    c = ct.leer(); c = c[c.pais == "COL"].set_index(["subsector", "anio"]).Mt_CO2eq
    out = []
    for a in ANIOS:
        d = dane_bloques(a); ey = f"Y_{a}"
        E = lambda *k: sum(e[ey].get(x, 0) or 0 for x in k) / 1e3
        W = lambda k: float(w.get((k, a), 0))
        C = lambda *k: sum(float(c.get((x, a), 0)) for x in k)
        filas = [
            ("Agropecuario", d["Agropecuario (A)"], sum(E(x) for x in e.index if str(x).startswith(("3.", "5.A"))), W("Agriculture"),
             C(*[s for s in c.index.get_level_values(0).unique() if s.startswith(("enteric", "manure", "rice", "crop", "synthetic", "other-agri"))])),
            ("Electricidad y calor", d["Electricidad (058-060)"], E("1.A.1.a"), W("Electricity/Heat"), C("electricity-generation", "heat-plants", "other-energy-use")),
            ("Carbón (minería)", d["Carbón (017)"], E("1.B.1"), float("nan"), C("coal-mining", "other-solid-fuels")),
            ("Petróleo y gas (extr.+refin.+transp.)", d["Petróleo y gas, extracción (018+021)"] + d["Refinación (043+044)"] + d["Gas por tuberías (061)"],
             E("1.B.2") + E("1.A.1.bc"), float("nan"), C("oil-and-gas-production", "oil-and-gas-refining", "oil-and-gas-transport")),
            ("Hogares / edificios", d["Hogares"], E("1.A.4"), W("Building"), C("residential-onsite-fuel-usage", "non-residential-onsite-fuel-usage", "other-onsite-fuel-usage")),
            ("Total (sin UTCUTS)", d["Total"], float(e[ey].sum() / 1e3), W("Total excluding LULUCF"), float("nan")),
        ]
        out += [dict(anio=a, bloque=n, DANE=dn, EDGAR=ed, WRI=wr, ClimateTRACE=cc) for n, dn, ed, wr, cc in filas]
    t = pd.DataFrame(out)
    t.round(2).to_csv(ROOT / "data" / "ambiental" / "contraste_bloques_colombia.csv", index=False)
    print(t.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
