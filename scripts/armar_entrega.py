"""Arma la carpeta final para SharePoint, ordenada por tema y con un índice de cada archivo.

    py -3 scripts/armar_entrega.py [carpeta_destino]

Estructura (la misma que describen el anexo de entregables del informe y la lámina de entregables):
    LEEME.txt · INDICE_de_archivos.xlsx
    01_Informe_final_y_presentacion   02_Matrices_MIP   03_Emisiones_GEI   04_Empleo
    05_Analisis_estructural   06_Notas_metodologicas   07_Informes_interactivos   08_Auditorias_y_contrastes
    09_Actividad_2

Copia solo entregables vigentes: nada de microdatos, cachés, código, bloqueos de Office (~$) ni versiones
anteriores. Quedan fuera, por obsoletos: analisis_ambiental.html (datos de la OCDE), fuentes_gei.html (contraste
de octubre, anterior a los inventarios oficiales), presentacion.html (la reemplaza la presentación en PowerPoint)
y colombia_2020_leontief_antes_ahora.xlsx (compara con un corte de Colombia que ya no se usa).
El destino debe estar vacío o no existir. Al final compara cada copia con su original (SHA-256).
"""
import hashlib, re, shutil, sys
from datetime import date
from pathlib import Path

R = Path(__file__).resolve().parents[1]
DEST = Path(sys.argv[1]) if len(sys.argv) > 1 else R.parent / f"Entrega_final_SharePoint_{date.today():%Y-%m-%d}"
INF, MET, EMP = R / "output/informes_html", R / "output/metodologia", R / "empleo"
PAISES = ["Argentina", "Brasil", "Colombia", "Mexico", "Uruguay"]
SERIE = "Mexico_serie_estimada_INEGI_2003-2018"

CARPETAS = {  # carpeta: (qué contiene, para qué sirve)
    "01_Informe_final_y_presentacion": ("Informe final (Word y PDF) y presentación (PowerPoint y PDF)",
                                        "Empezar aquí: método, resultados y conclusiones de los cinco países"),
    "02_Matrices_MIP": ("39 libros MIP oficiales, por país; aparte, la serie de México estimada por el INEGI (16 libros)",
                        "Matriz, coeficientes, inversas de Leontief y Ghosh, multiplicadores y auditoría contra la fuente"),
    "03_Emisiones_GEI": ("36 libros de emisiones por país y la homologación de fuentes",
                         "Emisiones por actividad, huella en la cadena y trazabilidad de cada categoría del inventario"),
    "04_Empleo": ("Libro de multiplicadores, 35 MIP con empleo (más 16 de la serie estimada) y correspondencias",
                  "Empleo directo por sector, numerador y denominador del multiplicador, sexo, calificación y ocupación"),
    "05_Analisis_estructural": ("5 libros, uno por país", "Encadenamientos, sectores clave, tipo II, remuneraciones por sexo y área, grupos de ingreso"),
    "06_Notas_metodologicas": ("Las cuatro notas metodológicas, en Word y PDF, y el diagrama del proceso",
                               "Detalle técnico de cada componente; el informe final las reúne"),
    "07_Informes_interactivos": ("Informes HTML; se abren con doble clic en el navegador",
                                 "Explorar los resultados con gráficos y filtros"),
    "08_Auditorias_y_contrastes": ("Libros de control", "Revisar el balanceo y las comparaciones con matrices oficiales"),
    "09_Actividad_2": ("Informe de la Actividad 2 (Word y PDF) y su explorador interactivo (HTML)",
                       "Análisis estructural, aperturas por sexo e ingreso, RAS, Leontief y Ghosh y multiplicador de empleo de los cinco países"),
}

plan = []  # (origen, destino relativo, descripción)
def pon(origen, destino, desc):
    origen, destino = Path(origen), Path(destino)
    if destino.suffix == "": destino = destino / origen.name
    plan.append((origen, destino, desc))

def pais_anio(nombre):
    p = next((x for x in PAISES if x in nombre), "")
    a = re.search(r"(19|20)\d\d", nombre)
    return p, a.group(0) if a else ""

# 01 · informe final y presentación
C = "01_Informe_final_y_presentacion"
for e, d in [("pdf", "Informe final (PDF): las cuatro metodologías, los resultados y las conclusiones en un solo documento"),
             ("docx", "Informe final (Word editable), mismo contenido que el PDF")]:
    pon(R / f"reports/informe_final/informe_final.{e}", f"{C}/Informe_final_MIP_cinco_paises.{e}", d)
