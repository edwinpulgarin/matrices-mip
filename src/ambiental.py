"""
Extensión ambiental de la MIP: de las emisiones por industria a los
multiplicadores y a la huella de la demanda final.

Marco (SEEA Central Framework 2012 + UN Handbook Cap. 20 / Miller & Blair
cap. 7): una cuenta satélite en unidades físicas, alineada con las industrias
de la MIP, se acopla a la inversa de Leontief.

    e                vector de emisiones por industria (unidad física)
    ε  = e / x       intensidad directa: emisión por peso producido
    m  = ε' L        multiplicador ambiental: emisión directa + indirecta que
                     provoca UN peso de demanda final del sector j
    h  = m · f       huella (territorial) de la demanda final del sector
    Σ h = ε' L f = ε' x = Σ e     identidad de cierre

La identidad de cierre es la verificación del módulo: lo que la demanda final
«explica» tiene que sumar exactamente lo que la cuenta ambiental registra en las
industrias. Los hogares emiten por su cuenta (combustión directa) y se llevan
aparte: no pertenecen a ninguna industria de la MIP.

Alcance que NO hay que sobre-leer: la MIP publicada es DOMÉSTICA (las
importaciones van en fila primaria), así que `L` sólo mueve producción
nacional. La huella resultante es TERRITORIAL —las emisiones que ocurren dentro
del país por atender la demanda final—, no la huella de consumo, que además
necesitaría las emisiones incorporadas en lo importado.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Extension:
    e: pd.Series                # emisiones por industria
    eps: pd.Series              # intensidad directa  e / x
    m: pd.Series                # multiplicador ambiental  ε' L
    directo_pct: pd.Series      # ε / m  (qué parte del multiplicador es propia)
    h: pd.Series                # huella de la demanda final por industria  m · f
    h_comp: pd.DataFrame        # huella por componente de la demanda final  m · Y
    cierre: float               # Σ h − Σ e  (tiene que ser ~0)
    e_hogares: float = 0.0


def extender(x: pd.Series, f: pd.Series, Y: pd.DataFrame, L: pd.DataFrame,
             e: pd.Series, e_hogares: float = 0.0) -> Extension:
    idx = x.index
    e = e.reindex(idx).fillna(0.0)
    eps = (e / x.replace(0, np.nan)).fillna(0.0)
    Lr = L.reindex(index=idx, columns=idx)
    m = pd.Series(eps.to_numpy() @ Lr.to_numpy(), index=idx, name="m")
    directo = (eps / m.replace(0, np.nan)).fillna(0.0)
    h = m * f.reindex(idx)
    Yr = Y.reindex(idx)
    h_comp = Yr.mul(m, axis=0)
    cierre = float(h.sum() - e.sum())
    return Extension(e=e, eps=eps, m=m, directo_pct=directo, h=h, h_comp=h_comp,
                     cierre=cierre, e_hogares=e_hogares)
