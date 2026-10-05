"""
Emisiones directas de GEI por actividad ISIC Rev.4 — OCDE, «Greenhouse Gas
Footprints» edición 2025 (dataflow DSD_ICIO_GHG_SCOPE_2025@DF_ICIO_GHG_SCOPE_2025,
alcance S1 «emisiones directas»), 2010-2022, 45 actividades.

Es la única fuente que cubre a Argentina, Brasil, Colombia y México con el
mismo criterio y con TODOS los gases (CO2, CH4, N2O, F-gases), agropecuario
incluido. La OCDE la construye desde los inventarios nacionales (UNFCCC) y los
balances energéticos y la reparte por actividad ISIC; no es una cuenta publicada
por cada instituto de estadística, y eso se dice en cada libro. Uruguay no está
en la base.

El CSV de `data/ambiental/` guarda sólo los cuatro países (Mt CO2eq).
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

import pandas as pd

RUTA = Path(__file__).resolve().parents[1] / "data" / "ambiental" / "oecd_ghg_s1.csv"
URL = ("https://sdmx.oecd.org/public/rest/data/OECD.STI.PIE,DSD_ICIO_GHG_SCOPE_2025@DF_ICIO_GHG_SCOPE_2025,"
       "/A..{pais}.{pais_vacio}.S1.?startPeriod=2010")
PAISES = ["ARG", "BRA", "COL", "MEX"]


def descargar() -> None:
    frames = []
    for p in PAISES:
        req = urllib.request.Request(
            URL.format(pais=p, pais_vacio=""),
            headers={"Accept": "application/vnd.sdmx.data+csv;version=1.0.0;labels=id", "User-Agent": "curl/8.0"})
        d = pd.read_csv(urllib.request.urlopen(req, timeout=300))
        d.columns = [c.split(":")[0] for c in d.columns]
        frames.append(d[["EMISSIONS_ORIGIN_AREA", "ACTIVITY", "TIME_PERIOD", "OBS_VALUE"]])
    out = pd.concat(frames)
    out.columns = ["pais", "actividad", "anio", "Mt_CO2eq"]
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(RUTA, index=False)


def emisiones(pais_iso3: str, anio: int) -> pd.Series:
    """Gg CO2eq por actividad ISIC (45 grupos de la OCDE)."""
    if not RUTA.exists():
        descargar()
    d = pd.read_csv(RUTA)
    s = d[(d.pais == pais_iso3) & (d.anio == anio)].set_index("actividad")["Mt_CO2eq"] * 1000.0
    if s.empty:
        raise KeyError(f"la OCDE no publica {pais_iso3} {anio}")
    return s