for e, d in [("pdf", "Presentación del proyecto (PDF)"), ("pptx", "Presentación del proyecto (PowerPoint editable, con notas del orador)")]:
    pon(R / f"output/presentacion/Presentacion_MIP_CEPAL.{e}", C, d)

# 02 · matrices MIP
for f in sorted((R / "matrices").glob("*/MIP_*.xlsx")):
    p, a = pais_anio(f.name)
    d = f"MIP de {p.replace('Mexico', 'México')} {a}"
    if p == "Mexico": d += " a partir de la MIP oficial del INEGI" if "OFICIAL" in f.name else " reconstruida desde el COU 2013 del INEGI"
    pon(f, f"02_Matrices_MIP/{f.parent.name}", d)
for f in sorted((R / "matrices/Mexico/Estimadas_INEGI").glob("MIP_*.xlsx")):  # nunca junto a las oficiales
    pon(f, f"02_Matrices_MIP/{SERIE}", f"MIP de México {pais_anio(f.name)[1]} estimada por el INEGI (estadística experimental, SUT-RAS)")

# 03 · emisiones
pon(R / "reports/revision_correspondencia/Homologacion_fuentes_MIP.xlsx", "03_Emisiones_GEI",
    "Homologación de las categorías de cada inventario con las actividades de la MIP (los cinco países)")
for f in sorted((R / "matrices_ambientales").glob("AMB_*_GEI_COMPLETO.xlsx")):
    p, a = pais_anio(f.name)
    pon(f, f"03_Emisiones_GEI/{p}", f"Emisiones GEI por actividad, {p.replace('Mexico', 'México')} {a}")

# 04 · empleo
C = "04_Empleo"
pon(EMP / "Multiplicadores_empleo_cinco_paises.xlsx", C, "Multiplicadores de empleo: numerador, denominador y empleo directo de cada sector, con fórmulas")
pon(EMP / "Correspondencias_CIIU_sector_MIP.xlsx", C, "Correspondencia de la rama de cada encuesta con los sectores de la MIP")
pon(EMP / "Ocupaciones_por_sector_MIP.xlsx", C, "Empleo por ocupación y sector, y empleo generado por ocupación")
pon(EMP / "como_relacionamos_ocupaciones_y_sectores.html", C, "Explicación del método ocupación ↔ sector, con un ejemplo real (se abre en el navegador)")
for p in PAISES:
    for f in sorted((EMP / "MIP_con_empleo" / p).glob("MIP_empleo_*.xlsx")):
        pon(f, f"{C}/MIP_con_empleo/{p}", f"MIP con cuenta de empleo, {p.replace('Mexico', 'México')} {pais_anio(f.name)[1]}")
for f in sorted((EMP / "MIP_con_empleo/Mexico_estimada_INEGI").glob("MIP_empleo_*.xlsx")):
    pon(f, f"{C}/MIP_con_empleo/{SERIE}", f"MIP con empleo de la serie estimada por el INEGI, México {pais_anio(f.name)[1]}")
pon(EMP / "MIP_con_empleo/resumen_panel.csv", f"{C}/MIP_con_empleo", "Una fila por país y año: empleo, % mujeres, multiplicador y controles")
pon(EMP / "MIP_con_empleo/resumen_panel_mexico_estimada_INEGI.csv", f"{C}/MIP_con_empleo", "Lo mismo para la serie estimada de México")
for f in sorted((EMP / "multiplicadores_anio_foco").glob("*.xlsx")):
    p, a = pais_anio(f.name)
    pon(f, f"{C}/Multiplicadores_anio_foco", f"Multiplicadores y ocupaciones de los sectores prioritarios, {p.replace('Mexico', 'México')} {a}")
pon(EMP / "multiplicadores_anio_foco/resumen.csv", f"{C}/Multiplicadores_anio_foco", "Resumen de los cinco años foco")
for n, d in [("cno2001_eph.csv", "Etiquetas de ocupación CNO-2001 (Argentina, EPH)"),
             ("uruguay_bcu_ciiu4.csv", "CIIU Rev. 4 → actividades del BCU, COU 2016 y 2017 (Uruguay)"),
             ("uruguay_bcu_ciiu4_cou2012.csv", "CIIU Rev. 4 → las 107 actividades del COU 2012 (Uruguay)")]:
    pon(EMP / "correspondencias" / n, f"{C}/Tablas_de_correspondencia", d)

