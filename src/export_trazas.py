"""
Hojas de trazabilidad de los libros ambientales: «5. Puente inventario → MIP», «6. Reparto por actividad» y
«7. Fuente oficial». La cadena completa queda en fórmulas:

    hoja 7 (fuente oficial, tal cual) → hoja 5 (una fórmula por categoría apunta a sus celdas)
    hoja 5 (destinos de cada categoría) ← hoja 6 (SUMIF por categoría)
    hoja 6 (categoría × actividad) → hoja 1 (SUMIF por actividad = e)

Los controles vuelven a «0. Verificación» como (nombre, rango, tolerancia en Gg).
"""

from __future__ import annotations

import re

from openpyxl.styles import Font
from openpyxl.utils import column_index_from_string, get_column_letter as gcl

from . import export_libro as ex

HP, HR, HF = "5. Puente inventario → MIP", "6. Reparto por actividad", "7. Fuente oficial"
HC = "Correspondencia fuente ↔ MIP"
NUM = "#,##0.0"
GG = 1000.0                                                 # Mt → Gg
_NUMERO = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")


def _valor(v):
    """Texto del CSV → número cuando lo es; los códigos con cero a la izquierda («017», «0191») quedan como texto."""
    if v is None:
        return None
    s = str(v)
    if s in ("", "nan", "None"):
        return None
    if not _NUMERO.match(s.strip()):
        return s
    t = s.strip().lstrip("-")
    if len(t) > 1 and t[0] == "0" and t[1] != ".":
        return s
    f = float(s)
    return int(f) if f.is_integer() and re.fullmatch(r"-?\d+", s.strip()) else f


def _q(s) -> str:
    return str(s).replace('"', '""')


