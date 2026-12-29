"""
Informe final del proyecto: un solo documento con las cuatro metodologías, los resultados y la síntesis.

    py -3 scripts/informe_final.py            → reports/informe_final/informe_final.tex y .pdf
    py -3 scripts/informe_final.py --sin-pdf  → solo genera las fuentes

El Word sale de la misma fuente con scripts/build_informe_final_docx.py.

Estructura:
    Portada, ficha, resumen ejecutivo, guía de lectura, índices
    Parte I    Las matrices insumo-producto          (nota de las MIP, con tildes y actualizada)
    Parte II   Extensión ambiental                   (nota ambiental)
    Parte III  Empleo                                (nota de empleo + capítulo nuevo: el multiplicador paso a paso)
    Parte IV   Estructura productiva y hogares       (nota estructural)
    Parte V    Síntesis                              (capítulos nuevos: sectores dominantes y conclusiones)
    Anexos     notación, entregables, registro de cambios, auditoría, ejemplo, reproducibilidad, anexo estadístico,
               referencias
Las cifras de los capítulos nuevos salen de los mismos archivos que usan la presentación y el libro de
multiplicadores de empleo: nada se escribe a mano sin fuente.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import informe_final_partes as IP  # noqa: E402

OUT = ROOT / "reports" / "informe_final"
FIG = OUT / "figuras" / "nuevas"
GEN = OUT / "generadas"
FECHA = "28 de diciembre de 2026"
PA = ["Argentina", "Brasil", "Colombia", "México", "Uruguay"]
KE = {"Argentina": "argentina", "Brasil": "brasil", "Colombia": "colombia", "México": "mexico", "Uruguay": "uruguay"}
FOCO = {"Argentina": 2023, "Brasil": 2015, "Colombia": 2023, "México": 2018, "Uruguay": 2017}
UNIDAD = {"Argentina": "puestos", "Brasil": "ocupaciones", "Colombia": "tiempo completo", "México": "puestos", "Uruguay": "personas"}
COLOR = {"Argentina": "#036BAA", "Brasil": "#1FA187", "Colombia": "#F0A030", "México": "#8E2C5E", "Uruguay": "#5FB0DC"}
AZ, MAR, CIE, PAL, NAR, GRI, TEA = "#036BAA", "#023E66", "#6FB8E0", "#E8F1F8", "#E08A1E", "#5F7080", "#1B8A74"

J = lambda f: json.loads((ROOT / f).read_text(encoding="utf-8"))  # noqa: E731
EXT = J("output/informes_html/extensiones_datos.json")
EST = J("reports/metodologia_estructural/datos.json")
EMP = J("reports/metodologia_empleo/datos.json")
QD = J("output/presentacion/cuadrantes.json")
PANEL = pd.read_csv(ROOT / "empleo" / "MIP_con_empleo" / "resumen_panel.csv")
LIBRO_EMP = ROOT / "empleo" / "Multiplicadores_empleo_cinco_paises.xlsx"


# ═══════════════════════════════════════════ formato ═══════════════════════════════════════════

def es(v: float, d: int = 1) -> str:
    return f"{v:,.{d}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def miles(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def pc(v: float, d: int = 0) -> str:
    return es(100 * v, d) + "\\,\\%"


def tx(s: str) -> str:
    """Texto plano → LaTeX."""
    s = str(s)
    for a, b in (("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("$", "\\$"), ("#", "\\#"), ("_", "\\_"),
                 ("{", "\\{"), ("}", "\\}"), ("~", "\\textasciitilde{}"), ("^", "\\textasciicircum{}")):
        s = s.replace(a, b)
    return s


def corta(s: str, n: int = 58) -> str:
    s = re.sub(r"\s+", " ", str(s)).strip()
    s = re.split(r"\.\s*\d{2,5}\s*[-–]?", s)[0].strip().rstrip(".;,")
    if s.isupper():
        s = s.capitalize()
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(",;: y") + "…"


def amb(p: str) -> dict:
    return next(r for r in EXT["ambiental"][p] if r["anio"] == EXT["ref"][p])


def emp_foco(p: str) -> pd.Series:
    return PANEL[(PANEL.pais == p) & (PANEL.anio == FOCO[p])].iloc[0]


# ═══════════════════════════════════════════ datos sectoriales de empleo ═══════════════════════════════════════════

def sectores_empleo() -> pd.DataFrame:
    df = pd.read_excel(LIBRO_EMP, sheet_name="Todos los años")
    df.columns = ["pais", "anio", "codigo", "actividad", "E", "x", "l", "e", "m", "m1", "part", "prio"]
    return df


# ═══════════════════════════════════════════ figuras nuevas ═══════════════════════════════════════════

def _mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "Calibri", "font.size": 9.5, "axes.edgecolor": "#B8C5D1", "axes.linewidth": 0.6,
                         "xtick.color": GRI, "ytick.color": GRI, "axes.labelcolor": "#1B2733", "pdf.fonttype": 42})
    return plt


def guardar(fig, nombre: str):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{nombre}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{nombre}.png", dpi=300, bbox_inches="tight")


def fig_multemp():
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    orden = sorted(PA, key=lambda p: emp_foco(p).mult_empleo)
    y = np.arange(len(orden))
    m = np.array([emp_foco(p).mult_empleo for p in orden])
    ax.barh(y, np.ones_like(m), color=MAR, height=0.56, label="Empleo directo (= 1)")
    ax.barh(y, m - 1, left=1, color=CIE, height=0.56, label="Empleo en la cadena de proveedores (m − 1)")
    for k, v in enumerate(m):
        ax.text(v + 0.02, k, es(v, 2), va="center", fontsize=9.5, color="#1B2733", fontweight="bold")
        ax.text(0.5, k, "1", va="center", ha="center", fontsize=9, color="white")
        ax.text(1 + (v - 1) / 2, k, es(v - 1, 2), va="center", ha="center", fontsize=9, color=MAR)
    ax.set_yticks(y, [f"{p} {FOCO[p]}" for p in orden])
    ax.set_xlim(0, 1.95)
    ax.set_xticks([])
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.04), ncol=2, frameon=False, fontsize=9)
    guardar(fig, "fig_multemp")
    plt.close(fig)


RANGO = {"mip": ((-1, 1), (-1, 1)), "amb": ((-6, 5.5), (-4, 4.75)), "emp": ((-5, 3.75), (-3, 3))}
QCOL = [NAR, AZ, MAR, "#8A99A8"]
QTINT = ["#FBE6CC", "#DCEAF5", "#DCEAF5", "#EEF2F6"]


def fig_cuadrantes(d: str, nombres_ley: list[str], titulo_x: str, titulo_y: str):
    plt = _mpl()
    N = list(QD["Argentina"][d]["resumen"])
    (x0, x1), (y0, y1) = RANGO[d]
    fig, axs = plt.subplots(2, 3, figsize=(7.2, 5.0))
    for k, p in enumerate(PA):
        ax = axs.flat[k]
        P = QD[p][d]["puntos"]

        def lg(t, a, b):
            m = 0.03 * (b - a)
            return min(b - m, max(a + m, math.log2(t) if t > 0 else a))
        ax.add_patch(plt.Rectangle((x0, 0), -x0, y1, color=QTINT[2], lw=0))
        ax.add_patch(plt.Rectangle((0, 0), x1, y1, color=QTINT[0], lw=0))
        ax.add_patch(plt.Rectangle((x0, y0), -x0, -y0, color=QTINT[3], lw=0))
        ax.add_patch(plt.Rectangle((0, y0), x1, -y0, color=QTINT[1], lw=0))
        ax.axhline(0, color="#8FA1B0", lw=0.6)
        ax.axvline(0, color="#8FA1B0", lw=0.6)
        for q, c in zip(N, QCOL):
            xs = [lg(t["x"], x0, x1) for t in P if t["q"] == q]
            ys = [lg(t["y"], y0, y1) for t in P if t["q"] == q]
            ax.scatter(xs, ys, s=14, color=c, edgecolor="white", linewidth=0.4, zorder=3)
        top = sorted([t for t in P if t["q"] == N[0]], key=lambda t: -t["w"])[:2]
        if d == "amb":
            top += sorted([t for t in P if t["q"] == N[2]], key=lambda t: -t["y"])[:1]
        usados = []
        for t in top:
            px, py = lg(t["x"], x0, x1), lg(t["y"], y0, y1)
            der = px < x0 + 0.6 * (x1 - x0)
            ty = py
            for u in usados:
                if abs(u - ty) < 0.09 * (y1 - y0):
                    ty = u - 0.1 * (y1 - y0)
            usados.append(ty)
            ax.annotate(t["n"], (px, py), xytext=(px + (0.03 if der else -0.03) * (x1 - x0), ty), fontsize=7.2,
                        ha="left" if der else "right", va="center", color="#1B2733", fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8), zorder=4)
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ticks = [v for v in (-4, -2, 0, 2, 4) if x0 <= v <= x1] if d != "mip" else [-1, 0, 1]
        lab = {-4: "1/16", -2: "1/4", -1: "1/2", 0: "1", 1: "2", 2: "4", 4: "16"}
        ax.set_xticks(ticks, [lab[v] for v in ticks], fontsize=7.5)
        yt = [v for v in (-4, -2, 0, 2, 4) if y0 <= v <= y1] if d != "mip" else [-1, 0, 1]
        ax.set_yticks(yt, [lab[v] for v in yt], fontsize=7.5)
        r = QD[p][d]["resumen"][N[0]]
        sub = f"{r['n']} clave de {QD[p][d]['n']}" if d == "mip" else f"{es(100 * r['peso'], 0)} % en {r['n']} sectores"
        ax.set_title(f"{p} {QD[p]['anio']}", loc="left", fontsize=10, fontweight="bold", color=MAR, pad=13)
        ax.text(0, 1.015, sub, transform=ax.transAxes, ha="left", va="bottom", fontsize=7.6, color="#A85C0A", fontweight="bold")
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
    ax = axs.flat[5]
    ax.axis("off")
    for k, (q, c) in enumerate(zip(nombres_ley, QCOL)):
        ax.scatter([0.05], [0.88 - k * 0.13], s=40, color=c, transform=ax.transAxes)
        ax.text(0.13, 0.88 - k * 0.13, q, transform=ax.transAxes, va="center", fontsize=9, fontweight="bold" if k == 0 else "normal")
    ax.text(0.02, 0.3, f"Horizontal: {titulo_x}.\nVertical: {titulo_y}.\nEscala logarítmica: el cruce es el promedio (= 1).",
            transform=ax.transAxes, fontsize=7.8, color=GRI, va="top", linespacing=1.4)
    fig.tight_layout(h_pad=1.6, w_pad=1.2)
    guardar(fig, f"fig_cuad_{d}")
    plt.close(fig)


def figuras_nuevas():
    fig_multemp()
    fig_cuadrantes("mip", ["Clave", "Impulsor: compra más", "Base: vende más", "Independiente"],
                   "encadenamiento hacia atrás (BL)", "hacia adelante (FL, Ghosh)")
    fig_cuadrantes("amb", ["Dominante", "Emisor directo", "Arrastre por la cadena", "Bajo impacto"],
                   "intensidad directa ÷ promedio", "emisiones indirectas ÷ promedio")
    fig_cuadrantes("emp", ["Dominante", "Empleo directo", "Empleo en la cadena", "Bajo empleo"],
                   "empleo directo por unidad ÷ promedio", "empleo indirecto ÷ promedio")