# 05 · análisis estructural
for f in sorted((R / "reports/estructural").glob("MIP_analisis_*.xlsx")):
    p, a = pais_anio(f.name)
    pon(f, "05_Analisis_estructural", f"Análisis estructural, {p.replace('Mexico', 'México')} {a}")

# 06 · notas metodológicas (con nombre que dice qué son)
C = "06_Notas_metodologicas"
for i, (orig, nuevo, tema) in enumerate([(MET / "Metodologia_MIP_completa_2026", "Matrices_MIP", "matrices insumo-producto"),
                                        (R / "reports/metodologia_ambiental/metodologia_ambiental", "Emisiones_GEI", "emisiones de gases de efecto invernadero"),
                                        (R / "reports/metodologia_empleo/metodologia_empleo", "Empleo", "empleo"),
                                        (R / "reports/metodologia_estructural/metodologia_estructural", "Analisis_estructural", "análisis estructural")], 1):
    for e in ["pdf", "docx"]:
        pon(orig.with_suffix(f".{e}"), f"{C}/Nota_{i}_{nuevo}.{e}", f"Nota metodológica {i}: {tema} ({'PDF' if e == 'pdf' else 'Word'})")
pon(MET / "diagrama_flujo_mip.png", f"{C}/Diagrama_del_proceso_MIP.png", "Diagrama del proceso: del COU a la MIP y sus extensiones")

# 07 · informes interactivos (nombres que dicen qué muestran)
C = "07_Informes_interactivos"
for orig, nuevo, d in [("informe_dom_total", "Indicadores_de_las_39_matrices", "Multiplicadores e indicadores de las 39 matrices, con la versión doméstica y la total"),
                       ("tabla_matrices", "Control_de_calidad_de_las_matrices", "Control de calidad de cada matriz"),
                       ("corte_importaciones", "Corte_nacional_e_importado", "Cómo se separa lo nacional de lo importado en cada país"),
                       ("resultados_ambientales", "Resultados_emisiones_GEI", "Resultados de emisiones por país, año y actividad"),
                       ("informe_empleo", "Resultados_empleo", "Resultados de empleo por país y año"),
                       ("extensiones_ambiental_empleo", "Emisiones_y_empleo_juntos", "Emisiones y empleo en una sola vista"),
                       ("analisis_estructural", "Analisis_estructural", "Resultados del análisis estructural")]:
    pon(INF / f"{orig}.html", f"{C}/{nuevo}.html", d)
pon(INF / "panel_estructural/Encadenamientos_MIP.html", f"{C}/Encadenamientos_por_pais.html", "Panel de encadenamientos por país")
for f in sorted((INF / "panel_estructural/graficos").glob("*.png")):
    p = pais_anio(f.name.title())[0]
    pon(f, f"{C}/Graficos_de_encadenamientos", f"{'Mapa de sectores' if f.name.startswith('mapa') else 'Senda de encadenamientos'}, {p.replace('Mexico', 'México')}")

# 08 · auditorías y contrastes
for n, d in [("informe_dom_total.xlsx", "Indicadores de las 39 matrices, en Excel"),
             ("ras_celdas.xlsx", "Celdas que mueve el balanceo RAS, matriz por matriz, y su efecto en los multiplicadores"),
             ("MIP_Argentina_1997_OFICIAL_INDEC.xlsx", "MIP oficial del INDEC 1997, para el contraste"),
             ("Multiplicadores_Argentina_1997.xlsx", "Multiplicadores de Argentina 1997: reconstruida frente a la oficial"),
             ("MIP_Colombia_2021_FORMULAS.xlsx", "MIP de Colombia 2021 con todas las fórmulas a la vista, para seguir el cálculo")]:
    pon(R / "output/libros_auxiliares" / n, "08_Auditorias_y_contrastes", d)

# 09 · Actividad 2
C = "09_Actividad_2"
for e, d in [("pdf", "Informe de la Actividad 2 (PDF): método y resultados de los cinco países"),
             ("docx", "Informe de la Actividad 2 (Word editable), mismo contenido que el PDF")]:
    pon(R / f"reports/actividad2/actividad2.{e}", f"{C}/Informe_Actividad_2_cinco_paises.{e}", d)
