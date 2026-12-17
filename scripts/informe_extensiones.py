"""
Página HTML con las extensiones ambiental y de empleo (para el equipo).

    py -3 scripts/informe_extensiones.py <datos.json>

Inserta el JSON de cifras en scripts/informe_extensiones_plantilla.html y escribe
output/informes_html/extensiones_ambiental_empleo.html.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
datos = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
# homologación (año de referencia) desde la tabla para el equipo
import pandas as pd  # noqa: E402
h = pd.read_excel(ROOT / "reports" / "revision_correspondencia" / "Homologacion_fuentes_MIP.xlsx", "Resumen")
datos["homolog"] = {}
for _, r in h.iterrows():
    if datos["ref"].get(r["País"]) == r["Año"]:
        datos["homolog"][r["País"]] = dict(cats=int(r["Categorías con emisión"]), directas=int(r["Directas (1 → 1)"]),
                                           repartos=int(r["Repartos"]), hogares=int(r["Hogares"]), na=int(r["No asignadas"]),
                                           excl=int(r["Excluidas (UTCUTS)"]), parejas=int(r["Parejas categoría → actividad"]))
html = (ROOT / "scripts" / "informe_extensiones_plantilla.html").read_text(encoding="utf-8")
out = ROOT / "output" / "informes_html" / "extensiones_ambiental_empleo.html"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html.replace("__DATOS__", json.dumps(datos, ensure_ascii=False)), encoding="utf-8")
print(out)
