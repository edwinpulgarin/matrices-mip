"""
Informe HTML del análisis estructural (no calcula nada: inyecta reports/metodologia_estructural/datos.json en la plantilla).

    py -3 scripts/estructural_informe.py [--fragmento RUTA]

Escribe output/informes_html/analisis_estructural.html (documento completo, se abre con doble clic) y, con --fragmento,
la versión sin <!doctype>/<html>/<head>/<body> que pide el publicador de artefactos.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANTILLA = ROOT / "scripts" / "estructural_informe_plantilla.html"
DATOS = ROOT / "reports" / "metodologia_estructural" / "datos.json"
SALIDA = ROOT / "output" / "informes_html" / "analisis_estructural.html"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
         "diciembre"]


def main():
    datos = json.loads(DATOS.read_text(encoding="utf-8"))
    hoy = dt.date.today()
    frag = (PLANTILLA.read_text(encoding="utf-8")
            .replace("__DATOS__", json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
            .replace("__FECHA__", f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"))
    titulo_fin = frag.index("</title>") + len("</title>")
    head, cuerpo = frag[:titulo_fin], frag[titulo_fin:]
    estilo_fin = cuerpo.index("</style>") + len("</style>")
    completo = ("<!doctype html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n"
                "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
                + head + cuerpo[:estilo_fin] + "\n</head>\n<body>" + cuerpo[estilo_fin:] + "\n</body>\n</html>\n")
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(completo, encoding="utf-8")
    print("→", SALIDA.relative_to(ROOT), f"({len(completo) / 1024:.0f} KB)")
    if "--fragmento" in sys.argv:
        p = Path(sys.argv[sys.argv.index("--fragmento") + 1])
        p.write_text(frag, encoding="utf-8")
        print("→", p)


if __name__ == "__main__":
    main()
