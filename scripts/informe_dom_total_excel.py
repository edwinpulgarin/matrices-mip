# -*- coding: utf-8 -*-
"""
El mismo contenido de `output/informes_html/informe_dom_total.html`, en un libro de Excel.

No calcula nada —igual que la página— : lee los dos CSV que ya emiten otros
scripts y los vuelca a hojas con formato.

  reports/comparacion_dom_total.csv   <- scripts/comparar_dom_total.py
  reports/estado_ras.csv              <- scripts/estado_ras.py

Diferencia con el HTML: la página agrupa por país en bloques con su gráfico; acá
cada indicador es UNA tabla con la columna «País», autofiltro y panel congelado,
que es lo que se puede ordenar y filtrar en una hoja de cálculo. Las cifras y las
columnas son las mismas, y la hoja «Datos completos» agrega las columnas del CSV
que la página no muestra.

Uso:  py -3 scripts/informe_dom_total_excel.py
Sale: output/libros_auxiliares/informe_dom_total.xlsx
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# Se reutilizan los textos de la página para que las dos salidas no se separen:
# si alguien corrige una derivación en el HTML, este libro la hereda.
from informe_dom_total_html import (CADENA, OFICIAL, PAISES, PASOS_COEF,
                                    PASOS_MULT, PASOS_RAS, cargar)

SALIDA = ROOT / "output" / "libros_auxiliares" / "informe_dom_total.xlsx"

# Paleta del HTML, en su versión clara (un libro se imprime y se proyecta).
DOM, TOT = "00786D", "B0561F"
INK, MUTED, HAIR, SUNK = "131B1A", "5C6A68", "DCE3E1", "EDF1F0"
OK, MED, ALTO = "2F7D5B", "8A6D1F", "A33B1E"

F_NUM = '#,##0.0000'
F_PCT = '0.0" %"'
F_PCT2 = '0.00" %"'
F_DPCT = '+0.00" %";-0.00" %";0.00" %"'   # las Δ llevan signo, como en la página
F_MOV = '0.0000" %"'
F_SCI = '0.0E+00'
F_ENT = '#,##0'

MONO = "Consolas"
SANS = "Segoe UI"

CHIP = {"no hizo falta": (OK, "no hizo falta"),
        "discrepancia": (MED, "sólo discrepancia"),
        "RAS": (ALTO, "RAS completo"),
        "no aplica": (MUTED, "no aplica")}

hair = Side(style="thin", color=HAIR)


# ── texto ────────────────────────────────────────────────────────────────────

def plano(html: str) -> str:
    """Los textos de la página traen marcas: acá se leen como texto corrido.

    Los subíndices y superíndices pasan a la notación `x_j` / `x^b`, que es
    inequívoca y no depende de que la fuente tenga el glifo unicode (Excel
    reemplaza los que le faltan por un cuadro).
    """
    t = html.replace("&nbsp;", " ")
    t = re.sub(r"<sub>(.*?)</sub>", r"_\1", t)
    t = re.sub(r"<sup>(.*?)</sup>", r"^\1", t)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def num(x, dec=4):
    return "—" if pd.isna(x) else f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")


def pct(x, dec=1, signo=False):
    if pd.isna(x):
        return "—"
    s = f"{x:+.{dec}f}" if signo else f"{x:.{dec}f}"
    return s.replace(".", ",") + " %"


# ── piezas de hoja ───────────────────────────────────────────────────────────

def ancho(ws, anchos):
    for j, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(j)].width = a


def titulo(ws, fila, texto, sub=""):
    """Título de hoja y, debajo, una línea de contexto."""
    c = ws.cell(fila, 1, texto)
    c.font = Font(name=SANS, size=15, bold=True, color=INK)
    ws.row_dimensions[fila].height = 24
    if sub:
        c = ws.cell(fila + 1, 1, sub)
        c.font = Font(name=SANS, size=9.5, color=MUTED)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=fila + 1, start_column=1,
                       end_row=fila + 1, end_column=9)
        ws.row_dimensions[fila + 1].height = 30
        return fila + 3
    return fila + 2


def encabezado(ws, fila, cols):
    """Fila de encabezado: (rótulo, ancho, formato, separador a la izquierda)."""
    for j, (rot, _, _, sep) in enumerate(cols, 1):
        c = ws.cell(fila, j, rot)
        c.font = Font(name=MONO, size=8.5, color=MUTED)
        c.fill = PatternFill("solid", fgColor=SUNK)
        c.alignment = Alignment(wrap_text=True, vertical="bottom",
                                horizontal="right" if j > 3 else "left")
        c.border = Border(bottom=hair, top=hair,
                          left=Side(style="thin", color=MUTED) if sep else None)
    ws.row_dimensions[fila].height = 30
    ancho(ws, [w for _, w, _, _ in cols])


def cuerpo(ws, fila, cols, filas, pais_col=0):
    """Vuelca las filas y devuelve la primera fila libre.

    `pais_col` marca la columna que agrupa: cuando cambia de valor se dibuja una
    línea arriba, que es lo que en la página separa un país del siguiente.
    """
    prev = None
    for r in filas:
        salto = pais_col is not None and prev is not None and r[pais_col] != prev
        for j, ((_, _, fmt, sep), v) in enumerate(zip(cols, r), 1):
            c = ws.cell(fila, j, None if (isinstance(v, float) and pd.isna(v)) else v)
            es_num = isinstance(v, (int, float)) and not isinstance(v, bool)
            c.font = Font(name=MONO if es_num else SANS, size=9.5,
                          color=MUTED if j == 3 else INK)
            if fmt:
                c.number_format = fmt
            c.alignment = Alignment(horizontal="right" if es_num else "left")
            c.border = Border(bottom=hair,
                              top=Side(style="thin", color=MUTED) if salto else None,
                              left=Side(style="thin", color=HAIR) if sep else None)
            if fmt == F_DPCT and es_num:
                c.font = Font(name=MONO, size=9.5, color=TOT)
        prev = r[pais_col] if pais_col is not None else None
        fila += 1
    return fila


def rematar(ws, cabecera, ultima, ncols):
    """Autofiltro sobre la tabla y panel congelado bajo el encabezado."""
    ws.auto_filter.ref = (f"A{cabecera}:{get_column_letter(ncols)}{ultima - 1}")
    ws.freeze_panes = ws.cell(cabecera + 1, 4)
    ws.sheet_view.showGridLines = False


def nota(ws, fila, texto):
    c = ws.cell(fila + 1, 1, texto)
    c.font = Font(name=SANS, size=9, color=MUTED)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=fila + 1, start_column=1,
                   end_row=fila + 1, end_column=9)
    ws.row_dimensions[fila + 1].height = 15 * (1 + len(texto) // 150)


def grafico(ws, fila_hdr, ultima, col_dom, col_tot, titulo_g, ancla):
    """Doméstica vs. total sobre las 39 matrices, en el orden de la tabla.

    Es el equivalente del pequeño múltiplo de la página: no es un eje temporal
    —Argentina salta de 1997 a 2004— sino la serie de matrices, rotulada.
    """
    ch = LineChart()
    ch.title = titulo_g
    ch.height, ch.width = 7.5, 26
    ch.style = 2
    for col in (col_dom, col_tot):
        ch.add_data(Reference(ws, min_col=col, min_row=fila_hdr, max_row=ultima - 1),
                    titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=fila_hdr + 1, max_row=ultima - 1))
    for s, color in zip(ch.series, (DOM, TOT)):
        s.graphicalProperties.line.solidFill = color
        s.graphicalProperties.line.width = 22000
        s.smooth = False
    ch.y_axis.title = None
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ws.add_chart(ch, ancla)


# ── hojas ────────────────────────────────────────────────────────────────────

def hoja_leeme(wb, d):
    ws = wb.create_sheet("Léeme")
    ws.sheet_view.showGridLines = False
    ancho(ws, [22, 16, 16, 16, 14, 14, 14, 14, 14])

    f = titulo(ws, 2, f"Los indicadores de las {len(d)} matrices, indicador por indicador",
               "CEPAL · Reconstrucción de MIP desde COU · UN Handbook F74 Rev. 1. "
               "Mismas cifras que output/informes_html/informe_dom_total.html.")

    c = ws.cell(f, 1, "Todo lo que se publica se deriva de la Z DOMÉSTICA: las celdas llevan sólo "
                      "insumo de origen nacional y el importado va en una fila primaria. Cada "
                      "indicador está abierto por país y por año, y al lado, cuánto valdría si se "
                      "hubiera usado la matriz TOTAL (nacional + importada), que es lo que "
                      "publicaba la versión anterior.")
    c.font = Font(name=SANS, size=11, color=INK)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=f, start_column=1, end_row=f, end_column=9)
    ws.row_dimensions[f].height = 46
    f += 2

    cifras = [
        (f"{len(d)}", f"matrices, {len(PAISES)} países, {int(d.anio.min())}–{int(d.anio.max())}"),
        (f"{num(d.dom_mult_medio.min(), 2)}–{num(d.dom_mult_medio.max(), 2)}",
         "rango del multiplicador medio (doméstica)"),
        (f"{pct(d.dif_mult_medio_pct.min(), 1, True)} a {pct(d.dif_mult_medio_pct.max(), 1, True)}",
         "cuánto subiría con la matriz total"),
        (f"{int((d.modo == 'no hizo falta').sum())} · {int((d.modo == 'discrepancia').sum())} · "
         f"{int((d.modo == 'RAS').sum())}",
         "sin balanceo · sólo discrepancia · RAS completo"),
    ]
    for j, (v, et) in enumerate(cifras):
        col = 1 + j * 2
        c = ws.cell(f, col, v)
        c.font = Font(name=SANS, size=16, bold=True, color=DOM)
        c.alignment = Alignment(horizontal="left")
        ws.merge_cells(start_row=f, start_column=col, end_row=f, end_column=col + 1)
        c = ws.cell(f + 1, col, et)
        c.font = Font(name=SANS, size=8.5, color=MUTED)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=f + 1, start_column=col, end_row=f + 1, end_column=col + 1)
    ws.row_dimensions[f].height = 24
    ws.row_dimensions[f + 1].height = 26
    f += 3

    bloques = [
        ("Hoja «1 Multiplicador»", "m_j = Σᵢ l_ij · L = (I − A)⁻¹ · Cap. 20",
         "Cuánta producción total se activa por cada unidad de demanda final del sector j. "
         "Sobre la matriz doméstica mide producción DEL PROPIO PAÍS: es la lectura de "
         "profundidad de la cadena local."),
        ("Hoja «2 Coeficiente técnico»", "a_ij = z_ij / x_j · A = Z · diag(g)⁻¹ · Cap. 20",
         "Cuánto insumo nacional del sector i hace falta por unidad producida por el sector j. "
         "La suma de la columna es el efecto DIRECTO —la primera vuelta de compras—; el resto "
         "del multiplicador es el efecto INDIRECTO, y es el que más se altera al cambiar la "
         "definición de la matriz."),
        ("Hoja «3 Balanceo RAS»", "min Σ |u_ij − u⁰_ij| sujeto a las dos identidades · Cap. 11",
         "El RAS es el único paso de toda la cadena que no se puede rehacer con aritmética "
         "directa entre hojas, así que es el que un auditor quiere ver acotado. Sólo corre si "
         "el cuadro publicado entra sin cumplir las identidades: el «desbalance de entrada» "
         "mide la calidad del cuadro del instituto, no la del pipeline."),
        ("Hoja «Derivaciones»", "",
         "Los pasos de cada cálculo, en el orden en que se ejecutan: del COU a la matriz Z, y "
         "de Z a cada uno de los tres indicadores. Quien quiera rehacer un número a mano puede "
         "seguirlos de arriba abajo."),
        ("Hoja «Datos completos»", "",
         "Los dos CSV cruzados, con todas sus columnas —incluidas las que la página no "
         "muestra: comprobaciones L·f = x, Spearman de multiplicadores, sectores clave, "
         "sector de mayor brecha—."),
    ]
    for et, form, txt in bloques:
        c = ws.cell(f, 1, et)
        c.font = Font(name=SANS, size=10.5, bold=True, color=INK)
        if form:
            c = ws.cell(f, 3, form)
            c.font = Font(name=MONO, size=9, color=DOM)
            ws.merge_cells(start_row=f, start_column=3, end_row=f, end_column=9)
        c = ws.cell(f + 1, 1, txt)
        c.font = Font(name=SANS, size=9.5, color=INK)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=f + 1, start_column=1, end_row=f + 1, end_column=9)
        ws.row_dimensions[f + 1].height = 15 * (1 + len(txt) // 120)
        f += 3

    c = ws.cell(f, 1, "Qué mide cada fuente y qué se estima")
    c.font = Font(name=SANS, size=11, bold=True, color=INK)
    f += 1
    leyenda = [
        ("medido", OK, "valoración y origen vienen celda a celda"),
        ("origen medido", MED, "sólo el corte nacional / importado"),
        ("proporcionalidad", ALTO, "ambos se estiman por fila"),
        (OFICIAL, MUTED, "matriz ya publicada por el instituto: no pasa por la cadena"),
    ]
    for et, color, txt in leyenda:
        c = ws.cell(f, 1, et)
        c.font = Font(name=SANS, size=9.5, bold=True, color=color)
        c = ws.cell(f, 3, txt)
        c.font = Font(name=SANS, size=9.5, color=INK)
        ws.merge_cells(start_row=f, start_column=3, end_row=f, end_column=9)
        f += 1
    f += 1

    for txt in [
        "«Proporcionalidad» es el proportional adjustment del §7.76 para impuestos y márgenes, y "
        "el import proportionality assumption del §8.33 para el origen. El propio §8.33 advierte "
        "que el método «works much better with large numbers of products (for example, 10,000) as "
        "opposed to, say, fewer than 100 products», y nuestras aperturas van de 66 a 262 "
        "productos; el §8.38 pide usarlo sólo después de agotar el dato directo, que es "
        "exactamente el orden que sigue el repositorio.",
        "Las columnas Δ están en PUNTOS PORCENTUALES tal como salen del CSV (16,39 se lee "
        "«16,39 %»), no como fracción: se pueden sumar y promediar sin reescalar.",
        "Generado por scripts/informe_dom_total_excel.py desde reports/comparacion_dom_total.csv "
        "y reports/estado_ras.csv. El libro no calcula: todas las cifras salen de esos dos "
        "archivos, los mismos que alimentan la página HTML.",
        "Industria × industria, Modelo D (estructura fija de ventas de producto), precios "
        "básicos, matriz doméstica. Argentina 1997 y 2004–2023 · Brasil 2010–2021 · "
        "Colombia 2014–2024 · México 2008, 2012, 2013 y 2018 · Uruguay 2012, 2016 y 2017.",
    ]:
        c = ws.cell(f, 1, txt)
        c.font = Font(name=SANS, size=9, color=MUTED)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=f, start_column=1, end_row=f, end_column=9)
        ws.row_dimensions[f].height = 14 * (1 + len(txt) // 135)
        f += 2


def hoja_derivaciones(wb):
    ws = wb.create_sheet("Derivaciones")
    ws.sheet_view.showGridLines = False
    ancho(ws, [4, 20, 46, 78])
    f = titulo(ws, 2, "Cómo se calcula cada número",
               "Los mismos pasos que despliega la página. El orden es el orden en que se "
               "ejecutan, no el de exposición.")

    secciones = [
        ("Del cuadro de oferta y utilización a la matriz Z", CADENA,
         "Los pasos 3 y 4 son los que cambian de fuente a fuente, y por eso cada año declara "
         "cuál le tocó. Todo lo demás es idéntico en las 38."),
        ("Cómo se calcula el multiplicador (indicador 1)", PASOS_MULT, ""),
        ("Cómo se calcula el coeficiente técnico (indicador 2)", PASOS_COEF, ""),
        ("Cómo se mide el efecto del balanceo (indicador 3)", PASOS_RAS, ""),
    ]
    for tit, pasos, pie in secciones:
        c = ws.cell(f, 1, tit)
        c.font = Font(name=SANS, size=11, bold=True, color=INK)
        c.fill = PatternFill("solid", fgColor=SUNK)
        for j in range(1, 5):
            ws.cell(f, j).fill = PatternFill("solid", fgColor=SUNK)
            ws.cell(f, j).border = Border(bottom=hair)
        ws.row_dimensions[f].height = 20
        f += 1
        for i, (et, form, desc) in enumerate(pasos, 1):
            d = plano(desc)
            for j, v in enumerate((i, et, plano(form), d), 1):
                c = ws.cell(f, j, v)
                c.alignment = Alignment(wrap_text=j > 2, vertical="top",
                                        horizontal="right" if j == 1 else "left")
                c.border = Border(bottom=hair)
            ws.cell(f, 1).font = Font(name=MONO, size=8.5, color=MUTED)
            ws.cell(f, 2).font = Font(name=SANS, size=9.5, bold=True, color=INK)
            ws.cell(f, 3).font = Font(name=MONO, size=9.5, color=DOM)
            ws.cell(f, 4).font = Font(name=SANS, size=9.5, color=INK)
            ws.row_dimensions[f].height = max(15 * (1 + len(d) // 95), 30)
            f += 1
        if pie:
            nota(ws, f - 1, pie)
            f += 2
        f += 1


def hoja_mult(wb, d):
    ws = wb.create_sheet("1 Multiplicador")
    f = titulo(ws, 2, "Indicador 1 · Multiplicador de producción",
               "m_j = Σᵢ l_ij  ·  L = (I − A)⁻¹  ·  UN Handbook Cap. 20. Las cuatro columnas "
               "centrales son la matriz DOMÉSTICA, la que se publica; «Si fuera total» es la "
               "misma cifra sobre la matriz total.")
    cols = [
        ("País", 13, None, False), ("Año", 7, F_ENT, False), ("Fuente", 26, None, False),
        ("Sectores", 9, F_ENT, False),
        ("Medio", 11, F_NUM, True), ("Mediano", 11, F_NUM, False),
        ("Máximo", 11, F_NUM, False), ("Ponderado", 11, F_NUM, False),
        ("Si fuera total", 13, F_NUM, True), ("Δ", 11, F_DPCT, False),
        ("Importado % CI", 13, F_PCT, False),
    ]
    hdr = f
    encabezado(ws, hdr, cols)
    filas = [(r.pais, int(r.anio), r.variante, int(r.n),
              r.dom_mult_medio, r.dom_mult_mediano, r.dom_mult_max, r.dom_mult_pond,
              r.tot_mult_medio, r.dif_mult_medio_pct, r.importado_pct)
             for _, r in d.iterrows()]
    ult = cuerpo(ws, hdr + 1, cols, filas)
    rematar(ws, hdr, ult, len(cols))
    nota(ws, ult, "«Medio» es el promedio simple sobre los n sectores; «Ponderado» pesa cada "
                  "sector por su producción. «Importado % CI» es qué fracción del consumo "
                  "intermedio sale de la fila primaria de importado, y es la que explica el "
                  "tamaño de Δ.")
    grafico(ws, hdr, ult, 5, 9,
            "Multiplicador medio · doméstica (verde) vs. total (naranja)", f"A{ult + 4}")
    return ws


def hoja_coef(wb, d):
    ws = wb.create_sheet("2 Coeficiente técnico")
    f = titulo(ws, 2, "Indicador 2 · Coeficiente técnico",
               "a_ij = z_ij / x_j  ·  A = Z · diag(g)⁻¹  ·  UN Handbook Cap. 20. La suma de la "
               "columna de A es el efecto directo; el resto del multiplicador, el indirecto.")
    cols = [
        ("País", 13, None, False), ("Año", 7, F_ENT, False), ("Fuente", 26, None, False),
        ("Sectores", 9, F_ENT, False),
        ("Σᵢaᵢⱼ medio", 12, F_NUM, True), ("Σᵢaᵢⱼ máx.", 12, F_NUM, False),
        ("Indirecto", 11, F_NUM, False), ("CI / VBP", 11, F_NUM, False),
        ("Σᵢaᵢⱼ total", 12, F_NUM, True), ("Δ directo", 11, F_DPCT, False),
        ("Δ indirecto", 12, F_DPCT, False),
    ]
    hdr = f
    encabezado(ws, hdr, cols)
    filas = [(r.pais, int(r.anio), r.variante, int(r.n),
              r.dom_directo_medio, r.dom_a_max, r.dom_indirecto_medio, r.dom_ci_sobre_vbp,
              r.tot_directo_medio, r.dif_directo_medio_pct, r.dif_indirecto_medio_pct)
             for _, r in d.iterrows()]
    ult = cuerpo(ws, hdr + 1, cols, filas)
    rematar(ws, hdr, ult, len(cols))
    nota(ws, ult, "m_j = 1 + d_j + (m_j − 1 − d_j): los tres tramos suman exacto. El tercero es "
                  "el efecto indirecto, y es donde la definición de la matriz pesa más: pasar a "
                  "la total lo mueve mucho más que al directo.")
    grafico(ws, hdr, ult, 5, 9,
            "Efecto directo medio · doméstica (verde) vs. total (naranja)", f"A{ult + 4}")
    return ws


def hoja_ras(wb, d):
    ws = wb.create_sheet("3 Balanceo RAS")
    f = titulo(ws, 2, "Indicador 3 · Efecto del balanceo RAS",
               "min Σ |u_ij − u⁰_ij| sujeto a las dos identidades  ·  UN Handbook Cap. 11. El "
               "único paso que no se rehace con aritmética directa entre hojas, y por eso el "
               "que se acota.")
    cols = [
        ("País", 13, None, False), ("Año", 7, F_ENT, False), ("Fuente", 26, None, False),
        ("Balanceo", 17, None, True),
        ("Desbalance de entrada", 13, F_SCI, False), ("Movió", 12, F_MOV, False),
        ("Celdas fijadas", 11, F_ENT, False),
        ("Celdas de A que bajan", 13, F_PCT2, True), ("Mín. Δ Σᵢaᵢⱼ", 12, F_SCI, False),
    ]
    hdr = f
    encabezado(ws, hdr, cols)
    filas = []
    for _, r in d.iterrows():
        modo = r.modo if isinstance(r.modo, str) else "no aplica"
        filas.append((r.pais, int(r.anio), r.variante, CHIP[modo][1],
                      r.desbalance, 100 * r.mueve if pd.notna(r.mueve) else float("nan"),
                      r.negativos, r.celdas_dA_neg_pct, r.min_dcol_A))
    ult = cuerpo(ws, hdr + 1, cols, filas)

    # El chip de color de la página: acá, el color del texto de la celda.
    for i, (_, r) in enumerate(d.iterrows()):
        modo = r.modo if isinstance(r.modo, str) else "no aplica"
        ws.cell(hdr + 1 + i, 4).font = Font(name=SANS, size=9.5, bold=True,
                                            color=CHIP[modo][0])
    # La barra de «Movió», que en la página escala contra la matriz que más movió.
    ws.conditional_formatting.add(
        f"F{hdr + 1}:F{ult - 1}",
        DataBarRule(start_type="num", start_value=0, end_type="max", color=ALTO,
                    showValue=True))
    rematar(ws, hdr, ult, len(cols))
    nota(ws, ult, "«Movió» es el cambio máximo de una celda de la utilización como fracción del "
                  "total de U. «Celdas fijadas» son las negativas que quedan fuera del RAS "
                  "—variación de existencias legítima— y vuelven con su valor exacto (Box 11.3). "
                  "Las dos últimas columnas son la consecuencia medida: correr el balanceo por "
                  "separado en cada versión rompe la monotonía en celdas sueltas de A, pero "
                  "nunca en la suma de la columna ni en el multiplicador.")
    return ws


def hoja_datos(wb, d):
    ws = wb.create_sheet("Datos completos")
    f = titulo(ws, 2, "Los dos CSV cruzados, con todas sus columnas",
               "reports/comparacion_dom_total.csv + reports/estado_ras.csv. Las columnas van "
               "con su nombre de origen, para poder rastrear cada cifra hasta el script que la "
               "emite.")
    hdr = f
    for j, col in enumerate(d.columns, 1):
        c = ws.cell(hdr, j, col)
        c.font = Font(name=MONO, size=8.5, color=MUTED)
        c.fill = PatternFill("solid", fgColor=SUNK)
        c.alignment = Alignment(wrap_text=True, vertical="bottom")
        c.border = Border(bottom=hair, top=hair)
        ws.column_dimensions[get_column_letter(j)].width = max(11, min(24, len(col) + 3))
    ws.row_dimensions[hdr].height = 32

    for i, (_, r) in enumerate(d.iterrows()):
        for j, col in enumerate(d.columns, 1):
            v = r[col]
            if isinstance(v, float) and pd.isna(v):
                v = None
            elif hasattr(v, "item"):
                v = v.item()
            c = ws.cell(hdr + 1 + i, j, v)
            es_num = isinstance(v, (int, float)) and not isinstance(v, bool)
            c.font = Font(name=MONO if es_num else SANS, size=9, color=INK)
            c.border = Border(bottom=hair)
            if es_num and not isinstance(v, int):
                c.number_format = '0.000000' if abs(v) < 1e6 else '#,##0'
    ws.auto_filter.ref = f"A{hdr}:{get_column_letter(len(d.columns))}{hdr + len(d)}"
    ws.freeze_panes = ws.cell(hdr + 1, 4)
    ws.sheet_view.showGridLines = False


# ── libro ────────────────────────────────────────────────────────────────────

def main():
    d = cargar()
    d["_o"] = d.pais.map({p: i for i, p in enumerate(PAISES)})
    d = d.sort_values(["_o", "anio", "variante"]).drop(columns="_o").reset_index(drop=True)

    wb = Workbook()
    wb.remove(wb.active)
    hoja_leeme(wb, d)
    hoja_mult(wb, d)
    hoja_coef(wb, d)
    hoja_ras(wb, d)
    hoja_derivaciones(wb)
    hoja_datos(wb, d)
    wb.properties.title = f"Indicadores de las {len(d)} matrices · doméstica vs. total"
    wb.properties.creator = "CEPAL · Reconstrucción de MIP desde COU"

    SALIDA.parent.mkdir(exist_ok=True)
    wb.save(SALIDA)
    print(f"[OK] {SALIDA.relative_to(ROOT)}  ({SALIDA.stat().st_size:,} bytes, "
          f"{len(d)} matrices, {len(wb.sheetnames)} hojas)")


if __name__ == "__main__":
    main()
