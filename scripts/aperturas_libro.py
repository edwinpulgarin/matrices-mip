"""Hojas de las aperturas y del modelo tipo II, agregadas al libro de cada país por scripts/estructural_libro.py."""

from __future__ import annotations

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill

import estructural_libro as EL

HOJAS = [
    ("Remuneraciones abiertas", "Fila de remuneraciones de asalariados (D.1) abierta por sexo y área con la encuesta de empleo."),
    ("Consumo hogares por grupo", "Consumo de los hogares de producción doméstica por actividad y grupo de ingreso, balanceado con RAS."),
    ("Grupos de ingreso", "Ingreso, gasto y propensión por grupo; quién recibe el ingreso laboral (P); multiplicadores de Miyazawa."),
    ("Multiplicadores tipo II", "Producción, ingreso laboral (total, por sexo/área y por grupo) y empleo con los hogares endógenos."),
    ("Matriz ampliada", "Coeficientes técnicos con la fila de ingreso laboral por grupo y las columnas de consumo por grupo."),
]


def _bloque_notas(ws, fila, a):
    filas = [("Aperturas y modelo tipo II", "")] + [(h, d) for h, d in HOJAS] + [
        ("Cuentas nacionales", a["fuente_cn"])] + [("Encuestas", t) for t in a["notas"]] + [
        ("Método", "W = d1 · s (participación de cada grupo de trabajador en el ingreso laboral asalariado de la actividad). "
                   "Consumo inicial C⁰ = h_j × participación del grupo en el gasto de la categoría de la encuesta que corresponde "
                   "a la actividad (comercio, servicios a empresas y actividades sin categoría: participación en el gasto "
                   "total). RAS con filas = consumo de los hogares de cuentas nacionales y columnas = gasto de cada grupo "
                   "según la encuesta. Ingreso del grupo en escala de cuentas nacionales = consumo / (parte doméstica δ × "
                   "propensión media a consumir de la encuesta). A* = [A c; V 0]; L* = (I − A*)⁻¹ (Miyazawa 1976)."),
        ("Lectura", "Multiplicador tipo II = producción total por unidad de demanda final de j cuando el ingreso laboral que se "
                    "genera vuelve como consumo de los hogares. Efecto inducido = tipo II − tipo I. Es un techo: supone que la "
                    "propensión media a consumir se aplica al ingreso adicional y que no hay restricciones de capacidad."),
        ("Controles", "  ".join(f"{k}: {v:.3g}" for k, v in a["ctrl"].items()) +
         f"  ·  δ (parte doméstica del consumo de los hogares) = {a['delta']:.1%}  ·  D.1 / VAB = {a['d1_tot'] / a['va_tot']:.1%}"),
    ]
    for i, (x, y) in enumerate(filas, fila):
        c = ws.cell(i, 1, x)
        c.font = Font(bold=True, color=EL.AZUL, size=12) if i == fila else Font(bold=True)
        d = ws.cell(i, 2, y)
        d.alignment = Alignment(wrap_text=True, vertical="top")