pon(INF / "actividad2.html", f"{C}/Explorador_Actividad_2.html",
    "Explorador interactivo de la Actividad 2: filtros por país, tipología y sector; tablas descargables en CSV")

# ── controles antes de copiar ──
top = lambda d: d.parts[0]
assert {top(d) for _, d, _ in plan} == set(CARPETAS)
n = lambda carpeta, pat, serie=None: sum(top(d) == carpeta and d.match(pat) and (serie is None or (SERIE in d.parts) == serie) for _, d, _ in plan)
assert n("02_Matrices_MIP", "*.xlsx", False) == 39 and n("02_Matrices_MIP", "*.xlsx", True) == 16
assert n("03_Emisiones_GEI", "AMB_*.xlsx") == 36 and n("05_Analisis_estructural", "*.xlsx") == 5
assert n("04_Empleo", "MIP_empleo_*.xlsx", False) == 35 and n("04_Empleo", "MIP_empleo_*.xlsx", True) == 16
assert len({d for _, d, _ in plan}) == len(plan), "dos archivos al mismo destino"
faltan = [str(o) for o, _, _ in plan if not o.exists()]
assert not faltan, faltan
if DEST.exists() and any(DEST.iterdir()): sys.exit(f"{DEST} no está vacía: elija otra carpeta")

sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
for o, d, _ in plan:
    (DEST / d).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(o, DEST / d)
    assert sha(o) == sha(DEST / d), d

# ── LEEME de la raíz y de cada carpeta ──
hoy = date.today()
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
fecha = f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"
lineas = [f"MATRICES INSUMO-PRODUCTO DE CINCO PAÍSES: ARGENTINA, BRASIL, COLOMBIA, MÉXICO Y URUGUAY",
          f"Entrega final del proyecto · {fecha}", "",
          "POR DÓNDE EMPEZAR",
          "  1. 01_Informe_final_y_presentacion: la presentación da el panorama; el informe final, el detalle.",
          "  2. INDICE_de_archivos.xlsx: cada archivo de la entrega, con su país, año y qué contiene.",
          "  3. Los libros de Excel de cada tema (carpetas 02 a 05).",
          "  4. 09_Actividad_2: el informe de la Actividad 2 y su explorador interactivo.", "",
          "CARPETAS"]
for c, (que, para) in CARPETAS.items():
    lineas += [f"  {c}", f"      {que}.", f"      {para}."]
lineas += ["",
           "CÓMO ESTÁN NOMBRADOS LOS ARCHIVOS",
           "  MIP_<País>_<Año>_LIBRO.xlsx          matriz insumo-producto (México: _LIBRO_OFICIAL, a partir de la MIP del INEGI)",
           "  MIP_Mexico_<Año>_LIBRO_ESTIMADA_INEGI.xlsx   serie aparte de México estimada por el INEGI",
           "  AMB_<País>_<Año>_GEI_COMPLETO.xlsx   emisiones de gases de efecto invernadero por actividad",
           "  MIP_empleo_<País>_<Año>.xlsx         matriz con la cuenta de empleo",
           "  MIP_analisis_<País>_<Año>.xlsx       análisis estructural", "",
           "PARA TENER EN CUENTA",
           f"  - La serie {SERIE} (en 02 y en 04) son matrices que estima el INEGI",
           "    (estadística experimental). Sirven para agregados; para ordenar sectores, usar las oficiales.",
           "  - México 2013 tiene dos libros: el reconstruido desde el COU y el que parte de la MIP oficial del INEGI.",
           "  - Esta carpeta reemplaza todas las entregas anteriores. Ya no se incluyen 02_Matrices_ambientales",
           "    (datos de la OCDE, que el equipo descartó), analisis_ambiental.html, fuentes_gei.html,",
           "    presentacion.html ni colombia_2020_leontief_antes_ahora.xlsx, que quedaron desactualizados.",
           "  - Los microdatos de las encuestas no se distribuyen; sus fuentes están citadas en las notas metodológicas."]
(DEST / "LEEME.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8-sig")

for c, (que, para) in CARPETAS.items():
    filas = [(d, desc) for _, d, desc in plan if top(d) == c]
    txt = [c.replace("_", " ", 1).upper().replace("_", " "), "", f"{que}.", f"{para}.", "", "CONTENIDO"]
    sub = ""
    for d, desc in sorted(filas, key=lambda x: (len(x[0].parts) > 2, str(x[0]).lower())):
        s = "/".join(d.parts[1:-1])
        if s != sub: txt += ["", f"  {s}/"]; sub = s
        txt.append(f"  {'    ' if s else ''}{d.name:<48s} {desc}")
    (DEST / c / "_LEEME.txt").write_text("\n".join(txt) + "\n", encoding="utf-8-sig")

