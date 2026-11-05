"""
Contraste de fuentes de emisiones de GEI (Mt CO2eq) por país y año:
WRI Climate Watch, EDGAR (JRC), OCDE Huellas S1 y — para Colombia — el DANE (CAEFM-EA).

Salida: data/ambiental/contraste_fuentes.csv y reports/ambiental_contraste_fuentes.md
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

from src import ambiental_wri as wri, ambiental_edgar as edgar

DANE = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\colombia\DANE_CAEFM-EA_2005-2023p.xlsx")
COL0, COLN, COL_HOG = 2, 62, 75     # 61 actividades y «Hogares» en los cuadros del DANE (0-based)
NL = chr(10)
PAISES = {"ARG": "Argentina", "BRA": "Brasil", "COL": "Colombia", "MEX": "México", "URY": "Uruguay"}


def dane() -> pd.DataFrame:
    """Mt CO2eq del DANE por año. El CO2 de biomasa se excluye como en los inventarios IPCC
    (es el criterio de las MIP ambientales del repo). `DANE_actividades` = 61 actividades,
    sin hogares; `DANE_total` = actividades + hogares."""
    wb = openpyxl.load_workbook(DANE, data_only=True)
    out = []
    for anio in range(2005, 2024):
        rows = list(wb[f"Cuadro {anio - 2004}"].iter_rows(values_only=True))
        assert f"Año {anio}" in str(rows[7][0]), rows[7][0]
        r0 = next(i for i, r in enumerate(rows) if str(r[0]).strip().startswith("Gases Efecto Invernadero"))
        r1 = next(i for i, r in enumerate(rows) if str(r[0]).strip().startswith("Gases Precursores"))
        b = {str(rows[i][0]).strip(): rows[i] for i in range(r0 + 1, r1) if rows[i][0]}
        tot, bio = b["Total emisiones de GEI en CO2eq"], b["Biomasa (CO2)"]
        act = lambda r: sum(float(x or 0) for x in r[COL0:COLN])
        hog = lambda r: float(r[COL_HOG] or 0)
        out.append({"anio": anio, "DANE_actividades": (act(tot) - act(bio)) / 1e3,
                    "DANE_hogares": (hog(tot) - hog(bio)) / 1e3})
    d = pd.DataFrame(out)
    d["DANE_total"] = d.DANE_actividades + d.DANE_hogares
    return d


def main() -> None:
    w = wri.leer()
    wt = w[w.sector.isin(["Total excluding LULUCF"])].pivot(index=["pais", "anio"], columns="sector", values="Mt_CO2eq")
    wt.columns = ["WRI_sin_UTCUTS"]
    e = edgar.leer().groupby(["pais", "anio"]).Mt_CO2eq.sum().rename("EDGAR").to_frame()
    o = pd.read_csv(ROOT / "data" / "ambiental" / "oecd_ghg_s1.csv").groupby(["pais", "anio"]).Mt_CO2eq.sum().rename("OCDE_S1").to_frame()
    t = wt.join(e, how="outer").join(o, how="outer").reset_index()
    t = t.merge(dane().assign(pais="COL"), on=["pais", "anio"], how="left")
    t = t[(t.anio >= 2004) & (t.anio <= 2023)].sort_values(["pais", "anio"])
    t.round(2).to_csv(ROOT / "data" / "ambiental" / "contraste_fuentes.csv", index=False)

    # por bloques IPCC (WRI vs EDGAR), último año común
    bl = {"Energy": "Energía", "Industrial Processes": "Procesos industriales", "Agriculture": "Agricultura", "Waste": "Residuos"}
    wb_ = w[w.sector.isin(bl)].assign(bloque=lambda d: d.sector.map(bl)).groupby(["pais", "bloque", "anio"]).Mt_CO2eq.sum().rename("WRI")
    eb = edgar.leer().assign(bloque=lambda d: d.Sector.map(edgar.BLOQUE)).groupby(["pais", "bloque", "anio"]).Mt_CO2eq.sum().rename("EDGAR")
    b = pd.concat([wb_, eb], axis=1).reset_index()
    b["EDGAR/WRI"] = b.EDGAR / b.WRI
    b.round(3).to_csv(ROOT / "data" / "ambiental" / "contraste_bloques.csv", index=False)
    # Colombia, mismo alcance: el DANE sólo cubre combustión y CH4 fugitivo (energía + hogares);
    # no trae ganadería/suelos agrícolas ni residuos. Se compara contra Energía + Procesos industriales.
    c = b[b.pais == "COL"].pivot(index="anio", columns="bloque", values=["WRI", "EDGAR"])
    oc = pd.read_csv(ROOT / "data" / "ambiental" / "oecd_ghg_s1.csv")
    oc = oc[(oc.pais == "COL") & ~oc.actividad.isin(["A01", "A02", "A03", "E"])].groupby("anio").Mt_CO2eq.sum()
    k = pd.DataFrame({
        "DANE_total": dane().set_index("anio").DANE_total,
        "WRI_energia+procesos": c["WRI"]["Energía"] + c["WRI"]["Procesos industriales"],
        "EDGAR_energia+procesos": c["EDGAR"]["Energía"] + c["EDGAR"]["Procesos industriales"],
        "OCDE_sin_agro_residuos": oc}).dropna(subset=["DANE_total"]).loc[2010:2022]
    k["DANE/WRI"] = k.DANE_total / k["WRI_energia+procesos"]
    k["DANE/EDGAR"] = k.DANE_total / k["EDGAR_energia+procesos"]
    k.round(3).to_csv(ROOT / "data" / "ambiental" / "contraste_colombia_alcance.csv")

    md = ["# Contraste de fuentes de emisiones de GEI (Mt CO2eq)", "",
          "WRI = Climate Watch (sin UTCUTS); EDGAR = JRC informe 2025 (CO2 fósil, PCG AR5); OCDE = Huellas GEI 2025, alcance S1 "
          "(sólo industrias, **sin hogares**); DANE = CAEFM-EA (sin CO2 de biomasa).", "",
          "## Totales sin uso del suelo", "", "```", t[t.anio.isin([2010, 2014, 2018, 2021])].round(1).to_string(index=False), "```", "",
          "## Por bloque IPCC, 2018 (EDGAR vs WRI)", "", "```", b[b.anio == 2018].round(2).to_string(index=False), "```", "",
          "## Colombia, mismo alcance (energía + procesos; el DANE no incluye agro biológico ni residuos)", "", "```",
          k.round(2).to_string(), "```", ""]
    (ROOT / "reports" / "ambiental_contraste_fuentes.md").write_text(NL.join(md), encoding="utf-8")
    print(NL.join(md))


if __name__ == "__main__":
    main()
