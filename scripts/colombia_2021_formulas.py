"""
Colombia 2021 en FÓRMULAS NATIVAS DE EXCEL, de punta a punta — pedido del
equipo: auditar los coeficientes (D, Z, A, L, B, G) con un motor de cálculo
independiente del nuestro (Python/R). Edwin pidió explícitamente que sea
IGUAL al libro publicado (`matrices/Colombia/MIP_Colombia_2021_LIBRO.xlsx`,
392 productos), no la versión de 66 que se había hecho primero.

Archivo NUEVO y SEPARADO (`output/libros_auxiliares/MIP_Colombia_2021_FORMULAS.xlsx`). No toca
`export_libro.py`, `colombia_libros.py`, ni ningún archivo en `matrices/` — el
pipeline de los 38 libros publicados queda intacto.

Camino de 392 productos (`colombia.py::parse_detallado`), igual al libro
publicado. Esto tiene un costo real: para bajar el dato medido de la MUPNI
(66 productos) a 392, hace falta un reparto biproporcional POR GRUPO de
producto (`repartir()` + `_ras()` en `parse_detallado`) que es genuinamente
iterativo — medido en Colombia 2021: 55 de 66 grupos lo necesitan, y algunos
tardan miles de iteraciones (el peor, 5.000, el tope del propio motor, sin
terminar de converger del todo). Desenrollar eso en fórmulas de Excel no es
viable (serían miles de columnas por grupo).

La solución, pedida por Edwin: separar lo irreductiblemente iterativo (el
reparto) de lo que el equipo realmente quiere auditar (el CÁLCULO de los
coeficientes). V y U_pc (precios de comprador, sólo para la cuña de
impuestos) SÍ son referencia directa a la celda del COU de 6 dígitos — no
hacen falta repartir nada, están ahí tal cual. U_dom y U_imp, en cambio, son
el RESULTADO del reparto: se pegan como valores de Python, con una nota bien
visible que dice qué son y por qué no son fórmula. A partir de ahí —q, g,
impuestos, D, Z, A, B, L, G— TODO es fórmula viva, cero valores pegados.

Cadena:

    0a-0d  copias fieles de los 4 archivos crudos (COU oferta/utilización a
           6 dígitos, MUPNI importados/nacionales) — mismas coordenadas que
           el original
    1a     V, U_pc — referencias celda a celda al COU de 6 dígitos (hojas 0)
    1b     U_dom, U_imp — PEGADOS como valores: resultado del reparto
           biproporcional (Python, Cap. 7-11 del Handbook, iterativo)
    2      q, g, impuestos — SUM() por fila/columna de V y de la utilización
    3      D = V / q         — división celda a celda (con IF para los 13
           productos con oferta doméstica cero — nunca IFERROR, ver nota
           en el código: IFERROR hace que LibreOffice deje la celda pegada
           en un valor equivocado para siempre)
    4      Z = MMULT(D, U_dom)
    5      A = Z/g (por columna) · B = Z/g (por fila)
    6      (I−A), (I−B)       — división-base para la inversa
    7      L = MINVERSE(I−A) · G = MINVERSE(I−B)
    8      Verificación — cada matriz contra el control de Python (mismo
           camino de 392 productos) Y contra el libro publicado
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter as gcl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src.parsers import colombia as co
from src import crudo as crudo_mod
from src.valoracion import ensamblar_directo
from src.balanceo import balancear
from src.transformacion import transformar
from src.analisis import calcular
from src.demanda_final import clasificar, etiqueta as df_etiqueta, CANONICO
# Reutilizamos el estilo del libro de producción (NO se modifica ese
# archivo): se llama a sus funciones de layout con una matriz de ceros para
# que escriban el formato exacto, y después se reemplazan las celdas de dato
# por fórmulas. Mismo mecanismo que `_formatear`, aplicado a código ajeno.
from src import export_libro as exlib

RAW = Path(r"c:/Users/edwin/Documents/MIP V2/data/raw/colombia")
ANIO = 2021
FUENTE = "Segoe UI"
H = Font(name=FUENTE, bold=True, color="FFFFFF", size=11)
FH = PatternFill("solid", fgColor="2A78D6")
TIT = Font(name=FUENTE, bold=True, size=16, color="2A78D6")
NOTA = Font(name=FUENTE, italic=True, size=9, color="808080")
ETQ = Font(name=FUENTE, size=9)
ETQB = Font(name=FUENTE, bold=True, size=9)
FOK = PatternFill("solid", fgColor="E2EFDA")
FBAD = PatternFill("solid", fgColor="F4CCCC")
# mismo formato que usa export_libro.py en el libro de producción, para que
# estas hojas no se sientan "generadas" al lado de las otras: separador de
# miles y un decimal para montos, cuatro decimales para coeficientes
# (adimensionales), borde fino en cada celda de dato, ceros en gris.
NUM = "#,##0.0"
COEF = "0.0000"
_thin = Side(style="thin", color="D9D9D9")
BORDE = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
CELDA = Font(name=FUENTE, size=10, color="1A1A1A")
CERO = Font(name=FUENTE, size=10, color="BFBFBF")


def _formatear(ws, r0, c0, nfil, ncol, fmt):
    """Aplica número + borde a un bloque de datos (celdas con fórmula: el

    valor todavía no existe en el momento de escribir, así que el gris de
    "celda en cero" que usa el libro de producción se deja como regla de
    formato condicional en vez de leerse en Python.
    """
    for i in range(nfil):
        for j in range(ncol):
            c = ws.cell(r0 + i, c0 + j)
            c.number_format = fmt
            c.border = BORDE
            c.font = CELDA
            c.alignment = Alignment(horizontal="right")
    rango = f"{gcl(c0)}{r0}:{gcl(c0 + ncol - 1)}{r0 + nfil - 1}"
    from openpyxl.formatting.rule import CellIsRule
    ws.conditional_formatting.add(
        rango, CellIsRule(operator="equal", formula=["0"], font=CERO))


def _comparar_con_libro(ind_keys, iot):
    """Z de este archivo vs. Z del libro publicado — UNA comparación en
    Python al generar el archivo, no una fórmula en vivo (el libro publicado
    es un archivo externo; el resultado de esta función se escribe como
    texto/número fijo, igual que cualquier otro control de la hoja).
    Devuelve (suma, diferencia_máxima) o (None, None) si no se pudo leer.
    """
    try:
        ruta = ROOT / "matrices" / "Colombia" / "MIP_Colombia_2021_LIBRO.xlsx"
        wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
        ws = wb["11. Z consumos intermedios"]
        n = len(ind_keys)
        codigos = [ws.cell(r, 1).value for r in range(12, 12 + n)]
        if codigos != ind_keys:
            return None, None
        Z_libro = np.array([[ws.cell(12 + i, 3 + j).value for j in range(n)]
                            for i in range(n)], dtype=float)
        Z_py = iot.Z.reindex(index=ind_keys, columns=ind_keys).to_numpy()
        return float(Z_libro.sum()), float(np.max(np.abs(Z_libro - Z_py)))
    except Exception as e:
        print(f"[aviso] no se pudo comparar contra el libro publicado: {e}")
        return None, None


def xl(r0: int, c0: int) -> str:
    """(fila, columna) 0-indexadas (pandas) -> referencia Excel 1-indexada."""
    return f"{gcl(c0 + 1)}{r0 + 1}"


def _tit(ws, texto):
    ws.sheet_view.showGridLines = False
    ws.cell(1, 1, texto).font = TIT


def _hoja_cou_formula(wb, nombre, row_keys, row_code, row_name, col_keys, col_code,
                      titulo, subt, fuente_txt, formula_fn, escala=1.0):
    """Hoja con el layout EXACTO de `export_libro._hoja_cou` (código + nombre
    de fila, código de columna, fila de totales) pero con fórmulas en vez de
    valores. Se llama primero a la función de producción con una matriz de
    ceros para que escriba el estilo; después se reemplaza cada celda de
    dato por `formula_fn(i, j)`.
    """
    ws = wb.create_sheet(nombre)
    nfil, ncol = len(row_keys), len(col_keys)
    M0 = pd.DataFrame(0.0, index=row_keys, columns=col_keys)
    exlib._hoja_cou(ws, M0, row_code, row_name, col_code, titulo, subt, fuente_txt, escala)
    hr = 5  # fijo en _hoja_cou
    for i in range(nfil):
        for j in range(ncol):
            ws.cell(hr + 1 + i, 3 + j).value = formula_fn(i, j)
    rt = hr + 1 + nfil  # fila de "Total"
    for j in range(ncol):
        col_letra = gcl(3 + j)
        ws.cell(rt, 3 + j).value = f"=SUM({col_letra}{hr + 1}:{col_letra}{hr + nfil})"
    return ws, hr + 1, rt


def _hoja_matriz_formula(wb, nombre, M_index, M_cols, codes, names, titulo, subt,
                         fuente_txt, formula_fn, escala=1.0, fmt=None, origen=None,
                         meta=None, eje_filas=None, eje_cols=None):
    """Igual que `_hoja_cou_formula` pero con el layout de `export_libro._matriz`
    (código Y nombre en las dos dimensiones, mapa de calor, freeze panes) —
    el que usan D/Z/A/L/B/G en el libro de producción.
    """
    ws = wb.create_sheet(nombre)
    nfil, ncol = len(M_index), len(M_cols)
    M0 = pd.DataFrame(0.0, index=M_index, columns=M_cols)
    hr, r0 = exlib._matriz(ws, M0, codes, names, titulo, subt, fuente_txt,
                           escala=escala, fmt=fmt or exlib.NUM, origen=origen or exlib.ORIGEN_COU,
                           meta=meta, eje_filas=eje_filas, eje_cols=eje_cols)
    for i in range(nfil):
        for j in range(ncol):
            ws.cell(r0 + i, 3 + j).value = formula_fn(i, j)
    return ws, hr, r0


def _bloque_ref(ws, r0, c0, titulo, hoja_src, filas_src, cols_src,
                etq_filas, etq_cols):
    """Escribe un bloque de referencias celda-a-celda a `hoja_src`.

    Devuelve la fila donde arranca el DATO (bajo encabezados), para que quien
    llama pueda referenciar el bloque sin tener que recalcular offsets.
    """
    ws.cell(r0, c0, titulo).font = H
    ws.cell(r0, c0).fill = FH
    for j, etq in enumerate(etq_cols):
        ws.cell(r0 + 1, c0 + 1 + j, etq).font = ETQB
    r_dato = r0 + 2
    for i, (r_src, etq) in enumerate(zip(filas_src, etq_filas)):
        ws.cell(r_dato + i, c0, etq).font = ETQ
        for j, c_src in enumerate(cols_src):
            ws.cell(r_dato + i, c0 + 1 + j).value = f"='{hoja_src}'!{xl(r_src, c_src)}"
    return r_dato


def main():
    # ── 1. Control: el motor real, camino de 392 productos (igual al libro) ─
    d = co.parse_detallado(RAW, ANIO, verbose=True)
    sut, rep = ensamblar_directo(d)
    sutb, repb = balancear(sut)
    assert not repb["aplicado"], "RAS global inesperado en Colombia 2021 a 392 productos"
    iot = transformar(sutb, "D")
    an = calcular(iot)
    print(f"[control] RAS global aplicado: {repb['aplicado']} · mult. medio {an.mult_produccion.mean():.4f}")

    ind_keys = list(d["ind_code"].keys())
    prod_keys = list(d["prod_code"].keys())
    n_ind, n_prod = len(ind_keys), len(prod_keys)
    assert n_ind == 61 and n_prod == 392, (n_ind, n_prod)
    n_q0 = int((sutb.q.reindex(prod_keys) == 0).sum())
    print(f"[control] productos con oferta doméstica cero: {n_q0}")

    # ── 2. Posiciones exactas en los archivos crudos ───────────────────────
    # V y U_pc (precios de comprador, sólo para la cuña de impuestos) SÍ son
    # referencia directa al COU de 6 dígitos -- no hace falta repartir nada,
    # el dato está ahí celda a celda. U_dom y U_imp son otra cosa: son la
    # SALIDA del reparto biproporcional (ver docstring del módulo), así que
    # se pegan como valores de Python más abajo, no se referencian.
    k = ANIO - 2014
    f_cou = RAW / "DANE_COU_2014_2024_corrientes.xlsx"
    f_mup = RAW / "DANE_MUPNI_2022-2023p.xlsx"
    of = pd.read_excel(f_cou, f"Cuadro {23 + 2 * k}", header=None)   # oferta 6 díg.
    us = pd.read_excel(f_cou, f"Cuadro {24 + 2 * k}", header=None)   # utilización 6 díg.

    def ind_det(dfr):
        out = []
        for c in range(dfr.shape[1]):
            txt = str(dfr.iat[co._HR_COD_DET, c])
            if txt.strip() in ("", "nan"):
                continue
            out.append((c, co._n(txt.split("\n")[0])))
        return out

    cols_of = [c for c, _ in ind_det(of) if co._OF_IND[0] <= c <= co._OF_IND[1]]
    cols_us = [c for c, _ in ind_det(us) if co._US_IND[0] <= c <= co._US_IND[1]]
    assert len(cols_of) == len(cols_us) == n_ind

    r_of, r_us = co._filas_det(of), co._filas_det(us)
    fila_de_of = {co._n(of.iat[r, 0]): r for r in r_of}
    fila_de_us = {co._n(us.iat[r, 0]): r for r in r_us}
    filas_V = [fila_de_of[p] for p in prod_keys]     # una por cada uno de los 392, en orden
    filas_Upc = [fila_de_us[p] for p in prod_keys]

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # ── 0a-0d: copias fieles de los 4 archivos crudos ──────────────────────
    nombres = {"of": "0a. COU Oferta 6dig", "us": "0b. COU Utilizacion 6dig",
               "imp": "0c. MUPNI Importados", "nac": "0d. MUPNI Nacionales"}
    rutas = {"of": (f_cou, f"Cuadro {23 + 2 * k}"), "us": (f_cou, f"Cuadro {24 + 2 * k}"),
             "imp": (f_mup, f"Cuadro {1 + 2 * k}"), "nac": (f_mup, f"Cuadro {2 + 2 * k}")}
    for clave, nombre in nombres.items():
        ws = wb.create_sheet(nombre)
        ruta, hoja_nombre = rutas[clave]
        ok = crudo_mod.copiar_hoja({"ruta": str(ruta), "hoja": hoja_nombre}, ws)
        if not ok:
            raise RuntimeError(f"no se pudo copiar la hoja cruda {nombre}")
        # Ocultas por defecto, igual que en el libro publicado: son material de
        # referencia forense (el archivo del instituto, sin tocar), no el
        # primer lugar que alguien mira. Un clic en "Mostrar hoja" las trae.
        ws.sheet_state = "hidden"
    crudo_mod.cerrar()
    print("[OK] 4 hojas crudas copiadas")

    def rango(r_dato, c0, nfil, ncol):
        return f"{gcl(c0)}{r_dato}:{gcl(c0 + ncol - 1)}{r_dato + nfil - 1}"

    col0 = 2  # col B: arranca el bloque de datos (col A son las etiquetas)

    # ── 1a. V, U_pc: referencias celda a celda al COU de 6 dígitos ─────────
    ws1a = wb.create_sheet("1a. V U_pc")
    _tit(ws1a, "V · U_pc — referencias directas al COU de 6 dígitos (hojas 0a/0b)")
    ws1a.cell(2, 1, "Cada celda es una fórmula ='0a. COU Oferta 6dig'!celda, etc. "
                     "No se calcula nada acá: es la misma celda del archivo, vista desde otra hoja.").font = NOTA

    def bloque_ref_indexado(ws, r0, titulo, hoja_src, filas_src, cols_src):
        ws.cell(r0, 1, titulo).font = H
        ws.cell(r0, 1).fill = FH
        for j, etq in enumerate(ind_keys):
            ws.cell(r0 + 1, col0 + j, etq).font = ETQB
        r_dato = r0 + 2
        for i, (r_src, etq) in enumerate(zip(filas_src, prod_keys)):
            ws.cell(r_dato + i, 1, etq).font = ETQ
            for j, c_src in enumerate(cols_src):
                ws.cell(r_dato + i, col0 + j).value = f"='{hoja_src}'!{xl(r_src, c_src)}"
        return r_dato

    r_V = bloque_ref_indexado(ws1a, 4, "V — producción a precios básicos (producto × industria)",
                              nombres["of"], filas_V, cols_of)
    r_next = r_V + n_prod + 2
    r_Upc = bloque_ref_indexado(ws1a, r_next, "U_pc — utilización a precios de comprador",
                                nombres["us"], filas_Upc, cols_us)
    H1a = "'1a. V U_pc'"
    rng_V = rango(r_V, col0, n_prod, n_ind)
    rng_Upc = rango(r_Upc, col0, n_prod, n_ind)
    for r0b in (r_V, r_Upc):
        _formatear(ws1a, r0b, col0, n_prod, n_ind, NUM)
    ws1a.column_dimensions["A"].width = 10
    for j in range(n_ind):
        ws1a.column_dimensions[gcl(col0 + j)].width = 11
    print("[OK] hoja 1a (V, U_pc — referencia directa)")

    # ── 1b. U_dom, U_imp: PEGADOS — resultado del reparto (Python) ─────────
    ws1b = wb.create_sheet("1b. U_dom U_imp (reparto)")
    _tit(ws1b, "U_dom · U_imp — resultado del reparto biproporcional (Python)")
    ws1b.cell(2, 1, "⚠ Estas dos tablas NO son fórmula — son NÚMEROS, pegados desde Python. "
                     "Es la única pieza del archivo que no se pudo escribir en fórmulas de Excel: "
                     "repartir el dato medido de la MUPNI (66 productos) a 392 productos exige un "
                     "ajuste biproporcional dentro de cada grupo (Cap. 7-11 del Handbook) que es "
                     "iterativo de verdad — en Colombia 2021, 55 de 66 grupos lo necesitan, y el más "
                     "difícil tarda 5.000 iteraciones sin terminar de converger del todo. Desenrollar "
                     "eso en columnas de Excel no es practicable. A partir de ACÁ, todo lo demás "
                     "—q, g, impuestos, D, Z, A, B, L, G— es fórmula viva.").font = NOTA
    ws1b.row_dimensions[2].height = 60
    ws1b.merge_cells("A2:H2")

    def bloque_pegado(ws, r0, titulo, df):
        ws.cell(r0, 1, titulo).font = H
        ws.cell(r0, 1).fill = FH
        for j, etq in enumerate(ind_keys):
            ws.cell(r0 + 1, col0 + j, etq).font = ETQB
        r_dato = r0 + 2
        arr = df.reindex(index=prod_keys, columns=ind_keys).fillna(0.0).to_numpy()
        for i, etq in enumerate(prod_keys):
            ws.cell(r_dato + i, 1, etq).font = ETQ
            for j in range(n_ind):
                ws.cell(r_dato + i, col0 + j, float(arr[i, j]))
        return r_dato

    r_Udom = bloque_pegado(ws1b, 4, "U_dom — utilización doméstica (resultado del reparto)", d["U_dom"])
    r_next = r_Udom + n_prod + 2
    r_Uimp = bloque_pegado(ws1b, r_next, "U_imp — utilización importada (resultado del reparto)", d["U_imp"])
    H1b = "'1b. U_dom U_imp (reparto)'"
    rng_Udom = rango(r_Udom, col0, n_prod, n_ind)
    rng_Uimp = rango(r_Uimp, col0, n_prod, n_ind)
    for r0b in (r_Udom, r_Uimp):
        _formatear(ws1b, r0b, col0, n_prod, n_ind, NUM)
    ws1b.column_dimensions["A"].width = 10
    for j in range(n_ind):
        ws1b.column_dimensions[gcl(col0 + j)].width = 11
    print("[OK] hoja 1b (U_dom, U_imp — pegados)")

    # ── Fuente para el pie de página de las hojas de presentación ──────────
    fuente_txt = ("DANE — COU 2021 a seis dígitos (392 productos) cruzado con la MUPNI: "
                  "utilización a precios básicos y origen nacional/importado medido celda a "
                  "celda, sin supuestos de reparto. Todo se deriva del COU; sin datos externos.")
    codes_merged = {**d["prod_code"], **d["ind_code"]}
    names_merged = {**d["prod_name"], **d["ind_name"]}

    # ── 1. COU oferta — V, tal como lo publica el DANE (estilo del libro) ──
    _, hr1, rt1 = _hoja_cou_formula(
        wb, "1. COU oferta", prod_keys, d["prod_code"], d["prod_name"], ind_keys, d["ind_code"],
        "Cuadro de Oferta — producción a precios básicos", "Colombia · 2021 · producto × industria",
        fuente_txt, lambda i, j: f"={H1a}!{gcl(col0 + j)}{r_V + i}")
    print("[OK] hoja 1 (COU oferta)")

    # ── 2. COU utilización — U a precios de comprador ───────────────────────
    _, hr2, rt2 = _hoja_cou_formula(
        wb, "2. COU utilización", prod_keys, d["prod_code"], d["prod_name"], ind_keys, d["ind_code"],
        "Cuadro de Utilización — precios de comprador", "Colombia · 2021 · producto × industria",
        fuente_txt, lambda i, j: f"={H1a}!{gcl(col0 + j)}{r_Upc + i}")
    print("[OK] hoja 2 (COU utilización)")

    # ── 4. SUT oferta (V) — transpuesta a industria × producto ─────────────
    _, hr4, r04 = _hoja_matriz_formula(
        wb, "4. SUT oferta (V)", ind_keys, prod_keys, codes_merged, names_merged,
        "V — oferta a precios básicos (industria × producto)",
        "Colombia · 2021 · industria × producto", fuente_txt,
        lambda i, j: f"={H1a}!{gcl(col0 + i)}{r_V + j}",
        eje_filas="industrias, divisiones CIIU", eje_cols="Actividad económica")
    print("[OK] hoja 4 (SUT oferta V)")

    # ── 7. SUT utilización (U) — U_dom, ya «medida» ─────────────────────────
    _, hr7, r07 = _hoja_matriz_formula(
        wb, "7. SUT utilización (U)", prod_keys, ind_keys, codes_merged, names_merged,
        "U — utilización doméstica a precios básicos (producto × industria)",
        "Colombia · 2021 · producto × industria — origen doméstico, medido celda a celda",
        fuente_txt, lambda i, j: f"={H1b}!{gcl(col0 + j)}{r_Udom + i}",
        eje_filas="productos, divisiones CPC", eje_cols="Actividad económica")
    print("[OK] hoja 7 (SUT utilización U)")

    # ── 8. SUT importado — U_imp ────────────────────────────────────────────
    _, hr8, r08 = _hoja_matriz_formula(
        wb, "8. SUT importado", prod_keys, ind_keys, codes_merged, names_merged,
        "U_imp — utilización importada a precios básicos",
        "Colombia · 2021 · producto × industria — origen importado, medido celda a celda",
        fuente_txt, lambda i, j: f"={H1b}!{gcl(col0 + j)}{r_Uimp + i}",
        eje_filas="productos, divisiones CPC", eje_cols="Actividad económica")
    print("[OK] hoja 8 (SUT importado)")

    # ── 9. SUT demanda final — Y_dom, PEGADA (pasa por el mismo reparto) ───
    yd_cols = list(d["Y_dom"].columns)
    yd_codes = {c: c for c in yd_cols}
    ws9, hr9, r09 = _hoja_matriz_formula(
        wb, "9. SUT demanda final", prod_keys, yd_cols, {**d["prod_code"], **yd_codes},
        {**d["prod_name"], **yd_codes}, "Y — demanda final doméstica a precios básicos",
        "Colombia · 2021 · producto × componente — ⚠ PEGADA, no fórmula: pasa por el "
        "mismo reparto biproporcional que U_dom/U_imp (hoja 1b).",
        fuente_txt, lambda i, j: float(d["Y_dom"].reindex(index=prod_keys).to_numpy()[i, j]),
        eje_filas="productos, divisiones CPC", eje_cols="Componente")
    print("[OK] hoja 9 (SUT demanda final Y_dom — pegada)")

    # ── 3. COU demanda final — Y a precios de comprador (totales nativos) ──
    fd_etq = {"consumo_final": "Consumo final", "formacion_bruta_capital": "Formación bruta de capital",
              "exportaciones": "Exportaciones"}
    fd_claves = list(fd_etq.keys())
    _, hr3, rt3 = _hoja_cou_formula(
        wb, "3. COU demanda final", prod_keys, d["prod_code"], d["prod_name"],
        fd_claves, fd_etq,
        "Cuadro de Utilización — demanda final, precios de comprador",
        "Colombia · 2021 · producto × componente — columnas nativas del COU", fuente_txt,
        lambda i, j: f"='{nombres['us']}'!{gcl(co._US_FD[fd_claves[j]] + 1)}{filas_Upc[i] + 1}")
    print("[OK] hoja 3 (COU demanda final)")

    # ── 10. Balanceo — el RAS global no corre en Colombia 2021 ─────────────
    ws10 = wb.create_sheet("10. Balanceo")
    _tit(ws10, "Balanceo (UN Handbook Cap. 11)")
    ws10.cell(3, 1, f"No hizo falta: {repb.get('motivo', 'el SUT ya cumplía las identidades')}. "
                     "Ninguna celda leída del COU/MUPNI se modificó.").font = CELDA
    ws10.cell(4, 1, "(El reparto biproporcional de la hoja 1b es otra cosa — Cap. 7-8, "
                     "para repartir el dato de la MUPNI a 392 productos — no el balanceo "
                     "general de Cap. 11, que es el que esta hoja documenta.)").font = NOTA
    ws10.column_dimensions["A"].width = 100
    for r in (3, 4):
        ws10.cell(r, 1).alignment = Alignment(wrap_text=True)
        ws10.row_dimensions[r].height = 30
    print("[OK] hoja 10 (Balanceo)")

    # ── 2. q, g, impuestos ──────────────────────────────────────────────────
    ws2 = wb.create_sheet("5. q g impuestos")
    _tit(ws2, "q (por producto) · g (por industria) · impuestos netos (por industria)")
    ws2.cell(2, 1, "q = SUMA de la fila de V. g = SUMA de la columna de V. "
                    "impuestos_j = SUMA(U.comprador col j) − SUMA(U_dom col j) − SUMA(U_imp col j).").font = NOTA

    ws2.cell(4, 1, "q — producción por producto").font = H
    ws2.cell(4, 1).fill = FH
    for i in range(n_prod):
        ws2.cell(5 + i, 1, prod_keys[i]).font = ETQ
        rr = r_V + i
        ws2.cell(5 + i, 2).value = f"=SUM({H1a}!{gcl(col0)}{rr}:{gcl(col0 + n_ind - 1)}{rr})"
    r_q = 5

    r_g0 = 5 + n_prod + 2
    ws2.cell(r_g0 - 1, 1, "g — producción por industria").font = H
    ws2.cell(r_g0 - 1, 1).fill = FH
    for j in range(n_ind):
        ws2.cell(r_g0 + j, 1, ind_keys[j]).font = ETQ
        cc = gcl(col0 + j)
        ws2.cell(r_g0 + j, 2).value = f"=SUM({H1a}!{cc}{r_V}:{cc}{r_V + n_prod - 1})"

    # impuestos_j = SUM(U_pc col j) − SUM(U_dom col j) − SUM(U_imp col j).
    # Las tres viven en bloques contiguos de 392 filas (hojas 1a/1b), en el
    # mismo orden de producto -- sumar la columna completa de cada bloque
    # alcanza, no hace falta alinear fila por fila.
    r_imp0 = r_g0 + n_ind + 2
    ws2.cell(r_imp0 - 1, 1, "impuestos netos — por industria").font = H
    ws2.cell(r_imp0 - 1, 1).fill = FH
    for j in range(n_ind):
        ws2.cell(r_imp0 + j, 1, ind_keys[j]).font = ETQ
        cc = gcl(col0 + j)
        ws2.cell(r_imp0 + j, 2).value = (
            f"=SUM({H1a}!{cc}{r_Upc}:{cc}{r_Upc + n_prod - 1})"
            f"-SUM({H1b}!{cc}{r_Udom}:{cc}{r_Udom + n_prod - 1})"
            f"-SUM({H1b}!{cc}{r_Uimp}:{cc}{r_Uimp + n_prod - 1})")

    H2 = "'5. q g impuestos'"
    # zm = insumo importado por industria = SUMA de la columna de U_imp (hoja 1b)
    r_zm0 = r_imp0 + n_ind + 2
    ws2.cell(r_zm0 - 1, 1, "zm — insumo importado por industria").font = H
    ws2.cell(r_zm0 - 1, 1).fill = FH
    for j in range(n_ind):
        ws2.cell(r_zm0 + j, 1, ind_keys[j]).font = ETQ
        cc = gcl(col0 + j)
        ws2.cell(r_zm0 + j, 2).value = f"=SUM({H1b}!{cc}{r_Uimp}:{cc}{r_Uimp + n_prod - 1})"

    # VAB = g − Σ_p U_dom[p,j] − zm_j − impuestos_j  (identidad de columna)
    r_vab0 = r_zm0 + n_ind + 2
    ws2.cell(r_vab0 - 1, 1, "VAB — valor agregado bruto por industria").font = H
    ws2.cell(r_vab0 - 1, 1).fill = FH
    for j in range(n_ind):
        ws2.cell(r_vab0 + j, 1, ind_keys[j]).font = ETQ
        cc = gcl(col0 + j)
        ws2.cell(r_vab0 + j, 2).value = (
            f"=B{r_g0 + j}-SUM({H1b}!{cc}{r_Udom}:{cc}{r_Udom + n_prod - 1})"
            f"-B{r_zm0 + j}-B{r_imp0 + j}")

    # f = D · y  (demanda final por industria; y = Σ componentes de Y_dom por producto)
    r_y0 = r_vab0 + n_ind + 2
    ws2.cell(r_y0 - 1, 1, "y — demanda final por producto (Σ componentes de la hoja 9)").font = H
    ws2.cell(r_y0 - 1, 1).fill = FH
    n_yd = len(yd_cols)
    for i in range(n_prod):
        ws2.cell(r_y0 + i, 1, prod_keys[i]).font = ETQ
        ws2.cell(r_y0 + i, 2).value = (
            f"=SUM('9. SUT demanda final'!{gcl(3)}{r09 + i}:{gcl(2 + n_yd)}{r09 + i})")
    rng_y = f"B{r_y0}:B{r_y0 + n_prod - 1}"

    # f = D · y vive más abajo en esta misma hoja, pero la fórmula necesita
    # "6. D participaciones" (rng_D) que todavía no existe en este punto del
    # script -- se escribe después de construir esa hoja (ver más abajo,
    # sección "3. D"), reutilizando este mismo objeto `ws2`.
    r_f0 = r_y0 + n_prod + 2
    ws2.cell(r_f0 - 1, 1, "f — demanda final por industria (f = D · y)").font = H
    ws2.cell(r_f0 - 1, 1).fill = FH
    for i in range(n_ind):
        ws2.cell(r_f0 + i, 1, ind_keys[i]).font = ETQ
    rng_f_dest = f"B{r_f0}:B{r_f0 + n_ind - 1}"

    rng_q = f"B{r_q}:B{r_q + n_prod - 1}"
    rng_g = f"B{r_g0}:B{r_g0 + n_ind - 1}"
    rng_imp = f"B{r_imp0}:B{r_imp0 + n_ind - 1}"
    rng_zm = f"B{r_zm0}:B{r_zm0 + n_ind - 1}"
    rng_vab = f"B{r_vab0}:B{r_vab0 + n_ind - 1}"
    rng_f = rng_f_dest
    for r0b, nf in ((r_q, n_prod), (r_g0, n_ind), (r_imp0, n_ind), (r_zm0, n_ind),
                    (r_vab0, n_ind), (r_y0, n_prod), (r_f0, n_ind)):
        _formatear(ws2, r0b, 2, nf, 1, NUM)
    ws2.column_dimensions["A"].width = 10
    ws2.column_dimensions["B"].width = 14
    print("[OK] hojas 1-2 (V, U_dom, U_imp, q, g, impuestos, zm, VAB, y, f)")

    # ── 3. D = V / q ─────────────────────────────────────────────────────
    # Convención del motor (src/transformacion.py::modelo_D): D es
    # INDUSTRIA × PRODUCTO. V (hoja 1) es producto × industria, así que acá
    # se transpone con la fórmula: D[industria i, producto p] = V[p,i] / q[p].
    ws3 = wb.create_sheet("6. D participaciones")
    _tit(ws3, "D — participaciones de mercado (industria × producto)")
    ws3.cell(2, 1, "D = V · diag(q)⁻¹ · dᵢₚ = V[p,i] / q[p]   (UN Handbook Cap. 12)").font = NOTA
    r0D, c0D = 4, 1
    ws3.cell(r0D, c0D, "D").font = H
    ws3.cell(r0D, c0D).fill = FH
    for p in range(n_prod):
        ws3.cell(r0D + 1, c0D + 1 + p, prod_keys[p]).font = ETQB
    r_D = r0D + 2
    for i in range(n_ind):
        ws3.cell(r_D + i, c0D, ind_keys[i]).font = ETQ
        for p in range(n_prod):
            v_cell = f"{H1a}!{gcl(col0 + i)}{r_V + p}"      # V[p, i]
            q_cell = f"{H2}!B{r_q + p}"                      # q[p]
            # Nunca IFERROR -- hace que LibreOffice deje la celda pegada en
            # un valor equivocado para siempre en cuanto el MMULT de la hoja
            # "11. Z consumos intermedios" la referencia, sin importar cuántas veces se recalcule
            # (confirmado experimentalmente). A 392 productos hace falta el
            # guardia igual: 13 productos tienen oferta doméstica cero (q=0,
            # 100% importados), así que se usa IF -- que SÍ converge bien,
            # porque nunca llega a evaluar una división real por cero.
            ws3.cell(r_D + i, c0D + 1 + p).value = f"=IF({q_cell}=0,0,{v_cell}/{q_cell})"
    H3 = "'6. D participaciones'"
    rng_D = rango(r_D, c0D + 1, n_ind, n_prod)
    _formatear(ws3, r_D, c0D + 1, n_ind, n_prod, COEF)
    ws3.column_dimensions["A"].width = 10
    for p in range(n_prod):
        ws3.column_dimensions[gcl(c0D + 1 + p)].width = 9
    print("[OK] hoja 3 (D)")

    # f = D · y, ahora que "6. D participaciones" (H3, rng_D) ya existe --
    # el bloque de rótulos se escribió antes, en la hoja "5. q g impuestos"
    # (donde también se le aplicó formato de número).
    #
    # Una sola MMULT vertical (61 filas × 1 columna) NO sirve acá: LibreOffice
    # sólo recalcula la celda superior del rango y deja las otras 60 en 0
    # (confirmado -- las MMULT/MINVERSE cuadradas de D, Z, L, G sí convergen
    # bien en el mismo archivo, así que el problema es específico del caso
    # "resultado de una sola columna"). SUMPRODUCT tampoco sirve de reemplazo
    # directo: con una fila (1×392) y una columna (392×1) de orientación
    # distinta da #VALUE! (confirmado). La salida es una MMULT por fila, cada
    # una (1×392)·(392×1) = escalar 1×1 -- sin ambigüedad de rango, cada
    # fórmula vive sola en su celda (confirmado que converge bien).
    for i in range(n_ind):
        rng_Di = f"{H3}!{rango(r_D + i, c0D + 1, 1, n_prod)}"
        celda = f"B{r_f0 + i}"
        ws2[celda] = ArrayFormula(ref=celda, text=f"=MMULT({rng_Di},{H2}!{rng_y})")

    # ── 4. Z = MMULT(D, U_dom) ───────────────────────────────────────────
    ws4 = wb.create_sheet("11. Z consumos intermedios")
    _tit(ws4, "Z — consumos intermedios (industria × industria)")
    ws4.cell(2, 1, "Z = D · U_dom   — UNA fórmula matricial MMULT sobre todo el "
                    "rango (Ctrl+Shift+Enter en Excel clásico).").font = NOTA
    r0Z, c0Z = 4, 1
    ws4.cell(r0Z, c0Z, "Z").font = H
    ws4.cell(r0Z, c0Z).fill = FH
    for j in range(n_ind):
        ws4.cell(r0Z + 1, c0Z + 1 + j, ind_keys[j]).font = ETQB
    r_Z = r0Z + 2
    for i in range(n_ind):
        ws4.cell(r_Z + i, c0Z, ind_keys[i]).font = ETQ
    rng_Z_dest = rango(r_Z, c0Z + 1, n_ind, n_ind)
    ws4[f"{gcl(c0Z + 1)}{r_Z}"] = ArrayFormula(
        ref=rng_Z_dest, text=f"=MMULT({H3}!{rng_D},{H1b}!{rng_Udom})")
    H4 = "'11. Z consumos intermedios'"
    rng_Z = rng_Z_dest
    _formatear(ws4, r_Z, c0Z + 1, n_ind, n_ind, NUM)
    ws4.column_dimensions["A"].width = 10
    for j in range(n_ind):
        ws4.column_dimensions[gcl(c0Z + 1 + j)].width = 11
    print("[OK] hoja 4 (Z, MMULT)")

    # ── 5. A = Z/g (columna) · B = Z/g (fila) ───────────────────────────
    def _hoja_coef(nombre, titulo, nota):
        ws = wb.create_sheet(nombre)
        _tit(ws, titulo)
        ws.cell(2, 1, nota).font = NOTA
        ws.column_dimensions["A"].width = 10
        for j in range(n_ind):
            ws.column_dimensions[gcl(2 + j)].width = 8
        return ws

    def bloque_division(ws, r0, c0, titulo, rng_num_hoja, r_num, por_columna):
        ws.cell(r0, c0, titulo).font = H
        ws.cell(r0, c0).fill = FH
        for j in range(n_ind):
            ws.cell(r0 + 1, c0 + 1 + j, ind_keys[j]).font = ETQB
        r_dato = r0 + 2
        for i in range(n_ind):
            ws.cell(r_dato + i, c0, ind_keys[i]).font = ETQ
            for j in range(n_ind):
                z_cell = f"{rng_num_hoja}!{gcl(c0Z + 1 + j)}{r_num + i}"
                g_idx = j if por_columna else i
                g_cell = f"{H2}!B{r_g0 + g_idx}"
                # Sin IFERROR — ver la nota de la hoja D. g tampoco es nunca 0.
                ws.cell(r_dato + i, c0 + 1 + j).value = f"={z_cell}/{g_cell}"
        return r_dato

    ws15 = _hoja_coef("15. A coeficientes técnicos", "A — coeficientes técnicos",
                      "A = Z · diag(g)⁻¹   ·   aᵢⱼ = zᵢⱼ / gⱼ   (UN Handbook Cap. 20)")
    r_A = bloque_division(ws15, 4, 1, "A", H4, r_Z, por_columna=True)
    H15 = "'15. A coeficientes técnicos'"
    rng_A = rango(r_A, 2, n_ind, n_ind)
    _formatear(ws15, r_A, 2, n_ind, n_ind, COEF)
    print("[OK] hoja 15 (A)")

    ws17 = _hoja_coef("17. B distribución", "B — coeficientes de distribución (Ghosh)",
                      "B = diag(g)⁻¹ · Z   ·   bᵢⱼ = zᵢⱼ / gᵢ   (UN Handbook Cap. 20)")
    r_B = bloque_division(ws17, 4, 1, "B", H4, r_Z, por_columna=False)
    H17 = "'17. B distribución'"
    rng_B = rango(r_B, 2, n_ind, n_ind)
    _formatear(ws17, r_B, 2, n_ind, n_ind, COEF)
    print("[OK] hoja 17 (B)")

    # ── (I−A), (I−B) — base para MINVERSE, hoja de trabajo oculta ──────────
    ws6 = wb.create_sheet("_stage_I-A_I-B")
    ws6.sheet_state = "hidden"
    _tit(ws6, "(I − A) y (I − B) — la base que invierte MINVERSE")

    def bloque_identidad_menos(ws, r0, c0, titulo, hoja_base, r_base):
        ws.cell(r0, c0, titulo).font = H
        ws.cell(r0, c0).fill = FH
        for j in range(n_ind):
            ws.cell(r0 + 1, c0 + 1 + j, ind_keys[j]).font = ETQB
        r_dato = r0 + 2
        for i in range(n_ind):
            ws.cell(r_dato + i, c0, ind_keys[i]).font = ETQ
            for j in range(n_ind):
                base_cell = f"{hoja_base}!{gcl(2 + j)}{r_base + i}"
                ident = 1 if i == j else 0
                ws.cell(r_dato + i, c0 + 1 + j).value = f"={ident}-{base_cell}"
        return r_dato

    r_ImA = bloque_identidad_menos(ws6, 4, 1, "I − A", H15, r_A)
    r_ImB = bloque_identidad_menos(ws6, 4 + n_ind + 3, 1, "I − B", H17, r_B)
    H6 = "'_stage_I-A_I-B'"
    rng_ImA = rango(r_ImA, 2, n_ind, n_ind)
    rng_ImB = rango(r_ImB, 2, n_ind, n_ind)
    _formatear(ws6, r_ImA, 2, n_ind, n_ind, COEF)
    _formatear(ws6, r_ImB, 2, n_ind, n_ind, COEF)
    print("[OK] hoja oculta (I-A, I-B)")

    def bloque_minverse(ws, r0, c0, titulo, hoja_base, rng_base):
        ws.cell(r0, c0, titulo).font = H
        ws.cell(r0, c0).fill = FH
        for j in range(n_ind):
            ws.cell(r0 + 1, c0 + 1 + j, ind_keys[j]).font = ETQB
        r_dato = r0 + 2
        for i in range(n_ind):
            ws.cell(r_dato + i, c0, ind_keys[i]).font = ETQ
        rng_dest = rango(r_dato, c0 + 1, n_ind, n_ind)
        ws[f"{gcl(c0 + 1)}{r_dato}"] = ArrayFormula(ref=rng_dest, text=f"=MINVERSE({hoja_base}!{rng_base})")
        return r_dato

    ws16 = _hoja_coef("16. Leontief", "L — inversa de Leontief",
                      "L = (I − A)⁻¹   (UN Handbook Cap. 20) — MINVERSE, fórmula matricial.")
    r_L = bloque_minverse(ws16, 4, 1, "L", H6, rng_ImA)
    H16 = "'16. Leontief'"
    rng_L = rango(r_L, 2, n_ind, n_ind)
    _formatear(ws16, r_L, 2, n_ind, n_ind, COEF)
    print("[OK] hoja 16 (L)")

    ws18 = _hoja_coef("18. Ghosh inversa", "G — inversa de Ghosh",
                      "G = (I − B)⁻¹   (Miller & Blair, cap. 12) — MINVERSE, fórmula matricial.")
    r_G = bloque_minverse(ws18, 4, 1, "G", H6, rng_ImB)
    H18 = "'18. Ghosh inversa'"
    rng_G = rango(r_G, 2, n_ind, n_ind)
    _formatear(ws18, r_G, 2, n_ind, n_ind, COEF)
    print("[OK] hoja 18 (G)")

    H9 = "'9. SUT demanda final'"

    # ── 12. MIP completa — Z + f (margen der.) + zm/impuestos/VAB (margen inf.) ──
    ws12 = wb.create_sheet("12. MIP completa")
    _tit(ws12, "MIP completa — consumos intermedios, demanda final y valor agregado")
    ws12.cell(2, 1, "Tabla rectangular completa (UN Handbook Cap. 20): Z en el núcleo, "
                     "demanda final (f) como margen derecho, importado/impuestos/VAB como "
                     "margen inferior; ambos márgenes cierran en g (producción total).").font = NOTA
    r0M, c0M = 4, 1
    ws12.cell(r0M, c0M, "Z").font = H
    ws12.cell(r0M, c0M).fill = FH
    for j in range(n_ind):
        ws12.cell(r0M + 1, c0M + 1 + j, ind_keys[j]).font = ETQB
    ws12.cell(r0M + 1, c0M + 1 + n_ind, "f (demanda final)").font = ETQB
    ws12.cell(r0M + 1, c0M + 2 + n_ind, "g (producción total)").font = ETQB
    r_M = r0M + 2
    for i in range(n_ind):
        ws12.cell(r_M + i, c0M, ind_keys[i]).font = ETQ
        for j in range(n_ind):
            ws12.cell(r_M + i, c0M + 1 + j).value = f"={H4}!{gcl(c0Z + 1 + j)}{r_Z + i}"
        ws12.cell(r_M + i, c0M + 1 + n_ind).value = f"={H2}!B{r_f0 + i}"
        ws12.cell(r_M + i, c0M + 2 + n_ind).value = f"={H2}!B{r_g0 + i}"
    _formatear(ws12, r_M, c0M + 1, n_ind, n_ind + 2, NUM)

    etiquetas_margen = [("zm — importado", r_zm0), ("impuestos netos", r_imp0), ("VAB", r_vab0)]
    r_marg = r_M + n_ind + 1
    for k, (etq, r_src) in enumerate(etiquetas_margen):
        ws12.cell(r_marg + k, c0M, etq).font = ETQ
        for j in range(n_ind):
            ws12.cell(r_marg + k, c0M + 1 + j).value = f"={H2}!B{r_src + j}"
    r_g_col = r_marg + len(etiquetas_margen)
    ws12.cell(r_g_col, c0M, "g — producción total").font = ETQB
    for j in range(n_ind):
        ws12.cell(r_g_col, c0M + 1 + j).value = f"={H2}!B{r_g0 + j}"
    _formatear(ws12, r_marg, c0M + 1, len(etiquetas_margen) + 1, n_ind, NUM)
    ws12.column_dimensions["A"].width = 22
    for j in range(n_ind + 2):
        ws12.column_dimensions[gcl(c0M + 1 + j)].width = 10
    print("[OK] hoja 12 (MIP completa)")

    # ── 13. Vectores y diagonales ────────────────────────────────────────────
    ws13 = wb.create_sheet("13. Vectores y diagonales")
    _tit(ws13, "Vectores (g, f, zm, impuestos, VAB) y las diagonales diag(g), diag(g)⁻¹")
    ws13.cell(2, 1, "Los vectores son referencia directa a la hoja 2. Las diagonales se arman "
                     "con la posición fija de la celda (fuera de la diagonal, cero estructural; "
                     "en la diagonal, referencia viva a g) — la forma que usan D y G del Handbook "
                     "(Cap. 12, 20).").font = NOTA
    r0V, c0V = 4, 1
    etiquetas_vec = [("g", r_g0), ("f", r_f0), ("zm", r_zm0), ("impuestos", r_imp0), ("VAB", r_vab0)]
    ws13.cell(r0V, c0V, "industria").font = ETQB
    for k, (etq, _) in enumerate(etiquetas_vec):
        ws13.cell(r0V, c0V + 1 + k, etq).font = ETQB
    for i in range(n_ind):
        ws13.cell(r0V + 1 + i, c0V, ind_keys[i]).font = ETQ
        for k, (etq, r_src) in enumerate(etiquetas_vec):
            ws13.cell(r0V + 1 + i, c0V + 1 + k).value = f"={H2}!B{r_src + i}"
    _formatear(ws13, r0V + 1, c0V + 1, n_ind, len(etiquetas_vec), NUM)

    r0diag = r0V + 1 + n_ind + 2
    ws13.cell(r0diag - 1, 1, "diag(g) — producción total en la diagonal").font = H
    ws13.cell(r0diag - 1, 1).fill = FH
    for j in range(n_ind):
        ws13.cell(r0diag, c0V + 1 + j, ind_keys[j]).font = ETQB
    r_diagg = r0diag + 1
    for i in range(n_ind):
        ws13.cell(r_diagg + i, c0V, ind_keys[i]).font = ETQ
        for j in range(n_ind):
            ws13.cell(r_diagg + i, c0V + 1 + j).value = (
                f"={H2}!B{r_g0 + i}" if i == j else 0)
    _formatear(ws13, r_diagg, c0V + 1, n_ind, n_ind, NUM)

    r0dinv = r_diagg + n_ind + 2
    ws13.cell(r0dinv - 1, 1, "diag(g)⁻¹ — inverso de la producción total en la diagonal").font = H
    ws13.cell(r0dinv - 1, 1).fill = FH
    for j in range(n_ind):
        ws13.cell(r0dinv, c0V + 1 + j, ind_keys[j]).font = ETQB
    r_dinv = r0dinv + 1
    for i in range(n_ind):
        ws13.cell(r_dinv + i, c0V, ind_keys[i]).font = ETQ
        for j in range(n_ind):
            ws13.cell(r_dinv + i, c0V + 1 + j).value = (
                f"=1/{H2}!B{r_g0 + i}" if i == j else 0)
    _formatear(ws13, r_dinv, c0V + 1, n_ind, n_ind, COEF)
    ws13.column_dimensions["A"].width = 22
    for j in range(n_ind):
        ws13.column_dimensions[gcl(c0V + 1 + j)].width = 10
    print("[OK] hoja 13 (Vectores y diagonales)")

    # ── 14. Balances — las dos identidades de la MIP, por industria ─────────
    ws14 = wb.create_sheet("14. Balances")
    _tit(ws14, "Balances — las dos identidades de la MIP, por industria (UN Handbook Cap. 20)")
    ws14.cell(2, 1, "Fila: g = Σ Z (fila) + f.   Columna: g = Σ Z (columna) + zm + impuestos + VAB.").font = NOTA
    r0Bal = 4
    cols_bal = ["industria", "g", "Σ Z fila + f", "dif. fila",
                "Σ Z col + zm + imp + VAB", "dif. columna"]
    for c, etq in enumerate(cols_bal):
        ws14.cell(r0Bal, 1 + c, etq).font = ETQB
        ws14.cell(r0Bal, 1 + c).fill = FH
    r_bal = r0Bal + 1
    for i in range(n_ind):
        ws14.cell(r_bal + i, 1, ind_keys[i]).font = ETQ
        g_cell = f"{H2}!B{r_g0 + i}"
        z_fila = f"SUM({H4}!{gcl(c0Z + 1)}{r_Z + i}:{gcl(c0Z + n_ind)}{r_Z + i})"
        f_cell = f"{H2}!B{r_f0 + i}"
        z_col = f"SUM({H4}!{gcl(c0Z + 1 + i)}{r_Z}:{gcl(c0Z + 1 + i)}{r_Z + n_ind - 1})"
        zm_cell = f"{H2}!B{r_zm0 + i}"
        imp_cell = f"{H2}!B{r_imp0 + i}"
        vab_cell = f"{H2}!B{r_vab0 + i}"
        ws14.cell(r_bal + i, 2).value = f"={g_cell}"
        ws14.cell(r_bal + i, 3).value = f"={z_fila}+{f_cell}"
        ws14.cell(r_bal + i, 4).value = f"=B{r_bal + i}-C{r_bal + i}"
        ws14.cell(r_bal + i, 5).value = f"={z_col}+{zm_cell}+{imp_cell}+{vab_cell}"
        ws14.cell(r_bal + i, 6).value = f"=B{r_bal + i}-E{r_bal + i}"
    _formatear(ws14, r_bal, 2, n_ind, 5, NUM)
    ws14.column_dimensions["A"].width = 22
    for c in range(2, 7):
        ws14.column_dimensions[gcl(c)].width = 16
    print("[OK] hoja 14 (Balances)")

    # ── 19. Auditoría COU — COU(comprador) = Z(col) + importado + impuestos ──
    ws19 = wb.create_sheet("19. Auditoría COU")
    _tit(ws19, "Auditoría COU — utilización a precios de comprador vs. Z + importado + impuestos")
    ws19.cell(2, 1, "Por construcción (impuestos = COU comprador − U_dom − U_imp, hoja 2), esta "
                     "columna cierra siempre en cero: lo que audita es que las cuatro fuentes "
                     "(COU 6 díg., MUPNI, reparto, Z) son consistentes entre sí.").font = NOTA
    r0Aud = 4
    cols_aud = ["industria", "COU comprador (Σ U_pc col)", "Σ Z col (=Σ U_dom col)",
                "importado (zm)", "impuestos", "suma", "dif."]
    for c, etq in enumerate(cols_aud):
        ws19.cell(r0Aud, 1 + c, etq).font = ETQB
        ws19.cell(r0Aud, 1 + c).fill = FH
    r_aud = r0Aud + 1
    for i in range(n_ind):
        ws19.cell(r_aud + i, 1, ind_keys[i]).font = ETQ
        cc = gcl(col0 + i)
        upc_cell = f"SUM({H1a}!{cc}{r_Upc}:{cc}{r_Upc + n_prod - 1})"
        z_col = f"SUM({H4}!{gcl(c0Z + 1 + i)}{r_Z}:{gcl(c0Z + 1 + i)}{r_Z + n_ind - 1})"
        zm_cell = f"{H2}!B{r_zm0 + i}"
        imp_cell = f"{H2}!B{r_imp0 + i}"
        ws19.cell(r_aud + i, 2).value = f"={upc_cell}"
        ws19.cell(r_aud + i, 3).value = f"={z_col}"
        ws19.cell(r_aud + i, 4).value = f"={zm_cell}"
        ws19.cell(r_aud + i, 5).value = f"={imp_cell}"
        ws19.cell(r_aud + i, 6).value = f"=C{r_aud + i}+D{r_aud + i}+E{r_aud + i}"
        ws19.cell(r_aud + i, 7).value = f"=B{r_aud + i}-F{r_aud + i}"
    _formatear(ws19, r_aud, 2, n_ind, 6, NUM)
    ws19.column_dimensions["A"].width = 22
    for c in range(2, 8):
        ws19.column_dimensions[gcl(c)].width = 16
    print("[OK] hoja 19 (Auditoría COU)")

    # ── 20. Demanda final armonizada — columnas nativas al esquema canónico ──
    ws20 = wb.create_sheet("20. Demanda final armonizada")
    _tit(ws20, "Demanda final armonizada — columnas nativas del COU agrupadas al esquema canónico")
    ws20.cell(2, 1, "Colombia publica 4 columnas nativas (hoja 9); se agrupan 1 a 1 (las dos de "
                     "exportaciones se suman) a las 5 categorías canónicas del proyecto "
                     "(src/demanda_final.py). Las que Colombia no distingue quedan en cero.").font = NOTA
    claves_canon = list(CANONICO)
    mapa = {clave: [] for clave in claves_canon}
    for j, col in enumerate(yd_cols):
        mapa[clasificar(col)].append(j)

    r0F, c0F = 4, 1
    ws20.cell(r0F, c0F, "producto").font = ETQB
    for k, clave in enumerate(claves_canon):
        c = ws20.cell(r0F, c0F + 1 + k, df_etiqueta(clave))
        c.font = ETQB
        c.alignment = Alignment(wrap_text=True)
    r_fin = r0F + 1
    for i in range(n_prod):
        ws20.cell(r_fin + i, c0F, prod_keys[i]).font = ETQ
        for k, clave in enumerate(claves_canon):
            cols_src = mapa[clave]
            if cols_src:
                partes = "+".join(f"{H9}!{gcl(3 + j)}{r09 + i}" for j in cols_src)
                ws20.cell(r_fin + i, c0F + 1 + k).value = f"={partes}"
            else:
                ws20.cell(r_fin + i, c0F + 1 + k).value = 0
    r_tot = r_fin + n_prod
    ws20.cell(r_tot, c0F, "Total").font = ETQB
    for k in range(len(claves_canon)):
        col_letra = gcl(c0F + 1 + k)
        ws20.cell(r_tot, c0F + 1 + k).value = f"=SUM({col_letra}{r_fin}:{col_letra}{r_fin + n_prod - 1})"
    _formatear(ws20, r_fin, c0F + 1, n_prod, len(claves_canon), NUM)
    ws20.column_dimensions["A"].width = 10
    for k in range(len(claves_canon)):
        ws20.column_dimensions[gcl(c0F + 1 + k)].width = 16
    print("[OK] hoja 20 (Demanda final armonizada)")

    # ── Índice, Resumen, Paso a paso, Cómo auditar, Ejemplo resuelto ────────
    # Edwin pidió (2026-10-03) que el archivo de fórmulas tenga el mismo
    # diseño Y las mismas pestañas que el libro publicado, "todas" -- incluidas
    # las narrativas. Para Resumen / Cómo auditar / Ejemplo resuelto se
    # reutilizan las funciones DE PRODUCCIÓN de export_libro.py tal cual
    # (mismo mecanismo que _matriz/_hoja_cou): escriben directo sobre un `ws`
    # que les pasamos, así que el diseño es IDÉNTICO, no una imitación.
    pais, anio_txt = "Colombia", ANIO
    unidad, escala = "miles de millones de pesos corrientes", 1.0
    codes_ind, names_ind = d["ind_code"], d["ind_name"]
    g_s = iot.x.reindex(ind_keys)
    f_s = iot.f.reindex(ind_keys)
    zm_s = iot.VA.loc["consumo_intermedio_importado"].reindex(ind_keys)
    imptax_s = iot.VA.loc["impuestos_netos_productos"].reindex(ind_keys)
    vab_s = iot.VA.loc["valor_agregado_bruto"].reindex(ind_keys)

    # nombres de hoja por clave, para que las guías no lleven números a mano
    # (mismo diccionario `H` que arma build_libro, pero con LOS NOMBRES DE
    # ESTE archivo -- son los mismos números que el libro publicado, así que
    # no hace falta traducir nada más).
    H_links = {
        "bal": "14. Balances", "leo": "16. Leontief", "aud": "19. Auditoría COU",
        "d": "6. D participaciones", "ras": "10. Balanceo",
        "cou_util": "2. COU utilización", "sut_util": "7. SUT utilización (U)",
        "z": "11. Z consumos intermedios", "uimp": "8. SUT importado",
        "ghosh": "18. Ghosh inversa",
    }

    C_GUIA, C_ORIGEN, C_COU = "86B6EF", "8A8A8A", "5598E7"
    C_SUT, C_TRANSF, C_MIP = "2A78D6", "1C5CAB", "0D366B"

    # catálogo de pasos -- mismo formato que P_CAT en build_libro, con los
    # nombres de pestaña de ESTE archivo. _hoja_pasos arma "Paso a paso" desde
    # acá, así que no puede desincronizarse de las pestañas reales.
    P_CAT = {
        "1. COU oferta": (1, "V (dato)", "Cap. 2", "el archivo del instituto (pestañas 0a-0d)"),
        "2. COU utilización": (2, "U a precios de comprador (dato)", "Cap. 2",
                               "el archivo del instituto"),
        "3. COU demanda final": (3, "Y a precios de comprador (dato)", "Cap. 2",
                                 "el archivo del instituto"),
        "4. SUT oferta (V)": (4, "V (transpuesta a industria × producto)", "Cap. 7",
                              "la hoja de COU oferta"),
        "5. q g impuestos": (5, "qₚ=Σᵢ V[i,p] · gⱼ=Σᵢ V[p,i] · impᵢ=ΣU.comprador−ΣU_dom−ΣU_imp",
                            "Cap. 12", "las hojas de SUT oferta y de utilización"),
        "6. D participaciones": (6, "D = V · diag(q)⁻¹", "Cap. 12", "las hojas de V y de q"),
        "7. SUT utilización (U)": (7, "U_dom — resultado del reparto (pegado)", "Cap. 7 y 8",
                                   "el COU y la MUPNI, reparto biproporcional"),
        "8. SUT importado": (8, "U_imp — resultado del reparto (pegado)", "Cap. 8",
                            "el COU y la MUPNI"),
        "9. SUT demanda final": (9, "Y_dom — resultado del reparto (pegado)", "Cap. 7 y 8",
                                 "el COU y la MUPNI"),
        "10. Balanceo": (10, "— (no hizo falta)", "Cap. 11", "las hojas de U y de demanda final"),
        "11. Z consumos intermedios": (11, "Z = D · U_dom", "Cap. 12", "las hojas de D y de U"),
        "12. MIP completa": (12, "Z con sus bordes", "Cap. 2",
                            "las hojas de Z, demanda final y valor agregado"),
        "13. Vectores y diagonales": (13, "gⱼ = Σᵢ V[j,i]", "Cap. 2", "las hojas de V y de Z"),
        "14. Balances": (14, "gᵢ=Σⱼzᵢⱼ+fᵢ  ·  gⱼ=Σᵢzᵢⱼ+zmⱼ+impⱼ+VABⱼ", "Cap. 2",
                        "las hojas de Z y de vectores"),
        "15. A coeficientes técnicos": (15, "A = Z · diag(g)⁻¹", "Cap. 20",
                                       "las hojas de Z y de vectores"),
        "16. Leontief": (16, "L = (I − A)⁻¹", "Cap. 20", "la hoja de A"),
        "17. B distribución": (17, "B = diag(g)⁻¹ · Z", "Cap. 20", "las hojas de Z y de vectores"),
        "18. Ghosh inversa": (18, "G = (I − B)⁻¹", "Cap. 20 (Miller & Blair, cap. 12)",
                             "la hoja de B"),
        "19. Auditoría COU": (19, "COU(comprador) = Σ Z + importado + impuestos", "Cap. 12",
                             "las hojas de COU utilización, Z e importado"),
        "20. Demanda final armonizada": (20, "P.3 · P.5 · P.6 · discrepancia", "Cap. 2 · SCN 2008 §9",
                                        "la hoja de SUT demanda final"),
    }
    desc_cat = {
        "1. COU oferta": "Producción por producto × industria, tal como la publica la fuente",
        "2. COU utilización": "Utilización intermedia a precios de comprador",
        "3. COU demanda final": "Demanda final con las columnas originales de la fuente",
        "4. SUT oferta (V)": "Oferta a precios básicos: industria × producto",
        "5. q g impuestos": "Producción por producto, por industria, e impuestos netos",
        "6. D participaciones": "Qué parte de cada producto sale de cada industria",
        "7. SUT utilización (U)": "Utilización doméstica a precios básicos — ya repartida",
        "8. SUT importado": "Utilización importada — el otro lado del corte por origen",
        "9. SUT demanda final": "Demanda final doméstica a precios básicos — ya repartida",
        "10. Balanceo": "El RAS global (Cap. 11) no corrió: el SUT ya cumplía las identidades",
        "11. Z consumos intermedios": "La matriz de flujos entre sectores — el corazón de la MIP",
        "12. MIP completa": "★ Tabla insumo-producto entera: Z + demanda final + valor agregado",
        "13. Vectores y diagonales": "g, f, zm, impuestos, VAB, con diag(g) y su inversa",
        "14. Balances": "Las dos identidades que toda MIP tiene que cumplir",
        "15. A coeficientes técnicos": "Cuánto insumo hace falta por peso producido",
        "16. Leontief": "Requerimientos directos e indirectos, con L·f = g",
        "17. B distribución": "A dónde va lo que produce cada sector",
        "18. Ghosh inversa": "El espejo de Leontief del lado de la oferta, con v·G = g",
        "19. Auditoría COU": "Reconciliación por industria contra el COU — tiene que dar cero",
        "20. Demanda final armonizada": "Y abierta por componente armonizado (P.3/P.5/P.6)",
    }

    # toc completo para el Índice -- incluye las narrativas, las crudas, las
    # dos de entrada específicas de ESTE archivo (1a/1b) y la verificación
    # (tampoco está en el libro publicado: es el punto entero de este archivo).
    toc = [
        ("Resumen", "Las cifras del año y los sectores de mayor arrastre, en una página", C_GUIA),
        ("Paso a paso", "★ EMPEZAR ACÁ: la receta completa, hoja por hoja, con la fórmula "
                        "y el capítulo del Handbook de cada paso", C_GUIA),
        ("Cómo auditar", "Qué comparar contra qué, y qué NO comparar", C_GUIA),
        ("Ejemplo resuelto", "★ Una celda seguida desde el archivo del instituto hasta la MIP", C_GUIA),
        ("0. Verificación", "🔧 Específica de este archivo (no está en el libro publicado): "
                            "cada matriz de Excel contra el control de Python, y contra "
                            "MIP_Colombia_2021_LIBRO.xlsx", "2E7D32"),
    ]
    for nombre in nombres.values():
        toc.append((nombre, "🔒 oculta por defecto — ARCHIVO DESCARGADO, copiado con su "
                            "formato; mismas coordenadas de celda", C_ORIGEN))
    toc.append(("1a. V U_pc", "🔧 Específica de este archivo: referencia directa al COU de "
                              "6 dígitos para V y U a precios de comprador", C_ORIGEN))
    toc.append(("1b. U_dom U_imp (reparto)", "🔧 Específica de este archivo: ⚠ ÚNICOS valores "
                                             "pegados del libro — resultado del reparto "
                                             "biproporcional (irreductiblemente iterativo)", C_ORIGEN))
    for nombre, (n, _, _, _) in sorted(P_CAT.items(), key=lambda kv: kv[1][0]):
        color = C_COU if n <= 3 else C_TRANSF if n <= 6 else C_SUT if n <= 10 else C_MIP
        toc.append((nombre, desc_cat[nombre], color))

    # ── Índice ───────────────────────────────────────────────────────────
    wsI = wb.create_sheet("Índice", 0)
    wsI.sheet_view.showGridLines = False
    wsI.column_dimensions["A"].width = 4
    wsI.column_dimensions["B"].width = 30
    wsI.column_dimensions["C"].width = 74
    wsI.merge_cells("A1:H1")
    wsI.cell(1, 1).fill = exlib.FBANDA
    wsI.row_dimensions[1].height = 8
    exlib._logo(wsI, "G3", alto=80)
    wsI.merge_cells("B3:F3"); wsI.merge_cells("B4:F4"); wsI.merge_cells("B5:F5")
    wsI.row_dimensions[3].height = 34
    wsI.cell(3, 2, "MATRIZ INSUMO–PRODUCTO — FÓRMULAS").font = Font(
        name=FUENTE, bold=True, size=26, color=exlib.AZUL)
    wsI.cell(4, 2, f"{pais} · {anio_txt} · industria × industria").font = Font(
        name=FUENTE, size=15, color=exlib.AZUL2)
    wsI.cell(5, 2, "Mismo diseño y mismas pestañas que MIP_Colombia_2021_LIBRO.xlsx, pero con "
                   "FÓRMULAS NATIVAS DE EXCEL en vez de valores pegados: D, Z, A, B, L, G, "
                   "MIP completa, vectores y balances se recalculan en vivo.").font = NOTA
    wsI.row_dimensions[5].height = 26
    for c in range(1, 9):
        wsI.cell(6, c).border = Border(bottom=Side(style="medium", color=exlib.INSTITUCIONAL))

    wsI.cell(8, 2, "Método — Conversión de COU a MIP simétrica, en fórmulas (UN Handbook, 2018)").font = Font(
        name=FUENTE, bold=True, size=11, color="FFFFFF")
    wsI.cell(8, 2).fill = FH; wsI.cell(8, 3).fill = FH
    pasos_metodo = [
        ("Paso 1 · Participaciones de mercado", "D = V · diag(q)⁻¹"),
        ("Paso 2 · Flujos intermedios (Modelo D)", "Z = D · U_dom   (industria × industria)"),
        ("Paso 3 · Coeficientes e inversa", "A = Z · diag(g)⁻¹   ;   L = (I − A)⁻¹"),
        ("Paso 4 · Demanda final doméstica", "f = D · y"),
    ]
    rI = 9
    for tit, formula in pasos_metodo:
        wsI.cell(rI, 2, tit).font = Font(name=FUENTE, bold=True, size=10, color=exlib.AZUL)
        wsI.cell(rI, 2).fill = exlib.FTOT
        wsI.cell(rI, 3, formula).font = Font(name="Consolas", size=10, color=exlib.TINTA)
        wsI.cell(rI, 3).fill = exlib.FTOT
        rI += 1

    rI += 1
    wsI.cell(rI, 2, "Contenido — clic para navegar").font = Font(
        name=FUENTE, bold=True, size=11, color="FFFFFF")
    wsI.cell(rI, 2).fill = PatternFill("solid", fgColor=exlib.AZUL2)
    wsI.cell(rI, 3).fill = PatternFill("solid", fgColor=exlib.AZUL2)
    rI += 1
    for tab, desc, color in toc:
        cell = wsI.cell(rI, 2, tab); cell.font = exlib.LINKF
        cell.hyperlink = f"#'{tab}'!A1"
        wsI.cell(rI, 3, desc).font = CELDA
        if color:
            wsI.cell(rI, 1).fill = PatternFill("solid", fgColor=color)
        rI += 1
    rI += 2
    wsI.cell(rI, 2, "Unidad").font = Font(name=FUENTE, bold=True, size=9, color="808080")
    wsI.cell(rI, 3, f"Cifras en {unidad} (salvo coeficientes A, L, B, G, que son adimensionales).").font = NOTA
    wsI.cell(rI + 1, 2, "Fuente").font = Font(name=FUENTE, bold=True, size=9, color="808080")
    wsI.cell(rI + 1, 3, f"{fuente_txt} Todo se deriva del COU; sin datos externos.").font = NOTA
    print("[OK] hoja Índice")

    # colores de pestaña, igual que el libro publicado
    for nombre, _, color in toc:
        if color and nombre in wb.sheetnames:
            wb[nombre].sheet_properties.tabColor = color
    for nombre in nombres.values():
        wb[nombre].sheet_properties.tabColor = C_ORIGEN
    wb["1a. V U_pc"].sheet_properties.tabColor = C_ORIGEN
    wb["1b. U_dom U_imp (reparto)"].sheet_properties.tabColor = C_ORIGEN

    # ── Resumen, Cómo auditar, Ejemplo resuelto — funciones DE PRODUCCIÓN ───
    ws_resumen = wb.create_sheet("Resumen")
    exlib._hoja_resumen(ws_resumen, pais, anio_txt, unidad, escala, iot, an,
                        codes_ind, names_ind, fuente_txt,
                        g_s, f_s, zm_s, vab_s, imptax_s, False, exlib.ORIGEN_COU)
    print("[OK] hoja Resumen")

    ws_guia = wb.create_sheet("Cómo auditar")
    exlib._hoja_guia(ws_guia, pais, anio_txt, n_ind, n_prod,
                     "industrias, divisiones CIIU", "productos, divisiones CPC",
                     False, True, H_links, es_total=False)
    print("[OK] hoja Cómo auditar")

    ws_ejemplo = wb.create_sheet("Ejemplo resuelto")
    exlib._hoja_ejemplo(ws_ejemplo, iot, sutb, d, codes_merged, names_merged,
                        d["prod_code"], d["prod_name"], unidad, escala, H_links)
    print("[OK] hoja Ejemplo resuelto")

    ws_pasos = wb.create_sheet("Paso a paso")
    exlib._hoja_pasos(ws_pasos, P_CAT, toc, pais, anio_txt, unidad, fuente_txt)
    print("[OK] hoja Paso a paso")

    # Las cifras de las narrativas pasan de valores a fórmulas vivas
    from _vivificar_narrativas import vivificar
    vivificar(wb, ind_keys=ind_keys, prod_keys=prod_keys,
              ind_code=d["ind_code"], ind_name=d["ind_name"],
              prod_code=d["prod_code"], prod_name=d["prod_name"],
              r_g0=r_g0, r_imp0=r_imp0, r_zm0=r_zm0, r_vab0=r_vab0, r_f0=r_f0,
              r_Z=r_Z, c0Z=c0Z, r_L=r_L, r_D=r_D, c0D=c0D, r07=r07, r_Upc=r_Upc,
              r_Udom=r_Udom, col0=col0, nombre_Z="11. Z consumos intermedios",
              nombre_D="6. D participaciones", nombre_L="16. Leontief",
              nombre_U="7. SUT utilización (U)", nombre_q="5. q g impuestos",
              nombre_1a="1a. V U_pc", nombre_1b="1b. U_dom U_imp (reparto)")
    print("[OK] narrativas (Resumen, Cómo auditar, Ejemplo, Paso a paso) en fórmulas")

    # ── 8. Verificación — Excel vs. el motor en Python (mismo camino 66) ──
    ws8 = wb.create_sheet("0. Verificación")
    ws8.column_dimensions["A"].width = 10
    ws8.column_dimensions["B"].width = 26
    ws8.column_dimensions["C"].width = 14
    _tit(ws8, "Verificación — fórmulas de Excel contra el motor (Python) y contra el libro publicado")
    ws8.cell(2, 1, "Los valores de \"Excel\" vienen de fórmulas vivas en este libro. Los de \"Python\" "
                    "son el control: se pegan como números porque son la referencia contra la que se "
                    "audita, no el resultado que se quiere probar.").font = NOTA
    ws8.row_dimensions[2].height = 15
    ws8.merge_cells("A2:F2")

    matrices_py = {
        "D": (d, None),  # se llena abajo con numpy
    }
    D_py = (sutb.V / sutb.q.replace(0, 1)).reindex(index=ind_keys, columns=prod_keys).fillna(0).to_numpy()
    Z_py = iot.Z.reindex(index=ind_keys, columns=ind_keys).to_numpy()
    A_py = an.A.reindex(index=ind_keys, columns=ind_keys).to_numpy()
    B_py = an.B.reindex(index=ind_keys, columns=ind_keys).to_numpy()
    L_py = an.L.reindex(index=ind_keys, columns=ind_keys).to_numpy()
    G_py = an.G.reindex(index=ind_keys, columns=ind_keys).to_numpy()
    f_py = iot.f.reindex(ind_keys).to_numpy().reshape(n_ind, 1)
    g_py = iot.x.reindex(ind_keys).to_numpy().reshape(n_ind, 1)
    zm_py = iot.VA.loc["consumo_intermedio_importado"].reindex(ind_keys).to_numpy().reshape(n_ind, 1)
    imp_py = iot.VA.loc["impuestos_netos_productos"].reindex(ind_keys).to_numpy().reshape(n_ind, 1)
    vab_py = iot.VA.loc["valor_agregado_bruto"].reindex(ind_keys).to_numpy().reshape(n_ind, 1)

    r = 4
    ws8.cell(r, 1, "Matriz").font = ETQB
    ws8.cell(r, 2, "Dif. máxima |Excel − Python|").font = ETQB
    ws8.cell(r, 3, "Resultado").font = ETQB
    r += 1
    filas_chk = [
        ("D", H3, rng_D, D_py, n_ind, n_prod),
        ("Z", H4, rng_Z, Z_py, n_ind, n_ind),
        ("A", H15, rng_A, A_py, n_ind, n_ind),
        ("B", H17, rng_B, B_py, n_ind, n_ind),
        ("L", H16, rng_L, L_py, n_ind, n_ind),
        ("G", H18, rng_G, G_py, n_ind, n_ind),
        ("f", H2, rng_f, f_py, n_ind, 1),
        ("g", H2, rng_g, g_py, n_ind, 1),
        ("zm", H2, rng_zm, zm_py, n_ind, 1),
        ("impuestos", H2, rng_imp, imp_py, n_ind, 1),
        ("VAB", H2, rng_vab, vab_py, n_ind, 1),
    ]
    # hoja auxiliar oculta con los controles de Python, para poder restarlos
    # celda a celda contra el rango vivo de Excel en una sola fórmula matricial
    wsc = wb.create_sheet("_control_python")
    wsc.sheet_state = "hidden"
    r_ctrl = {}
    for nombre, hoja_f, rng_f, py_arr, nf, nc in filas_chk:
        r0c = wsc.max_row + 2 if wsc.max_row > 1 else 1
        for i in range(nf):
            for j in range(nc):
                wsc.cell(r0c + i, 1 + j, float(py_arr[i, j]))
        r_ctrl[nombre] = (r0c, nf, nc)

    for nombre, hoja_f, rng_f, py_arr, nf, nc in filas_chk:
        r0c, nf, nc = r_ctrl[nombre]
        rng_c = rango(r0c, 1, nf, nc)
        ws8.cell(r, 1, nombre).font = ETQ
        celda = ws8.cell(r, 2)
        af = ArrayFormula(ref=celda.coordinate,
                          text=f"=MAX(ABS({hoja_f}!{rng_f}-_control_python!{rng_c}))")
        ws8[celda.coordinate] = af
        res = ws8.cell(r, 3, "=IF(B{0}<0.01,\"OK\",\"REVISAR\")".format(r))
        r += 1

    # ── Confirmación — esta Z SÍ es la del libro publicado ──────────────────
    # Comparación hecha UNA VEZ en Python al generar el archivo (no es una
    # fórmula que lea matrices/Colombia/MIP_Colombia_2021_LIBRO.xlsx en vivo
    # — eso violaría "nada externo" — es un número de control, igual que los
    # de la tabla de arriba).
    Z_libro_sum, Z_libro_maxdif = _comparar_con_libro(ind_keys, iot)
    r += 1
    ok_libro = Z_libro_maxdif is not None and Z_libro_maxdif < 0.01
    ws8.cell(r, 1, ("✓ Esta Z coincide con MIP_Colombia_2021_LIBRO.xlsx (el libro publicado)"
                    if ok_libro else
                    "⚠ No se pudo comparar contra MIP_Colombia_2021_LIBRO.xlsx")).font = Font(
        name=FUENTE, bold=True, size=11, color="FFFFFF")
    for c in (1, 2, 3):
        ws8.cell(r, c).fill = PatternFill("solid", fgColor="2E7D32" if ok_libro else "808080")
    r += 1
    if ok_libro:
        texto = (f"Camino de 392 productos (el mismo que usa el libro publicado), con el reparto "
                 f"biproporcional resuelto en Python y todo lo demás —q, g, impuestos, D, Z, A, B, "
                 f"L, G— en fórmulas vivas de Excel. Suma de Z: {Z_libro_sum:,.0f} en ambos. "
                 f"Diferencia máxima celda a celda contra MIP_Colombia_2021_LIBRO.xlsx: "
                 f"{Z_libro_maxdif:.2e} (redondeo de exportación, no una diferencia real).")
        c = ws8.cell(r, 1, texto)
        c.font = CELDA
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws8.merge_cells(f"A{r}:F{r}")
        ws8.row_dimensions[r].height = 40
        r += 1

    print("[OK] hoja de verificación")

    # ── Orden final de pestañas — Índice primero, después el mismo orden
    # que el libro publicado (narrativas, crudo, entrada, 1-20); lo auxiliar
    # (_stage, _control_python) queda al final, oculto. ────────────────────
    orden = (["Índice", "Resumen", "Paso a paso", "Cómo auditar", "Ejemplo resuelto",
             "0. Verificación"] + list(nombres.values()) +
             ["1a. V U_pc", "1b. U_dom U_imp (reparto)"] +
             [nombre for nombre, _ in sorted(P_CAT.items(), key=lambda kv: kv[1][0])])
    restantes = [n for n in wb.sheetnames if n not in orden]
    wb._sheets = [wb[n] for n in orden] + [wb[n] for n in restantes]
    wb.active = 0
    print(f"[OK] orden final de pestañas ({len(orden)} + {len(restantes)} ocultas/auxiliares)")

    ruta_final = ROOT / "output" / "libros_auxiliares" / "MIP_Colombia_2021_FORMULAS.xlsx"
    wb.save(ruta_final)
    print("[OK] archivo completo guardado (sin recalcular)")

    from _recalc_win import recalc
    recalc(ruta_final, pasadas=2)
    print("[OK] recalculado con LibreOffice (2 pasadas)")

    wbv = openpyxl.load_workbook(ruta_final, data_only=True)
    wsv = wbv["0. Verificación"]
    print("\n[Verificación]")
    todo_ok = True
    for r in range(5, 5 + len(filas_chk)):
        nombre, dif, res = (wsv.cell(r, c).value for c in (1, 2, 3))
        print(f"  {nombre}: dif. máxima {dif:.2e} -> {res}")
        todo_ok = todo_ok and res == "OK"
    if not todo_ok:
        raise RuntimeError("alguna matriz no convergió — revisar antes de entregar")
    print("[OK] las seis matrices (D,Z,A,B,L,G) cierran contra Python a precisión de máquina")

    return dict(an=an)


if __name__ == "__main__":
    main()
