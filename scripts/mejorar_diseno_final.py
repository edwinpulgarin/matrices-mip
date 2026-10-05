# -*- coding: utf-8 -*-
"""
Mejora el diseno visual de los libros finales de MIP (output/matrices_finales/**/*.xlsx)
SIN tocar ningun valor de celda, formula ni texto.

Reglas (ver encargo del usuario):
  - Hojas "0a/0b/0c..." (volcado literal de la fuente oficial): NO se tocan en absoluto.
  - Hojas narrativas (Indice, Resumen, Paso a paso, Como auditar, Ejemplo resuelto):
    solo se ajusta la configuracion de impresion (no se tocan fuentes/fills/hipervinculos).
  - Resto de hojas numeradas (proyecto, grillas de datos): se aplica:
      1) Recolorea el relleno del encabezado (que hoy es un azul marino uniforme
         FF17375E) al color de la propia pestana (tabColor), en version solida.
      2) Congela paneles donde falten (todas ya los traen, salvo "N. Balanceo").
      3) Formatos numericos: separador de miles sin decimales para valores
         monetarios grandes; 2 decimales para matrices de coeficientes/Leontief/
         Ghosh/distribucion; porcentaje para "participaciones" (shares).
      4) Bordes finos grises en toda la grilla de datos.
      5) Bandas zebra muy suaves en filas de datos (solo donde no hay ya un
         relleno propio, y nunca donde la hoja ya tiene un heatmap por
         formato condicional).
      6) Configuracion de impresion: horizontal, ajustar a ancho, repetir
         encabezado en cada pagina.

Uso:
    python scripts/mejorar_diseno_final.py --file <ruta.xlsx>      # un solo archivo
    python scripts/mejorar_diseno_final.py --all                   # los 33 libros
    python scripts/mejorar_diseno_final.py --all --dry-run         # solo reporta, no guarda
"""

import argparse
import glob
import re
import sys
import traceback

from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Border, Side
from openpyxl.utils import get_column_letter, column_index_from_string

# ---------------------------------------------------------------------------
# Configuracion / constantes
# ---------------------------------------------------------------------------

ROOT_GLOB = "output/matrices_finales/*/*.xlsx"

NARRATIVE_SHEETS = {
    "Índice", "Resumen", "Paso a paso", "Cómo auditar", "Ejemplo resuelto",
}

ORIGIN_RE = re.compile(r"^0[a-zA-Z]\.")

HEADER_FILL_RGB = "FF17375E"   # azul marino uniforme que usa hoy el pipeline
DEFAULT_TAB_RGB = "FF1F4E79"   # color de marca por si una hoja no trae tabColor

THIN_GRAY = Side(style="thin", color="FFD9D9D9")
THIN_BORDER = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)

ZEBRA_RGB = "FFF7F9FC"  # banda alterna muy suave (azul-gris casi blanco)
ZEBRA_FILL = PatternFill(fill_type="solid", fgColor=ZEBRA_RGB)
NO_FILL_RGBS = {None, "00000000", "00FFFFFF"}

COEF_SHEET_KEYWORDS = ["coeficientes", "distribución", "leontief", "ghosh"]
SHARE_SHEET_KEYWORDS = ["participaci"]

FREEZE_RE = re.compile(r"^([A-Za-z]+)(\d+)$")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def classify_sheet(title):
    if ORIGIN_RE.match(title):
        return "origin"
    if title in NARRATIVE_SHEETS:
        return "narrative"
    return "grid"


def strip_num_prefix(name):
    return re.sub(r"^\d+[a-zA-Z]?\.\s*", "", name).strip().lower()


def get_tab_rgb(ws):
    tc = ws.sheet_properties.tabColor
    rgb = getattr(tc, "rgb", None) if tc is not None else None
    if isinstance(rgb, str) and len(rgb) == 8:
        return rgb
    return DEFAULT_TAB_RGB


def cell_fill_rgb(cell):
    try:
        if cell.fill is not None and cell.fill.patternType == "solid":
            rgb = cell.fill.fgColor.rgb
            if isinstance(rgb, str):
                return rgb
    except Exception:
        pass
    return None


