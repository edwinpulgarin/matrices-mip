"""
México — consumo de energía por rama industrial y de autotransporte, leído de los Balances Nacionales de Energía de SENER.

 · 2013 y 2018: BNE 2018, Cuadro 41 (p. 89, transporte) y Cuadro 42 (pp. 90-95, industria por rama y combustible), serie 2008-2018.
 · 2008: BNE 2011, Cuadro 49 (pp. 118-124), serie 2001-2011. Las columnas 2008-2009 del Cuadro 42 del BNE 2018 están corridas
   (p. ej. «Gas licuado» de cemento = el coque), por lo que no se usan.
   Autotransporte 2008: Cuadro 41 del BNE 2018 (la fila sí suma).

Valores en PJ. Sólo sirven para ponderar dentro de una categoría del inventario.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[1]
BNE18 = ROOT / "data" / "ambiental" / "energia" / "mex" / "BNE_2018_SENER.pdf"
BNE11 = ROOT / "data" / "ambiental" / "energia" / "mex" / "BNE_2011_SENER.pdf"

# Factores de emisión de CO2 (t/TJ): nacionales del informe del INEGYCEI (Tablas 11 y 13); combustóleo, queroseno y coque de petróleo, IPCC 2006.
FE = {"Gas seco": 57.756, "Diesel": 72.851, "Gas licuado": 65.083, "Gasolinas y naftas": 73.791, "Coque de petróleo": 97.5,
      "Carbón": 90.912, "Coque de carbón": 109.598, "Combustóleo": 77.4, "Querosenos": 71.5}
_NUM = r"\d[\d,]*\.\d{2}"
_FILA = re.compile(r"([A-Za-zÁÉÍÓÚÑáéíóúñü ,.\-()]+?)\s*((?:" + _NUM + r"\s*){11})")


def _tabla(ruta: Path, paginas: range, idx: dict) -> dict:
    """{año: {rama: {combustible: PJ}}}. `idx`: año → posición de la columna."""
    d = fitz.open(ruta)
    out = {y: {} for y in idx}
    rama = None
    for pg in paginas:
        t = re.sub(r"\s+", " ", d[pg - 1].get_text())
        t = re.sub(r"(?<=[\d,.]) (?=[\d,.])", "", t).replace("pétróleo", "petróleo")
        i = t.find("(Petajoules)")
        for m in _FILA.finditer(t[i:]):
            et = m.group(1).strip()
            nums = [float(v.replace(",", "")) for v in re.findall(_NUM, m.group(2))]
            et = re.sub(r"^.*?\b20\d\d\b", "", et).strip().replace("pétróleo", "petróleo")
            if et.startswith("Pemex Petroqu") and not et.endswith("Total"):
                et = "Pemex Petroquímica Total"
            if et.endswith("Total"):
                rama = et[:-5].strip()
                et = "Total"
            if rama is None and not et:
                continue
            for y, j in idx.items():
                out[y].setdefault(rama or et, {})[et] = nums[j]
    return out


@lru_cache(maxsize=None)
def industria(anio: int) -> dict:
    if anio == 2008:
        return _tabla(BNE11, range(118, 125), {2008: 7})[2008]
    return _tabla(BNE18, range(90, 96), {anio: anio - 2008})[anio]


@lru_cache(maxsize=None)
def autotransporte(anio: int) -> dict:
    d = fitz.open(BNE18)
    t = re.sub(r"\s+", " ", d[88].get_text())
    t = re.sub(r"(?<=[\d,.]) (?=[\d,.])", "", t)
    i = t.find("Autotransporte")
    res = {}
    for m in _FILA.finditer(t[i:]):
        et = m.group(1).strip()
        nums = [float(v.replace(",", "")) for v in re.findall(_NUM, m.group(2))]
        if et in res:
            break                                         # siguiente subsector
        if et in ("Autotransporte", "Total de petrolíferos", "Gas licuado", "Gasolinas y naftas", "Diesel", "Gas seco", "Querosenos", "Combustóleo"):
            res[et] = nums[anio - 2008]
        elif res:
            break
    return res


def co2_rama(comb: dict, sin_gas: bool = False) -> float:
    """Mt de CO2 de una rama con los factores de FE. Bagazo, solar y electricidad no cuentan."""
    tot = 0.0
    for f, ef in FE.items():
        if f == "Gas seco" and sin_gas:
            continue
        tot += comb.get(f, 0.0) * ef / 1e3
    return tot
