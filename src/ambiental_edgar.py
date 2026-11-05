"""
Emisiones de GEI por país y sector — EDGAR (JRC, Comisión Europea / AIE), informe 2025
(`EDGAR_2025_GHG_booklet_2025.xlsx`, https://edgar.jrc.ec.europa.eu/booklet/). Estimación
independiente (no parte de los inventarios nacionales), CO2 fósil + CH4 + N2O + gases F con
PCG AR5, en Mt CO2eq, 1970-2024. 8 sectores; UTCUTS va aparte y aquí no se usa.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

import pandas as pd

DIR = Path(__file__).resolve().parents[1] / "data" / "ambiental" / "edgar"
LIBRO = DIR / "EDGAR_2025_GHG_booklet_2025.xlsx"
URL = "https://edgar.jrc.ec.europa.eu/booklet/EDGAR_2025_GHG_booklet_2025.xlsx"
ISO = {"Argentina": "ARG", "Brazil": "BRA", "Colombia": "COL", "Mexico": "MEX", "Uruguay": "URY"}
# sectores EDGAR → bloque IPCC comparable con Climate Watch
BLOQUE = {"Power Industry": "Energía", "Industrial Combustion": "Energía", "Buildings": "Energía",
          "Transport": "Energía", "Fuel Exploitation": "Energía", "Processes": "Procesos industriales",
          "Agriculture": "Agricultura", "Waste": "Residuos"}


def leer() -> pd.DataFrame:
    """Mt CO2eq por país, sector EDGAR y año (todos los gases sumados)."""
    if not LIBRO.exists():
        DIR.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, LIBRO)
    d = pd.read_excel(LIBRO, "GHG_by_sector_and_country")
    d = d[d.Country.isin(ISO)].dropna(subset=["Sector"])
    anios = [c for c in d.columns if isinstance(c, (int, float)) or str(c).isdigit()]
    d = d.melt(id_vars=["Country", "Sector"], value_vars=anios, var_name="anio", value_name="Mt_CO2eq")
    d["anio"] = d.anio.astype(int)
    d["pais"] = d.Country.map(ISO)
    return d.groupby(["pais", "Sector", "anio"], as_index=False).Mt_CO2eq.sum()
