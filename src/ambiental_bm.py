"""
Deflactor del PIB, factor de paridad de poder adquisitivo (PPA), población y PIB —
Banco Mundial (API pública, indicadores NY.GDP.DEFL.ZS, PA.NUS.PPP, SP.POP.TOTL,
NY.GDP.MKTP.CN). Sirven para llevar x y f de cada MIP a una unidad común:
millones de dólares internacionales de 2021 (PPA).

    real_2021 = nominal_t × defl_2021 / defl_t      (precios constantes de 2021)
    int$_2021 = real_2021 / PPA_2021                (PPA del PIB, UML por int$)

El deflactor es UNO por país-año (el implícito del PIB): supone que los precios de
todos los sectores se mueven igual. Es la hipótesis que se hace al pasar a precios
constantes sin deflactores sectoriales; está dicha en el informe.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pandas as pd

RUTA = Path(__file__).resolve().parents[1] / "data" / "ambiental" / "banco_mundial.csv"
IND = {"NY.GDP.DEFL.ZS": "deflactor", "PA.NUS.PPP": "ppa", "SP.POP.TOTL": "poblacion", "NY.GDP.MKTP.CN": "pib_nominal",
       "PA.NUS.FCRF": "tc_oficial"}
BASE = 2021


def descargar() -> None:
    frames = []
    for cod, nom in IND.items():
        url = (f"https://api.worldbank.org/v2/country/ARG;BRA;COL;MEX;URY/indicator/{cod}"
               f"?format=json&per_page=500&date=1995:2025")
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
        d = json.load(urllib.request.urlopen(req, timeout=120))[1]
        frames.append(pd.DataFrame([{"iso": r["countryiso3code"], "anio": int(r["date"]), "indicador": nom,
                                     "valor": r["value"]} for r in d if r["value"] is not None]))
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(frames).to_csv(RUTA, index=False)


def tabla() -> pd.DataFrame:
    if not RUTA.exists():
        descargar()
    return pd.read_csv(RUTA).pivot_table(index=["iso", "anio"], columns="indicador", values="valor")


def factor_a_int_millones(iso: str, anio: int, x_en_millones: float) -> float:
    """Multiplicador que lleva una cifra en las unidades de la MIP (x_en_millones millones de UML
    corrientes) a MILLONES de dólares internacionales de 2021."""
    t = tabla()
    d_t, d_b = t.loc[(iso, anio), "deflactor"], t.loc[(iso, BASE), "deflactor"]
    ppa_b = t.loc[(iso, BASE), "ppa"]
    return x_en_millones * (d_b / d_t) / ppa_b
