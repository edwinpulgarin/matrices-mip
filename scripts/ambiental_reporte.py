"""
Consolida en `reports/ambiental_resumen.md` los libros de `matrices_ambientales/`:
fuente, emisiones, multiplicador medio, cierre y los tres sectores de mayor
multiplicador de cada país-año. Sólo lee los libros ya calculados.
"""

import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

FUENTES = {"GEI": "DANE (cuenta de combustión, 61 actividades)", "GEI_OCDE": "OCDE GHG Footprints 2025 (S1, ISIC Rev.4)",
           "GEI_INGEI": "Inventario nacional (IPCC), 6 sectores"}


def main():
    filas, qa = [], []
    for f in sorted((ROOT / "matrices_ambientales").glob("AMB_*.xlsx")):
        pais, anio, tag = re.match(r"AMB_(\w+?)_(\d{4})_(.+)\.xlsx", f.name).groups()
        wb = openpyxl.load_workbook(f, data_only=True, read_only=True)
        r = list(wb["Resumen"].iter_rows(min_row=1, max_row=40, min_col=2, max_col=4, values_only=True))
        d = {str(a): b for a, b, _ in r if a}
        top = []
        i0 = next(i for i, x in enumerate(r) if x[0] and str(x[0]).startswith("Sector") and x[1] and "m (t" in str(x[1]))
        for x in r[i0 + 1:i0 + 4]:
            top.append(f"{x[0]} ({x[1]:.3g})")
        n_sec = sum(1 for _ in wb["3. Multiplicadores"].iter_rows(min_row=5, max_col=1, values_only=True) if _[0])
        v = wb["0. Verificación"]
        ok = all(v.cell(k, 3).value == "OK" for k in (5, 6, 7))
        filas.append((pais, int(anio), FUENTES.get(tag, tag), n_sec, d.get("Emisiones de los sectores (GEI)"),
                      d.get("Multiplicador ambiental medio"), d.get("Cierre Σ(m·f) − Σ e"), ok, "; ".join(top)))
        qa.append(dict(pais=pais, anio=int(anio), base=tag, archivo=f.name, sectores=n_sec,
                       e_Gg=d.get("Emisiones de los sectores (GEI)"), cierre=d.get("Cierre Σ(m·f) − Σ e"), excel_igual_python=ok))
    filas.sort(key=lambda t: (t[0], t[1]))
    out = ["# Extensión ambiental — resumen de los libros\n",
           "GEI en Gg CO2eq; multiplicador medio en t CO2eq por millón de demanda final **en moneda corriente del año** "
           "(no comparable entre años ni países). `Excel=Python`: las fórmulas del libro coinciden con el motor.\n",
           "| País | Año | Fuente de las emisiones | Sectores | Emisiones | m medio | Σh−Σe | Excel=Python | 3 mayores multiplicadores |",
           "|:--|--:|:--|--:|--:|--:|--:|:-:|:--|"]
    for p, a, fu, n, e, m, c, ok, top in filas:
        out.append(f"| {p} | {a} | {fu} | {n} | {e:,.0f} | {m:.4g} | {c:.1e} | {'✅' if ok else '⚠️'} | {top} |")
    (ROOT / "reports" / "ambiental_resumen.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    import pandas as pd
    pd.DataFrame(qa).to_csv(ROOT / "data" / "ambiental" / "libros_qa.csv", index=False)
    print(f"[OK] {len(filas)} libros -> reports/ambiental_resumen.md")


if __name__ == "__main__":
    main()
