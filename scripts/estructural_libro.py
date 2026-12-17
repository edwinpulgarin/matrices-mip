"""
Libro Excel del análisis estructural por país (valores, sin fórmulas huérfanas).

    py -3 scripts/estructural_libro.py [pais ...]

Lee reports/estructural/_cache.pkl (scripts/estructural.py) y escribe reports/estructural/Estructural_{Pais}_{anio}.xlsx
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import estructural as E  # noqa: E402

AZUL = "1F4E78"
ENC = PatternFill("solid", fgColor=AZUL)
SUAVE = PatternFill("solid", fgColor="DDEBF7")
CLAVE = PatternFill("solid", fgColor="FCE4D6")
B = Font(bold=True)
BL = Font(bold=True, color="FFFFFF")
FINO = Border(bottom=Side(style="thin", color="BFBFBF"))
TIPO_COLOR = {"Clave": "F8CBAD", "Impulsor (atrás)": "BDD7EE", "Base (adelante)": "C6E0B4", "Independiente": "EDEDED"}

# (columna del DataFrame, encabezado, formato, ancho)
COLS = [
    ("codigo", "Código", "@", 10), ("actividad", "Actividad", "@", 46),
    ("tipo", "Tipología (BL, FL Ghosh)", "@", 18),
    ("peso_pib", "Peso en el PIB (VAB)", "0.00%", 11), ("peso_x", "Peso en la producción", "0.00%", 11),
    ("peso_export", "Peso en las exportaciones", "0.00%", 12), ("orient_export", "Exportaciones / producción", "0.0%", 12),
    ("va_x", "VAB / producción", "0.0%", 10),
    ("BL", "BL Rasmussen (atrás)", "0.000", 10), ("FL_ghosh", "FL Ghosh (adelante)", "0.000", 10),
    ("FL", "FL Leontief (adelante, clásico)", "0.000", 11), ("CV_atras", "Coef. variación (atrás)", "0.00", 10),
    ("CW_atras", "Chenery-Watanabe atrás", "0.000", 11), ("CW_adelante", "Chenery-Watanabe adelante", "0.000", 11),
    ("tipo_CW", "Tipología Chenery-Watanabe", "@", 18),
    ("mult_prod", "Multiplicador de producción", "0.000", 11), ("mult_directo", "  directo", "0.000", 9),
    ("mult_indirecto", "  indirecto", "0.000", 9), ("mult_ghosh", "Multiplicador de Ghosh", "0.000", 10),
    ("m_dir", "Insumo importado / producción", "0.0%", 11), ("m_ci", "Importado / consumo intermedio", "0.0%", 11),
    ("m_tot", "Contenido importado total", "0.0%", 11), ("v_tot", "Contenido de VA doméstico total", "0.0%", 11),
    ("t_tot", "Contenido de impuestos total", "0.0%", 10),
]
COLS_EMP = [("empleo", "Empleo", "#,##0", 12), ("l_dir", "Empleo directo por millón", "0.000", 11),
            ("e_tot", "Empleo total por millón", "0.000", 11), ("mult_empleo", "Multiplicador de empleo (tipo I)", "0.00", 11),
            ("empleo_sostenido", "Empleo sostenido por la demanda final", "#,##0", 13)]
COLS_NIV = [("x", "Producción", "#,##0", 13), ("va", "VAB", "#,##0", 13), ("zm", "Insumos importados", "#,##0", 13),
            ("ex", "Exportaciones", "#,##0", 13), ("f", "Demanda final", "#,##0", 13)]


def _titulo(ws, txt, sub=""):
    ws["A1"] = txt
    ws["A1"].font = Font(bold=True, size=14, color=AZUL)
    if sub:
        ws["A2"] = sub
        ws["A2"].font = Font(italic=True, color="595959")


def _tabla(ws, df, cols, fila=4, col=1, filtro=True, congelar=True):
    for j, (_, h, _, w) in enumerate(cols):
        c = ws.cell(fila, col + j, h)
        c.fill, c.font = ENC, BL
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(col + j)].width = w
    ws.row_dimensions[fila].height = 45
    for i, (_, r) in enumerate(df.iterrows(), 1):
        for j, (k, _, fmt, _) in enumerate(cols):
            v = r[k]
            if isinstance(v, (float, np.floating)) and not np.isfinite(v):
                v = None
            c = ws.cell(fila + i, col + j, v.item() if isinstance(v, np.generic) else v)
            c.number_format = fmt
            if k == "tipo" and v in TIPO_COLOR:
                c.fill = PatternFill("solid", fgColor=TIPO_COLOR[v])
    if filtro:
        ws.auto_filter.ref = f"{get_column_letter(col)}{fila}:{get_column_letter(col + len(cols) - 1)}{fila + len(df)}"
    if congelar:
        ws.freeze_panes = ws.cell(fila + 1, col + 2)
    return fila + len(df)


def _escala(ws, col_letra, f0, f1, invertir=False):
    a, b = ("F8696B", "63BE7B") if invertir else ("FFFFFF", "5B9BD5")
    ws.conditional_formatting.add(f"{col_letra}{f0}:{col_letra}{f1}",
                                  ColorScaleRule(start_type="min", start_color=a, end_type="max", end_color=b))


def _hoja_notas(wb, r):
    P, t, ctrl = r["P"], r["tot"], r["ctrl"]
    ws = wb.active
    ws.title = "Índice y notas"
    _titulo(ws, f"Análisis estructural y multiplicadores · {P['nombre']} {P['anio']}",
            f"MIP industria × industria, precios básicos, doméstica ({t['n']} actividades). Fuente: matrices/{P['pais']}/{P['libro']}")
    filas = [
        ("Hojas", ""),
        ("Resumen", "Cifras agregadas, distribución por tipología y los diez primeros sectores en cada indicador."),
        ("Sectores", "Todos los sectores con todos los indicadores (filtrable). Es la hoja de referencia."),
        ("Tipología", "Cuadrantes de Rasmussen: BL (hacia atrás, Leontief) contra FL (hacia adelante, Ghosh)."),
        ("Insumos importados", "Dependencia de importaciones: directa, sobre el consumo intermedio y total (directa + indirecta)."),
        ("Demanda final", "Producción, valor agregado, importaciones y empleo que activa cada componente de la demanda final."),
        ("Niveles", f"Valores absolutos en millones de {P['moneda']} corrientes."),
        ("L Leontief / G Ghosh", "Matrices inversas completas."),
        ("Aperturas (más abajo)", "Remuneraciones por sexo y área, consumo de los hogares por grupo de ingreso, grupos de ingreso, multiplicadores tipo II y matriz ampliada."),
        ("", ""),
        ("Definiciones", ""),
        ("A, L", "A = Z·x̂⁻¹ (coeficientes técnicos domésticos);  L = (I − A)⁻¹ (Leontief)."),
        ("B, G", "B = x̂⁻¹·Z (coeficientes de distribución);  G = (I − B)⁻¹ (Ghosh)."),
        ("Multiplicador de producción", "Σᵢ Lᵢⱼ: producción total de la economía por una unidad de demanda final de j = 1 (inicial) + Σᵢ Aᵢⱼ (directo) + resto (indirecto)."),
        ("Multiplicador de Ghosh", "Σₖ Gⱼₖ: producción total que habilita una unidad de insumo primario (VAB, impuestos, importaciones) en j."),
        ("BL", "Encadenamiento hacia atrás de Rasmussen: (Σᵢ Lᵢⱼ / n) / (Σ L / n²). Mayor que 1 = arrastra más que el promedio."),
        ("FL Ghosh", "Encadenamiento hacia adelante con la inversa de Ghosh: (Σₖ Gⱼₖ / n) / (Σ G / n²). Es la versión recomendada (Miller y Blair 2009, §12.2); la FL con Leontief se incluye como referencia clásica."),
        ("Tipología", "Clave: BL ≥ 1 y FL ≥ 1 · Impulsor: sólo BL ≥ 1 · Base: sólo FL ≥ 1 · Independiente: ambos < 1."),
        ("Coef. de variación", "Dispersión de la columna de L: alto = el arrastre se concentra en pocos proveedores. Sólo comparable dentro del país."),
        ("Chenery-Watanabe", "Atrás = consumo intermedio doméstico / producción; adelante = ventas intermedias / producción. Umbral 0,5."),
        ("Contenido importado total", "(m'L)ⱼ con mⱼ = insumos importados / producción: importaciones directas e indirectas por unidad de demanda final de j."),
        ("Contenido de VA doméstico", "(v'L)ⱼ. Cumple VA + importado + impuestos = 1 para cada sector (identidad de columna)."),
        ("Empleo", "lⱼ = empleo / producción (por millón de moneda nacional, no comparable entre países); eⱼ = (l'L)ⱼ; multiplicador tipo I = eⱼ / lⱼ. El empleo tipo II está en la hoja «Multiplicadores tipo II»."),
        ("Rankings", f"Los rankings del Resumen excluyen los sectores con menos de {E.UMBRAL_X:.1%} de la producción; la hoja Sectores los trae todos."),
        ("", ""),
        ("Empleo: fuente", r["fuente_emp"]),
        ("", ""),
        ("Controles", ""),
    ] + [(k, f"{v:.2e}") for k, v in ctrl.items()]
    if ctrl.get("columna", 0) > 1e-6:
        filas.append(("Nota sobre el control de columna",
                      "El libro de origen trae un residuo de columna en pocas actividades (ajuste del RAS sobre las columnas de U, "
                      "preexistente y documentado en el libro). Afecta en esa medida a VA + importado + impuestos = 1 y al control de Ghosh; "
                      "el total de la economía cierra."))
    import empleo_multiplicadores as em
    for (pais, cod), txt in em.AVISOS.items():
        if pais == r["clave"]:
            filas.append((f"Aviso · {cod}", txt))
    for i, (a, b) in enumerate(filas, 4):
        ws.cell(i, 1, a).font = B if not b or a in ("Hojas", "Definiciones", "Controles") else Font()
        if a in ("Hojas", "Definiciones", "Controles"):
            ws.cell(i, 1).font = Font(bold=True, color=AZUL, size=12)
        c = ws.cell(i, 2, b)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 120


def _hoja_resumen(wb, r):
    P, T, t = r["P"], r["T"], r["tot"]
    ws = wb.create_sheet("Resumen")
    _titulo(ws, f"Resumen · {P['nombre']} {P['anio']}")
    agg = [("Actividades", t["n"], "0"), ("Multiplicador de producción medio", t["mult_medio"], "0.000"),
           ("Multiplicador ponderado por la demanda final", t["mult_pond"], "0.000"),
           ("Multiplicador de Ghosh medio", t["ghosh_medio"], "0.000"),
           ("Insumos importados / consumo intermedio total", t["zm"] / (t["zm"] + t["ci_dom"]), "0.0%"),
           ("Contenido importado de la demanda final", t["m_tot_pond"], "0.0%"),
           ("Exportaciones / producción", t["ex"] / t["x"], "0.0%"),
           ("VAB / producción", t["va"] / t["x"], "0.0%")]
    if np.isfinite(t["empleo"]):
        agg.append(("Empleo total", t["empleo"], "#,##0"))
    for i, (a, v, fmt) in enumerate(agg, 3):
        ws.cell(i, 2, a)
        ws.cell(i, 3, float(v)).number_format = fmt
    # tipología
    f0 = 3
    for j, h in enumerate(["Tipología", "Sectores", "% producción", "% PIB"]):
        ws.cell(f0, 7 + j, h).font = B
    for i, tp in enumerate(TIPO_COLOR, 1):
        s = T[T.tipo == tp]
        ws.cell(f0 + i, 7, tp).fill = PatternFill("solid", fgColor=TIPO_COLOR[tp])
        ws.cell(f0 + i, 8, len(s))
        ws.cell(f0 + i, 9, float(s.peso_x.sum())).number_format = "0.0%"
        ws.cell(f0 + i, 10, float(s.peso_pib.sum())).number_format = "0.0%"
    # rankings
    rel = T[T.relevante]
    rk = [("peso_pib", "Mayor peso en el PIB", "0.0%", T), ("peso_export", "Mayor peso en las exportaciones", "0.0%", T),
          ("mult_prod", "Mayor multiplicador de producción", "0.000", rel),
          ("mult_ghosh", "Mayor multiplicador de Ghosh", "0.000", rel),
          ("BL", "Mayor encadenamiento hacia atrás (BL)", "0.000", rel),
          ("FL_ghosh", "Mayor encadenamiento hacia adelante (FL Ghosh)", "0.000", rel),
          ("m_tot", "Mayor contenido importado total", "0.0%", rel), ("orient_export", "Mayor orientación exportadora", "0.0%", rel)]
    if "e_tot" in T:
        rk.append(("e_tot", "Mayor empleo total por millón", "0.00", rel[~rel.actividad.str.contains(
            r"hogares|doméstic|domésticos", case=False)]))
    fila = 15
    for k, (col, tit, fmt, base) in enumerate(rk):
        c0 = 1 + (k % 2) * 5
        if k % 2 == 0 and k:
            fila += 13
        ws.cell(fila, c0, tit).font = Font(bold=True, color=AZUL)
        top = base.nlargest(10, col)
        for i, (_, s) in enumerate(top.iterrows(), 1):
            ws.cell(fila + i, c0, i)
            ws.cell(fila + i, c0 + 1, f"{s.codigo} · {s.actividad}"[:80])
            ws.cell(fila + i, c0 + 2, float(s[col])).number_format = fmt
    for col, w in zip("ABCDEFGHIJ", (4, 62, 12, 3, 3, 4, 62, 12, 12, 12)):
        ws.column_dimensions[col].width = w


def _hoja_sectores(wb, r):
    T = r["T"]
    ws = wb.create_sheet("Sectores")
    cols = COLS + (COLS_EMP if "e_tot" in T else [])
    _titulo(ws, f"Todos los sectores · {r['P']['nombre']} {r['P']['anio']}",
            "Indicadores adimensionales. Filtrar por tipología o por cualquier columna.")
    f1 = _tabla(ws, T, cols)
    for k in ("BL", "FL_ghosh", "mult_prod", "m_tot"):
        j = [c[0] for c in cols].index(k)
        _escala(ws, get_column_letter(j + 1), 5, f1)


def _hoja_tipologia(wb, r):
    T = r["T"]
    ws = wb.create_sheet("Tipología")
    _titulo(ws, "Tipología de Rasmussen (BL Leontief, FL Ghosh)",
            "Ordenada por tipología y dentro de cada una por peso en la producción. La columna «relevante» marca ≥ 0,2 % de la producción.")
    orden = {k: i for i, k in enumerate(TIPO_COLOR)}
    df = T.assign(_o=T.tipo.map(orden)).sort_values(["_o", "peso_x"], ascending=[True, False])
    df = df.assign(relevante=np.where(df.relevante, "sí", "no"), coincide=np.where(df.tipo == df.tipo_leontief, "sí", "no"))
    _tabla(ws, df, [("codigo", "Código", "@", 10), ("actividad", "Actividad", "@", 50), ("tipo", "Tipología", "@", 18),
                    ("BL", "BL", "0.000", 9), ("FL_ghosh", "FL Ghosh", "0.000", 9), ("FL", "FL Leontief", "0.000", 9),
                    ("tipo_leontief", "Tipología con FL Leontief", "@", 18), ("coincide", "¿Coincide?", "@", 10),
                    ("peso_x", "Peso producción", "0.00%", 10), ("peso_pib", "Peso PIB", "0.00%", 10),
                    ("relevante", "Relevante", "@", 9)])


def _hoja_import(wb, r):
    T = r["T"]
    ws = wb.create_sheet("Insumos importados")
    _titulo(ws, "Insumos importados por sector",
            "Directo: insumos importados del propio sector. Total: incluye los importados que usan sus proveedores domésticos (m'L).")
    df = T.sort_values("m_tot", ascending=False)
    f1 = _tabla(ws, df, [("codigo", "Código", "@", 10), ("actividad", "Actividad", "@", 50),
                         ("m_dir", "Importado / producción", "0.0%", 11), ("m_ci", "Importado / consumo intermedio", "0.0%", 12),
                         ("m_tot", "Contenido importado total", "0.0%", 11), ("v_tot", "Contenido VA doméstico total", "0.0%", 11),
                         ("zm", "Insumos importados (millones)", "#,##0", 14),
                         ("import_inducidas", "Importaciones que activa su demanda final (millones)", "#,##0", 16),
                         ("peso_x", "Peso producción", "0.00%", 10)])
    _escala(ws, "E", 5, f1)


def _hoja_demanda(wb, r):
    ws = wb.create_sheet("Demanda final")
    _titulo(ws, "Qué activa cada componente de la demanda final",
            "x = L·y por componente. El VAB más las importaciones intermedias y los impuestos inducidos suman la demanda final del componente.")
    df = pd.DataFrame(r["comp"]).T.reset_index().rename(columns={"index": "componente"})
    df = df.assign(mult=df.x / df.f, va_f=df.va / df.f, m_f=df.m / df.f,
                   emp_m=df.empleo / df.f if "empleo" in df else np.nan)
    # componentes que netean casi a cero (discrepancia con signos mezclados): los cocientes no tienen sentido
    chico = df.f.abs() < 0.01 * df.f.abs().sum()
    df.loc[chico, ["mult", "va_f", "m_f", "emp_m"]] = np.nan
    if chico.any():
        ws["A3"] = ("Cocientes en blanco: componentes con menos del 1 % de la demanda final, que netean valores positivos "
                    "y negativos (p. ej. la discrepancia estadística).")
    cols = [("componente", "Componente", "@", 50), ("f", "Demanda final (millones)", "#,##0", 15),
            ("x", "Producción activada", "#,##0", 15), ("mult", "Producción / demanda", "0.000", 11),
            ("va", "VAB activado", "#,##0", 15), ("va_f", "VAB / demanda", "0.0%", 10),
            ("m", "Importaciones intermedias activadas", "#,##0", 15), ("m_f", "Importado / demanda", "0.0%", 10)]
    if df.empleo.notna().any():
        cols += [("empleo", "Empleo sostenido", "#,##0", 14), ("emp_m", "Empleo por millón", "0.00", 10)]
    _tabla(ws, df, cols, filtro=False, congelar=False)


def _hoja_niveles(wb, r):
    ws = wb.create_sheet("Niveles")
    _titulo(ws, f"Niveles · millones de {r['P']['moneda']} corrientes",
            "Sólo para referencia: los niveles en moneda corriente no se comparan entre países ni entre años.")
    cols = [("codigo", "Código", "@", 10), ("actividad", "Actividad", "@", 50)] + COLS_NIV
    if "empleo" in r["T"]:
        cols.append(("empleo", "Empleo", "#,##0", 12))
    _tabla(ws, r["T"], cols)


def _hoja_matriz(wb, nombre, M, codes, tit):
    ws = wb.create_sheet(nombre)
    _titulo(ws, tit)
    ws.cell(4, 1, "Código").font = B
    for j, c in enumerate(codes):
        ws.cell(4, j + 2, c).font = B
        ws.cell(j + 5, 1, c).font = B
        for i in range(len(codes)):
            ws.cell(i + 5, j + 2, float(M[i, j])).number_format = "0.0000"
    ws.cell(4 + len(codes) + 1, 1, "Σ columna").font = B
    for j in range(len(codes)):
        ws.cell(4 + len(codes) + 1, j + 2, float(M[:, j].sum())).number_format = "0.0000"
    ws.freeze_panes = "B5"


def escribir(r) -> Path:
    wb = Workbook()
    _hoja_notas(wb, r)
    _hoja_resumen(wb, r)
    _hoja_sectores(wb, r)
    _hoja_tipologia(wb, r)
    _hoja_import(wb, r)
    _hoja_demanda(wb, r)
    _hoja_niveles(wb, r)
    _hoja_matriz(wb, "L Leontief", r["L"], r["codes"], "Matriz de Leontief L = (I − A)⁻¹ (filas: proveedor; columnas: demanda final de)")
    _hoja_matriz(wb, "G Ghosh", r["G"], r["codes"], "Matriz de Ghosh G = (I − B)⁻¹ (filas: insumo primario en; columnas: producción de)")
    cache_ap = E.ROOT / "reports" / "aperturas" / "_aperturas.pkl"
    if cache_ap.exists():
        import pickle
        import aperturas_libro
        AP = pickle.loads(cache_ap.read_bytes())
        if r["clave"] in AP:
            aperturas_libro.agregar(wb, AP[r["clave"]], r)
            orden = ["Índice y notas", "Resumen", "Sectores", "Tipología", "Insumos importados", "Demanda final",
                     "Remuneraciones abiertas", "Consumo hogares por grupo", "Grupos de ingreso", "Multiplicadores tipo II",
                     "Niveles", "L Leontief", "G Ghosh", "Matriz ampliada"]
            wb._sheets = [wb[h] for h in orden if h in wb.sheetnames]
    p = E.OUT / f"MIP_analisis_{r['P']['pais']}_{r['P']['anio']}.xlsx"
    wb.save(p)
    return p


if __name__ == "__main__":
    R = E.calcular_todo()
    for c in [a for a in sys.argv[1:]] or list(R):
        print("→", escribir(R[c]).relative_to(E.ROOT))
