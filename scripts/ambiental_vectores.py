"""
Genera los vectores oficiales de emisiones y sus trazas, con la correspondencia revisada categoría por categoría.

    py -3 scripts/ambiental_vectores.py [pais ...]       (sin argumentos: los cinco países)

Salidas (data/ambiental/): completo_{pais}_{anio}.csv y trazas/{puente,reparto,fuente,fuente_meta,ficha}_{pais}_{anio}.csv.
Las reglas de cada país están en scripts/revision_correspondencia_{arg,bra,col,mex,ury}.py y su justificación en
scripts/revision_fichas.py (México: EVID en scripts/revision_correspondencia_libro.py).

Se detiene si una categoría con emisión no tiene justificación, si algo no cierra con el inventario, si queda una fila en
cero o un peso negativo. La entrega anterior (23 de octubre de 2026) está en data/ambiental/_anteriores/entrega_2026-10-23/.
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import revision_comun as rc
import ambiental_arg as aa
import ambiental_bra_mcti as am
import ambiental_col as ao
import ambiental_mex as ax
import ambiental_ury as au
import revision_correspondencia_arg as ra
import revision_correspondencia_bra as rb
import revision_correspondencia_col as rco
import revision_correspondencia_libro as rl
import revision_correspondencia_mex as rm
import revision_correspondencia_ury as ru
import revision_fichas as rf
from src import ambiental_relevancia as relevancia

PAISES = ("argentina", "brasil", "colombia", "mexico", "uruguay")
TABLA = {"argentina": rf.ARG, "brasil": rf.BRA, "colombia": rf.COL, "mexico": rl.EVID, "uruguay": rf.URY}
REPARTO_META = {
    "argentina": "Balance Energético Nacional (Secretaría de Energía); COU del INDEC; columna «Descripción» del INGEI (ISIC); IPCC 2006, Vol. 5, Cuadro 6.9",
    "brasil": "Balanço Energético Nacional (EPE); TRU del IBGE; Estimativas Anuais 6ª ed., pp. 23, 27, 50, 52, 53 y 68",
    "colombia": "Balance Energético Colombiano (UPME); COU del DANE; IDEAM, Inventario 1990-2021, pp. 49, 54 y 55",
    "mexico": "SENER, Balance Nacional de Energía 2018 (Cuadros 41 y 42) y 2011 (Cuadro 49); INEGI, MIP por clase; IPCC 2006, Vol. 5, Cuadro 6.9",
    "uruguay": "Balance y Encuesta Industrial 2013 del MIEM; COU del BCU; Folleto INGEI 1990-2022, p. 8; PNUD URU/18/G31, Producto 2 (DINACEA 2018)",
}


def ficha(pais: str, code: str, total: float, no_asignada: float) -> tuple[str, str]:
    """(confianza, justificación) de una categoría. Falla con KeyError si una categoría con emisión no tiene ficha."""
    if abs(total) < 1e-12:
        return "0", "Sin emisión este año: no genera ninguna asociación."
    code = str(code).split("·")[0]
    if pais == "colombia" and code.startswith("4"):
        return "E", "Uso de la tierra: fuera del alcance, igual en los cinco países."
    conf, txt = rf.evidencia(TABLA[pais], code)
    if abs(no_asignada - total) < 1e-9 and conf != "N":
        conf = "N"                                                   # p. ej. 2D2 en 1997: ese año la MIP no tiene fila de parafinas
    return conf, txt


def _escribir(pais: str, anio: int, R, fuente: pd.DataFrame, meta: dict) -> dict:
    meta = {**meta, "Reparto dentro de cada categoría": REPARTO_META[pais]}
    fuera = relevancia.depurar(R, pais, anio)                      # lista cerrada de actividades por categoría
    fuera.to_csv(rc.VIGENTE / f"excluidas_{pais}_{anio}.csv", index=False, encoding="utf-8")
    R.guardar(pais, anio, fuente, meta)
    p = R.puente()
    filas = [(c, *ficha(pais, c, t, n)) for c, t, n in zip(p.code, p.total_Mt, p.no_asignada_Mt)]
    pd.DataFrame(filas, columns=["code", "confianza", "justificacion"]).to_csv(
        rc.VIGENTE / f"ficha_{pais}_{anio}.csv", index=False, encoding="utf-8")
    c = rc.controles(pais, anio, R, float(p.total_Mt.sum()))
    assert abs(c["cierre_Mt"]) < 1e-6 and c["filas_cero"] == 0 and c["pesos_negativos"] == 0, c
    print(f"{pais} {anio}: sectores {c['sectores_Mt']:,.2f} · hogares {c['hogares_Mt']:,.2f} · no asignada {c['no_asignada_Mt']:,.2f} Mt · "
          f"{c['filas']} filas", flush=True)
    return c


def _calla(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def generar(paises=PAISES, anios=None) -> pd.DataFrame:
    filas = []
    pide = lambda todos: [y for y in todos if anios is None or y in anios]
    if "colombia" in paises:
        D = ao.ideam_completo()
        for y in pide(rco.ANIOS):
            filas.append(_escribir("colombia", y, _calla(rco.calcular, y, D)["R"], ao.ideam(y, D)[0], ao.META))
    if "brasil" in paises:
        W = am.fuente_ancha()
        for y in pide(rb.ANIOS):
            filas.append(_escribir("brasil", y, _calla(rb.calcular, y, W)["R"], W, am.META))
    if "argentina" in paises:
        F = aa.ingei_filas()
        I = aa.ingei(F)
        for y in pide(ra.ANIOS):
            meta = {**aa.META, "Clasificación de la MIP": "MIP simétrica 1997 del INDEC, 124 ramas"} if y == 1997 else aa.META
            r = _calla(ra.calcular97, I) if y == 1997 else _calla(ra.calcular, y, I)
            filas.append(_escribir("argentina", y, r["R"], F[F["Año"] == y].reset_index(drop=True), meta))
    if "uruguay" in paises:
        for y in pide(ru.ANIOS):
            filas.append(_escribir("uruguay", y, _calla(ru.calcular, y)["R"], au.ingei_filas(y), au.META))
    if "mexico" in paises:
        for y in pide((2008, 2012, 2013, 2018)):
            filas.append(_escribir("mexico", y, _calla(rm.calcular, y)["R"], ax.hoja_fuente(y), ax.META))
    return pd.DataFrame(filas)


if __name__ == "__main__":
    generar([a.lower() for a in sys.argv[1:]] or PAISES)
