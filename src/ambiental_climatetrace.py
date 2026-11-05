"""
Emisiones de GEI por país y SUBSECTOR — Climate TRACE (coalición con la WRI entre sus socios),
paquetes por país `downloads.climatetrace.org/latest/country_packages/co2e_100yr/<ISO>.zip`
(~70 subsectores, CO2eq a 100 años, 2015-2024, estimadas con satélite y modelos por instalación).
Sólo se leen los `*_country_emissions_*.csv` (agregados por país) y se consolidan en
`data/ambiental/climatetrace_pais_subsector.csv` (Mt CO2eq).
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pandas as pd

DIR = Path(__file__).resolve().parents[1] / "data" / "ambiental"
RUTA = DIR / "climatetrace_pais_subsector.csv"
URL = "https://downloads.climatetrace.org/latest/country_packages/co2e_100yr/{iso}.zip"
PAISES = ["ARG", "BRA", "COL", "MEX", "URY"]


def consolidar() -> pd.DataFrame:
    frames = []
    for iso in PAISES:
        zp = DIR / "ctrace" / f"{iso}.zip"
        if not zp.exists():
            import urllib.request
            zp.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(URL.format(iso=iso), zp)
        z = zipfile.ZipFile(zp)
        for n in z.namelist():
            if "country_emissions" in n and n.endswith(".csv"):
                d = pd.read_csv(io.BytesIO(z.read(n)), usecols=["iso3_country", "sector", "subsector", "start_time", "emissions_quantity"])
                frames.append(d)
    t = pd.concat(frames)
    t["anio"] = pd.to_datetime(t.start_time).dt.year
    t["Mt_CO2eq"] = t.emissions_quantity / 1e6
    out = (t.groupby(["iso3_country", "sector", "subsector", "anio"], as_index=False).Mt_CO2eq.sum()
             .rename(columns={"iso3_country": "pais"}))
    out.to_csv(RUTA, index=False)
    return out


def leer() -> pd.DataFrame:
    return pd.read_csv(RUTA) if RUTA.exists() else consolidar()
