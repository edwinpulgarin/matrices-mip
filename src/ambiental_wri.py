"""
Emisiones de GEI por país y sector IPCC — WRI, Climate Watch (fuente «Climate Watch»,
id 274; compila inventarios nacionales UNFCCC y datos de la AIE). API pública
https://www.climatewatchdata.org/api/v1/data/historical_emissions. Unidad: Mt CO2eq.

Publica ~14 categorías por país-año-gas (Energía y sus 6 subsectores, Procesos
industriales, Agricultura, Residuos, UTCUTS, bunkers), NO por actividad económica.
El CSV de `data/ambiental/` guarda sólo el gas «All GHG» de los cinco países.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pandas as pd

RUTA = Path(__file__).resolve().parents[1] / "data" / "ambiental" / "wri_climatewatch.csv"
URL = ("https://www.climatewatchdata.org/api/v1/data/historical_emissions"
       "?regions[]={pais}&source_ids[]=274&page=1&per_page=500")
PAISES = ["ARG", "BRA", "COL", "MEX", "URY"]


def descargar() -> None:
    filas = []
    for p in PAISES:
        d = json.load(urllib.request.urlopen(URL.format(pais=p), timeout=120))["data"]
        for r in d:
            if r["gas"] != "All GHG":
                continue
            for e in r["emissions"]:
                filas.append((p, r["sector"], e["year"], e["value"]))
    out = pd.DataFrame(filas, columns=["pais", "sector", "anio", "Mt_CO2eq"])
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(RUTA, index=False)


def leer() -> pd.DataFrame:
    if not RUTA.exists():
        descargar()
    return pd.read_csv(RUTA)
