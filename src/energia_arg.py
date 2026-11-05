"""
Balance Energético Nacional (Secretaría de Energía) — consumo de combustibles por rubro y CO2 físico, Argentina.

Archivos en `data/ambiental/energia/arg/` (portal datos.energia.gob.ar, dataset «balances-energeticos»):
 · ben_1997.csv, ben_2004.csv — formato «serie» (columnas con nombre, consumos en negativo).
 · ben_2018.xlsx … ben_2023.xlsx — formato «horizontal» (hoja FINAL HOR; transformación en negativo, consumo en positivo).
Unidad: miles de tep (1 tep = 41.868 GJ). CO2 con factores por defecto del IPCC 2006 (t CO2/TJ). La biomasa (leña, bagazo,
carbón de leña, bioetanol, biodiésel) va con factor 0 (CO2 biogénico).

Siderurgia: el carbono del coque se cuenta una sola vez, al entrar al alto horno (columna «altos hornos»); el gas de alto
horno que se quema después (consumo propio, autoproducción) va con factor 0 para no contarlo dos veces. El gas de coquería
sí se cuenta donde se quema (su carbono viene del carbón que entra a las coquerías, que no es combustión).
"""

from __future__ import annotations

import csv
import unicodedata
from pathlib import Path

import openpyxl
import pandas as pd

CARPETA = Path(__file__).resolve().parents[1] / "data" / "ambiental" / "energia" / "arg"
TJ_POR_KTEP = 41.868

# combustible normalizado → (clave de búsqueda en la etiqueta, t CO2 / TJ)
FUENTES = {
    "gas de pozo": ("gas natural de pozo|gas de pozo", 56.1),
    "carbón mineral": ("carbon mineral", 94.6),
    "gas distribuido": ("gas distribuido", 56.1),
    "gas de refinería": ("gas de refineria", 57.6),
    "gas licuado": ("gas licuado", 63.1),
    "gasolina natural": ("gasolina natural|gasolina estabilizada", 64.2),
    "otras naftas": ("otras naftas", 73.3),
    "motonafta": ("motonafta", 69.3),
    "kerosene": ("kerosene", 71.5),
    "gasoil": ("diesel oil|gasoil", 74.1),
    "fueloil": ("fuel oil|fueloil", 77.4),
    "carbón residual": ("carbon residual", 97.5),
    "gas de coquería": ("gas de coqueria|gas coqueria", 44.4),
    "gas de alto horno": ("gas de alto horno|gas alto horno", 0.0),
    "coque": ("coque", 107.0),
}
# rubro → (columna en el xlsx horizontal, columna en el csv de la serie)
RUBROS = {
    "centrales_servicio_publico": (12, "centrales"), "autoproduccion": (13, "autoproduccion"),
    "altos_hornos": (19, "altos_hornos"), "consumo_propio": (20, "cons_prop"),
    "residencial": (23, "residencial"), "comercial_publico": (24, "comercial_y_pub"), "transporte": (25, "transporte"),
    "agropecuario": (26, "agrop"), "industria": (27, "industria"),
}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def _fuente(etiqueta: str) -> str | None:
    e = _norm(etiqueta)
    for k, (pat, _) in FUENTES.items():
        if any(e.startswith(p) for p in pat.split("|")):
            return k
    return None


def balance(anio: int) -> pd.DataFrame:
    """Combustible fósil × rubro, en miles de tep consumidos (positivo = quemado o, en altos hornos, coque cargado)."""
    out = pd.DataFrame(0.0, index=list(FUENTES), columns=list(RUBROS))
    xlsx, csv_ = CARPETA / f"ben_{anio}.xlsx", CARPETA / f"ben_{anio}.csv"
    if xlsx.exists():
        ws = openpyxl.load_workbook(xlsx, read_only=True, data_only=True).worksheets[0]
        filas = [(r[3], r) for r in ws.iter_rows(values_only=True) if len(r) > 27 and r[3] is not None]
        for lab, r in filas:
            f = _fuente(lab)
            if f is None:
                continue
            for rub, (c, _) in RUBROS.items():
                out.loc[f, rub] += float(r[c] or 0)
    elif csv_.exists():
        with open(csv_, encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                f = _fuente(r["formas_de_energia"])
                if f is None:
                    continue
                for rub, (_, c) in RUBROS.items():
                    out.loc[f, rub] += float(r[c] or 0)
    else:
        raise FileNotFoundError(f"no hay balance para {anio} en {CARPETA}")
    # transformación (centrales, altos hornos): los insumos vienen en negativo en ambos formatos; el consumo final y
    # propio viene positivo en el xlsx y negativo en el csv → se toma el valor absoluto
    for rub in ("centrales_servicio_publico", "autoproduccion", "altos_hornos"):
        out[rub] = (-out[rub]).clip(lower=0)
    for rub in ("consumo_propio", "residencial", "comercial_publico", "transporte", "agropecuario", "industria"):
        out[rub] = out[rub].abs()
    # en altos hornos sólo cuenta el coque cargado (el gas de alto horno es producto, no insumo)
    out.loc[[f for f in FUENTES if f != "coque"], "altos_hornos"] = 0.0
    return out


def co2(anio: int) -> pd.DataFrame:
    """Mt CO2 por combustible y rubro."""
    ef = pd.Series({k: v[1] for k, v in FUENTES.items()})
    return balance(anio).mul(ef, axis=0) * TJ_POR_KTEP / 1e6
