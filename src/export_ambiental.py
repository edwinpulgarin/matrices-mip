"""
Libro Excel de la extensión ambiental, con los cálculos en FÓRMULAS vivas.

Insumos pegados (amarillo): emisiones de la fuente, x, f, Y de la MIP y L.
Todo lo demás —ε, m, huella, cierre— es fórmula de Excel, y la hoja
«0. Verificación» lo contrasta con el motor en Python (`src/ambiental.py`).

Un mismo constructor sirve a todos los países: lo que cambia es la fuente de
las emisiones y la clasificación de los sectores (las 61 actividades del DANE
en Colombia; los grupos de actividad que la OCDE publica en el resto, a los que
se agrega la MIP).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as gcl
from openpyxl.worksheet.formula import ArrayFormula

from . import export_libro as ex
from . import export_trazas

NUM, COEF = "#,##0.0", "0.0000"
R0 = 5


def construir(ruta: Path, *, titulo: str, subtitulo: str, keys, codes: dict, names: dict,
              x, f, Y, L, ext, emis_cols: list, e_formula, hog: dict | None,
              unidad_x: str, x_en_millones: float, fuente: str, metodo: list,
              puente=None, nota_e: str = "", etiqueta_e: str = "e — GEI (Gg CO2eq)", trazas: dict | None = None) -> Path:
    """`emis_cols`: lista de (encabezado, valores np.array, valor_hogares|None, es_total_dane).
    `e_formula(r, col)`: fórmula de e para la fila r, con `col[encabezado]` = letra de columna.
    `x_en_millones`: cuántos millones de unidad monetaria vale una unidad de x
    (1000 si x está en miles de millones; 1 si está en millones)."""
    n = len(keys)
    RF = R0 + n - 1
    rt = RF + 1
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    F = ex.FUENTE
    ENT = Font(name=F, bold=True, color="FFFFFF", size=10)
    NORM = Font(name=F, size=10)
    NEG = Font(name=F, size=10, bold=True)
    NOTA = ex.NOTA
    TITF = Font(name=F, bold=True, size=14, color=ex.AZUL)
    FH, FT = ex.FH, ex.FTOT
    PEGADO = PatternFill("solid", fgColor="FFF2CC")

    def enc(ws, r, c, t, ancho=None):
        cell = ws.cell(r, c, t)
        cell.font, cell.fill = ENT, FH
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        if ancho:
            ws.column_dimensions[gcl(c)].width = ancho
        return cell

    def tit(ws, t, sub):
        ws.sheet_view.showGridLines = False
        ws.cell(1, 1, t).font = TITF
        ws.cell(2, 1, sub).font = NOTA

    def idcols(ws, i, k):
        ws.cell(R0 + i, 1, codes[k]).font = NEG
        ws.cell(R0 + i, 2, names[k]).font = NORM

    Ycols = list(Y.columns)
    ny = len(Ycols)

    # ── MIP (insumos) ───────────────────────────────────────────────────────
    wm = wb.create_sheet("MIP (insumos)")
    tit(wm, "Insumos tomados de la MIP publicada",
        f"{unidad_x}. En amarillo: dato pegado, no fórmula.")
    for j, t in enumerate(["Código", "Sector", "x — producción", "f — demanda final"] + [str(c) for c in Ycols]):
        enc(wm, R0 - 1, 1 + j, t, 14)
    wm.column_dimensions["B"].width = 58
    for i, k in enumerate(keys):
        idcols(wm, i, k)
        for j, v in enumerate([x[k], f[k]] + [Y.loc[k, c] for c in Ycols]):
            c = wm.cell(R0 + i, 3 + j, float(v)); c.number_format = NUM; c.fill = PEGADO; c.font = NORM
    wm.cell(rt, 2, "Total").font = NEG
    for j in range(2 + ny):
        col = gcl(3 + j)
        c = wm.cell(rt, 3 + j, f"=SUM({col}{R0}:{col}{RF})"); c.number_format = NUM; c.font = NEG; c.fill = FT
    wm.freeze_panes = "C5"

    # ── L ───────────────────────────────────────────────────────────────────
    wl = wb.create_sheet("L (Leontief)")
    tit(wl, "L = (I − A)⁻¹ de la MIP publicada",
        "Adimensional. Fila i = sector que provee; columna j = sector cuya demanda final sube.")
    for j, k in enumerate(keys):
        enc(wl, R0 - 1, 2 + j, codes[k], 9)
    wl.column_dimensions["A"].width = 12
    Lm = L.reindex(index=keys, columns=keys).to_numpy()
    for i, k in enumerate(keys):
        wl.cell(R0 + i, 1, codes[k]).font = NEG
        for j in range(n):
            c = wl.cell(R0 + i, 2 + j, float(Lm[i, j])); c.number_format = COEF; c.font = NORM; c.fill = PEGADO
    wl.freeze_panes = "B5"

    # ── 1. Emisiones ────────────────────────────────────────────────────────
    w1 = wb.create_sheet("1. Emisiones")
    tit(w1, "e — emisiones de gases de efecto invernadero por sector (Gg de CO2 equivalente)",
        "En amarillo: dato pegado de la fuente.")
    heads = [h for h, *_ in emis_cols]
    col = {h: gcl(3 + j) for j, h in enumerate(heads)}
    ce = 3 + len(heads)          # columna de e
    for j, t in enumerate(["Código", "Sector"] + heads + [etiqueta_e]):
        enc(w1, R0 - 1, 1 + j, t, 16)
    w1.column_dimensions["B"].width = 58
    for i, k in enumerate(keys):
        idcols(w1, i, k)
        for j, (h, vals, hv, _) in enumerate(emis_cols):
            c = w1.cell(R0 + i, 3 + j, float(vals[i])); c.number_format = NUM; c.fill = PEGADO; c.font = NORM
        c = w1.cell(R0 + i, ce, e_formula(R0 + i, col)); c.number_format = NUM; c.font = NEG
    w1.cell(rt, 2, "Total sectores").font = NEG
    for j in range(len(heads) + 1):
        cl = gcl(3 + j)
        c = w1.cell(rt, 3 + j, f"=SUM({cl}{R0}:{cl}{RF})"); c.number_format = NUM; c.font = NEG; c.fill = FT
    tiene_hog = hog is not None
    fila_nota = rt + 2
    if tiene_hog:
        w1.cell(rt + 1, 2, "Hogares (combustión directa)").font = NORM
        for j, (h, vals, hv, _) in enumerate(emis_cols):
            c = w1.cell(rt + 1, 3 + j, float(hv or 0)); c.number_format = NUM; c.fill = PEGADO; c.font = NORM
        c = w1.cell(rt + 1, ce, e_formula(rt + 1, col)); c.number_format = NUM; c.font = NEG
        w1.cell(rt + 2, 2, "Total economía (sectores + hogares)").font = NEG
        for j in range(len(heads) + 1):
            cl = gcl(3 + j)
            c = w1.cell(rt + 2, 3 + j, f"={cl}{rt}+{cl}{rt+1}"); c.number_format = NUM; c.font = NEG; c.fill = FT
        fila_nota = rt + 4
    if nota_e:
        w1.cell(fila_nota, 1, nota_e).font = NOTA
    w1.freeze_panes = "C5"
    CE = gcl(ce)

    # ── 2. Intensidades ──────────────────────────────────────────────────────
    w2 = wb.create_sheet("2. Intensidades")
    tit(w2, "ε = e / x — intensidad directa de emisión",
        "Toneladas de CO2eq por millón de unidades monetarias producidas.")
    for j, t in enumerate(["Código", "Sector", "e — Gg CO2eq", "x", "ε — t CO2eq / millón"]):
        enc(w2, R0 - 1, 1 + j, t, 18)
    w2.column_dimensions["B"].width = 58
    k_t = 1000.0 / x_en_millones     # Gg / x  ->  t por millón
    for i, k in enumerate(keys):
        r = R0 + i
        idcols(w2, i, k)
        c = w2.cell(r, 3, f"='1. Emisiones'!{CE}{r}"); c.number_format = NUM; c.font = NORM
        c = w2.cell(r, 4, f"='MIP (insumos)'!C{r}"); c.number_format = NUM; c.font = NORM
        c = w2.cell(r, 5, f"=IF(D{r}=0,0,C{r}/D{r}*{k_t!r})"); c.number_format = "0.000000"; c.font = NEG
    w2.cell(rt, 2, "Total economía (sin hogares)").font = NEG
    c = w2.cell(rt, 3, f"=SUM(C{R0}:C{RF})"); c.number_format = NUM; c.font = NEG; c.fill = FT
    c = w2.cell(rt, 4, f"=SUM(D{R0}:D{RF})"); c.number_format = NUM; c.font = NEG; c.fill = FT
    c = w2.cell(rt, 5, f"=C{rt}/D{rt}*{k_t!r}"); c.number_format = "0.000000"; c.font = NEG; c.fill = FT
    w2.freeze_panes = "C5"
    EPS = f"'2. Intensidades'!$E${R0}:$E${RF}"

    # ── 3. Multiplicadores ───────────────────────────────────────────────────
    w3 = wb.create_sheet("3. Multiplicadores")
    tit(w3, "m = ε′·L — multiplicador ambiental",
        "t de CO2eq, directas e indirectas, que provoca UN millón de demanda final del sector (producción doméstica).")
    for j, t in enumerate(["Código", "Sector", "ε — directa", "m — total (directa + indirecta)", "Parte directa",
                           "Parte indirecta", "Directa / total", "Posición (1 = mayor)", "Mult. producción (Σ col. L)"]):
        enc(w3, R0 - 1, 1 + j, t, 17)
    w3.column_dimensions["B"].width = 58
    for i, k in enumerate(keys):
        r = R0 + i
        idcols(w3, i, k)
        colL = gcl(2 + i)
        c = w3.cell(r, 3, f"='2. Intensidades'!E{r}"); c.number_format = "0.000000"; c.font = NORM
        c = w3.cell(r, 4, f"=SUMPRODUCT({EPS},'L (Leontief)'!{colL}${R0}:{colL}${RF})")
        c.number_format = "0.000000"; c.font = NEG
        c = w3.cell(r, 5, f"=C{r}"); c.number_format = "0.000000"; c.font = NORM
        c = w3.cell(r, 6, f"=D{r}-C{r}"); c.number_format = "0.000000"; c.font = NORM
        c = w3.cell(r, 7, f"=IF(D{r}=0,0,C{r}/D{r})"); c.number_format = "0.0%"; c.font = NORM
        c = w3.cell(r, 8, f"=RANK(D{r},$D${R0}:$D${RF})+COUNTIF($D${R0}:D{r},D{r})-1"); c.font = NORM
        c = w3.cell(r, 9, f"=SUM('L (Leontief)'!{colL}${R0}:{colL}${RF})"); c.number_format = COEF; c.font = NORM
    w3.freeze_panes = "C5"
    M_RNG = f"'3. Multiplicadores'!$D${R0}:$D${RF}"

    # ── 4. Huella ────────────────────────────────────────────────────────────
    w4 = wb.create_sheet("4. Huella demanda final")
    tit(w4, "h = m · f — emisiones que provoca la demanda final de cada sector",
        "Gg de CO2eq. Huella TERRITORIAL: emisiones dentro del país por atender la demanda final con producción doméstica.")
    for j, t in enumerate(["Código", "Sector", "f — demanda final", "h = m·f — Gg CO2eq"] + [str(c) for c in Ycols] + ["Parte del total"]):
        enc(w4, R0 - 1, 1 + j, t, 17)
    w4.column_dimensions["B"].width = 58
    k_h = x_en_millones / 1000.0      # m (t/millón) × f (unid.) -> Gg
    for i, k in enumerate(keys):
        r = R0 + i
        idcols(w4, i, k)
        c = w4.cell(r, 3, f"='MIP (insumos)'!D{r}"); c.number_format = NUM; c.font = NORM
        c = w4.cell(r, 4, f"='3. Multiplicadores'!D{r}*C{r}*{k_h!r}"); c.number_format = NUM; c.font = NEG
        for j in range(ny):
            colY = gcl(5 + j)
            c = w4.cell(r, 5 + j, f"='3. Multiplicadores'!$D{r}*'MIP (insumos)'!{colY}{r}*{k_h!r}")
            c.number_format = NUM; c.font = NORM
        c = w4.cell(r, 5 + ny, f"=D{r}/D${rt}"); c.number_format = "0.0%"; c.font = NORM
    w4.cell(rt, 2, "Total (sectores)").font = NEG
    for j in range(2 + ny):
        cl = gcl(3 + j)
        c = w4.cell(rt, 3 + j, f"=SUM({cl}{R0}:{cl}{RF})"); c.number_format = NUM; c.font = NEG; c.fill = FT
    r_c = rt + 2
    if tiene_hog:
        w4.cell(rt + 1, 2, "Hogares (combustión directa, fuera de la MIP)").font = NORM
        c = w4.cell(rt + 1, 4, f"='1. Emisiones'!{CE}{rt+1}"); c.number_format = NUM; c.font = NORM
        w4.cell(rt + 2, 2, "Emisiones totales de la economía").font = NEG
        c = w4.cell(rt + 2, 4, f"=D{rt}+D{rt+1}"); c.number_format = NUM; c.font = NEG; c.fill = FT
        r_c = rt + 4
    w4.cell(r_c, 2, "Cierre: Σ h − Σ e  (tiene que dar 0)").font = NEG
    c = w4.cell(r_c, 4, f"=D{rt}-'1. Emisiones'!{CE}{rt}"); c.number_format = "0.00E+00"; c.font = NEG
    w4.freeze_panes = "C5"

    # ── 5-7. Trazabilidad: puente, reparto y fuente oficial ──────────────────
    chequeos = []
    if trazas is not None:
        chequeos = export_trazas.escribir(wb, trazas, keys, rt, CE, tiene_hog, enc, tit, PEGADO, NORM, NEG, NOTA, FT)
        chequeos.append(export_trazas.escribir_correspondencia(wb, trazas, keys, names, rt, CE, tiene_hog,
                                                               enc, tit, NORM, NEG, NOTA, FT))

    # ── Resumen ──────────────────────────────────────────────────────────────
    ws = wb.create_sheet("Resumen", 0)
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 62
    ws.column_dimensions["C"].width = 20
    ws.column_dimensions["D"].width = 52
    ws.cell(2, 2, titulo).font = Font(name=F, bold=True, size=22, color=ex.AZUL)
    ws.cell(3, 2, subtitulo).font = Font(name=F, size=11, color=ex.AZUL2)

    def cab_sec(r, t):
        for c in (2, 3, 4):
            ws.cell(r, c).fill = FH
        ws.cell(r, 2, t).font = ENT
    cab_sec(5, "CIFRAS DEL AÑO")
    filas = [("Emisiones de los sectores (GEI)", f"='1. Emisiones'!{CE}{rt}", NUM, "Gg CO2eq")]
    if tiene_hog:
        filas += [("Emisiones de los hogares (combustión directa)", f"='1. Emisiones'!{CE}{rt+1}", NUM, "Gg CO2eq"),
                  ("Emisiones totales de la economía", "=C6+C7", NUM, "Gg CO2eq")]
    filas += [
        ("Intensidad media de la economía", f"='2. Intensidades'!E{rt}", "0.0000", "t CO2eq por millón de unidades monetarias"),
        ("Multiplicador ambiental medio", f"=AVERAGE({M_RNG})", "0.0000", "t CO2eq por millón de demanda final"),
        ("   mínimo", f"=MIN({M_RNG})", "0.0000", ""),
        ("   máximo", f"=MAX({M_RNG})", "0.0000", ""),
        ("Parte indirecta del multiplicador, en promedio", f"=1-AVERAGE('3. Multiplicadores'!G{R0}:G{RF})", "0.0%",
         "lo que el sector emite por lo que compra"),
        ("Cierre Σ(m·f) − Σ e", f"='4. Huella demanda final'!D{r_c}", "0.00E+00", "tiene que dar 0"),
    ]
    r = 6
    for etq, fx, fmt, nota in filas:
        ws.cell(r, 2, etq).font = ex.CELDAB
        c = ws.cell(r, 3, fx); c.number_format = fmt; c.font = Font(name=F, bold=True, size=11, color=ex.AZUL)
        c.alignment = Alignment(horizontal="right")
        ws.cell(r, 4, nota).font = NOTA
        r += 1
    r += 1
    ntop = min(15, n)
    cab_sec(r, f"LOS {ntop} SECTORES CUYA DEMANDA FINAL MÁS EMISIONES PROVOCA POR UNIDAD")
    r += 1
    for j, t in enumerate(["Sector", "m (t CO2eq / millón)", "Intensidad directa ε"]):
        enc(ws, r, 2 + j, t)
    r += 1
    r_top = r
    for kk in range(1, ntop + 1):
        pos = f"MATCH({kk},'3. Multiplicadores'!$H${R0}:$H${RF},0)"
        ws.cell(r, 2).value = f"=INDEX('3. Multiplicadores'!$B${R0}:$B${RF},{pos})"
        c = ws.cell(r, 3, f"=INDEX({M_RNG},{pos})"); c.number_format = "0.0000"
        c = ws.cell(r, 4, f"=INDEX('3. Multiplicadores'!$C${R0}:$C${RF},{pos})"); c.number_format = "0.000000"
        for cc in (2, 3, 4):
            ws.cell(r, cc).font = ex.CELDA
        r += 1
    r += 1
    ws.cell(r, 2, "Lectura: m mide cuánto CO2eq se emite en TODA la cadena doméstica por cada millón que el país "
                  "demande de ese sector; ε sólo cuenta lo que el sector emite él mismo.").font = NOTA
    r += 2
    ws.cell(r, 2, f"Fuente: {fuente}").font = NOTA

    # ── Método y límites ─────────────────────────────────────────────────────
    wmm = wb.create_sheet("Método y límites", 1)
    wmm.sheet_view.showGridLines = False
    wmm.column_dimensions["A"].width = 3
    wmm.column_dimensions["B"].width = 34
    wmm.column_dimensions["C"].width = 110
    wmm.cell(2, 2, "Método y límites").font = Font(name=F, bold=True, size=18, color=ex.AZUL)
    for i, (a, b) in enumerate(metodo):
        wmm.cell(4 + i, 2, a).font = ex.CELDAB
        c = wmm.cell(4 + i, 3, b); c.font = ex.CELDA
        c.alignment = Alignment(wrap_text=True, vertical="top")
        wmm.row_dimensions[4 + i].height = 15 * max(2, 1 + len(b) // 105)

    # ── Puente (si la MIP se agregó) ─────────────────────────────────────────
    orden = ["Resumen", "Método y límites"] + ([export_trazas.HC] if trazas is not None else []) + [
        "1. Emisiones", "2. Intensidades", "3. Multiplicadores", "4. Huella demanda final"]
    if trazas is not None:
        orden += [export_trazas.HP, export_trazas.HR, export_trazas.HF]
    if puente is not None:
        wp = wb.create_sheet("Puente MIP → sectores")
        tit(wp, "Qué industrias de la MIP componen cada sector",
            "La MIP se agregó (suma exacta de flujos) a la clasificación en que la fuente publica las emisiones.")
        for j, t in enumerate(["Código industria MIP", "Industria MIP", "Sector de la cuenta ambiental", "x de la industria"]):
            enc(wp, 4, 1 + j, t, 30)
        wp.column_dimensions["B"].width = 60
        wp.column_dimensions["C"].width = 60
        for i, (a, b, cs, xv) in enumerate(puente):
            wp.cell(5 + i, 1, a).font = NORM
            wp.cell(5 + i, 2, b).font = NORM
            wp.cell(5 + i, 3, cs).font = NORM
            c = wp.cell(5 + i, 4, float(xv)); c.number_format = NUM; c.font = NORM
        wp.freeze_panes = "A5"
        orden.append("Puente MIP → sectores")
    orden += ["MIP (insumos)", "L (Leontief)"]

    # ── 0. Verificación ──────────────────────────────────────────────────────
    wv = wb.create_sheet("0. Verificación")
    tit(wv, "Verificación — fórmulas de Excel contra el motor en Python",
        "Los valores de Python se pegan como control. Diferencia máxima celda a celda.")
    for j, t in enumerate(["Magnitud", "Dif. máxima |Excel − Python|", "Resultado"]):
        enc(wv, 4, 1 + j, t, 30)
    ctrl = wb.create_sheet("_control_python")
    ctrl.sheet_state = "hidden"
    series = [("ε", ext.eps.reindex(keys).to_numpy() * k_t, "'2. Intensidades'", "E"),
              ("m", ext.m.reindex(keys).to_numpy() * k_t, "'3. Multiplicadores'", "D"),
              ("h", ext.h.reindex(keys).to_numpy() * k_h * k_t, "'4. Huella demanda final'", "D")]
    for j, (nombre, arr, hoja, colx) in enumerate(series):
        for i in range(n):
            ctrl.cell(1 + i, 1 + j, float(arr[i]))
        r = 5 + j
        wv.cell(r, 1, nombre).font = ex.CELDAB
        cl = gcl(1 + j)
        wv[f"B{r}"] = ArrayFormula(f"B{r}", f"=MAX(ABS({hoja}!{colx}{R0}:{colx}{RF}-_control_python!{cl}1:{cl}{n}))")
        wv.cell(r, 3, f'=IF(B{r}<0.000001*MAX(1,MAX(ABS(_control_python!{cl}1:{cl}{n}))),"OK","REVISAR")').font = Font(
            name=F, bold=True, color="2E7D32")
        wv[f"C{r}"] = ArrayFormula(f"C{r}", f'=IF(B{r}<0.000001*MAX(1,MAX(ABS(_control_python!{cl}1:{cl}{n}))),"OK","REVISAR")')
    # controles de trazabilidad: diferencias que tienen que dar 0 (tolerancia 0.01 Gg por redondeo de la fuente)
    for j, (nombre, rango, tol) in enumerate(chequeos):
        r = 8 + j
        wv.cell(r, 1, nombre).font = ex.CELDAB
        wv[f"B{r}"] = ArrayFormula(f"B{r}", f"=MAX(ABS({rango}))")
        wv[f"C{r}"] = f'=IF(B{r}<{tol},"OK","REVISAR")'
        wv.cell(r, 3).font = Font(name=F, bold=True, color="2E7D32")
    if chequeos:
        wv.cell(9 + len(chequeos), 1, "Filas 5-7: fórmulas del libro contra el motor en Python. Filas siguientes: la cadena "
                                      "fuente oficial → puente → reparto → e, celda a celda, con fórmulas del libro.").font = NOTA
    orden += ["0. Verificación", "_control_python"]
    wb._sheets = [wb[s] for s in orden]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    wb.save(ruta)
    return ruta, r_top, rt