def parse_freeze(ws):
    """Devuelve (fila_datos, col_datos) a partir de ws.freeze_panes, o None."""
    fp = ws.freeze_panes
    if not fp:
        return None
    m = FREEZE_RE.match(str(fp))
    if not m:
        return None
    col_letters, row_str = m.groups()
    return int(row_str), column_index_from_string(col_letters)


def get_cf_ranges(ws):
    """Rangos (min_row, min_col, max_row, max_col) con formato condicional."""
    bounds = []
    try:
        for cf in ws.conditional_formatting:
            try:
                for rng in cf.sqref.ranges:
                    bounds.append((rng.min_row, rng.min_col, rng.max_row, rng.max_col))
            except Exception:
                continue
    except Exception:
        pass
    return bounds


def in_any_range(bounds, r, c):
    for (r1, c1, r2, c2) in bounds:
        if r1 <= r <= r2 and c1 <= c <= c2:
            return True
    return False


def find_codigo_row(ws, max_row, max_search_row=40):
    """Fila donde la columna A vale literalmente 'Código' (encabezado real de tabla)."""
    limit = min(max_row, max_search_row)
    for r in range(1, limit + 1):
        v = ws.cell(row=r, column=1).value
        if isinstance(v, str) and v.strip() == "Código":
            return r
    return None


# ---------------------------------------------------------------------------
# Estilo de hojas "grid" (proyecto, tablas numericas)
# ---------------------------------------------------------------------------