def escribir(wb, tz: dict, keys: list, rt: int, CE: str, tiene_hog: bool, enc, tit, PEGADO, NORM, NEG, NOTA, FT) -> list:
    P, Rp, Fu, meta = tz["puente"], tz["reparto"], tz["fuente"], tz["meta"]
    R0 = 5
    F = ex.FUENTE

    # ── 7. Fuente oficial ───────────────────────────────────────────────────
    wf = wb.create_sheet(HF)
    wf.sheet_view.showGridLines = False
    wf.cell(1, 1, "Fuente oficial — los datos tal como los publica el organismo").font = Font(
        name=F, bold=True, size=14, color=ex.AZUL)
    for i, (k, v) in enumerate(meta.items()):
        wf.cell(3 + i, 1, k).font = ex.CELDAB
        wf.cell(3 + i, 2, v).font = ex.CELDA
    h0 = 3 + len(meta) + 1
    cols = [str(c) for c in Fu.columns]
    for j, t in enumerate(cols):
        enc(wf, h0, 1 + j, t, 14)
    wf.column_dimensions["A"].width = 46
    for i, fila in enumerate(Fu.itertuples(index=False)):
        for j, v in enumerate(fila):
            val = _valor(v)
            if val is not None:
                c = wf.cell(h0 + 1 + i, 1 + j, val)
                c.font = NORM
                if isinstance(val, float):
                    c.number_format = "#,##0.000"
    wf.freeze_panes = wf.cell(h0 + 1, 2)
    colF = {c: gcl(1 + j) for j, c in enumerate(cols)}
    ult = h0 + len(Fu)

    def formula_fuente(refs) -> str:
        partes = []
        for r in refs:
            if isinstance(r, dict):
                crit = r.get("criterios") or [(r["por"], r["igual"])]
                rv = f"'{HF}'!${colF[r['sumifs']]}${h0 + 1}:${colF[r['sumifs']]}${ult}"
                cr = ",".join(f"'{HF}'!${colF[c]}${h0 + 1}:${colF[c]}${ult},\"{_q(v)}\"" for c, v in crit)
                partes.append(f"SUMIFS({rv},{cr})*{r['factor']!r}")
            else:
                fila, col, fac = r
                partes.append(f"'{HF}'!{colF[str(col)]}{h0 + 1 + int(fila)}*{fac!r}")
        return "=" + ("+".join(partes) if partes else "0")

    # ── 6. Reparto (antes que el puente: el puente la suma) ─────────────────
    wr = wb.create_sheet(HR)
    tit(wr, "Reparto: cuánto de cada categoría va a cada actividad (Gg CO2eq)",
        "Peso = participación de la actividad en la categoría. La suma por actividad es e (hoja 1); "
        "la suma por categoría, el puente (hoja 5).")
    hr = ["Código IPCC", "Categoría", "Código MIP", "Actividad", "Regla", "Peso", "Combustión CO2",
          "Combustión CH4+N2O", "No combustión", "Total", "Fila en hoja 1", "Fila en hoja 5"]
    for j, t in enumerate(hr):
        enc(wr, R0 - 1, 1 + j, t, 14)
    wr.column_dimensions["B"].width = 40
    wr.column_dimensions["D"].width = 50
    wr.column_dimensions["E"].width = 60
    fila1 = {str(k): R0 + i for i, k in enumerate(keys)}
    if tiene_hog:
        fila1["HOGARES"] = rt + 1
    fila_p = {str(c): R0 + i for i, c in enumerate(P.code)}
    for i, r in enumerate(Rp.itertuples(index=False)):
        f = R0 + i
        wr.cell(f, 1, str(r.code)).font = NEG
        wr.cell(f, 2, str(r.categoria)).font = NORM
        wr.cell(f, 3, str(r.codigo_mip)).font = NORM
        wr.cell(f, 4, str(r.actividad)).font = NORM
        wr.cell(f, 5, str(r.regla)).font = NORM
        c = wr.cell(f, 6, float(r.peso)); c.number_format = "0.0000%"; c.font = NORM
        for j, v in enumerate([r.comb_CO2_Mt, r.comb_CH4N2O_Mt, r.no_comb_Mt]):
            c = wr.cell(f, 7 + j, float(v) * GG); c.number_format = NUM; c.fill = PEGADO; c.font = NORM
        c = wr.cell(f, 10, f"=G{f}+H{f}+I{f}"); c.number_format = NUM; c.font = NEG
        wr.cell(f, 11, fila1[str(r.codigo_mip)]).font = NORM
        wr.cell(f, 12, fila_p[str(r.code)]).font = NORM
    wr.freeze_panes = "C5"
    nr = R0 + max(len(Rp), 1) - 1

    # ── 5. Puente ───────────────────────────────────────────────────────────
    wp = wb.create_sheet(HP)
    tit(wp, "Puente: cada categoría del inventario oficial → actividades de la MIP (Gg CO2eq)",
        "En amarillo: valor leído de la fuente. «Fuente oficial» es una fórmula que apunta a la(s) celda(s) de la hoja 7; "
        "«Reparto» suma la hoja 6. Las diferencias tienen que dar 0.")
    hp = ["Código IPCC", "Categoría", "Combustión CO2", "Combustión CH4+N2O", "No combustión", "Total usado",
          "Fuente oficial (fórmula → hoja 7)", "Dif. usado − fuente", "→ Sectores de la MIP", "→ Hogares",
          "→ No asignada", "→ Excluida (uso de la tierra)", "Dif. total − destinos", "Reparto (Σ hoja 6)",
          "Dif. reparto − (sectores + hogares)", "Regla de asignación"]
    for j, t in enumerate(hp):
        enc(wp, R0 - 1, 1 + j, t, 15)
    wp.column_dimensions["A"].width = 13
    wp.column_dimensions["B"].width = 50
    wp.column_dimensions["P"].width = 120
    fin = R0 + len(P) - 1
    for i, r in enumerate(P.itertuples(index=False)):
        f = R0 + i
        wp.cell(f, 1, str(r.code)).font = NEG
        wp.cell(f, 2, str(r.categoria)).font = NORM
        for j, v in enumerate([r.comb_CO2_Mt, r.comb_CH4N2O_Mt, r.no_comb_Mt]):
            c = wp.cell(f, 3 + j, float(v) * GG); c.number_format = NUM; c.fill = PEGADO; c.font = NORM
        for j, v in enumerate([r.sectores_Mt, r.hogares_Mt, r.no_asignada_Mt, r.excluida_Mt]):
            c = wp.cell(f, 9 + j, float(v) * GG); c.number_format = NUM; c.fill = PEGADO; c.font = NORM
        formulas = {6: (f"=C{f}+D{f}+E{f}", NUM), 7: (formula_fuente(r.ref), NUM), 8: (f"=F{f}-G{f}", "0.000"),
                    13: (f"=F{f}-SUM(I{f}:L{f})", "0.000"),
                    14: (f"=SUMIF('{HR}'!$L$5:$L${nr},ROW(),'{HR}'!$J$5:$J${nr})", NUM),
                    15: (f"=N{f}-(I{f}+J{f})", "0.000")}
        for j, (fx, fmt) in formulas.items():
            c = wp.cell(f, j, fx); c.number_format = fmt; c.font = NORM
        wp.cell(f, 16, str(r.regla)).font = NORM
    tp = fin + 1
    wp.cell(tp, 2, "Total del inventario").font = NEG
    for j in range(3, 16):
        cl = gcl(j)
        c = wp.cell(tp, j, f"=SUM({cl}{R0}:{cl}{fin})"); c.number_format = NUM; c.font = NEG; c.fill = FT
    hog_e = f"+'1. Emisiones'!{CE}{rt + 1}" if tiene_hog else ""
    wp.cell(tp + 2, 2, "Cierre con la hoja 1: Σ e (sectores) + hogares + no asignada − (total − excluida)").font = NEG
    c = wp.cell(tp + 2, 7, f"='1. Emisiones'!{CE}{rt}{hog_e}+K{tp}-(F{tp}-L{tp})"); c.number_format = "0.000"; c.font = NEG
    wp.freeze_panes = "C5"

    # ── control por actividad en la hoja 1 ──────────────────────────────────
    w1 = wb["1. Emisiones"]
    ce = column_index_from_string(CE)
    enc(w1, R0 - 1, ce + 1, "Σ reparto (hoja 6)", 16)
    enc(w1, R0 - 1, ce + 2, "Dif. e − reparto", 14)
    for f in list(range(R0, R0 + len(keys))) + ([rt + 1] if tiene_hog else []):
        c = w1.cell(f, ce + 1, f"=SUMIF('{HR}'!$K$5:$K${nr},ROW(),'{HR}'!$J$5:$J${nr})"); c.number_format = NUM; c.font = NORM
        c = w1.cell(f, ce + 2, f"={CE}{f}-{gcl(ce + 1)}{f}"); c.number_format = "0.000"; c.font = NORM
    d1 = gcl(ce + 2)
    chequeos = [
        ("Fuente oficial (hoja 7) = valor usado (hoja 5), por categoría", f"'{HP}'!H{R0}:H{fin}", 0.01),
        ("Valor usado = sectores + hogares + no asignada + excluida", f"'{HP}'!M{R0}:M{fin}", 0.01),
        ("Puente (hoja 5) = reparto (hoja 6), por categoría", f"'{HP}'!O{R0}:O{fin}", 0.01),
        ("Reparto (hoja 6) = e (hoja 1), por actividad", f"'1. Emisiones'!{d1}{R0}:{d1}{R0 + len(keys) - 1}", 0.01),
    ]
    if tiene_hog:
        chequeos.append(("Hogares: reparto (hoja 6) = hoja 1", f"'1. Emisiones'!{d1}{rt + 1}", 0.01))
    chequeos.append(("Cierre: Σ e + hogares + no asignada = inventario sin uso de la tierra", f"'{HP}'!G{tp + 2}", 0.05))
    return chequeos


