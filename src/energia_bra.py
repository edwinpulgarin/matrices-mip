"""
Balanço Energético Nacional (EPE) — consumo de combustibles por sector y CO2 físico, Brasil.

Lee `data/ambiental/energia/BEN_BRA_Anexo_IX.xlsx` (Anexo IX, «Balanços Consolidados 1970-2024», una hoja por año,
10³ tep; https://www.epe.gov.br/sites-pt/publicacoes-dados-abertos/publicacoes/). Filas = rubros del balance,
columnas = fuentes de energía. El CO2 se calcula con factores por defecto del IPCC 2006 (t CO2/TJ) sobre el poder
calorífico del BEN (1 tep = 41.868 GJ). Sólo combustibles fósiles: la biomasa (leña, caña, carbón vegetal, etanol,
biodiésel) va con factor 0 (CO2 biogénico).
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pandas as pd

LIBRO = Path(__file__).resolve().parents[1] / "data" / "ambiental" / "energia" / "BEN_BRA_Anexo_IX.xlsx"
TJ_POR_KTEP = 41.868

# columna (0-based) → (nombre, t CO2 / TJ)
FUENTES = {
    2: ("petróleo", 73.3), 3: ("gas natural", 56.1), 4: ("carbón vapor", 94.6), 5: ("carbón metalúrgico", 94.6),
    13: ("diésel", 74.1), 14: ("óleo combustible", 77.4), 15: ("gasolina", 69.3), 16: ("GLP", 63.1), 17: ("nafta", 73.3),
    18: ("querosene", 71.5), 19: ("gas de ciudad y coquería", 44.4), 20: ("coque de carbón", 107.0),
    25: ("otras secundarias de petróleo", 80.0), 27: ("alcatrán", 80.7),
}
# orden fijo de los rubros de consumo final energético a partir de «SETOR ENERGÉTICO»
ORDEN = ["sector_energetico", "residencial", "comercial", "publico", "agropecuario", "transportes_total", "rodoviario",
         "ferroviario", "aereo", "hidroviario", "industrial_total", "cimento", "ferro_gusa", "ferro_ligas", "mineracao",
         "nao_ferrosos", "quimica", "alimentos", "textil", "papel", "ceramica", "outros_industria", "nao_identificado"]


def _filas(rows) -> dict:
    """Rubro → índice de fila (por posición: el orden del BEN es fijo; se verifica la etiqueta inicial y la final)."""
    lab = [str(r[1]).strip().upper() if r[1] is not None else "" for r in rows]
    i0 = next(i for i, l in enumerate(lab) if l.startswith("SETOR ENERG"))
    out = {k: i0 + j for j, k in enumerate(ORDEN)}
    assert lab[out["residencial"]].startswith("RESIDENC") and lab[out["cimento"]].startswith("CIMENTO"), lab[i0:i0 + 24]
    assert "IDENTIFICADO" in lab[out["nao_identificado"]], lab[out["nao_identificado"]]
    cent = [i for i, l in enumerate(lab) if l.startswith("CENTRAIS EL")]
    out["centrales_publicas"], out["centrales_autoprodutoras"] = cent[0], cent[1]
    return out


def balance(anio: int) -> pd.DataFrame:
    """Rubro × fuente fósil, en 10³ tep (los insumos de las centrales vienen en negativo en el BEN)."""
    wb = openpyxl.load_workbook(LIBRO, read_only=True, data_only=True)
    rows = list(wb[str(anio)].iter_rows(values_only=True))
    f = _filas(rows)
    f = {k: v for k, v in f.items() if k not in ("transportes_total", "industrial_total")}
    out = {k: [float(rows[i][c] or 0) for c in FUENTES] for k, i in f.items()}
    return pd.DataFrame(out, index=[v[0] for v in FUENTES.values()]).T


def co2(anio: int) -> pd.DataFrame:
    """Gg CO2 por rubro y fuente (insumos de centrales en positivo)."""
    b = balance(anio).copy()
    for k in ("centrales_publicas", "centrales_autoprodutoras"):
        b.loc[k] = -b.loc[k]
    ef = pd.Series({v[0]: v[1] for v in FUENTES.values()})
    return b.mul(ef, axis=1) * TJ_POR_KTEP / 1000.0


def electricidad_final(anio: int) -> pd.Series:
    """Consumo final de electricidad (10³ tep) por rubro industrial: sirve de clave para repartir autoproducción."""
    wb = openpyxl.load_workbook(LIBRO, read_only=True, data_only=True)
    rows = list(wb[str(anio)].iter_rows(values_only=True))
    f = _filas(rows)
    ramas = ["cimento", "ferro_gusa", "ferro_ligas", "mineracao", "nao_ferrosos", "quimica", "alimentos", "textil", "papel", "ceramica", "outros_industria"]
    return pd.Series({k: float(rows[f[k]][22] or 0) for k in ramas})
