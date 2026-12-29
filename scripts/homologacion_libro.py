"""
Tabla de homologación inventario oficial → actividades de la MIP, compacta, para la revisión del equipo.

    py -3 scripts/homologacion_libro.py

Lee las trazas vigentes (data/ambiental/trazas) y las compara con la entrega del 5 de noviembre de 2026 (último commit que
tocó las trazas antes de la revisión de relevancia, `BASE`). Escribe
reports/revision_correspondencia/Homologacion_fuentes_MIP.xlsx con:
    Criterio · Resumen · una hoja por país (categoría → actividades con su participación, criterio, confianza y
    justificación) · Cambios (qué parejas salieron o entraron respecto de la entrega anterior).
"""

from __future__ import annotations

import io
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "data" / "ambiental" / "trazas"
OUT = ROOT / "reports" / "revision_correspondencia" / "Homologacion_fuentes_MIP.xlsx"
BASE = "84c42f2"                                      # entrega del 5 de noviembre de 2026
PARTES = ["comb_CO2_Mt", "comb_CH4N2O_Mt", "no_comb_Mt"]
PAISES = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "México", "uruguay": "Uruguay"}

CRITERIO = [
    ("Pregunta", "¿Cada sector que recibe emisiones de una categoría del inventario es relevante para ese proceso?"),
    ("Regla 1 · Directa", "Si la categoría corresponde a una sola actividad de la MIP (por definición IPCC o porque la fuente "
                          "nombra la industria), va entera a esa actividad."),
    ("Regla 2 · Lista cerrada", "Si corresponde a varias, sólo pueden recibirla las actividades donde el proceso ocurre: una "
                                "lista cerrada por categoría IPCC (src/ambiental_relevancia.py). Dentro de la lista se reparte "
                                "con el mejor dato disponible (inventario, balance energético, compras del producto en la MIP, "
                                "carga orgánica o, en último caso, producción)."),
    ("Cuándo la lista es amplia", "Cuando la clave es la compra del propio combustible que se quema (autotransporte con flotas "
                                  "propias, combustión comercial e institucional), la compra ES la evidencia del proceso: entra "
                                  "toda actividad que compra ese combustible, salvo alquiler imputado e inmobiliarias (L) y "
                                  "hogares como empleadores (T), que no operan vehículos ni calderas."),
    ("Cuándo la lista es estrecha", "Cuando la clave es un sustituto (lubricantes, parafina, solventes, proceso agrícola), "
                                    "sólo entran las actividades donde el proceso es típico: lubricantes a quien opera motores y "
                                    "maquinaria (industria, minería, construcción, agro, energía, transporte), parafina a la "
                                    "manufactura, arroz al cultivo de cereales, suelos y quemas al cultivo y no al contratista."),
    ("Regla 3 · No asignada", "Si la fuente no permite saber quién emite (refrigerantes 2.F, residuos de balances, parafina sin "
                              "fila en la MIP), la categoría queda como no asignada: fuera del vector, con su valor visible."),
    ("Valores", "Ninguna regla cambia el valor de una categoría: sólo a qué actividades llega. Lo que sale de una actividad "
                "fuera de la lista se reparte entre las que quedan, dentro de la misma regla."),
    ("Verificación", "tests/test_correspondencia.py comprueba en los 36 país-año que toda pareja está dentro de su lista; "
                     "scripts/auditoria_correspondencia.py repite la revisión completa (fuente, cierres, sector esperado, "
                     "estabilidad, intensidades, coherencia entre países)."),
    ("Confianza", "A dato o definición directa · B fuente oficial con un supuesto menor · C grupo conocido, reparto por clave "
                  "aproximada · N no asignada · E fuera del alcance (uso de la tierra)."),
]


def casos() -> list[tuple[str, int]]:
    c = [re.match(r"reparto_(\w+)_(\d{4})", x.stem).groups() for x in T.glob("reparto_*_*.csv")]
    return sorted((p, int(a)) for p, a in c)


def _git(ruta: Path) -> pd.DataFrame | None:
    rel = ruta.relative_to(ROOT).as_posix()
    r = subprocess.run(["git", "show", f"{BASE}:{rel}"], cwd=ROOT, capture_output=True)
    if r.returncode:
        return None
    return pd.read_csv(io.BytesIO(r.stdout), dtype={"code": str, "codigo_mip": str}, keep_default_na=False)


def leer(pais: str, anio: int):
    r = pd.read_csv(T / f"reparto_{pais}_{anio}.csv", dtype={"code": str, "codigo_mip": str}, keep_default_na=False)
    p = pd.read_csv(T / f"puente_{pais}_{anio}.csv", dtype={"code": str}, keep_default_na=False)
    f = pd.read_csv(T / f"ficha_{pais}_{anio}.csv", dtype=str, keep_default_na=False).set_index("code")
    r["mt"] = r[PARTES].sum(axis=1)
    return r, p, f


def filas_pais(pais: str, anio: int) -> list[list]:
    r, p, f = leer(pais, anio)
    out = []
    for _, c in p.iterrows():
        tot = float(c.total_Mt)
        if abs(tot) < 1e-12:
            continue
        g = r[(r.code == c.code) & (r.codigo_mip != "HOGARES")].groupby(["codigo_mip", "actividad"]).mt.sum()
        g = g.sort_values(ascending=False)
        hog, na, ex = float(c.hogares_Mt) / tot, float(c.no_asignada_Mt) / tot, float(c.excluida_Mt) / tot
        n = len(g)
        tipo = ("Excluida (uso de la tierra)" if ex > 0.999 else "No asignada" if na > 0.999 else
                "Hogares" if hog > 0.999 else "Directa (1 → 1)" if n == 1 and hog + na < 1e-9 else
                f"Reparto (1 → {n})" if n else "—")
        if n and (hog > 1e-9 or na > 1e-9) and not tipo.startswith(("Hogares", "No asignada")):
            tipo += " + " + " + ".join(t for t, v in (("hogares", hog), ("no asignada", na)) if v > 1e-9)
        acts = "; ".join(f"{a} {str(nm)[:55]} ({v / tot:.1%})" for (a, nm), v in g.items())
        fi = f.loc[c.code] if c.code in f.index else None
        out.append([anio, c.code, c.categoria, round(tot * 1e3, 3), tipo, n, acts, hog, na, c.regla,
                    fi.confianza if fi is not None else "", fi.justificacion if fi is not None else ""])
    return out


