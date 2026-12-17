"""
Correspondencias rama de actividad de la encuesta de hogares → sector de la MIP, un Excel para presentar.

    py -3 scripts/empleo_correspondencias.py        →  empleo/Correspondencias_CIIU_sector_MIP.xlsx

La tabla de cada país sale de scripts/empleo_puente.py, la misma que usa el cálculo: lo que se muestra es exactamente
lo que se aplica. Una fila por (código de la encuesta, condición, sector de la MIP). La columna de ocupados es el
resultado de asignar a cada persona de la encuesta del año foco con esa tabla: cada persona se cuenta una sola vez y la
columna suma el total de la encuesta.

Hojas: Metodología · Resumen · Ponderador · Colombia · Argentina · Brasil · México · Uruguay · Colombia Rev. 3 y Rev. 4.
Las columnas Validación y Comentario de cada hoja de país son para que el equipo registre su revisión.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
import _co_oficial as co  # noqa: E402
import empleo_multiplicadores as em  # noqa: E402
import empleo_puente as pu  # noqa: E402
from ambiental_oecd import leer_libro  # noqa: E402
from estructural import _vectores  # noqa: E402

ROOT = em.ROOT
OUT = ROOT / "empleo" / "Correspondencias_CIIU_sector_MIP.xlsx"

AZ, AZC, VER, AMA, ROJ, GRI = "1F4E78", "DDEBF7", "E2EFDA", "FFF2CC", "FCE4D6", "F2F2F2"
fill = lambda c: PatternFill("solid", fgColor=c)
LIN = Border(bottom=Side(style="thin", color="D9D9D9"))
COLOR_TIPO = {pu.DIRECTA: None, pu.CONDICIONAL: AZC, pu.REPARTO: AMA, pu.INCOMPLETO: VER, pu.SIN: GRI}
TIPOS = [pu.DIRECTA, pu.CONDICIONAL, pu.REPARTO, pu.INCOMPLETO, pu.SIN]

# país → (hoja, año de la encuesta, año de la MIP, encuesta, variable, clasificación, origen de la tabla)
FOCO = {
    "colombia": ("Colombia", 2023, 2023, "GEIH 2023", "RAMA4D_R4", "CIIU Rev. 4 A.C. (clase, 4 díg.)",
                 "OFICIAL: correlativa del DANE (nomenclatura de actividades, cuentas nacionales base 2015)"),
    "argentina": ("Argentina", 2023, 2023, "EPH 2023 (4 trimestres)", "PP04B_COD", "CAES-MERCOSUR 1.0 (clase, 4 díg.)",
                  "PROPIA: no hay correlativa oficial CAES → ClaNAE de la MIP; se construyó clase por clase con la "
                  "correspondencia ONU CIIU Rev. 4 → Rev. 3.1"),
    "brasil": ("Brasil", 2015, 2015, "PNAD Contínua 2015", "V4013", "CNAE-Domiciliar 2.0 (clase, 5 díg.)",
               "OFICIAL en su mayor parte: Tradutor atividade SCN × CNAE 2.0 del IBGE; clase domiciliar ubicada a mano "
               "sólo en las divisiones que el IBGE abre en varias actividades"),
    "mexico": ("México", 2018, 2018, "ENIGH 2018", "trabajos.scian", "Catálogo de actividad ENIGH (SCIAN 2013 adaptado)",
               "PROPIA sobre catálogos oficiales: catálogo ENIGH 2018 ↔ ramas SCIAN de la MIP del INEGI, código por código"),
    "uruguay": ("Uruguay", 2017, 2017, "ECH 2017", "f72_2", "CIIU Rev. 4 (clase, 4 díg.)",
                "OFICIAL: anexo CIIU Rev. 4 → actividades del COU del BCU (leído por OCR y cotejado completo con el PDF)"),
}
CORREGIDAS_CO = {"0162": "A0102 (Ganadería)", "0170": "A0102 (Ganadería)", "1084": "028 (Molinería y otros alimentos)",
                 "1089": "028 (Molinería y otros alimentos)"}




# ───────────────────────────── datos ─────────────────────────────

def libro(clave, anio):
    F = em.FUENTES[clave]
    return ROOT / "matrices" / F["pais"] / F["libro"].format(anio=anio)


def encuesta_cruda(clave, anio_enc, codes, anio_mip) -> pd.DataFrame | None:
    """Personas de la encuesta (codigo, publico, w, mujer, asal) con la misma lectura y caché que el cálculo."""
    import empleo_mip as mm
    mm.encuesta(clave, anio_enc, codes, anio_mip)
    df = mm._CACHE[(clave, anio_enc)][0].copy()
    df["codigo"] = df.codigo.astype(str)
    df["publico"] = df.publico.fillna(False).astype(bool)
    return df


def peso_alternativo(tipo: str, clave: str, anio: int, codes: list[str]) -> pd.Series:
    """Ponderadores alternativos para la sensibilidad: producción bruta o VAB de la MIP (sin información de empleo)."""
    ruta = libro(clave, anio)
    if tipo == "insumo":
        return pu.peso(clave, anio, codes)[0]
    if tipo == "produccion":
        return leer_libro(ruta)["x"].reindex(codes).astype(float).clip(lower=0.0).fillna(0.0)
    return _vectores(ruta, codes).va.clip(lower=0.0).set_axis(codes)


# ───────────────────────────── tabla por país ─────────────────────────────

def filas_pais(clave: str) -> tuple[pd.DataFrame, dict]:
    hoja, anio_enc, anio_mip, *_ = FOCO[clave]
    ruta = libro(clave, anio_mip)
    m = leer_libro(ruta)
    codes, names = list(m["codes"]), m["names"]
    p, fuente_p = pu.peso(clave, anio_mip, codes)
    p = p.reindex(codes).fillna(0.0)
    T = pu.tabla(clave)
    df = encuesta_cruda(clave, anio_enc, codes, anio_mip)
    info = dict(codes=codes, names=names, fuente_peso=fuente_p, ruta=ruta, df=df, p=p)
    if df is not None:
        A, res = pu.asignar(df[["codigo", "publico", "w"]], clave, codes, p)
        G = A.groupby(["codigo", "publico", "codigo_mip"]).w.sum().reset_index()
        por_cod = df.groupby(["codigo", "publico"]).w.sum()
        info.update(res=res, total=float(df.w.sum()), asignado=float(A.w.sum()), casos=len(df))
    else:
        G, por_cod = None, None
        info.update(res={}, total=np.nan, asignado=np.nan, casos=0)

    def ocupados(code, pub, d):
        if G is None:
            return np.nan
        s = G[(G.codigo == code) & (G.codigo_mip == d)]
        if pub is not None:
            s = s[s.publico == pub]
        return float(s.w.sum())

    def sin_asignar(code):
        if por_cod is None:
            return np.nan
        return float(por_cod[por_cod.index.get_level_values(0) == code].sum())

    out = []

    def fila(r_cod, desc, nivel, tipo, cond, d, frac, oc, regla):
        out.append({"Código de la encuesta": r_cod, "Descripción (clasificador oficial)": desc, "Nivel del código": nivel,
                    "Tipo": tipo, "Aplica a": cond, "Sector MIP": d,
                    "Nombre del sector MIP": names.get(d, "") if d else "",
                    "% del código que va a este sector": frac, "Ocupados asignados (expandidos)": oc,
                    "Regla / observación": regla})

    for r in T.itertuples(index=False):
        if r.tipo == pu.SIN:
            fila(r.codigo, r.descripcion, r.nivel, r.tipo, "Todos", "", np.nan, sin_asignar(r.codigo), r.regla)
            continue
        conds = ([("Empleo privado", False, r.dest_priv), ("Empleo público", True, r.dest_pub)]
                 if r.tipo == pu.CONDICIONAL else [("Todos", None, r.dest_priv)])
        for cond, pub, dest in conds:
            if r.tipo == pu.INCOMPLETO:
                s = pd.Series(dtype=float)
                if G is not None:
                    g = G[G.codigo == r.codigo]
                    if pub is not None:
                        g = g[g.publico == pub]
                    s = g.groupby("codigo_mip").w.sum()
                if s.sum() > 0:
                    for d, v in s.sort_values(ascending=False).items():
                        fila(r.codigo, r.descripcion, r.nivel, r.tipo, cond, d, v / s.sum(), float(v), r.regla)
                else:
                    for d in pu._en_libro(dest, codes, clave):
                        fila(r.codigo, r.descripcion, r.nivel, r.tipo, cond, d, np.nan, 0.0 if G is not None else np.nan,
                             r.regla + " (sin casos en la encuesta)")
                continue
            ds = pu._en_libro(dest, codes, clave)
            q = p[ds] / p[ds].sum() if p[ds].sum() > 0 else pd.Series(1.0 / len(ds), index=ds)
            regla = r.regla
            if r.tipo == pu.REPARTO and not regla:
                regla = "El código abarca varios sectores de la MIP."
            for d in ds:
                fila(r.codigo, r.descripcion, r.nivel, r.tipo, cond, d, float(q[d]), ocupados(r.codigo, pub, d), regla)
    # códigos que trae la encuesta y no están en el clasificador (errores de captura o versiones anteriores)
    if G is not None:
        fuera = sorted(set(por_cod.index.get_level_values(0)) - set(T.codigo))
        for c in fuera:
            s = G[G.codigo == c].groupby("codigo_mip").w.sum()
            if s.sum() > 0:
                for d, v in s.items():
                    fila(c, "(código no listado en el clasificador)", "—", pu.INCOMPLETO, "Todos", d, v / s.sum(), float(v),
                         "Se reparte como las personas de su grupo (mismos 3 ó 2 primeros dígitos) con código válido.")
            else:
                fila(c, "(código no listado en el clasificador)", "—", pu.SIN, "Todos", "", np.nan, sin_asignar(c),
                     "Sin grupo reconocible: se excluye.")
    D = pd.DataFrame(out)
    if G is not None:
        asig = D.loc[D.Tipo != pu.SIN, "Ocupados asignados (expandidos)"].sum()
        tot = D["Ocupados asignados (expandidos)"].sum()
        assert abs(asig - info["asignado"]) < 1e-6 * info["total"], (clave, asig, info["asignado"])
        assert abs(tot - info["total"]) < 1e-6 * info["total"], (clave, tot, info["total"])
    return D, info


def colombia_dane(D: pd.DataFrame) -> pd.DataFrame:
    """Añade a la hoja de Colombia la agrupación de la correlativa oficial del DANE y si coincide."""
    of = co.oficial()
    nuestro = D[D.Tipo != pu.SIN].groupby("Código de la encuesta")["Sector MIP"].apply(set)
    dane_txt, ok = [], []
    for c in D["Código de la encuesta"]:
        o = of[of.clase == c]
        if not len(o):
            dane_txt.append("—")
            ok.append("Clase 2022" if c in nuestro.index else "—")
            continue
        dane_txt.append(" / ".join(sorted(set(o.dane + " " + o.dane_nombre.str[:55]))))
        if nuestro.get(c, set()) == set(o.mip):
            ok.append("Sí (corregida)" if c in CORREGIDAS_CO else "Sí")
        else:
            ok.append(f"No (DANE: {', '.join(sorted(set(o.mip)))})")
    D = D.copy()
    D["Agrupación DANE"] = dane_txt
    D["Coincide con DANE"] = ok
    return D


# ───────────────────────────── sensibilidad ─────────────────────────────

def sens_argentina(anio=2023):
    """Empleo y multiplicadores de Argentina con tres ponderadores del reparto (sólo en Argentina y Uruguay el
    ponderador cambia el empleo por actividad; en el resto sólo cambia la composición)."""
    orig = pu.peso
    R = {}
    try:
        for t in ("insumo", "produccion", "vab"):
            pu.peso = orig if t == "insumo" else \
                (lambda tt: (lambda pais, a, codes: (peso_alternativo(tt, pais, a, codes), tt)))(t)
            R[t] = em.calcular("argentina", anio)["T"].set_index("codigo")
            pu.peso = orig
    finally:
        pu.peso = orig
    base = R["insumo"]
    nom = {"insumo": "Insumo de trabajo (elegido)", "produccion": "Producción bruta", "vab": "Valor agregado bruto"}
    agg = []
    for t, T in R.items():
        agg.append({"Ponderador": nom[t], "Empleo total": T.empleo.sum(),
                    "Multiplicador medio (ponderado por empleo)": float((T.multiplicador * T.empleo).sum() / T.empleo.sum()),
                    "Multiplicador mediano": float(T.multiplicador.median()),
                    "Sectores prioritarios": int(T.prioritario.sum()),
                    "Prioritarios en común con el elegido": int((T.prioritario & base.prioritario).sum()),
                    "Correlación de rangos del multiplicador con el elegido":
                        float(T.multiplicador.rank().corr(base.multiplicador.rank()))})
    det = pd.DataFrame({"Sector MIP": base.index, "Nombre del sector MIP": base.actividad.to_numpy(),
                        "Empleo · insumo de trabajo": base.empleo.to_numpy(),
                        "Empleo · producción": R["produccion"].empleo.reindex(base.index).to_numpy(),
                        "Empleo · VAB": R["vab"].empleo.reindex(base.index).to_numpy()})
    e0 = det["Empleo · insumo de trabajo"].replace(0, np.nan)
    det["Cambio máx. vs elegido (%)"] = np.maximum((det["Empleo · producción"] / e0 - 1).abs(),
                                                   (det["Empleo · VAB"] / e0 - 1).abs())
    det["Mult. · insumo de trabajo"] = base.multiplicador.to_numpy()
    det["Mult. · producción"] = R["produccion"].multiplicador.reindex(base.index).to_numpy()
    det["Mult. · VAB"] = R["vab"].multiplicador.reindex(base.index).to_numpy()
    dif = det[["Empleo · producción", "Empleo · VAB"]].sub(det["Empleo · insumo de trabajo"], axis=0).abs().max(axis=1)
    det = det[(det["Cambio máx. vs elegido (%)"] > 0.05) & (dif > 5000)]
    return pd.DataFrame(agg), det.sort_values("Empleo · insumo de trabajo", ascending=False)


def sens_composicion(clave, info) -> dict:
    """México / Brasil / Colombia: el empleo por sector viene de cuentas nacionales; el ponderador sólo cambia la
    composición (sexo, asalariados). Diferencia en puntos porcentuales frente al insumo de trabajo."""
    df, codes, anio = info["df"], info["codes"], FOCO[clave][2]
    comp = {}
    for t in ("insumo", "produccion", "vab"):
        p = peso_alternativo(t, clave, anio, codes)
        A, _ = pu.asignar(df[["codigo", "publico", "w", "mujer", "asal"]], clave, codes, p)
        A = A.assign(wm=A.w * A.mujer, wa=A.w * A.asal)
        g = A.groupby("codigo_mip")[["w", "wm", "wa"]].sum()
        comp[t] = pd.DataFrame({"mujer": g.wm / g.w, "asal": g.wa / g.w, "n": A.groupby("codigo_mip").size()})
    b = comp["insumo"]
    E = info["p"] if clave in ("mexico", "brasil") else b.n.astype(float)
    peso = E.reindex(b.index).fillna(0.0)
    peso = peso / peso.sum()
    out = {}
    for t in ("produccion", "vab"):
        c = comp[t].reindex(b.index)
        for v, nom in (("mujer", "% mujeres"), ("asal", "% asalariados")):
            d = (c[v] - b[v]).abs() * 100
            out[(t, nom, "medio")] = float((d.fillna(0) * peso).sum())
            out[(t, nom, "máximo")] = float(d[b.n >= 30].max())
    return out



# ───────────────────────────── formato ─────────────────────────────

FUENTE = "Arial"
C_ENC, C_SUB, C_BANDA, C_LINEA, C_TXT2 = "2F4F6F", "D9E1EA", "F4F6F8", "BFC8D2", "5A6570"
F_NORMAL = Font(name=FUENTE, size=10)
F_NEG = Font(name=FUENTE, size=10, bold=True)
F_ENC = Font(name=FUENTE, size=10, bold=True, color="FFFFFF")
F_TIT = Font(name=FUENTE, size=13, bold=True, color=C_ENC)
F_SEC = Font(name=FUENTE, size=11, bold=True, color=C_ENC)
F_GRIS = Font(name=FUENTE, size=9, color=C_TXT2)
F_GRIS_I = Font(name=FUENTE, size=9, italic=True, color=C_TXT2)
F_ROJO = Font(name=FUENTE, size=10, bold=True, color="C00000")
F_EDIT = Font(name=FUENTE, size=10, color="0000FF")
B_FINO = Border(bottom=Side(style="hair", color=C_LINEA))
B_ENC = Border(bottom=Side(style="thin", color=C_ENC))
B_TOT = Border(top=Side(style="thin", color=C_ENC))
fill = lambda c: PatternFill("solid", fgColor=c)
ARR = Alignment(vertical="top")
ARR_W = Alignment(vertical="top", wrap_text=True)
CEN = Alignment(horizontal="center", vertical="top")

# rótulos cortos del tipo (los que se ven en las hojas y usan las fórmulas del resumen)
TIPO_TXT = {pu.DIRECTA: "Directa", pu.CONDICIONAL: "Condicional", pu.REPARTO: "Reparto", pu.INCOMPLETO: "Incompleto",
            pu.SIN: "Sin sector"}
TIPO_FILL = {"Directa": None, "Condicional": "E3ECF6", "Reparto": "FBF0D9", "Incompleto": "E6F0E0", "Sin sector": "ECECEC"}
COLS = [  # (columna de filas_pais, rótulo, ancho, formato)
    ("Código de la encuesta", "Código", 9, None),
    ("Descripción (clasificador oficial)", "Descripción", 46, None),
    ("Nivel del código", "Nivel", 15, None),
    ("Tipo", "Tipo", 11, None),
    ("Aplica a", "Aplica a", 13, None),
    ("Sector MIP", "Sector MIP", 10, None),
    ("Nombre del sector MIP", "Nombre del sector MIP", 40, None),
    ("% del código que va a este sector", "Participación", 13, "0.0%"),
    ("Ocupados asignados (expandidos)", "Ocupados", 12, "#,##0"),
    ("Regla / observación", "Nota", 46, None),
]
COLS_CO = [("Agrupación DANE", "Agrupación DANE (correlativa base 2015)", 36, None),
           ("Coincide con DANE", "Coincide con DANE", 12, None)]
VALID = [("Validación", 12), ("Comentario", 34)]
FILA_ENC = 9                                        # fila del encabezado de las hojas por país


def celda(ws, f, c, v, font=F_NORMAL, al=ARR, fmt=None, borde=None, relleno=None):
    x = ws.cell(f, c, None if (isinstance(v, float) and pd.isna(v)) else v)
    x.font, x.alignment = font, al
    if fmt:
        x.number_format = fmt
    if borde:
        x.border = borde
    if relleno:
        x.fill = fill(relleno)
    return x


def encabezado(ws, f, rotulos, anchos=None):
    for j, t in enumerate(rotulos, 1):
        celda(ws, f, j, t, F_ENC, Alignment(vertical="center", wrap_text=True), relleno=C_ENC)
        if anchos:
            ws.column_dimensions[get_column_letter(j)].width = anchos[j - 1]
    ws.row_dimensions[f].height = 40


def titulo(ws, t, sub=None):
    celda(ws, 1, 1, t, F_TIT)
    if sub:
        celda(ws, 2, 1, sub, F_GRIS_I)
    ws.sheet_view.showGridLines = False


def texto(ws, f, t, ancho_cols, font=F_NORMAL, alto=None):
    """Párrafo en celdas combinadas; alto en líneas (aprox.)."""
    celda(ws, f, 1, t, font, ARR_W)
    ws.merge_cells(start_row=f, start_column=1, end_row=f, end_column=ancho_cols)
    if alto is None:
        alto = max(1, int(len(str(t)) / 150) + 1)
    ws.row_dimensions[f].height = 14 * alto
    return f + 1


def tabla_simple(ws, f, df, anchos=None, fmt=None, wrap=()):
    encabezado(ws, f, list(df.columns), anchos)
    for i, r in enumerate(df.itertuples(index=False), f + 1):
        for j, v in enumerate(r, 1):
            col = df.columns[j - 1]
            celda(ws, i, j, v, al=ARR_W if col in wrap else ARR, fmt=(fmt or {}).get(col), borde=B_FINO)
    return f + len(df) + 1


def imprimir(ws, fila_enc=None):
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    if fila_enc:
        ws.print_title_rows = f"{fila_enc}:{fila_enc}"
    ws.oddFooter.left.text = "&A"
    ws.oddFooter.right.text = "Página &P de &N"


# ───────────────────────────── hojas ─────────────────────────────

def hoja_notas(wb, fecha):
    ws = wb.active
    ws.title = "Metodología"
    titulo(ws, "Correspondencia entre la rama de actividad de las encuestas de hogares y los sectores de la MIP",
           f"Documento para validación · {fecha}")
    for j, w in enumerate([16, 30, 30, 30, 30, 30], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    N = 6
    f = 4
    celda(ws, f, 1, "1. Objeto", F_SEC); f += 1
    f = texto(ws, f, "El empleo de cada sector de la MIP se toma de cuentas nacionales. Las encuestas de hogares se usan "
                     "para abrir ese empleo por sexo, categoría ocupacional, ocupación y calificación; en Argentina y "
                     "Colombia, además, para distribuir el empleo oficial de cada sección o agrupación entre las "
                     "actividades de la MIP. En "
                     "Uruguay, donde cuentas nacionales no publica empleo, el nivel también proviene de la encuesta. Este libro documenta en "
                     "qué sector de la MIP se ubica cada persona de la encuesta según su rama de actividad. Es la misma "
                     "tabla que aplica el cálculo.", N, alto=3)
    f += 1
    celda(ws, f, 1, "2. Criterios de asignación", F_SEC); f += 1
    crit = pd.DataFrame([
        ("Nivel", "Cada persona se asigna con el código más detallado que registra la encuesta. Cada persona tiene un "
                  "único código, de modo que no se cuenta a la vez en la clase y en la división."),
        ("Directa", "El código corresponde a un solo sector de la MIP."),
        ("Condicional", "El código corresponde a dos sectores que la MIP separa según el productor sea público o "
                        "privado. Se resuelve con la pregunta de la encuesta sobre el empleador (cuadro 3)."),
        ("Reparto", "El código abarca varios sectores de la MIP. La persona se distribuye en proporción al insumo de "
                    "trabajo de esos sectores según cuentas nacionales (hoja Ponderador)."),
        ("Incompleto", "La persona tiene un código menos detallado que el resto (solo la división o «no especificado»). "
                       "Se distribuye como las personas de su mismo grupo que tienen el código completo."),
        ("Sin sector", "Organismos extraterritoriales, trabajo en el exterior o actividad no declarada. Se excluyen de "
                       "las aperturas; el nivel de empleo no cambia porque proviene de cuentas nacionales."),
    ], columns=["Tipo", "Criterio"])
    encabezado(ws, f, ["Tipo", "Criterio"])
    ws.merge_cells(start_row=f, start_column=2, end_row=f, end_column=N)
    for i, r in enumerate(crit.itertuples(index=False), f + 1):
        celda(ws, i, 1, r.Tipo, F_NEG, relleno=TIPO_FILL.get(r.Tipo), borde=B_FINO)
        celda(ws, i, 2, r.Criterio, al=ARR_W, borde=B_FINO)
        ws.merge_cells(start_row=i, start_column=2, end_row=i, end_column=N)
        ws.row_dimensions[i].height = 28
    f += len(crit) + 2
    celda(ws, f, 1, "3. Encuestas y variables por país", F_SEC); f += 1
    paises = pd.DataFrame([
        ("Colombia", "GEIH 2023", "RAMA4D_R4 · CIIU Rev. 4 A.C.", "P6430 = 2 (empleado del gobierno)",
         "No aplica", "Correlativa oficial DANE"),
        ("Argentina", "EPH 2023", "PP04B_COD · CAES-MERCOSUR 1.0", "PP04A = 1 (establecimiento estatal)",
         "Puestos INDEC por sección; VAB dentro de la sección", "Propia (CIIU Rev. 4 → Rev. 3.1)"),
        ("Brasil", "PNAD Contínua 2015", "V4013 · CNAE-Domiciliar 2.0", "V4012 = 2 o 4 (militar o empleado público)",
         "Ocupações por actividad (IBGE)", "Tradutor oficial IBGE"),
        ("México", "ENIGH 2018", "scian · catálogo ENIGH", "No aplica", "Puestos de trabajo por rama (INEGI)",
         "Propia sobre catálogos INEGI"),
        ("Uruguay", "ECH 2017", "f72_2 · CIIU Rev. 4", "No aplica", "VAB por actividad", "Anexo oficial BCU"),
    ], columns=["País", "Encuesta", "Variable de rama", "Condición público / privado", "Ponderador del reparto",
                "Correspondencia"])
    f = tabla_simple(ws, f, paises, wrap=set(paises.columns)) + 1
    celda(ws, f, 1, "4. Cómo validar", F_SEC); f += 1
    for t in ["Cada hoja de país tiene una fila por código, condición y sector de destino. «Participación» es la "
              "fracción del código que va a ese sector y «Ocupados» las personas expandidas asignadas a esa fila; las "
              "filas de un mismo código suman 100 %.",
              "Arriba de cada hoja se compara la suma de la columna Ocupados con el total de la encuesta; la diferencia "
              "debe ser cero.",
              "Las columnas Validación (lista: Conforme / Revisar) y Comentario, en azul, son para el equipo. Son las "
              "únicas celdas que hay que editar.",
              "Colombia trae además la agrupación de la correlativa oficial del DANE y si coincide con la asignación."]:
        f = texto(ws, f, "• " + t, N, alto=2)
    f += 1
    celda(ws, f, 1, "5. Fuentes", F_SEC); f += 1
    fuentes = pd.DataFrame([
        ("DANE", "Nomenclatura de actividades y productos, cuentas nacionales base 2015; Estructura detallada CIIU Rev. 4 A.C. 2022"),
        ("INDEC", "CAES-MERCOSUR 1.0 (versión EPH); Cuenta de generación del ingreso, puestos de trabajo por sección"),
        ("IBGE", "Estrutura CNAE-Domiciliar 2.0; Tradutor atividade SCN × CNAE 2.0; Tabelas de Recursos e Usos"),
        ("INEGI", "Catálogo de actividad ENIGH 2018 (SCIAN 2013); puestos de trabajo de la MIP 2018"),
        ("BCU", "Anexo CIIU Rev. 4 del cuadro de oferta y utilización 2016"),
    ], columns=["Institución", "Documento"])
    encabezado(ws, f, ["Institución", "Documento"])
    ws.merge_cells(start_row=f, start_column=2, end_row=f, end_column=N)
    for i, r in enumerate(fuentes.itertuples(index=False), f + 1):
        celda(ws, i, 1, r[0], F_NEG, borde=B_FINO)
        celda(ws, i, 2, r[1], borde=B_FINO)
        ws.merge_cells(start_row=i, start_column=2, end_row=i, end_column=N)
    f += len(fuentes) + 2
    celda(ws, f, 1, "Copias de las fuentes en data/empleo/oficiales/. Tabla generada por scripts/empleo_correspondencias.py "
                    "a partir de scripts/empleo_puente.py.", F_GRIS)
    imprimir(ws)


def hoja_resumen(wb, H, I, rangos):
    ws = wb.create_sheet("Resumen")
    titulo(ws, "Resumen por país", "Participación de cada tipo de asignación en los ocupados de la encuesta del año de "
                                   "referencia. Calculado con fórmulas sobre las hojas de cada país.")
    tipos = list(TIPO_TXT.values())
    rot = ["País", "Encuesta", "Sectores de la MIP", "Códigos del clasificador"] + tipos + ["Total", "Ocupados de la encuesta"]
    anchos = [12, 30, 11, 12] + [11] * len(tipos) + [9, 14]
    f0 = 4
    encabezado(ws, f0, rot, anchos)
    for i, k in enumerate(FOCO, f0 + 1):
        hoja, ae, am, enc = FOCO[k][:4]
        celda(ws, i, 1, hoja, F_NEG, borde=B_FINO)
        celda(ws, i, 2, enc, borde=B_FINO)
        celda(ws, i, 3, len(I[k]["codes"]), borde=B_FINO, fmt="#,##0")
        celda(ws, i, 4, pu.tabla(k).shape[0], borde=B_FINO, fmt="#,##0")
        r0, r1 = rangos[k]
        q = f"'{hoja}'"
        oc, tp = f"{q}!$I${r0}:$I${r1}", f"{q}!$D${r0}:$D${r1}"
        for j, t in enumerate(tipos, 5):
            col = get_column_letter(j)
            celda(ws, i, j, f'=IF(SUM({oc})=0,"n.d.",SUMIFS({oc},{tp},{col}${f0})/SUM({oc}))', borde=B_FINO,
                  fmt="0.0%", al=Alignment(horizontal="right", vertical="top"))
        a, b = get_column_letter(5), get_column_letter(4 + len(tipos))
        celda(ws, i, 5 + len(tipos), f'=IF(SUM({oc})=0,"n.d.",SUM({a}{i}:{b}{i}))', F_NEG, borde=B_FINO, fmt="0.0%",
              al=Alignment(horizontal="right", vertical="top"))
        celda(ws, i, 6 + len(tipos), f"=SUM({oc})", borde=B_FINO, fmt="#,##0")
    f = f0 + len(FOCO) + 2
    for t in ["Colombia: la clase CIIU 4 A.C. es igual o más detallada que la MIP, por lo que no hay repartos. Las filas "
              "condicionales corresponden a educación de mercado y de no mercado.",
              "Argentina: los repartos se concentran en comercio (varias clases CAES no separan mayorista de minorista) "
              "y en el agro. Las condicionales son enseñanza, salud e I+D.",
              "Brasil: casi todo es directo a nivel de clase domiciliar. Las condicionales son educación, salud y "
              "servicios sociales.",
              "México: la ENIGH registra la actividad con menos detalle que las ramas de la MIP (por ejemplo, un solo "
              "código para la agricultura). Como el empleo por rama es del INEGI, el reparto solo afecta las aperturas "
              "dentro de cada rama, no los multiplicadores.",
              "Uruguay: el BCU usa la adaptación nacional de 5 dígitos; algunas clases de la ECH (por ejemplo, 5510 hoteles) no figuran como tales en el anexo y se asignan con su grupo. Los repartos se hacen por VAB."]:
        f = texto(ws, f, t, len(rot), alto=2)
    ws.freeze_panes = ws.cell(f0 + 1, 2)
    imprimir(ws)


def hoja_ponderador(wb, I, sens_ar, det_ar, sens_comp):
    ws = wb.create_sheet("Ponderador")
    titulo(ws, "Ponderador de los códigos que abarcan varios sectores",
           "Criterio adoptado: insumo de trabajo de cuentas nacionales. Justificación y prueba de sensibilidad.")
    N = 10
    for j, w in enumerate([40, 14, 14, 14, 14, 14, 14, 14, 14, 14], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    f = 4
    celda(ws, f, 1, "Justificación", F_SEC); f += 1
    for t in [
        "1. Lo que se distribuye son personas. Si un código abarca los sectores j y k, la fracción que corresponde a j se "
        "estima con su participación en el empleo de cuentas nacionales, Ej / (Ej + Ek).",
        "2. La producción no se usa porque supone el mismo empleo por unidad producida en todos los sectores del código. "
        "Ese cociente es el que interviene en el multiplicador, así que el supuesto afecta el resultado.",
        "3. La remuneración de asalariados no se usa porque pondera por salario y no por personas, deja fuera a los "
        "trabajadores por cuenta propia (ingreso mixto) y no se publica por actividad de la MIP en Argentina ni en Uruguay.",
        "4. Donde no hay empleo por actividad se usa el VAB, que remunera a todos los factores e incluye el ingreso mixto. "
        "En Argentina el total de cada sección es el de puestos de trabajo del INDEC y el VAB solo distribuye dentro de "
        "la sección.",
        "5. En México y Brasil el empleo por sector viene de cuentas nacionales y el ponderador solo interviene en las "
        "aperturas. En Argentina y Uruguay también influye en el empleo por actividad. En Colombia no interviene: no hay "
        "códigos de reparto; el empleo de las 25 agrupaciones del DANE se distribuye en las 61 actividades con la GEIH."]:
        f = texto(ws, f, t, N, alto=2)
    f += 1
    celda(ws, f, 1, "Cuadro 1. Argentina 2023, resultados con cada ponderador", F_SEC); f += 1
    a = sens_ar.rename(columns={"Multiplicador medio (ponderado por empleo)": "Multiplicador medio",
                                "Prioritarios en común con el elegido": "Prioritarios en común",
                                "Correlación de rangos del multiplicador con el elegido": "Correlación de rangos"})
    a["Ponderador"] = a.Ponderador.str.replace(" (elegido)", " (adoptado)", regex=False)
    f = tabla_simple(ws, f, a, fmt={"Empleo total": "#,##0", "Multiplicador medio": "0.0000",
                                    "Multiplicador mediano": "0.0000", "Correlación de rangos": "0.000"}) + 1
    celda(ws, f, 1, "Cuadro 2. Argentina 2023, actividades cuyo empleo cambia más de 5 % y 5.000 puestos", F_SEC); f += 1
    d = det_ar.rename(columns={"Nombre del sector MIP": "Actividad", "Empleo · insumo de trabajo": "Empleo, insumo de trabajo",
                               "Empleo · producción": "Empleo, producción", "Empleo · VAB": "Empleo, VAB",
                               "Cambio máx. vs elegido (%)": "Cambio máximo",
                               "Mult. · insumo de trabajo": "Mult., insumo de trabajo", "Mult. · producción": "Mult., producción",
                               "Mult. · VAB": "Mult., VAB"})
    d = d[["Actividad", "Sector MIP"] + [c for c in d.columns if c not in ("Actividad", "Sector MIP")]]
    f = tabla_simple(ws, f, d, wrap={"Actividad"}, fmt={**{c: "#,##0" for c in d.columns if c.startswith("Empleo")},
                                                         "Cambio máximo": "0.0%",
                                                         **{c: "0.00" for c in d.columns if c.startswith("Mult")}}) + 1
    celda(ws, f, 1, "Cuadro 3. Colombia, México y Brasil, diferencia en las aperturas frente al insumo de trabajo "
                    "(puntos porcentuales)", F_SEC); f += 1
    rows = []
    for k, s in sens_comp.items():
        for t, nom in (("produccion", "Producción"), ("vab", "VAB")):
            rows.append({"País y ponderador": f"{FOCO[k][0]}, {nom}",
                         "Mujeres, media": s[(t, "% mujeres", "medio")], "Mujeres, máxima": s[(t, "% mujeres", "máximo")],
                         "Asalariados, media": s[(t, "% asalariados", "medio")],
                         "Asalariados, máxima": s[(t, "% asalariados", "máximo")]})
    C = pd.DataFrame(rows)
    f = tabla_simple(ws, f, C, fmt={c: "0.00" for c in C.columns[1:]})
    celda(ws, f, 1, "Media ponderada por empleo; máxima entre sectores con al menos 30 casos.", F_GRIS)
    imprimir(ws)


SUB = {
    "colombia": "GEIH 2023, clase CIIU Rev. 4 A.C. (RAMA4D_R4) → 61 actividades de la MIP. Educación (85xx): empleado "
                "del gobierno (P6430 = 2) → no mercado; resto → mercado.",
    "argentina": "EPH 2023, CAES-MERCOSUR 1.0 (PP04B_COD) → actividades de la MIP. Las filas de división solo atienden a "
                 "personas codificadas con 2 dígitos. PU/PR: establecimiento estatal (PP04A = 1) → PU; resto → PR.",
    "brasil": "PNAD Contínua 2015, clase CNAE-Domiciliar 2.0 (V4013) → 67 actividades del IBGE (comercio unificado en "
              "4580). Educación, salud y servicios sociales: V4012 = 2 o 4 → pública; resto → privada.",
    "mexico": "ENIGH 2018, catálogo de actividad (scian) → ramas de la MIP del INEGI. El catálogo de la ENIGH tiene "
              "códigos propios (1110 agricultura, 7221 preparación de alimentos, XX99 insuficientemente especificada).",
    "uruguay": "ECH 2017, CIIU Rev. 4 (f72_2, 4 dígitos) → actividades del BCU según su anexo oficial (5 dígitos). Ocupados "
               "(pobpcoac = 2), ponderador anual pesoano. El BCU no publica empleo por actividad: el nivel de empleo es el de la ECH.",
}


def hoja_pais(wb, clave, D, info):
    hoja, ae, am, enc = FOCO[clave][:4]
    ws = wb.create_sheet(hoja)
    titulo(ws, f"{hoja}: rama de actividad de la encuesta → sector de la MIP {am}", SUB[clave])
    cols = COLS + (COLS_CO if clave == "colombia" else [])
    nV = len(cols) + 1
    # bloque de control
    filas_ctl = [("Encuesta", enc, None), ("Casos", info["casos"] if info["df"] is not None else "n.d.", "#,##0"),
                 ("Ocupados de la encuesta", info["total"] if info["df"] is not None else "n.d.", "#,##0")]
    r0, r1 = FILA_ENC + 1, FILA_ENC + len(D)
    for i, (k, v, fm) in enumerate(filas_ctl, 4):
        celda(ws, i, 1, k, F_GRIS)
        celda(ws, i, 3, v, F_NORMAL, fmt=fm, al=Alignment(horizontal="right", vertical="top"))
    celda(ws, 7, 1, "Suma de la columna Ocupados", F_GRIS)
    celda(ws, 7, 3, f"=SUM(I{r0}:I{r1})", fmt="#,##0", al=Alignment(horizontal="right", vertical="top"))
    celda(ws, 4, 5, "Reparto según", F_GRIS)
    celda(ws, 4, 6, info["fuente_peso"])
    if info["df"] is not None:
        celda(ws, 5, 5, "Diferencia", F_GRIS)
        celda(ws, 5, 6, f"=C7-C6", F_NEG, fmt='#,##0;-#,##0;"0 (cuadra)"', al=Alignment(horizontal="left", vertical="top"))
        ws.cell(6, 3).comment = None
    celda(ws, 6, 5, "Validación", F_GRIS)
    celda(ws, 6, 6, f'=COUNTIF({get_column_letter(nV)}{r0}:{get_column_letter(nV)}{r1},"Conforme")&" conformes, "&'
                    f'COUNTIF({get_column_letter(nV)}{r0}:{get_column_letter(nV)}{r1},"Revisar")&" para revisar, de "&'
                    f'ROWS({get_column_letter(nV)}{r0}:{get_column_letter(nV)}{r1})&" filas"')
    # tabla
    rot = [c[1] for c in cols] + [v[0] for v in VALID]
    encabezado(ws, FILA_ENC, rot, [c[2] for c in cols] + [v[1] for v in VALID])
    for j in (nV, nV + 1):
        ws.cell(FILA_ENC, j).fill = fill("5B7FA6")
    D = D.copy()
    D["Tipo"] = D.Tipo.map(TIPO_TXT)
    grupo = (D["Código de la encuesta"] != D["Código de la encuesta"].shift()).cumsum()
    for i, (g, r) in enumerate(zip(grupo, D.itertuples(index=False)), r0):
        d = dict(zip(D.columns, r))
        banda = C_BANDA if g % 2 == 0 else None
        primera = i == r0 or grupo.iloc[i - r0 - 1] != g
        for j, (src, _, _, fm) in enumerate(cols, 1):
            v = d.get(src)
            font = F_NORMAL
            if src in ("Código de la encuesta", "Descripción (clasificador oficial)", "Nivel del código") and not primera:
                font = Font(name=FUENTE, size=10, color="9AA3AD")
            if src == "Coincide con DANE" and str(v).startswith("No"):
                font = F_ROJO
            x = celda(ws, i, j, v, font, ARR,
                      fmt=fm, borde=B_FINO, relleno=banda)
            if src == "Tipo" and TIPO_FILL.get(v):
                x.fill = fill(TIPO_FILL[v])
        for j in (nV, nV + 1):
            celda(ws, i, j, None, F_EDIT, borde=B_FINO, relleno=banda)
    dv = DataValidation(type="list", formula1='"Conforme,Revisar"', allow_blank=True)
    dv.add(f"{get_column_letter(nV)}{r0}:{get_column_letter(nV)}{r1}")
    ws.add_data_validation(dv)
    ws.freeze_panes = ws.cell(r0, 3)
    ws.auto_filter.ref = f"A{FILA_ENC}:{get_column_letter(nV + 1)}{r1}"
    imprimir(ws, FILA_ENC)
    return r0, r1


def hoja_rev(wb, dif, tot):
    ws = wb.create_sheet("Colombia Rev. 3 y Rev. 4")
    titulo(ws, "Colombia: CIIU Rev. 3 y Rev. 4 en la GEIH", "Efecto sobre los resultados actuales y tratamiento si se usa "
                                                            "la GEIH de cada año.")
    N = 6
    for j, w in enumerate([14, 18, 26, 22, 40, 12], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    f = 4
    celda(ws, f, 1, "Resultados actuales", F_SEC); f += 1
    for t in ["La MIP base 2015, la Matriz de Trabajo del DANE y la variable de rama de la GEIH 2023 (RAMA4D_R4) están "
              "en CIIU Rev. 4 A.C. No se requiere ningún puente entre revisiones.",
              "Para 2015-2024 se usa la GEIH 2023. El nivel de empleo y la apertura por sexo y categoría son de cada año "
              "(RAS a la Matriz de Trabajo); el reparto de las 25 agrupaciones en las 61 actividades y la mezcla de "
              "ocupaciones son los de 2023."]:
        f = texto(ws, f, "• " + t, N, alto=2)
    f += 1
    celda(ws, f, 1, "Variable de rama en la GEIH por año", F_SEC); f += 1
    anios = pd.DataFrame([
        ("2015-2019", "Marco 2005", "RAMA4D", "CIIU Rev. 3 A.C.", "Requiere correlativa o la versión recodificada del DANE"),
        ("2020", "Marco 2005", "RAMA4D_R4", "CIIU Rev. 4 A.C.", "Directo"),
        ("2021-2022", "Marco 2018", "Por verificar", "CIIU Rev. 4 A.C.", "Directo"),
        ("2023", "Marco 2018", "RAMA4D_R4", "CIIU Rev. 4 A.C.", "Directo (en uso)")],
        columns=["Año", "Marco muestral", "Variable", "Clasificación", "Tratamiento"])
    f = tabla_simple(ws, f, anios) + 1
    celda(ws, f, 1, "Si se usa la GEIH de cada año", F_SEC); f += 1
    for t in ["a) Usar el estudio «GEIH - CIIU 4 a.c. - 2015-2019» del catálogo de microdatos del DANE (catálogo 661), "
              "que recodifica la rama a Rev. 4.",
              "b) Si no trae la rama por persona, aplicar la correlativa CIIU Rev. 3 A.C. → Rev. 4 A.C. y distribuir las "
              "clases que se abren con los pesos de la GEIH 2020 o 2023.",
              "c) Aplicar la tabla de la hoja Colombia y regenerar 2015-2022 con la estructura de cada año."]:
        f = texto(ws, f, t, N, alto=2)
    f += 1
    celda(ws, f, 1, "Clases corregidas en esta revisión para seguir la correlativa del DANE", F_SEC); f += 1
    d = dif.rename(columns={"Clase CIIU Rev. 4 A.C. (GEIH RAMA4D_R4)": "Clase",
                            "Descripción de la clase (DANE)": "Descripción", "Sector MIP": "Sector actual",
                            "Ocupados GEIH 2023 (expandidos)": "Ocupados GEIH 2023"})
    d["Sector anterior"] = d.Clase.map(CORREGIDAS_CO)
    d = d[["Clase", "Descripción", "Sector anterior", "Sector actual", "Ocupados GEIH 2023"]]
    f = tabla_simple(ws, f, d, wrap={"Descripción"}, fmt={"Ocupados GEIH 2023": "#,##0"})
    celda(ws, f, 1, f"Equivalen a {d['Ocupados GEIH 2023'].sum() / tot:.2%} de los ocupados de la GEIH 2023.", F_GRIS)
    imprimir(ws)


def main():
    import datetime as dt
    H, I = {}, {}
    for k in FOCO:
        print("tabla", k, flush=True)
        H[k], I[k] = filas_pais(k)
    H["colombia"] = colombia_dane(H["colombia"])
    print("sensibilidad", flush=True)
    sens_ar, det_ar = sens_argentina(2023)
    sens_comp = {k: sens_composicion(k, I[k]) for k in ("colombia", "mexico", "brasil")}

    wb = Workbook()
    hoja_notas(wb, dt.date.today().strftime("%d/%m/%Y"))
    ws_res = None
    rangos = {}
    # las hojas de país van primero en el cálculo de rangos; el resumen se inserta después en su posición
    for k in FOCO:
        rangos[k] = hoja_pais(wb, k, H[k], I[k])
    hoja_resumen(wb, H, I, rangos)
    hoja_ponderador(wb, I, sens_ar, det_ar, sens_comp)
    C = H["colombia"]
    corr = C[C["Código de la encuesta"].isin(CORREGIDAS_CO)].groupby("Código de la encuesta").agg(
        {"Descripción (clasificador oficial)": "first", "Sector MIP": "first", "Ocupados asignados (expandidos)": "sum"})
    dif = corr.reset_index().rename(columns={"Código de la encuesta": "Clase CIIU Rev. 4 A.C. (GEIH RAMA4D_R4)",
                                             "Descripción (clasificador oficial)": "Descripción de la clase (DANE)",
                                             "Ocupados asignados (expandidos)": "Ocupados GEIH 2023 (expandidos)"})
    hoja_rev(wb, dif, I["colombia"]["total"])
    orden = ["Metodología", "Resumen", "Ponderador"] + [FOCO[k][0] for k in FOCO] + ["Colombia Rev. 3 y Rev. 4"]
    wb._sheets = [wb[n] for n in orden]
    wb.active = 0
    # El libro en empleo/ es el que circula para validación (trae marcas y ediciones del equipo): no se sobrescribe
    # salvo con --forzar.
    try:
        if OUT.exists() and "--forzar" not in sys.argv:
            raise PermissionError
        wb.save(OUT)
        ruta = OUT
    except PermissionError:
        ruta = OUT.with_name(OUT.stem + "_nuevo.xlsx")
        wb.save(ruta)
        print("   (no se sobrescribe el libro en validación; se guardó como", ruta.name, "· use --forzar para reemplazarlo)")
    print("no coinciden DANE:", list(C.loc[C["Coincide con DANE"].str.startswith("No"), "Código de la encuesta"]))
    print("->", ruta)


if __name__ == "__main__":
    main()
