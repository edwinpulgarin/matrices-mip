"""Arma la carpeta de entrega para SharePoint con la misma estructura que usa el equipo.

    py -3 scripts/armar_entrega.py [carpeta_destino]

Copia solo entregables vigentes: nada de microdatos, cachés, bloqueos de Office (~$) ni versiones anteriores.
No borra nada en el destino. Al final compara cada copia con su original (SHA-256).
"""
import hashlib, shutil, sys
from datetime import date
from pathlib import Path

R = Path(__file__).resolve().parents[1]
DEST = Path(sys.argv[1]) if len(sys.argv) > 1 else R.parent / f"Entrega_SharePoint_{date.today():%Y-%m-%d}"
inf, met = R / "output/informes_html", R / "output/metodologia"
FUERA_HTML = {"analisis_ambiental.html"}  # usa datos de la OCDE, que el equipo descartó

plan = []  # (origen, destino relativo)
def pon(origen, carpeta): plan.append((Path(origen), Path(carpeta) / Path(origen).name))
def arbol(raiz, carpeta, fuera=()):
    for f in sorted(Path(raiz).rglob("*")):
        rel = f.relative_to(raiz)
        if f.is_file() and not f.name.startswith("~$") and f.suffix not in {".pkl", ".rar"} and rel.parts[0] not in fuera:
            plan.append((f, Path(carpeta) / rel))

for f in sorted((R / "matrices").glob("*/MIP_*.xlsx")): pon(f, f"01_Matrices_MIP/{f.parent.name}")
for n in ["Metodologia_MIP_completa_2026.docx", "Metodologia_MIP_completa_2026.pdf", "Metodología_MIP_actualizada.pdf", "diagrama_flujo_mip.png"]:
    pon(met / n, "03_Metodologia")
pon(R / "Validación_Colombia/Metodología_actualizada.docx", "03_Metodologia")
for t in ["ambiental", "empleo", "estructural"]:
    for e in ["docx", "pdf"]: pon(R / f"reports/metodologia_{t}/metodologia_{t}.{e}", "03_Metodologia")
for f in sorted(inf.glob("*.html")):
    if f.name not in FUERA_HTML and not f.stem.endswith("_fragmento"): pon(f, "04_Informes_HTML")
arbol(inf / "panel_estructural", "04_Informes_HTML/panel_estructural")
for f in sorted((R / "output/libros_auxiliares").glob("[!~]*.xlsx")): pon(f, "05_Libros_auxiliares")
for f in sorted((R / "matrices_ambientales").glob("AMB_*_GEI_COMPLETO.xlsx")): pon(f, "06_Matrices_Ambientales")
pon(R / "reports/revision_correspondencia/Homologacion_fuentes_MIP.xlsx", "06_Matrices_Ambientales")
for f in sorted((R / "reports/estructural").glob("MIP_analisis_*.xlsx")): pon(f, "07_Analisis_estructural")
pon(R / "output/presentacion/Presentacion_MIP_CEPAL.pptx", "08_Presentacion")
arbol(R / "empleo", "empleo", fuera={"Uruguay_Fuentes"})

cuenta = lambda c, patron: sum(d.parts[0] == c and d.match(patron) for _, d in plan)
assert cuenta("01_Matrices_MIP", "MIP_*.xlsx") == 38 and cuenta("06_Matrices_Ambientales", "AMB_*.xlsx") == 35
assert cuenta("07_Analisis_estructural", "*.xlsx") == 5 and sum("MIP_con_empleo" in d.parts and d.suffix == ".xlsx" for _, d in plan) == 32
faltan = [o for o, _ in plan if not o.exists()]
assert not faltan, faltan

sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
for o, d in plan:
    (DEST / d).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(o, DEST / d)
    assert sha(o) == sha(DEST / d), d

(DEST / "LEEME.txt").write_text(f"""MATRICES INSUMO-PRODUCTO DE CINCO PAÍSES · Entrega del {date.today():%d/%m/%Y}
Argentina, Brasil, Colombia, México y Uruguay

01_Matrices_MIP           38 libros, por país y año
03_Metodologia            Notas en Word y PDF: matrices, emisiones, empleo y análisis estructural
04_Informes_HTML          Informes interactivos; se abren en el navegador
05_Libros_auxiliares      Auditorías y contrastes de las matrices
06_Matrices_Ambientales   35 libros de emisiones (GEI) y la homologación de fuentes a actividades
07_Analisis_estructural   5 libros: encadenamientos, tipo II, sexo, área y grupos de ingreso
08_Presentacion           Presentación del proyecto (PowerPoint editable)
empleo                    32 libros, correspondencias, ocupaciones por sector, metodología e informe

Por dónde empezar: 08_Presentacion y luego 04_Informes_HTML.

No hay carpeta 02. La anterior (02_Matrices_ambientales) usaba datos de la OCDE; la reemplaza 06_Matrices_Ambientales.
Por el mismo motivo ya no se incluye el informe analisis_ambiental.html; lo reemplaza resultados_ambientales.html.
""", encoding="utf-8-sig")
for c in sorted({d.parts[0] for _, d in plan}): print(f"{c:26s}{sum(d.parts[0] == c for _, d in plan):4d} archivos")
print(f"{len(plan)} copias verificadas · {sum((DEST/d).stat().st_size for _, d in plan)/1e6:.0f} MB → {DEST}")