def _bloque(code: str, excluida: bool) -> str:
    """Rama del árbol IPCC a la que pertenece la categoría, para filtrar la hoja."""
    if excluida:
        return "Uso de la tierra (excluido)"
    c = code.replace(".", "")
    for p, t in (("1A1", "1A1 Industrias de la energía"), ("1A2", "1A2 Manufactura y construcción"), ("1A3", "1A3 Transporte"),
                 ("1A4", "1A4 Comercial, residencial y agro"), ("1A5", "1A5 No especificado"), ("1B", "1B Fugitivas"), ("1C", "1C Transporte de CO2"),
                 ("2", "2 Procesos industriales y uso de productos"), ("3", "3 Agropecuario")):
        if c.startswith(p):
            return t
    return "Residuos"


def _tipo(n_act: int, hog: bool) -> str:
    if hog:
        return "Hogares" if n_act == 0 else f"Sectores + hogares (1 → {n_act} + hogares)"
    return "Directa (1 → 1)" if n_act == 1 else f"Reparto (1 → {n_act})"


def escribir_correspondencia(wb, tz: dict, keys: list, names: dict, rt: int, CE: str, tiene_hog: bool,
                             enc, tit, NORM, NEG, NOTA, FT) -> tuple:
    """Hoja «Correspondencia fuente ↔ MIP»: qué actividad(es) de la MIP recibe cada categoría del inventario oficial
    (una fila por pareja) y, a la derecha, la vista inversa. Los Gg apuntan a las hojas 5 y 6; devuelve el control
    de cierre para «0. Verificación». Se llama después de `escribir` (las hojas 5 y 6 tienen que existir)."""
    P, Rp, meta, fichas = tz["puente"], tz["reparto"], tz["meta"], tz.get("fichas")
    R0 = 5
    fila_p = {str(c): R0 + i for i, c in enumerate(P.code)}
    Rp = Rp.reset_index(drop=True).assign(fila6=lambda d: R0 + d.index, code=lambda d: d.code.astype(str),
                                          codigo_mip=lambda d: d.codigo_mip.astype(str))
    nombre = {str(k): str(names[k]) for k in keys}
    nombre["HOGARES"] = "Hogares — emisiones directas"

    wc = wb.create_sheet(HC)
    tit(wc, f"Correspondencia: categorías del inventario oficial ↔ actividades de la MIP",
        f"Clasificación de origen: {meta.get('Documento', '')} — {meta.get('Institución', '')}. "
        "Una fila por pareja categoría × actividad, con su justificación; a la derecha, la vista inversa (actividad ← categorías).")
    wc.cell(3, 1, "Tipos: Directa (1 → 1) = la categoría va entera a una actividad · Reparto (1 → n) = se distribuye "
                  "entre n actividades según el criterio · Hogares = combustión directa de los hogares, fuera de la MIP · "
                  "No asignada = la fuente no permite saber quién emite · Excluida = uso de la tierra (LULUCF), fuera del alcance. "
                  "Confianza: A dato o definición directa · B fuente oficial con un supuesto menor · C grupo conocido, reparto por clave "
                  "aproximada · N no asignada por falta de evidencia · E fuera del alcance.").font = NOTA
    hc = ["Código IPCC", "Categoría (como la publica la fuente)", "Tipo de correspondencia", "Código MIP",
          "Actividad de la MIP", "Criterio de asignación", "Gg CO2eq asignados", "Participación en la categoría",
          "Confianza", "Justificación y fuente", "Rama del inventario"]
    for j, (t, w) in enumerate(zip(hc, [13, 48, 26, 12, 58, 70, 14, 14, 10, 90, 30])):
        enc(wc, R0 - 1, 1 + j, t, w)

    f = R0
    por_act: dict[str, list[str]] = {}
    for p in P.itertuples(index=False):
        code = str(p.code)
        fp = fila_p[code]
        g = Rp[Rp.code == code]
        if len(g):
            hog = (g.codigo_mip == "HOGARES").any()
            tipo = _tipo(int(g.codigo_mip[g.codigo_mip != "HOGARES"].nunique()), bool(hog))
            pesos = g.peso.astype(float) / max(float(g.peso.astype(float).sum()), 1e-300)
            filas = [(r.codigo_mip, nombre.get(r.codigo_mip, str(r.actividad)), "" if tipo.startswith("Directa") else str(r.regla), f"='{HR}'!J{r.fila6}",
                      f"=IF(ABS('{HP}'!F{fp})<1E-9,{float(w)!r},'{HR}'!J{r.fila6}/'{HP}'!F{fp})")
                     for r, w in zip(g.itertuples(index=False), pesos)]
            for r in g.itertuples(index=False):
                if code not in por_act.setdefault(r.codigo_mip, []):
                    por_act[r.codigo_mip].append(code)
        else:
            if abs(float(p.no_asignada_Mt)) > 0:
                tipo, dest = "No asignada", "La fuente no permite saber quién emite: queda fuera del vector e"
            elif abs(float(p.excluida_Mt)) > 0:
                tipo, dest = "Excluida (uso de la tierra)", "Fuera del alcance: el vector no incluye LULUCF"
            else:
                continue                                    # sin emisión este año: no genera ninguna asociación (sigue en la hoja 5)
            filas = [("—", dest, str(p.regla), f"='{HP}'!F{fp}", "=1")]
        no_asig = abs(float(p.no_asignada_Mt)) > 0 and len(g) > 0     # parte a sectores u hogares y parte sin asignar
        if no_asig:
            filas.append(("—", "La fuente no permite saber quién emite: queda fuera del vector e", str(p.regla), f"='{HP}'!K{fp}",
                          f"='{HP}'!K{fp}/'{HP}'!F{fp}"))
        conf, just = ("", "")
        if fichas is not None and code in fichas.index:
            conf, just = fichas.loc[code, "confianza"], fichas.loc[code, "justificacion"]
        rama = _bloque(code, abs(float(p.excluida_Mt)) > 0)
        for cod_mip, act, regla, gg, part in filas:
            for j, v in enumerate([code, str(p.categoria), tipo, cod_mip, act, regla]):
                wc.cell(f, 1 + j, v).font = NEG if j == 0 else NORM
            c = wc.cell(f, 7, gg); c.number_format = NUM; c.font = NORM
            c = wc.cell(f, 8, part); c.number_format = "0.0%"; c.font = NORM
            wc.cell(f, 9, conf).font = NEG
            wc.cell(f, 10, just).font = NORM
            wc.cell(f, 11, rama).font = NORM
            f += 1
    fin = f - 1
    tp = fin + 1
    wc.cell(tp, 2, "Total del inventario (= hoja 5, «Total usado»)").font = NEG
    c = wc.cell(tp, 7, f"=SUM(G{R0}:G{fin})"); c.number_format = NUM; c.font = NEG; c.fill = FT
    ultp = R0 + len(P) - 1
    wc.cell(tp + 1, 2, "Diferencia con la hoja 5 (tiene que dar 0)").font = NORM
    c = wc.cell(tp + 1, 7, f"=G{tp}-'{HP}'!F{ultp + 1}"); c.number_format = "0.000"; c.font = NORM
    wc.auto_filter.ref = f"A{R0 - 1}:K{fin}"

    # ── vista inversa: actividad de la MIP ← categorías oficiales ────────────
    c0 = 13
    for j, (t, w) in enumerate(zip(["Código MIP", "Actividad de la MIP", "Nº de categorías",
                                    "Categorías oficiales que la alimentan (códigos IPCC)", "e — Gg CO2eq (hoja 1)"],
                                   [12, 58, 11, 60, 14])):
        enc(wc, R0 - 1, c0 + j, t, w)
    wc.column_dimensions[gcl(c0 - 1)].width = 3
    acts = [str(k) for k in keys] + (["HOGARES"] if tiene_hog else [])
    for i, k in enumerate(acts):
        r = R0 + i
        cats = por_act.get(k, [])
        f1 = rt + 1 if k == "HOGARES" else R0 + i
        for j, v in enumerate([k, nombre.get(k, k), len(cats), ", ".join(cats) if cats else "— (ninguna: e = 0)"]):
            wc.cell(r, c0 + j, v).font = NEG if j == 0 else NORM
        c = wc.cell(r, c0 + 4, f"='1. Emisiones'!{CE}{f1}"); c.number_format = NUM; c.font = NORM
    wc.freeze_panes = "C5"
    return ("Correspondencia: Σ parejas = total del inventario (hoja 5)", f"'{HC}'!G{tp + 1}", 0.05)
