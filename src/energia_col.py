"""
Balance Energético Colombiano (UPME, BECO 1975-2024) — consumo de combustibles por sector y CO2 físico.

Lee `data/ambiental/energia/BECO_COL_1975_2024.xlsx` (https://docs.upme.gov.co/DemandayEficiencia/Documents/Beco/BECO_VER_01_1975_2024.xlsx):
 · hoja «BECO_Datos 2006-2024»: filas = rubros del balance, columnas = (año, energético) en la unidad original
   del energético (kTon, MPC, kBL, GWh, Tcal);
 · hoja «Bases de Cálculo»: TJ por unidad original y factor de emisión nacional (kTon CO2 por unidad original),
   con la marca Renovable / No renovable.

El CO2 que se devuelve es sólo el de combustibles NO renovables (el CO2 de biomasa va aparte, como en el IPCC).
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pandas as pd

LIBRO = Path(__file__).resolve().parents[1] / "data" / "ambiental" / "energia" / "BECO_COL_1975_2024.xlsx"

# fila (0-based) del rubro en «BECO_Datos 2006-2024»
RUBROS = {
    "no_aprovechado": 14, "propio_electrico": 20, "propio_hc_extraccion": 21, "propio_hc_transformacion": 22,
    "propio_otros": 23, "ct_termicas": 26, "ct_autocogeneracion": 29, "ct_refinerias": 31,
    "res_urbano": 42, "res_rural": 43, "comercial_publico": 44,
    **{f"ind_{d}": 46 + i for i, d in enumerate(range(10, 33))},
    "tr_carretero_priv_inter": 71, "tr_carretero_priv_urb": 72, "tr_carretero_pub_inter": 73,
    "tr_carretero_pub_urb": 74, "tr_carga_urb": 75, "tr_carga_inter": 76,
    "tr_aereo": 77, "tr_fluvial": 78, "tr_maritimo": 79, "tr_ferroviario": 80,
    "agropecuario": 81, "minero": 82, "construcciones": 83, "no_identificado": 84,
}
TRANSFORMACION = ("ct_termicas", "ct_autocogeneracion")      # los insumos de combustible vienen en negativo


def _factores() -> pd.DataFrame:
    wb = openpyxl.load_workbook(LIBRO, read_only=True, data_only=True)
    r = list(wb["Bases de Cálculo"].iter_rows(values_only=True))
    f = {}
    for row in r[8:38]:
        sig = row[1]
        if sig and row[4] not in (None, "") and row[10] not in (None, ""):
            f[str(sig).strip()] = {"TJ_por_UO": float(row[6]), "kt_CO2_por_UO": float(row[10]),
                                   "renovable": "Renovable" == str(row[13]).strip()}
    return pd.DataFrame(f).T


def _leer(anio: int, con_unidad: bool) -> pd.DataFrame:
    wb = openpyxl.load_workbook(LIBRO, read_only=True, data_only=True)
    r = list(wb["BECO_Datos 2006-2024"].iter_rows(values_only=True))
    yr, fu, un = r[5], r[6], r[7]
    cols = [j for j in range(3, len(yr)) if str(yr[j]).startswith(str(anio)) and (un[j] is not None) == con_unidad]
    sig = [str(fu[j]).strip() for j in cols]
    return pd.DataFrame({k: [float(r[i][j] or 0) for j in cols] for k, i in RUBROS.items()}, index=sig).T


def consumo(anio: int) -> pd.DataFrame:
    """Rubro × energético en unidad original. El consumo de cada rubro sale del bloque «sin unidad»;
    los insumos de combustible de las centrales (térmicas y autoproducción) salen del bloque «con unidad»,
    donde vienen en negativo."""
    c = _leer(anio, False)
    ins = _leer(anio, True)
    for k in TRANSFORMACION:
        c.loc[k] = 0.0
        c.loc[k, ins.columns] = -ins.loc[k]
    return c


def co2(anio: int) -> pd.DataFrame:
    """Gg CO2 (combustibles no renovables) por rubro y energético."""
    c, f = consumo(anio), _factores()
    fos = [s for s in c.columns if s in f.index and not f.loc[s, "renovable"] and f.loc[s, "kt_CO2_por_UO"] > 0]
    return c[fos].mul(f.loc[fos, "kt_CO2_por_UO"].astype(float), axis=1)