def cambios(pais: str, anio: int) -> list[list]:
    r1, _, _ = leer(pais, anio)
    r0 = _git(T / f"reparto_{pais}_{anio}.csv")
    if r0 is None:
        return []
    r0["mt"] = r0[PARTES].astype(float).sum(axis=1)
    out = []
    for c in sorted(set(r0.code) | set(r1.code)):
        a0 = r0[r0.code == c].groupby(["codigo_mip", "actividad"]).mt.sum()
        a1 = r1[r1.code == c].groupby(["codigo_mip", "actividad"]).mt.sum()
        sale = [k for k in a0.index if k not in a1.index]
        entra = [k for k in a1.index if k not in a0.index]
        u = a0.index.union(a1.index)
        mov = 0.5 * (a1.reindex(u).fillna(0) - a0.reindex(u).fillna(0)).abs().sum()
        if sale or entra or mov > 1e-4:
            cat = (r1[r1.code == c].categoria.iloc[0] if (r1.code == c).any() else r0[r0.code == c].categoria.iloc[0])
            out.append([PAISES[pais], anio, c, cat, len(sale), "; ".join(f"{k[0]} {str(k[1])[:45]}" for k in sale[:40]),
                        len(entra), "; ".join(f"{k[0]} {str(k[1])[:45]}" for k in entra[:40]), round(mov * 1e3, 3)])
    return out


def _hoja(wb, titulo, enc, filas, anchos, envolver=()):
    ws = wb.create_sheet(titulo)
    for j, t in enumerate(enc, 1):
        c = ws.cell(1, j, t)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E78")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, fila in enumerate(filas, 2):
        for j, v in enumerate(fila, 1):
            c = ws.cell(i, j, v)
            c.alignment = Alignment(wrap_text=j in envolver, vertical="top")
    for j, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(enc))}{max(2, len(filas) + 1)}"
    return ws


def main() -> None:
    cs = casos()
    wb = Workbook()
    ws = wb.active
    ws.title = "Criterio"
    ws["A1"] = "Homologación de las fuentes ambientales oficiales con las actividades de la MIP"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "Revisión de relevancia de todas las asociaciones, cinco países, 36 país-año (16 de noviembre de 2026; México 2012 agregado el 21 de diciembre de 2026)"
    for i, (k, v) in enumerate(CRITERIO, 4):
        ws.cell(i, 1, k).font = Font(bold=True)
        ws.cell(i, 2, v).alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 120

    res, cam = [], []
    por_pais: dict[str, list] = {}
    for pais, anio in cs:
        fl = filas_pais(pais, anio)
        por_pais.setdefault(pais, []).extend(fl)
        ch = cambios(pais, anio)
        cam.extend(ch)
        tipos = pd.Series([f[4].split(" (")[0].split(" +")[0] for f in fl])
        res.append([PAISES[pais], anio, len(fl), int((tipos == "Directa").sum()), int((tipos == "Reparto").sum()),
                    int((tipos == "Hogares").sum()), int((tipos == "No asignada").sum()),
                    int((tipos == "Excluida").sum()), sum(f[5] for f in fl),
                    sum(c[4] for c in ch), sum(c[6] for c in ch), round(sum(c[8] for c in ch), 1)])
    _hoja(wb, "Resumen", ["País", "Año", "Categorías con emisión", "Directas (1 → 1)", "Repartos", "Hogares",
                          "No asignadas", "Excluidas (UTCUTS)", "Parejas categoría → actividad",
                          "Parejas que salen vs. 5-nov", "Parejas que entran vs. 5-nov", "Gg reubicados vs. 5-nov"],
          res, [12, 7, 12, 11, 10, 9, 11, 11, 14, 14, 14, 14])
    enc = ["Año", "Código IPCC", "Categoría (como la publica la fuente)", "Gg CO2eq", "Tipo", "Nº actividades",
           "Actividades de la MIP que la reciben (participación)", "% hogares", "% no asignada", "Criterio de reparto",
           "Confianza", "Justificación y fuente"]
    for pais in PAISES:
        if pais not in por_pais:
            continue
        w = _hoja(wb, PAISES[pais], enc, por_pais[pais], [7, 14, 38, 11, 22, 9, 80, 9, 9, 50, 9, 70], envolver=(3, 7, 10, 12))
        for row in w.iter_rows(min_row=2, min_col=8, max_col=9):
            for c in row:
                c.number_format = "0.0%"
        w.cell(1, 4).number_format = "#,##0.000"
    _hoja(wb, "Cambios", ["País", "Año", "Código IPCC", "Categoría", "Nº actividades que salen", "Actividades que salen",
                          "Nº que entran", "Actividades que entran", "Gg reubicados"],
          cam, [11, 7, 14, 36, 10, 70, 9, 50, 11], envolver=(4, 6, 8))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"{OUT} · {len(cs)} país-año · {sum(len(v) for v in por_pais.values())} categorías · {len(cam)} cambios")


if __name__ == "__main__":
    main()