def agregar(wb, a, r):
    ws0 = wb["Índice y notas"]
    _bloque_notas(ws0, ws0.max_row + 2, a)
    K, G, o = a["K"], a["G"], a["out"]
    cod_act = o[["codigo", "actividad"]]

    # remuneraciones abiertas
    ws = wb.create_sheet("Remuneraciones abiertas")
    EL._titulo(ws, "Remuneración de asalariados abierta por sexo y área",
               f"Millones de {r['P']['moneda']} corrientes. Participaciones de la encuesta; «nivel» indica si la estructura "
               "es la de la propia actividad, la de su agrupación (pocos casos) o la nacional.")
    W = a["W"]
    df = cod_act.copy()
    df["d1"] = o.d1.values
    for k in K:
        df[f"W_{k}"] = W[k].values
    for k in K:
        df[f"s_{k}"] = np.where(o.d1.values > 0, W[k].values / np.where(o.d1.values > 0, o.d1.values, 1), np.nan)
    niv = a.get("nivel_lab")
    df["nivel"] = niv.reindex(o.codigo).values if niv is not None else ""
    df["d1_va"] = o.d1.values / np.where(r["T"].va.values > 0, r["T"].va.values, np.nan)
    cols = [("codigo", "Código", "@", 10), ("actividad", "Actividad", "@", 44), ("d1", "Remuneración total (D.1)", "#,##0", 14)]
    cols += [(f"W_{k}", k, "#,##0", 13) for k in K] + [(f"s_{k}", f"% {k}", "0.0%", 10) for k in K]
    cols += [("d1_va", "D.1 / VAB", "0.0%", 9), ("nivel", "Nivel de la estructura", "@", 18)]
    f1 = EL._tabla(ws, df, cols)
    ws.cell(f1 + 1, 2, "Total").font = EL.B
    ws.cell(f1 + 1, 3, float(df.d1.sum())).number_format = "#,##0"
    for j, k in enumerate(K):
        ws.cell(f1 + 1, 4 + j, float(df[f"W_{k}"].sum())).number_format = "#,##0"
        ws.cell(f1 + 1, 4 + len(K) + j, float(df[f"W_{k}"].sum() / df.d1.sum())).number_format = "0.0%"

    # consumo por grupo
    ws = wb.create_sheet("Consumo hogares por grupo")
    EL._titulo(ws, "Consumo de los hogares por grupo de ingreso (después del RAS)",
               f"Millones de {r['P']['moneda']} corrientes, producción doméstica a precios básicos. Filas = cuentas nacionales; "
               "columnas = estructura de la encuesta.")
    C, C0 = a["C"], a["C0"]
    df = cod_act.copy()
    df["categoria"] = o.categoria.values
    df["hh"] = o.hh.values
    for g in G:
        df[f"C_{g}"] = C[g].values
    cols = [("codigo", "Código", "@", 10), ("actividad", "Actividad", "@", 44), ("categoria", "Categoría de la encuesta", "@", 24),
            ("hh", "Consumo de los hogares (cuentas nacionales)", "#,##0", 14)] + [(f"C_{g}", g, "#,##0", 12) for g in G]
    f1 = EL._tabla(ws, df, cols)
    f = f1 + 2
    ws.cell(f, 2, "Total después del RAS (= objetivo de columna)").font = EL.B
    ws.cell(f + 1, 2, "Total antes del RAS (estructura inicial C⁰)").font = EL.B
    ws.cell(f + 2, 2, "Ajuste del RAS (después / antes − 1)").font = EL.B
    ws.cell(f, 4, float(df.hh.sum())).number_format = "#,##0"
    for j, g in enumerate(G):
        ws.cell(f, 5 + j, float(C[g].sum())).number_format = "#,##0"
        ws.cell(f + 1, 5 + j, float(C0[g].sum())).number_format = "#,##0"
        ws.cell(f + 2, 5 + j, float(C[g].sum() / C0[g].sum() - 1) if C0[g].sum() else None).number_format = "0.0%"

    # grupos
    ws = wb.create_sheet("Grupos de ingreso")
    EL._titulo(ws, "Grupos de ingreso de los hogares", "Encuesta (moneda de la encuesta) y escala de cuentas nacionales (millones).")
    gr = a["grupos"]
    cols = [("grupo", "Grupo", "@", 16), ("hogares", "Hogares (expandidos)", "#,##0", 13),
            ("gasto_encuesta", "Gasto (encuesta)", "#,##0", 20), ("ingreso_encuesta", "Ingreso (encuesta)", "#,##0", 20),
            ("apc", "Propensión media a consumir", "0.00", 11), ("consumo_dom", "Consumo doméstico (CN)", "#,##0", 14),
            ("ingreso_cn", "Ingreso (escala CN)", "#,##0", 14), ("ingreso_laboral_cn", "Ingreso laboral asalariado recibido", "#,##0", 14),
            ("lab_sobre_ingreso", "Ingreso laboral / ingreso", "0.0%", 11),
            ("mult_prod_gasto", "Producción por unidad de ingreso del grupo", "0.000", 13)]
    f1 = EL._tabla(ws, gr, cols, filtro=False, congelar=False)
    f = f1 + 3
    ws.cell(f, 1, "P: parte del ingreso laboral asalariado de cada grupo de trabajador que reciben los hogares de cada grupo de ingreso").font = Font(bold=True, color=EL.AZUL)
    Pm = a["Pm"].reset_index().rename(columns={"index": "grupo"})
    EL._tabla(ws, Pm, [("grupo", "Grupo", "@", 16)] + [(k, k, "0.0%", 13) for k in K], fila=f + 1, filtro=False, congelar=False)
    f = f + len(G) + 4
    ws.cell(f, 1, "Multiplicadores de ingreso entre grupos (Miyazawa): ingreso que recibe el grupo de la fila por cada unidad de "
                  "ingreso exógeno que recibe el grupo de la columna").font = Font(bold=True, color=EL.AZUL)
    Km = a["Kmiy"].reset_index().rename(columns={"index": "grupo"})
    EL._tabla(ws, Km, [("grupo", "Grupo", "@", 16)] + [(g, g, "0.000", 11) for g in G], fila=f + 1, filtro=False, congelar=False)

    # multiplicadores tipo II
    ws = wb.create_sheet("Multiplicadores tipo II")
    EL._titulo(ws, "Multiplicadores con los hogares endógenos (tipo II)",
               "Por unidad de demanda final de cada actividad. Ingreso laboral = remuneración de asalariados generada en toda la economía.")
    cols = [("codigo", "Código", "@", 10), ("actividad", "Actividad", "@", 44), ("tipo", "Tipología", "@", 16),
            ("mult_I", "Producción tipo I", "0.000", 10), ("mult_II", "Producción tipo II", "0.000", 10),
            ("inducido", "Efecto inducido", "0.000", 10), ("ratio_II_I", "II / I", "0.00", 8),
            ("ingreso_I", "Ingreso laboral tipo I", "0.000", 10), ("ingreso_II", "Ingreso laboral tipo II", "0.000", 10)]
    cols += [(f"ingII_{k}", f"Ingreso II · {k}", "0.000", 10) for k in K if len(K) > 1]
    cols += [(f"ingII_{g}", f"Ingreso II · {g}", "0.0000", 10) for g in G if len(G) > 1]
    if "empleo_II" in o:
        cols += [("empleo_I", "Empleo por millón, tipo I", "0.000", 11), ("empleo_II", "Empleo por millón, tipo II", "0.000", 11)]
    f1 = EL._tabla(ws, o, cols)
    for k in ("mult_II", "ingreso_II"):
        j = [c[0] for c in cols].index(k)
        EL._escala(ws, EL.get_column_letter(j + 1), 5, f1)

    # matriz ampliada
    n = len(o)
    etq = list(o.codigo) + [f"Hogares {g}" for g in G]
    EL._hoja_matriz(wb, "Matriz ampliada", a["Ast"], etq,
                    f"A* = [A c; V 0]: las últimas {len(G)} filas son el ingreso laboral que recibe cada grupo por unidad "
                    f"producida; las últimas {len(G)} columnas, el consumo de producción doméstica por unidad de ingreso del grupo")
    ws = wb["Matriz ampliada"]
    for i in range(n, n + len(G)):
        ws.cell(i + 5, 1).fill = PatternFill("solid", fgColor="FCE4D6")
        ws.cell(4, i + 2).fill = PatternFill("solid", fgColor="FCE4D6")