# ── índice en Excel ──
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
AZ, CL, GR = "1B3A5C", "EAF0F6", "5A6B7B"
wb = Workbook(); ws = wb.active; ws.title = "Carpetas"
cab = Font(bold=True, color="FFFFFF", name="Calibri", size=11); fcab = PatternFill("solid", fgColor=AZ)
lin = Border(bottom=Side(style="thin", color="D5DEE8"))
def encabezado(h, fila, cols):
    for j, (t, w) in enumerate(cols, 1):
        x = h.cell(fila, j, t); x.font, x.fill = cab, fcab; x.alignment = Alignment(vertical="center", wrap_text=True)
        h.column_dimensions[x.column_letter].width = w
    h.row_dimensions[fila].height = 22
ws["A1"] = "Entrega final · Matrices insumo-producto de cinco países"; ws["A1"].font = Font(name="Calibri", bold=True, size=16, color=AZ)
ws["A2"] = f"{fecha} · {len(plan)} archivos · cada copia verificada contra su original (SHA-256)"; ws["A2"].font = Font(name="Calibri", size=10, color=GR)
encabezado(ws, 4, [("Carpeta", 34), ("Qué contiene", 62), ("Para qué sirve", 70), ("Archivos", 10)])
for i, (c, (que, para)) in enumerate(CARPETAS.items(), 5):
    vals = [c, que, para, sum(top(d) == c for _, d, _ in plan)]
    for j, v in enumerate(vals, 1):
        x = ws.cell(i, j, v); x.font = Font(name="Calibri", size=11); x.alignment = Alignment(vertical="top", wrap_text=True); x.border = lin
    ws.cell(i, 1).hyperlink = c; ws.cell(i, 1).font = Font(name="Calibri", bold=True, color=AZ, underline="single")
    ws.row_dimensions[i].height = 32
ws.freeze_panes = "A5"; ws.sheet_view.showGridLines = False

wa = wb.create_sheet("Archivos")
encabezado(wa, 1, [("Carpeta", 30), ("Subcarpeta", 34), ("Archivo", 46), ("País", 11), ("Año", 7), ("Qué contiene", 80), ("MB", 7)])
for i, (o, d, desc) in enumerate(sorted(plan, key=lambda x: str(x[1]).lower()), 2):
    p, a = pais_anio(d.name if "Graficos" not in str(d) else d.name.title())
    vals = [top(d), "/".join(d.parts[1:-1]), d.name, p.replace("Mexico", "México"), int(a) if a else None, desc, round(o.stat().st_size / 1e6, 1)]
    for j, v in enumerate(vals, 1):
        x = wa.cell(i, j, v); x.font = Font(name="Calibri", size=10); x.border = lin; x.alignment = Alignment(vertical="top", wrap_text=j == 6, horizontal="center" if j == 5 else None)
        if i % 2 == 0: x.fill = PatternFill("solid", fgColor=CL)
    wa.cell(i, 3).hyperlink = d.as_posix(); wa.cell(i, 3).font = Font(name="Calibri", color=AZ, underline="single")
    wa.cell(i, 7).number_format = "0.0"
wa.auto_filter.ref = f"A1:G{len(plan) + 1}"; wa.freeze_panes = "A2"; wa.sheet_view.showGridLines = False
for h in (ws, wa):  # impresión: horizontal, al ancho de la página, encabezado repetido
    h.page_setup.orientation, h.page_setup.paperSize = "landscape", h.PAPERSIZE_A4
    h.page_setup.fitToWidth, h.page_setup.fitToHeight = 1, 0
    h.sheet_properties.pageSetUpPr.fitToPage = True
    h.page_margins.left = h.page_margins.right = 0.4
wa.print_title_rows = "1:1"
wb.save(DEST / "INDICE_de_archivos.xlsx")

for c in CARPETAS: print(f"{c:34s}{sum(top(d) == c for _, d, _ in plan):4d} archivos")
print(f"{len(plan)} copias verificadas · {sum((DEST / d).stat().st_size for _, d, _ in plan) / 1e6:.0f} MB → {DEST}")
