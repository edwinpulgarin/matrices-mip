"""
Libro para el equipo: multiplicadores de empleo de los cinco países, con el numerador y el denominador a la vista.

    py -3 scripts/empleo_multiplicadores_excel.py   → empleo/Multiplicadores_empleo_cinco_paises.xlsx

Usa el mismo cálculo que los libros MIP_empleo (empleo_multiplicadores.calcular), así que cada cifra coincide con
empleo/MIP_con_empleo/resumen_panel.csv. Las columnas derivadas (l, e − l, m, m − 1, participación, promedio del
país) se escriben como fórmulas de Excel para que el equipo pueda seguir el cálculo celda a celda; solo el
requerimiento total e_j, que necesita la inversa de Leontief, va como valor.

    l_j = E_j / x_j               empleos directos por unidad producida en j
    e_j = Σ_i l_i · L_ij          empleos en toda la economía por unidad de demanda final de j
    m_j = e_j / l_j               multiplicador tipo I del sector: empleos totales por cada empleo directo
    M   = Σ_j E_j m_j / Σ_j E_j   multiplicador del país: promedio de m_j ponderado por el empleo directo
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import empleo_mip as emi  # noqa: E402
import empleo_multiplicadores as em  # noqa: E402

OUT = ROOT / "empleo" / "Multiplicadores_empleo_cinco_paises.xlsx"
PANEL = ROOT / "empleo" / "MIP_con_empleo" / "resumen_panel.csv"
CLAVES = ["argentina", "brasil", "colombia", "mexico", "uruguay"]
NOMBRE = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "México", "uruguay": "Uruguay"}
FOCO = {"argentina": 2023, "brasil": 2015, "colombia": 2023, "mexico": 2018, "uruguay": 2017}
MONEDA = {"argentina": "pesos argentinos", "brasil": "reales", "colombia": "pesos colombianos", "mexico": "pesos mexicanos",
          "uruguay": "pesos uruguayos"}
UNIDAD = {"argentina": "puestos de trabajo", "brasil": "ocupaciones", "colombia": "trabajos equivalentes a tiempo completo",
          "mexico": "puestos de trabajo", "uruguay": "personas ocupadas"}
FUENTE_E = {"argentina": "INDEC, Cuenta de Generación del Ingreso (puestos por actividad) y EPH para el reparto",
            "brasil": "IBGE, Tabelas de Recursos e Usos (ocupações por atividade)",
            "colombia": "DANE, Matriz de Trabajo (trabajo equivalente a tiempo completo por actividad)",
            "mexico": "INEGI, MIP (puestos de trabajo por rama)",
            "uruguay": "INE, Encuesta Continua de Hogares (personas ocupadas), con la correspondencia CIIU → actividad del BCU"}
NO_HOG = r"hogares (?:como |con )?emplead|servi[cç]i?os? dom[eé]stico|personal dom[eé]stico|empleados dom[eé]sticos"

# estilo
AZ, MAR, CIE, PAL, NAR, GRI = "036BAA", "023E66", "6FB8E0", "E8F1F8", "E08A1E", "5F7080"
F_ENC = PatternFill("solid", fgColor=MAR)
F_SUB = PatternFill("solid", fgColor=AZ)
F_PAL = PatternFill("solid", fgColor=PAL)
F_FORM = PatternFill("solid", fgColor="FFF7EC")
F_TOT = PatternFill("solid", fgColor="DCEAF5")
BLANCO = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
TIT = Font(name="Calibri", bold=True, color=MAR, size=18)
SUB = Font(name="Calibri", color=GRI, size=11)
NEG = Font(name="Calibri", bold=True, size=11)
TXT = Font(name="Calibri", size=11)
FINO = Side(style="thin", color="C9D6E2")
BORDE = Border(bottom=FINO)
ENVOLVER = Alignment(wrap_text=True, vertical="top")
CENTRO = Alignment(horizontal="center", vertical="center", wrap_text=True)


def es(v: float, d: int = 2) -> str:
    """Número con coma decimal y punto de miles."""
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def limpia(s: str) -> str:
    """Nombre de actividad legible: sin los códigos CIIU encadenados ni saltos de línea, y sin mayúsculas sostenidas."""
    s = re.sub(r"\s+", " ", str(s)).strip()
    s = re.split(r"\.\s*\d{2,5}\s*[-–]?", s)[0].strip().rstrip(".;,")
    s = re.sub(r"\s*\d{3,5}\s*-\s.*$", "", s).strip()
    if s.isupper():
        s = s.capitalize()
    return s


def escala(l: pd.Series) -> tuple[float, str]:
    """Potencia de 10 que deja la mediana de l entre 1 y 100 empleos, para que se lea sin muchos decimales."""
    med = float(l[l > 0].median())
    k = int(math.floor(-math.log10(med))) + 1 if med < 1 else 0
    f = 10.0 ** max(k, 0)
    txt = {1: "millón", 10: "10 millones", 100: "100 millones", 1000: "1.000 millones", 10000: "10.000 millones",
           100000: "100.000 millones"}.get(int(f), f"{int(f):,} millones")
    return f, txt


def datos() -> dict:
    R = {}
    for k in CLAVES:
        for a in emi.ANIOS[k]:
            r = em.calcular(k, a)
            T = r["T"].copy()
            T["domestico"] = T.actividad.str.contains(NO_HOG, case=False, regex=True)
            T["actividad"] = T.actividad.map(limpia)
            R[(k, a)] = dict(T=T, unidad=r["unidad"])
            print(f"{NOMBRE[k]} {a}: {len(T)} actividades", flush=True)
    return R


def ancho(ws, cols: dict[str, float]):
    for c, w in cols.items():
        ws.column_dimensions[c].width = w


def celda(ws, ref, v, font=TXT, fill=None, fmt=None, al=None, borde=None):
    c = ws[ref]
    c.value = v
    c.font = font
    if fill:
        c.fill = fill
    if fmt:
        c.number_format = fmt
    if al:
        c.alignment = al
    if borde:
        c.border = borde
    return c


# ────────────────────────────────────────── hojas ──────────────────────────────────────────

def hoja_leame(wb, R, P, ej):
    ws = wb.active
    ws.title = "Léame"
    ws.sheet_view.showGridLines = False
    ancho(ws, {"A": 3, "B": 30, "C": 100})
    celda(ws, "B2", "Multiplicadores de empleo de cinco países de América Latina", TIT)
    celda(ws, "B3", "Argentina, Brasil, Colombia, México y Uruguay · matrices insumo-producto del proyecto · tipo I (sin el efecto "
                    "del gasto de los hogares)", SUB)
    f = 5

    def bloque(titulo):
        nonlocal f
        ws.merge_cells(start_row=f, start_column=2, end_row=f, end_column=3)
        celda(ws, f"B{f}", titulo, BLANCO, F_ENC, al=Alignment(vertical="center", indent=1))
        ws.row_dimensions[f].height = 22
        f += 1

    def fila(k, v, alto=None, fill=None):
        nonlocal f
        celda(ws, f"B{f}", k, NEG, fill, al=ENVOLVER)
        celda(ws, f"C{f}", v, TXT, fill, al=ENVOLVER)
        if alto:
            ws.row_dimensions[f].height = alto
        f += 1

    co = P[(P.pais == "Colombia") & (P.anio == 2023)].iloc[0]
    bloque("¿Qué quiere decir «el multiplicador de empleo es 1,66»?")
    fila("En una frase", f"En Colombia 2023, por cada empleo directo de un sector hay, en promedio, {es(co.mult_empleo)} empleos en toda la "
                         f"economía: el empleo directo más {es(co.mult_empleo - 1)} empleos en los proveedores que le venden insumos, y en "
                         "los proveedores de esos proveedores.", 48)
    fila("Qué no quiere decir", "No es que cada empleo nuevo cree 1,66 empleos adicionales: el número ya incluye el empleo directo. "
                                "Tampoco incluye lo que gastan los hogares con sus salarios (eso es el multiplicador tipo II, en la hoja "
                                "«Tipo I y tipo II»).", 48)
    bloque("Cómo se calcula, sector por sector")
    fila("Denominador: l_j", "Empleos directos por unidad producida en el sector j:  l_j = E_j / x_j  (E_j: empleo del sector; x_j: su "
                             "producción). Es la intensidad de empleo del propio sector.", 34)
    fila("Numerador: e_j", "Empleos en toda la economía por unidad de demanda final de j:  e_j = Σ_i l_i · L_ij, donde L es la inversa de "
                           "Leontief de la matriz insumo-producto. Suma el empleo directo de j y el de toda su cadena de proveedores.", 48)
    fila("Multiplicador: m_j", "m_j = e_j / l_j = numerador / denominador. Cuántos empleos hay en total por cada empleo directo del sector.",
         20)
    fila("Indirectos: m_j − 1", "Empleos en los proveedores por cada empleo directo. Si m_j = 1,80, por cada empleo directo hay 0,80 en "
                                "la cadena.", 20)
    bloque("Cómo se pasa de los sectores al número del país")
    fila("Promedio ponderado", "M = Σ_j E_j · m_j / Σ_j E_j. Es el promedio de los multiplicadores de los sectores, ponderado por el empleo "
                               "directo de cada uno. Denominador: el empleo total del país. Numerador: la suma de los empleos directos "
                               "multiplicados por su multiplicador.", 48)
    fila("Ojo con el numerador", "El numerador no es un conteo de personas: el empleo indirecto de un sector es empleo directo de otro, así "
                                 "que se cuenta más de una vez. Por eso solo se usa dividido por el denominador, como promedio.", 34)
    fila("Media y mediana", "Los libros reportan la media ponderada (la de arriba) y la mediana de los sectores. La mediana es mayor "
                            "porque hay muchos sectores pequeños que emplean poco directamente y compran muchos insumos.", 34)
    fila("Multiplicadores muy altos", f"Algunos sectores tienen multiplicadores de 50 o más: por ejemplo, {ej['ext_act'].lower()} en "
                                      f"{ej['ext_pais']} ({es(ej['ext_m'], 1)}). Emplean muy poco directamente y compran mucho a otros "
                                      "sectores, así que el cociente se dispara aunque el empleo que mueven no sea grande. Por eso el número "
                                      "del país pondera cada sector por su empleo: esos casos casi no pesan.", 48)
    bloque(f"Ejemplo con números: {ej['actividad']} · {ej['pais']} {ej['anio']}")
    fila("Empleo directo", f"E = {es(ej['E'], 0)} {ej['unidad']}")
    fila("Producción", f"x = {es(ej['x'], 0)} millones de {ej['moneda']}")
    fila("Denominador", f"l = E ÷ x = {es(ej['l'] * ej['f'])} empleos directos por cada {ej['esc']} de {ej['moneda']} producidos")
    fila("Numerador", f"e = {es(ej['e'] * ej['f'])} empleos en toda la economía por cada {ej['esc']} de {ej['moneda']} de demanda final")
    fila("Multiplicador", f"m = e ÷ l = {es(ej['e'] * ej['f'])} ÷ {es(ej['l'] * ej['f'])} = {es(ej['m'])}. Por cada empleo directo en "
                          f"{ej['actividad'].lower()} hay {es(ej['m'] - 1)} empleos en sus proveedores.", 34)
    bloque("Qué trae cada hoja")
    fila("Resumen por país", "Los 35 país-año con el denominador (empleo directo), el numerador y el multiplicador, calculado con fórmula.")
    fila("Una hoja por país", "Año foco de cada país: empleo directo de cada sector, de mayor a menor, con l, e, m y el aporte de cada "
                              "sector al promedio. Las columnas en tono crema son fórmulas.", 34)
    fila("Todos los años", "La misma información para los 35 país-año, en una sola tabla con filtros.")
    fila("Tipo I y tipo II", "El multiplicador con el gasto de los hogares, para el año del análisis estructural.")
    bloque("Advertencias")
    fila("Unidades", "Cada país mide el empleo a su manera: puestos (Argentina, México), ocupaciones (Brasil), trabajo equivalente a "
                     "tiempo completo (Colombia) y personas (Uruguay). Los niveles no se comparan entre países; los multiplicadores sí, "
                     "porque no tienen unidades.", 48)
    fila("Moneda corriente", "l y e están en moneda corriente de cada país y año: se comparan entre sectores de un mismo país-año, no "
                             "entre países ni entre años.", 34)
    fila("Servicio doméstico", "No compra insumos: su multiplicador es 1. Se incluye en el promedio del país, como en los libros.", 20)
    fila("Modelo", "Tipo I, con matrices domésticas: precios y tecnología fijos, sin restricciones de capacidad. Lo importado no genera "
                   "empleo en el país.", 34)
    fila("Fuente", "Libros MIP_empleo del proyecto (empleo/MIP_con_empleo) y scripts/empleo_multiplicadores_excel.py. El empleo por "
                   "actividad sale de cuentas nacionales; la MIP, de los libros del proyecto.", 34)


def hoja_resumen(wb, R, P):
    ws = wb.create_sheet("Resumen por país")
    ws.sheet_view.showGridLines = False
    celda(ws, "B2", "Multiplicador de empleo por país y año: numerador, denominador y resultado", TIT)
    celda(ws, "B3", "Multiplicador del país = numerador / denominador = Σ E·m / Σ E (promedio de los sectores ponderado por su empleo "
                    "directo). Las columnas en tono crema son fórmulas.", SUB)
    enc = ["País", "Año", "Año foco", "Unidad de empleo", "Sectores", "Denominador:\nempleo directo total\nΣ E",
           "Numerador:\nΣ E × m", "Multiplicador del país\n= numerador ÷ denominador", "Empleos en la cadena por cada empleo directo\n(multiplicador − 1)",
           "Mediana de los sectores", "Sector con más empleo directo", "Su multiplicador", "Control: valor del panel"]
    f0 = 5
    for j, t in enumerate(enc, 2):
        c = ws.cell(f0, j, t)
        c.font, c.fill, c.alignment = BLANCO, F_ENC, CENTRO
    ws.row_dimensions[f0].height = 62
    i = f0
    for k in CLAVES:
        for a in emi.ANIOS[k]:
            i += 1
            T = R[(k, a)]["T"]
            v = T[T.empleo > 0]
            top = v.loc[v.empleo.idxmax()]
            pr = P[(P.pais == NOMBRE[k]) & (P.anio == a)].mult_empleo.iloc[0]
            vals = [NOMBRE[k], a, "sí" if a == FOCO[k] else "", UNIDAD[k], len(T), float(T.empleo.sum()),
                    float((v.empleo * v.multiplicador).sum()), f"=H{i}/G{i}", f"=I{i}-1", float(v.multiplicador.median()),
                    top.actividad.split(";")[0], float(top.multiplicador), float(pr)]
            fm = [None, "0", None, None, "0", "#,##0", "#,##0", "0.00", "0.00", "0.00", None, "0.00", "0.00"]
            for j, (val, fmt) in enumerate(zip(vals, fm), 2):
                c = ws.cell(i, j, val)
                c.font = NEG if j in (2, 9) else TXT
                c.border = BORDE
                c.alignment = Alignment(vertical="top", wrap_text=j == 12)
                if fmt:
                    c.number_format = fmt
                if j in (9, 10):
                    c.fill = F_FORM
                if a == FOCO[k] and j in (2, 3, 4):
                    c.fill = F_PAL
    ancho(ws, {"A": 2, "B": 12, "C": 7, "D": 8, "E": 30, "F": 9, "G": 16, "H": 16, "I": 17, "J": 17, "K": 11, "L": 46, "M": 13, "N": 11})
    ws.freeze_panes = ws.cell(f0 + 1, 4)
    ws.auto_filter.ref = f"B{f0}:N{i}"
    ws.conditional_formatting.add(f"I{f0 + 1}:I{i}", DataBarRule(start_type="num", start_value=1, end_type="max", color=CIE))
    n = i + 2
    celda(ws, f"B{n}", "Cómo leer una fila", NEG)
    celda(ws, f"B{n + 1}", "Colombia 2023: el denominador es el empleo de los 61 sectores; el numerador suma el empleo de cada sector "
                           "multiplicado por su multiplicador. El cociente, 1,66, es el promedio de los multiplicadores ponderado por el "
                           "empleo. El numerador cuenta más de una vez el empleo que trabaja para varios sectores: no es un conteo de personas.", TXT,
          al=ENVOLVER)
    ws.merge_cells(start_row=n + 1, start_column=2, end_row=n + 1, end_column=14)
    ws.row_dimensions[n + 1].height = 34
    celda(ws, f"B{n + 2}", "La última columna repite el valor publicado en resumen_panel.csv: la fórmula debe dar lo mismo.", SUB)


def hoja_pais(wb, R, k, a):
    T = R[(k, a)]["T"].copy()
    T = T.sort_values("empleo", ascending=False).reset_index(drop=True)
    fct, esc = escala(T.l_directo)
    ws = wb.create_sheet(f"{NOMBRE[k]} {a}")
    ws.sheet_view.showGridLines = False
    celda(ws, "B2", f"{NOMBRE[k]} {a} · empleo directo y multiplicador de empleo por sector", TIT)
    celda(ws, "B3", f"Empleo en {UNIDAD[k]}. Producción en millones de {MONEDA[k]} corrientes. l y e: empleos por cada {esc} de "
                    f"{MONEDA[k]}. Fuente del empleo: {FUENTE_E[k]}.", SUB)
    f0 = 9
    n = len(T)
    ult = f0 + n
    # recuadro con los totales del país
    celda(ws, "B5", "Denominador: empleo directo total (Σ E)", NEG, F_PAL, al=Alignment(vertical="center"))
    celda(ws, "E5", f"=SUM(E{f0 + 1}:E{ult})", Font(bold=True, size=13, color=MAR), F_PAL, "#,##0", Alignment(horizontal="right"))
    celda(ws, "B6", "Numerador: Σ E × m", NEG, F_PAL, al=Alignment(vertical="center"))
    celda(ws, "E6", f"=SUMPRODUCT(E{f0 + 1}:E{ult},K{f0 + 1}:K{ult})", Font(bold=True, size=13, color=MAR), F_PAL, "#,##0",
          Alignment(horizontal="right"))
    celda(ws, "B7", "Multiplicador del país = numerador ÷ denominador", Font(bold=True, color="FFFFFF"), F_SUB, al=Alignment(vertical="center"))
    celda(ws, "E7", "=E6/E5", Font(bold=True, size=14, color="FFFFFF"), F_SUB, "0.00", Alignment(horizontal="right"))
    for r in (5, 6, 7):
        ws.merge_cells(f"B{r}:D{r}")
    celda(ws, "G5", "Cómo se lee", NEG)
    celda(ws, "G6", "Por cada empleo directo de un sector hay, en promedio, este número de empleos en toda la economía (el directo más los "
                    "de la cadena de proveedores). Columnas crema: fórmulas.", TXT, al=ENVOLVER)
    ws.merge_cells("G6:N7")
    enc = ["N.º", "Código", "Actividad", "Empleo directo\nE", "Participación en el empleo\nE ÷ Σ E", "Producción x\n(millones)",
           f"Denominador l\nempleos directos por {esc}\n= E ÷ x × {fct:,.0f}".replace(",", "."),
           f"Numerador e\nempleos en toda la economía por {esc} de demanda final", "De ellos, en la cadena\ne − l",
           "Multiplicador m\n= e ÷ l", "Empleos en la cadena por cada empleo directo\nm − 1", "Aporte al promedio del país\nparticipación × m",
           "Sector prioritario", "Nota"]
    for j, t in enumerate(enc, 2):
        c = ws.cell(f0, j, t)
        c.font, c.fill, c.alignment = BLANCO, F_ENC, CENTRO
    ws.row_dimensions[f0].height = 78
    for i, r in T.iterrows():
        fl = f0 + 1 + i
        nota = []
        if r.domestico:
            nota.append("Sin compras intermedias: m = 1.")
        if r.aviso:
            nota.append(str(r.aviso))
        if r.empleo == 0:
            nota.append("Sin empleo en la fuente: no tiene multiplicador.")
        vals = [i + 1, str(r.codigo), r.actividad, float(r.empleo), f"=E{fl}/$E$5", float(r.x),
                f"=IF(G{fl}>0,E{fl}/G{fl}*{fct:g},\"\")", float(r.e_total * fct), f"=IF(H{fl}=\"\",\"\",I{fl}-H{fl})",
                f"=IF(OR(H{fl}=\"\",H{fl}=0),\"\",I{fl}/H{fl})", f"=IF(K{fl}=\"\",\"\",K{fl}-1)", f"=IF(K{fl}=\"\",0,F{fl}*K{fl})",
                "sí" if r.prioritario else "", " ".join(nota)]
        fm = ["0", "@", None, "#,##0", "0.0%", "#,##0", "0.00", "0.00", "0.00", "0.00", "0.00", "0.000", None, None]
        for j, (val, fmt) in enumerate(zip(vals, fm), 2):
            c = ws.cell(fl, j, val)
            c.font = NEG if j in (5, 11) else TXT
            c.border = BORDE
            c.alignment = Alignment(vertical="top", wrap_text=j in (4, 15))
            if fmt:
                c.number_format = fmt
            if isinstance(val, str) and val.startswith("="):
                c.fill = F_FORM
    t = ult + 1
    for j, val, fmt in [(4, "Total del país", None), (5, f"=SUM(E{f0 + 1}:E{ult})", "#,##0"), (6, f"=SUM(F{f0 + 1}:F{ult})", "0.0%"),
                        (7, f"=SUM(G{f0 + 1}:G{ult})", "#,##0"), (11, "=E7", "0.00"), (13, f"=SUM(M{f0 + 1}:M{ult})", "0.00")]:
        c = ws.cell(t, j, val)
        c.font, c.fill = NEG, F_TOT
        if fmt:
            c.number_format = fmt
    for j in range(2, 16):
        ws.cell(t, j).fill = F_TOT
    ws.cell(t + 1, 4, "El total de la columna «Aporte» es el multiplicador del país: la suma de participación × m.").font = SUB
    ancho(ws, {"A": 2, "B": 5, "C": 10, "D": 44, "E": 16, "F": 12, "G": 15, "H": 15, "I": 17, "J": 13, "K": 13, "L": 15, "M": 13, "N": 10,
               "O": 40})
    ws.freeze_panes = ws.cell(f0 + 1, 5)
    ws.auto_filter.ref = f"B{f0}:O{ult}"
    ws.conditional_formatting.add(f"E{f0 + 1}:E{ult}", DataBarRule(start_type="num", start_value=0, end_type="max", color=CIE))
    ws.conditional_formatting.add(f"K{f0 + 1}:K{ult}", DataBarRule(start_type="num", start_value=1, end_type="max", color="F3C489"))
    return dict(fct=fct, esc=esc, T=T)


def hoja_todos(wb, R):
    ws = wb.create_sheet("Todos los años")
    enc = ["País", "Año", "Código", "Actividad", "Empleo directo E", "Producción x (millones, moneda corriente)",
           "l = E ÷ x (por millón)", "e (por millón de demanda final)", "Multiplicador m = e ÷ l", "Empleos en la cadena por empleo directo",
           "Participación en el empleo", "Prioritario"]
    filas = []
    for k in CLAVES:
        for a in emi.ANIOS[k]:
            T = R[(k, a)]["T"]
            tot = T.empleo.sum()
            for _, r in T.iterrows():
                m = float(r.multiplicador) if r.empleo > 0 and not np.isnan(r.multiplicador) else None
                filas.append([NOMBRE[k], a, str(r.codigo), r.actividad, float(r.empleo), float(r.x), float(r.l_directo),
                              float(r.e_total), m, (m - 1) if m is not None else None, float(r.empleo / tot), "sí" if r.prioritario else ""])
    ws.append(enc)
    for fila in filas:
        ws.append(fila)
    fm = [None, "0", "@", None, "#,##0", "#,##0", "0.000000", "0.000000", "0.00", "0.00", "0.00%", None]
    for j, f in enumerate(fm, 1):
        if f:
            for (c,) in ws.iter_rows(min_row=2, min_col=j, max_col=j):
                c.number_format = f
    for j in range(1, len(enc) + 1):
        c = ws.cell(1, j)
        c.font, c.fill, c.alignment = BLANCO, F_ENC, CENTRO
    ws.row_dimensions[1].height = 48
    tab = Table(displayName="Multiplicadores", ref=f"A1:{get_column_letter(len(enc))}{len(filas) + 1}")
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
    ws.add_table(tab)
    ancho(ws, {"A": 11, "B": 7, "C": 11, "D": 52, "E": 14, "F": 18, "G": 13, "H": 13, "I": 13, "J": 15, "K": 13, "L": 11})
    ws.freeze_panes = "E2"


def hoja_tipo2(wb):
    import json
    E = json.loads((ROOT / "reports" / "metodologia_empleo" / "datos.json").read_text(encoding="utf-8"))
    ws = wb.create_sheet("Tipo I y tipo II")
    ws.sheet_view.showGridLines = False
    celda(ws, "B2", "Multiplicador de empleo tipo I y tipo II", TIT)
    celda(ws, "B3", "Tipo I: proveedores. Tipo II: además, el gasto de los salarios de los hogares en la producción interna. Año del "
                    "análisis estructural; media ponderada por el empleo.", SUB)
    enc = ["País", "Año", "Tipo I", "Tipo II", "Aumento por el gasto de los hogares"]
    for j, t in enumerate(enc, 2):
        c = ws.cell(5, j, t)
        c.font, c.fill, c.alignment = BLANCO, F_ENC, CENTRO
    ws.row_dimensions[5].height = 34
    for i, t in enumerate(E["tipo2"], 6):
        for j, (v, fmt) in enumerate([(t["pais"], None), (t["anio"], "0"), (t["tipo1"], "0.00"), (t["tipo2"], "0.00"),
                                      (f"=E{i}/D{i}-1", "0%")], 2):
            c = ws.cell(i, j, v)
            c.border = BORDE
            if fmt:
                c.number_format = fmt
            if j == 6:
                c.fill = F_FORM
    n = 6 + len(E["tipo2"]) + 1
    celda(ws, f"B{n}", "El tipo II es un techo: supone que el ingreso adicional se gasta con la propensión media, y solo vuelve endógena "
                       "la remuneración de los asalariados. Uruguay usa un solo hogar con propensión 1 porque falta su encuesta de gastos.",
          TXT, al=ENVOLVER)
    ws.merge_cells(f"B{n}:F{n}")
    ws.row_dimensions[n].height = 48
    ancho(ws, {"A": 2, "B": 14, "C": 8, "D": 10, "E": 10, "F": 22})


def main():
    P = pd.read_csv(PANEL)
    R = datos()
    # control: el promedio ponderado reproduce el panel
    for (k, a), d in R.items():
        T = d["T"]
        M = float((T.multiplicador.fillna(0) * T.empleo).sum() / T.empleo.sum())
        pr = float(P[(P.pais == NOMBRE[k]) & (P.anio == a)].mult_empleo.iloc[0])
        assert abs(M - pr) < 1e-9, (k, a, M, pr)
    # ejemplo del Léame: el sector de más empleo directo de Colombia 2023 con compras importantes
    T = R[("colombia", 2023)]["T"]
    r = T[T.actividad.str.contains("Construcción de edificaciones", case=False)].iloc[0] if T.actividad.str.contains(
        "Construcción de edificaciones", case=False).any() else T.loc[T.empleo.idxmax()]
    fct, esc = escala(T.l_directo)
    B = R[("brasil", 2015)]["T"]
    xb = B.loc[B.multiplicador.idxmax()]
    ej = dict(pais="Colombia", anio=2023, actividad=r.actividad, E=r.empleo, x=r.x, l=r.l_directo, e=r.e_total, m=r.multiplicador,
              f=fct, esc=esc, unidad=UNIDAD["colombia"], moneda=MONEDA["colombia"], ext_act=xb.actividad, ext_pais="Brasil 2015",
              ext_m=xb.multiplicador)
    wb = Workbook()
    hoja_leame(wb, R, P, ej)
    hoja_resumen(wb, R, P)
    for k in CLAVES:
        hoja_pais(wb, R, k, FOCO[k])
    hoja_todos(wb, R)
    hoja_tipo2(wb)
    wb.save(OUT)
    print("→", OUT.relative_to(ROOT), "· ejemplo:", r.actividad, f"m = {r.multiplicador:.2f}")


if __name__ == "__main__":
    main()
