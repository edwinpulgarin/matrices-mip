"""
Reúne en la carpeta empleo/ todos los entregables del componente de empleo.

    py -3 scripts/empleo_entregables.py

empleo/
    LEEME.md
    como_relacionamos_ocupaciones_y_sectores.html          (explicación del método ocupación ↔ sector; escrito a mano)
    Correspondencias_CIIU_sector_MIP.xlsx                 (scripts/empleo_correspondencias.py, ya escrito ahí)
    Ocupaciones_por_sector_MIP.xlsx                       (scripts/empleo_ocupacion_sector.py, ya escrito ahí)
    MIP_con_empleo/<País>/MIP_empleo_<País>_<Año>.xlsx   (scripts/empleo_mip.py, ya escritos ahí)
    MIP_con_empleo/resumen_panel.csv
    multiplicadores_anio_foco/                            (reports/empleo/: libros de multiplicadores y ocupaciones)
    metodologia/metodologia_empleo.{pdf,docx}
    informe/informe_empleo.html
    correspondencias/                                     (tablas auxiliares construidas para el empleo)
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "empleo"


def copiar(src: Path, carpeta: str):
    d = DEST / carpeta
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, d / src.name)
    return d / src.name


def main():
    hechos = []
    for f in sorted((ROOT / "reports" / "empleo").glob("Multiplicadores_empleo_*.xlsx")):
        hechos.append(copiar(f, "multiplicadores_anio_foco"))
    hechos.append(copiar(ROOT / "reports" / "empleo" / "resumen.csv", "multiplicadores_anio_foco"))
    for ext in ("pdf", "docx"):
        f = ROOT / "reports" / "metodologia_empleo" / f"metodologia_empleo.{ext}"
        if f.exists():
            hechos.append(copiar(f, "metodologia"))
    f = ROOT / "output" / "informes_html" / "informe_empleo.html"
    if f.exists():
        hechos.append(copiar(f, "informe"))
    # Uruguay COU 2012 (107 actividades): el anexo del COU 2016 llevado a 2012 (empleo_puente.uruguay_2012)
    import sys
    import pandas as pd
    sys.path.insert(0, str(ROOT / "scripts"))
    import empleo_puente as pu
    u = pd.read_csv(ROOT / "data" / "empleo" / "uruguay_bcu_ciiu4.csv", dtype=str)
    u.insert(1, "bcu_cou2012", [pu.uruguay_2012(b, c) for b, c in zip(u.bcu, u.ciiu5)])
    u.rename(columns={"bcu": "bcu_cou2016"}).to_csv(ROOT / "data" / "empleo" / "uruguay_bcu_ciiu4_cou2012.csv", index=False,
                                                    encoding="utf-8")
    for f in ("uruguay_bcu_ciiu4.csv", "uruguay_bcu_ciiu4_cou2012.csv", "cno2001_eph.csv"):
        hechos.append(copiar(ROOT / "data" / "empleo" / f, "correspondencias"))
    libros = sorted((DEST / "MIP_con_empleo").glob("*/MIP_empleo_*.xlsx"))
    print(f"{len(libros)} libros MIP con empleo; {len(hechos)} archivos copiados a {DEST.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