def style_grid_sheet(ws):
    max_row = ws.max_row
    max_col = ws.max_column
    if max_row < 1 or max_col < 1:
        return

    tab_rgb = get_tab_rgb(ws)
    header_fill = PatternFill(fill_type="solid", fgColor=tab_rgb)

    # --- Paso 1: detectar filas de encabezado (para no confundir con la
    # "insignia" PASO N que a veces vive sola en la fila 1) y recolorear
    # TODO relleno FF17375E -> color de la pestana, en toda la hoja.
    header_rows = set()
    for row in ws.iter_rows(min_row=1, max_row=max_row, max_col=max_col):
        for cell in row:
            rgb = cell_fill_rgb(cell)
            if rgb == HEADER_FILL_RGB:
                if cell.column == 1:
                    header_rows.add(cell.row)
                cell.fill = header_fill

    # --- Paso 2: ubicar el techo de la tabla real (fila "Código") y el
    # arranque de datos / columnas de etiqueta, usando freeze_panes si ya
    # existe (fuente de verdad mas confiable) y si no, detectandolo.
    freeze_info = parse_freeze(ws)
    codigo_row = find_codigo_row(ws, max_row)

    if freeze_info is not None:
        data_start_row, data_start_col = freeze_info
        label_col_end = data_start_col - 1
    elif codigo_row is not None:
        data_start_row = codigo_row + 1
        label_col_end = 0
        for c in range(1, max_col + 1):
            v = ws.cell(row=data_start_row, column=c).value
            if isinstance(v, str) or v is None:
                label_col_end = c
            else:
                break
        if label_col_end == 0:
            label_col_end = 1
        # Congelar paneles: esta hoja no lo traia (p.ej. "N. Balanceo").
        freeze_col_letter = get_column_letter(label_col_end + 1)
        ws.freeze_panes = f"{freeze_col_letter}{data_start_row}"
    else:
        # No se pudo identificar una tabla real (no deberia pasar en hojas
        # de proyecto); no forzamos nada mas para no arriesgar el formato.
        data_start_row, label_col_end = None, None

    table_top = codigo_row if codigo_row is not None else (
        data_start_row - 1 if data_start_row else None
    )

    # --- Paso 3: formato de impresion.
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    header_row_end = (data_start_row - 1) if data_start_row else None
    if header_row_end:
        ws.print_title_rows = f"1:{header_row_end}"

    if table_top is None:
        return  # sin tabla detectable: ya aplicamos recolor + impresion, listo.

    # --- Paso 4/5: bordes finos + zebra suave, evitando pisar celdas con
    # relleno propio (ceros grises, resaltados existentes) o con heatmap por
    # formato condicional.
    cf_bounds = get_cf_ranges(ws)
    stripe_index = 0
    prev_was_header = True
    for r in range(table_top, max_row + 1):
        is_header_row = r in header_rows
        if is_header_row:
            prev_was_header = True
        else:
            if prev_was_header:
                stripe_index = 0
            prev_was_header = False
        apply_stripe = (not is_header_row) and (stripe_index % 2 == 1) and not cf_bounds
        for c in range(1, max_col + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = THIN_BORDER
            if apply_stripe and not in_any_range(cf_bounds, r, c):
                rgb = cell_fill_rgb(cell)
                if rgb in NO_FILL_RGBS:
                    cell.fill = ZEBRA_FILL
        if not is_header_row:
            stripe_index += 1

    # --- Paso 6: formatos numericos (solo formatos EXACTOS conocidos, para
    # no tocar columnas de precision especial como 1/q o residuos de
    # balanceo, que ya usan formatos distintos a proposito).
    stripped = strip_num_prefix(ws.title)
    is_coef_sheet = any(k in stripped for k in COEF_SHEET_KEYWORDS)
    is_share_sheet = any(k in stripped for k in SHARE_SHEET_KEYWORDS)
    for row in ws.iter_rows(min_row=table_top, max_row=max_row, max_col=max_col):
        for cell in row:
            fmt = cell.number_format
            if fmt == "#,##0.0":
                cell.number_format = "#,##0"
            elif fmt == "#,##0.0000" and is_coef_sheet:
                cell.number_format = "#,##0.00"
            elif fmt == "0.0000" and is_coef_sheet:
                cell.number_format = "0.00"
            elif fmt == "0.0000" and is_share_sheet:
                cell.number_format = "0.00%"


# ---------------------------------------------------------------------------
# Estilo de hojas narrativas (portada / documento): solo impresion.
# Se deja el contenido, las fuentes, los colores y los hipervinculos intactos.
# ---------------------------------------------------------------------------

def style_narrative_sheet(ws):
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


# ---------------------------------------------------------------------------
# Procesamiento de un libro
# ---------------------------------------------------------------------------

def process_workbook(path, dry_run=False):
    wb = load_workbook(path, data_only=False)
    touched = {"grid": 0, "narrative": 0, "origin": 0}
    for ws in wb.worksheets:
        kind = classify_sheet(ws.title)
        touched[kind] += 1
        if kind == "origin":
            continue
        elif kind == "narrative":
            style_narrative_sheet(ws)
        else:
            style_grid_sheet(ws)
    if not dry_run:
        wb.save(path)
    return touched


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="Procesar un solo archivo .xlsx")
    ap.add_argument("--all", action="store_true", help="Procesar todos los libros finales")
    ap.add_argument("--dry-run", action="store_true", help="No guardar, solo reportar")
    args = ap.parse_args()

    if args.file:
        files = [args.file]
    elif args.all:
        files = sorted(f for f in glob.glob(ROOT_GLOB) if "~$" not in f)
    else:
        print("Usa --file <ruta> o --all")
        sys.exit(1)

    ok, failed, locked = [], [], []
    for f in files:
        try:
            touched = process_workbook(f, dry_run=args.dry_run)
            ok.append(f)
            print(f"OK  {f}  (grid={touched['grid']}, narrativas={touched['narrative']}, origen={touched['origin']})")
        except PermissionError as e:
            locked.append(f)
            print(f"BLOQUEADO (probablemente abierto en Excel): {f} -> {e}")
        except Exception as e:
            failed.append(f)
            print(f"ERROR {f}: {e}")
            traceback.print_exc()

    print()
    print(f"Total: {len(files)}  OK: {len(ok)}  Bloqueados: {len(locked)}  Fallidos: {len(failed)}")
    if locked:
        print("Bloqueados:", locked)
    if failed:
        print("Fallidos:", failed)


if __name__ == "__main__":
    main()
