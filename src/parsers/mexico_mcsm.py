"""
MIP ESTIMADA por el INEGI (México, 2003–2018) — industria × industria, precios básicos.

Fuente: INEGI, Dirección General Adjunta de Investigación, «Matrices de
Contabilidad Social de México» (inegi.org.mx/investigacion/mcsm), tabulados
«Matriz Insumo-Producto Estimada · Millones de pesos a precios corrientes ·
Industria por industria» (archivos `mip_pcr_ixi_{d,m}_{anio}.xlsx`). El propio
INEGI los rotula «Estadística experimental. Año Base 2013» y «Matrices
Insumo-Producto proyectadas».

Cómo se hicieron (documento «Fuente y metodología», cap. 3.7): el INEGI parte
del COU 2013 del año base y lo lleva a los totales anuales de sus cuentas
nacionales con el método SUT-RAS; de esos COU deriva la matriz simétrica. O sea
que, a diferencia de las MIP de 2008, 2012, 2013 y 2018, la estructura de los
años que no son de referencia es una PROYECCIÓN del INEGI, no una medición.
Por eso esta serie va aparte, rotulada «estimación del INEGI», y nunca se mezcla
con las MIP oficiales.

Formato (una hoja por archivo):
    fila 5        encabezado «código - nombre» de las 258 industrias (col B…)
    filas 6–263   industrias (Z doméstica e importada)
    cols 260–265  demanda final: consumo privado, de gobierno, FBKF, variación
                  de existencias, exportaciones y discrepancia estadística
    filas 264–268 (sólo doméstica) P.7 importaciones (= consumo intermedio
                  importado), D.21-D.31 impuestos netos sobre los productos,
                  D.1 remuneraciones, D.29-D.39 otros impuestos sobre la
                  producción y B.2b excedente bruto
    «Valor Bruto de la Producción» viene como fórmula sin valor guardado: se
    recalcula y se verifica que la fila y la columna den lo mismo.

Puestos de trabajo: las MIP estimadas no los traen. Se toman de la Cuenta de
Bienes y Servicios, año base 2013 (tabulados CBS_243 «Puestos de trabajo
ocupados remunerados, dependientes de la razón social» y CBS_249 «Puestos de
trabajo no dependientes de la razón social», por rama, 2003–2020). Es el mismo
concepto que la actualización de la MIP 2012 (remunerados + no dependientes, sin
propietarios ni familiares no remunerados), NO el de las MIP 2013 y 2018, que
suman además el trabajo no remunerado.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from .. import crudo as _crudo

RAW = Path(r"c:/Users/edwin/Documents/MIP V2/data/raw/mexico")
CARPETA = RAW / "inegi_mcsm"
CBS = RAW / "inegi_cbs" / "base2013"
ANIOS = list(range(2003, 2019))

N_IND = 258
FILA_HDR = 5            # 1-based
FILA0 = 6
COL0 = 2                # primera industria (1-based)
N_DF = 6
PRIMARIAS = {
    "zm": "P.7",
    "imptax": "D.21-D.31",
    "remuneraciones": "D.1",
    "otros_imp_prod": "D.29 - D.39",
    "excedente": "B.2b",
}

FUENTE = ("INEGI — Matrices de Contabilidad Social de México (Dirección General Adjunta de "
          "Investigación), Matriz Insumo-Producto Estimada {anio}, industria × industria, "
          "precios básicos, millones de pesos corrientes. Estadística experimental, año "
          "base 2013: proyectada por el INEGI con SUT-RAS desde el COU 2013")


def _codigo(etiqueta) -> str:
    return str(etiqueta).split(" - ")[0].strip()


def _num(v) -> float:
    if v is None or (isinstance(v, str) and (not v.strip() or v.strip().startswith("="))):
        return 0.0
    return float(v)


def _leer(ruta: Path, domestica: bool):
    import openpyxl
    wb = openpyxl.load_workbook(ruta, read_only=True)
    filas = list(wb.active.iter_rows(values_only=True))
    wb.close()

    hdr = filas[FILA_HDR - 1]
    cols_ind = list(range(COL0 - 1, COL0 - 1 + N_IND))
    codes = [_codigo(hdr[c]) for c in cols_ind]
    nombres = {_codigo(hdr[c]): str(hdr[c]).split(" - ", 1)[1].strip() for c in cols_ind}
    cols_df = list(range(COL0 - 1 + N_IND, COL0 - 1 + N_IND + N_DF))
    df_nombres = [str(hdr[c]).split(" - ", 1)[1].strip() for c in cols_df]

    filas_ind = filas[FILA0 - 1:FILA0 - 1 + N_IND]
    cod_filas = [_codigo(r[0]) for r in filas_ind]
    if cod_filas != codes:
        raise ValueError(f"{ruta.name}: las filas no siguen el orden de las columnas")

    Z = pd.DataFrame([[_num(r[c]) for c in cols_ind] for r in filas_ind], index=codes, columns=codes)
    Y = pd.DataFrame([[_num(r[c]) for c in cols_df] for r in filas_ind], index=codes, columns=df_nombres)

    prim = {}
    if domestica:
        resto = [r for r in filas[FILA0 - 1 + N_IND:] if r[0] is not None]
        for k, cod in PRIMARIAS.items():
            # por prefijo: «D.29 - D.39 - Otros…» lleva el separador dentro del código
            hall = [r for r in resto if str(r[0]).startswith(cod + " - ")]
            if len(hall) != 1:
                raise ValueError(f"{ruta.name}: fila primaria {cod} hallada {len(hall)} veces")
            prim[k] = pd.Series([_num(hall[0][c]) for c in cols_ind], index=codes)
    return Z, Y, prim, nombres


def _tal_cual(ruta: Path) -> pd.DataFrame:
    import openpyxl
    wb = openpyxl.load_workbook(ruta, read_only=True)
    filas = list(wb.active.iter_rows(values_only=True))
    wb.close()
    return pd.DataFrame(filas)


def parse(anio: int, tol_rel: float = 1e-9) -> dict:
    """Misma estructura que `mexico_mip.parse`, para reusar `desde_mip_oficial`."""
    if anio not in ANIOS:
        raise ValueError(f"El INEGI estima la MIP para {ANIOS[0]}–{ANIOS[-1]}, no para {anio}")
    f_dom = CARPETA / f"mip_pcr_ixi_d_{anio}.xlsx"
    f_imp = CARPETA / f"mip_pcr_ixi_m_{anio}.xlsx"
    Z, Y, p, nombres = _leer(f_dom, True)
    Zm, Ym, _, _ = _leer(f_imp, False)
    if list(Zm.columns) != list(Z.columns) or list(Ym.columns) != list(Y.columns):
        raise ValueError(f"MIP estimada {anio}: la importada no tiene las mismas industrias")

    vab = p["remuneraciones"] + p["otros_imp_prod"] + p["excedente"]
    x_col = Z.sum(axis=0) + p["zm"] + p["imptax"] + vab
    x_fila = Z.sum(axis=1) + Y.sum(axis=1)
    escala = max(float(x_fila.sum()), 1.0)
    res_x = float((x_col - x_fila).abs().max()) / escala
    res_zm = float((Zm.sum(axis=0) - p["zm"]).abs().max()) / escala
    if res_x > tol_rel:
        raise ValueError(f"MIP estimada {anio}: fila ≠ columna (residuo relativo {res_x:.1e})")
    if res_zm > tol_rel:
        raise ValueError(f"MIP estimada {anio}: Σcol de la importada ≠ fila P.7 ({res_zm:.1e})")

    crudo = [_crudo.hoja("MIP doméstica", _tal_cual(f_dom), f_dom, ""),
             _crudo.hoja("MIP importada", _tal_cual(f_imp), f_imp, "")]
    codes = list(Z.columns)
    pt = puestos(anio, codes)
    return {
        "Z": Z, "Y": Y, "M": Zm, "Y_imp": Ym,
        "x": x_fila.rename("produccion"), "zm": p["zm"],
        "imptax": p["imptax"], "vab": vab,
        "ind_code": codes, "ind_name": nombres,
        "extra": {"remuneraciones": p["remuneraciones"], "excedente": p["excedente"],
                  "puestos_trabajo": pt["total"],
                  "puestos_remunerados": pt["remunerados"],
                  "puestos_no_dependientes": pt["no_dependientes"]},
        "crudo": crudo,
        "residuo": res_x, "residuo_en": "Σfila Z + Y = Σcol Z + primarias",
        "residuo_zm": res_zm, "nivel": "RAMA", "anio": anio,
    }


# ── puestos de trabajo (Cuenta de Bienes y Servicios, base 2013) ───────────
def _cbs(archivo: str, anio: int) -> tuple[dict, float]:
    """{código SCIAN: puestos} de un tabulado CBS; 'ND' cuenta como 0.

    Se verificó (2013) que en cada grupo las ramas con dato suman el valor del
    grupo: los 'ND' no esconden puestos (sector público y ramas sin personal no
    dependiente).
    """
    import openpyxl
    wb = openpyxl.load_workbook(CBS / archivo, read_only=True)
    filas = list(wb.active.iter_rows(values_only=True))
    wb.close()
    hdr = [str(v).strip() if v is not None else "" for v in filas[4]]
    j = hdr.index(str(anio))
    out, total, primero = {}, None, None
    for r in filas[6:]:
        if r[0] is None:
            continue
        m = re.match(r"^[_\s]*[a-z]?([0-9][0-9,\-]*|[A-Z]+)\s*-", str(r[0]))
        if not m:
            continue
        cod = m.group(1)
        if primero is None:
            primero, total = cod, float(r[j])
        elif cod == primero:
            break                       # empieza el bloque de variaciones
        v = r[j]
        out.setdefault(cod, float(v) if isinstance(v, (int, float)) else 0.0)
    return out, total


def puestos(anio: int, codes: list[str]) -> pd.DataFrame:
    """Puestos remunerados + no dependientes por industria de la MIP estimada."""
    res = {}
    for clave, archivo in (("remunerados", "CBS_243.xlsx"), ("no_dependientes", "CBS_249.xlsx")):
        d, total = _cbs(archivo, anio)
        s = pd.Series({c: sum(d[p] for p in c.split(",")) for c in codes})
        if abs(s.sum() - total) > 0.5:
            raise ValueError(f"CBS {archivo} {anio}: las ramas suman {s.sum():,.0f} y el "
                             f"total publicado es {total:,.0f}")
        res[clave] = s
    df = pd.DataFrame(res)
    df["total"] = df["remunerados"] + df["no_dependientes"]
    return df
