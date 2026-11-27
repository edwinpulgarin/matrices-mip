"""
Cierre de la correspondencia: las categorías que antes quedaban «no asignada» se asignan con la regla que da la
literatura (IPCC 2006 y el manual de cuentas de emisiones de Eurostat). Ninguna emisión del inventario queda sin dueño
en la matriz ambiental; sólo el uso de la tierra queda fuera, porque también está fuera del alcance de las cuentas
(SEEA-CF; Eurostat 2015, §269).

    2D2  Cera de parafina        → hogares. IPCC 2006, Vol. 3, §5.3.2.2: el Tier 1 supone que el 20 % de la cera se emite,
                                    «mainly through the burning of candles»; los otros usos (cartón, recubrimientos) no emiten.
    2A4b Otros usos de la sosa    → compradores de productos químicos en papel, química, minerales no metálicos y
                                    electricidad (IPCC 2006, Vol. 3, §2.5.1: jabones y detergentes, química, pulpa y papel,
                                    desulfuración de gases). Clave: compras a la química (Eurostat 2015, §294).
    2A4d Otros usos de carbonatos → compradores de caliza y dolomita (fila de canteras) en metalurgia, electricidad, química y
         (y 2A4 sin desagregar)     minerales no metálicos sin cemento, cal, vidrio ni cerámica, que ya están en 2A1-2A4a (IPCC 2006, Vol. 3,
                                    §2.5.1 y Cuadro 2.7: fundentes, desulfuración, dolomita calcinada fuera de la industria de la cal).
    1A5  No especificado          → administración pública y defensa (Eurostat 2015, §262: «mainly … the military»).
    2G3  N2O de usos de productos → salud (IPCC 2006, Vol. 3, §8.4.1: anestesia y analgesia).
    1B2b Fugas de gas tras el     → usuarios no residenciales por sus compras de gas por red (IPCC 2006, Vol. 2, Cuadro 4.2.4:
         medidor (no residencial)   «leaks at industrial plants and power stations … commercial sectors»).
"""

from __future__ import annotations

import re

import pandas as pd

from src import ambiental_relevancia as rel
from src.ambiental_hfc import _libro, _poda

IPCC = "IPCC 2006, Vol. 3"


def _ctx(R, pais: str, anio: int):
    m = _libro(pais, anio)
    keys = list(R.keys)
    sec = {k: rel.sector(pais, anio, k, R.nombres.get(k, m["names"].get(k, ""))) for k in keys}
    secm = {k: rel.sector(pais, anio, k, m["names"][k]) for k in m["codes"]}
    return m, keys, sec, secm


def _compras(m, keys, filas) -> pd.Series:
    return m["Z"].loc[filas].sum(axis=0).reindex(keys).fillna(0.0)


def _asignar(R, code, acts, w, frac, regla, x):
    if not acts:
        raise ValueError(f"{code}: lista vacía para «{regla}»")
    w = w[acts]
    if w.sum() <= 0:
        w, regla = x[acts], regla + " (sin compras: producción)"
    w = _poda(w)
    R.asignar(code, list(w.index), w, frac=frac, regla=regla)


def parafina(R, code: str, frac: float = 1.0) -> None:
    R.hogares(code, frac, f"velas: {IPCC}, §5.3.2.2 (el 20 % que se emite es «mainly through the burning of candles»)")


def no_especificado(R, pais: str, anio: int, code: str) -> None:
    m, keys, sec, _ = _ctx(R, pais, anio)
    o = [k for k in keys if "O" in sec[k]]
    _asignar(R, code, o, m["x"].reindex(keys).fillna(0.0), 1.0,
             "administración pública y defensa (Eurostat 2015, §262: «mainly … the military»); producción", m["x"].reindex(keys).fillna(0.0))


def n2o_productos(R, pais: str, anio: int, code: str) -> None:
    m, keys, sec, _ = _ctx(R, pais, anio)
    x = m["x"].reindex(keys).fillna(0.0)
    q = [k for k in keys if "Q" in sec[k]]
    _asignar(R, code, q, x, 1.0, f"salud: anestesia y analgesia ({IPCC}, §8.4.1); producción", x)


def sosa(R, pais: str, anio: int, code: str, frac: float = 1.0) -> None:
    m, keys, sec, secm = _ctx(R, pais, anio)
    quim = [k for k in m["codes"] if "C20" in secm[k]]
    w = _compras(m, keys, quim)
    acts = [k for k in keys if sec[k] & {"C17_18", "C20", "C23", "D"}]
    _asignar(R, code, acts, w, frac, f"otros usos de la sosa (detergentes, química, papel, desulfuración: {IPCC}, §2.5.1); "
             "compras a la química (Eurostat 2015, §294)", m["x"].reindex(keys).fillna(0.0))


_YA_CONTADO = re.compile(r"cemento|\bcal\b|cal,|vidrio|cristal|arcilla|cer[aá]mic|ladrill")


def carbonatos(R, pais: str, anio: int, code: str, frac: float = 1.0) -> None:
    m, keys, sec, secm = _ctx(R, pais, anio)
    cant = [k for k in m["codes"] if secm[k] & {"B08"} or (pais == "uruguay" and secm[k] & {"B07", "B08"})]
    if not cant:
        raise KeyError(f"{pais} {anio}: sin fila de canteras")
    w = _compras(m, keys, cant)
    c23 = [k for k in keys if "C23" in sec[k]]
    fuera = [k for k in c23 if _YA_CONTADO.search(str(R.nombres.get(k, "")).lower().split(";")[0])]
    acts = [k for k in keys if sec[k] & {"C241_2431", "C242_2432", "D", "C20", "C23"} and k not in fuera]
    _asignar(R, code, acts, w, frac, f"otros usos de caliza y dolomita (fundentes, desulfuración, química: {IPCC}, §2.5.1, Cuadro 2.7); "
             "compras a canteras, sin cemento, cal, vidrio ni cerámica", m["x"].reindex(keys).fillna(0.0))


def fugas_usuarios(R, pais: str, anio: int, code: str, frac: float) -> None:
    m, keys, sec, secm = _ctx(R, pais, anio)
    gas = [k for k in m["codes"] if "D" in secm[k] and re.search(r"(?i)\bgas", m["names"][k]) and not re.search(r"(?i)el[eé]c?tric", m["names"][k])]
    if not gas:
        raise KeyError(f"{pais} {anio}: sin rama de distribución de gas")
    w = _compras(m, keys, gas)
    acts = [k for k in keys if k not in gas and w[k] > 0]
    _asignar(R, code, acts, w, frac, "fugas en instalaciones de industria, comercio y centrales (IPCC 2006, Vol. 2, Cuadro 4.2.4); "
             "compras de gas por red", m["x"].reindex(keys).fillna(0.0))


def otras_hfc(R, pais: str, anio: int, code: str, frac: float, pre: str = "") -> None:
    """2F6: pruebas electrónicas, fluidos de transferencia de calor y dieléctricos, usos médicos (IPCC 2006, Vol. 3, §7.7)."""
    m, keys, sec, _ = _ctx(R, pais, anio)
    x = m["x"].reindex(keys).fillna(0.0)
    acts = [k for k in keys if sec[k] & {"C26", "C27", "Q"}]
    _asignar(R, code, acts, x, frac, pre + f"electrónica, equipo eléctrico y salud ({IPCC}, §7.7; Eurostat EEEA/2017/01, p. 25); producción", x)
