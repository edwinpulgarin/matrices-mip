# -*- coding: utf-8 -*-
"""Genera los graficos de encadenamientos (mapa BL-FL) y sendas temporales
para el capitulo de resultados de la metodologia MIP. Fuente de datos:
Encadenamientos_MIP.html (JSON embebido).
"""
import json
import re
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(HERE, "..", "Encadenamientos_MIP.html")

with open(HTML_PATH, encoding="utf-8") as f:
    for line in f:
        if 'id="app-data"' in line:
            m = re.search(r'<script id="app-data" type="application/json">(.*)</script>', line)
            DATA = json.loads(m.group(1))
            break

PAISES = DATA["paises"]

# --- paleta categorica fija (color sigue a la entidad, nunca al rango) ---
COLOR = {
    "Estrategico": "#2a78d6",   # azul
    "Distribuidor": "#e34948",  # rojo
    "Demandante": "#1baf7a",    # aqua/verde
    "Impulsor": "#4a3aa7",      # violeta
}
MARKER = {
    "Estrategico": "o",
    "Distribuidor": "s",
    "Demandante": "^",
    "Impulsor": "D",
}
ORDER = ["Estrategico", "Distribuidor", "Demandante", "Impulsor"]
LABEL_TIPO = {
    "Estrategico": "Estrategico",
    "Distribuidor": "Distribuidor",
    "Demandante": "Demandante",
    "Impulsor": "Impulsor",
}
# Mapeo de nombres de tipo tal como vienen en el JSON original (Clave/Independiente)
TIPO_MAP = {
    "Clave": "Estrategico",
    "Distribuidor": "Distribuidor",
    "Demandante": "Demandante",
    "Independiente": "Impulsor",
}

MUTED = "#898781"
GRID = "#e1e0d9"
INK = "#0b0b0b"
SECOND_INK = "#52514e"

plt.rcParams.update({
    "font.size": 9,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "text.color": INK,
    "xtick.color": SECOND_INK,
    "ytick.color": SECOND_INK,
})


def quadrant_map(pais, d):
    foco = d["foco"]
    sectores = d["por_anio"][str(foco)]["sectores"]
    relevant = [s for s in sectores if s.get("share", 0) >= 0.002]

    fig, ax = plt.subplots(figsize=(6.3, 4.8), dpi=300)

    for tipo in ORDER:
        pts = [s for s in relevant if TIPO_MAP.get(s["tipo"], s["tipo"]) == tipo]
        if not pts:
            continue
        xs = [s["bl"] for s in pts]
        ys = [s["fl"] for s in pts]
        sizes = [18 + 2600 * math.sqrt(max(s.get("share_va", 0), 0)) for s in pts]
        ax.scatter(xs, ys, s=sizes, c=COLOR[tipo], marker=MARKER[tipo],
                   alpha=0.72, edgecolors="white", linewidths=0.5,
                   label=LABEL_TIPO[tipo], zorder=3)

    ax.set_xscale("log")
    ax.set_yscale("log")

    all_bl = [s["bl"] for s in relevant]
    all_fl = [s["fl"] for s in relevant]
    xmin, xmax = min(all_bl) * 0.85, max(all_bl) * 1.15
    ymin, ymax = min(all_fl) * 0.85, max(all_fl) * 1.15
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)

    ax.axvline(1.0, color=MUTED, linestyle="--", linewidth=0.9, zorder=1)
    ax.axhline(1.0, color=MUTED, linestyle="--", linewidth=0.9, zorder=1)
    ax.grid(True, which="major", color=GRID, linewidth=0.6, zorder=0)

    def nice_ticks(lo, hi):
        candidates = [0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9,
                      1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
        ticks = [c for c in candidates if lo <= c <= hi]
        if len(ticks) > 9:
            ticks = ticks[::2] if 1.0 in ticks[::2] else ticks[1::2]
        return ticks

    ax.xaxis.set_major_locator(mticker.FixedLocator(nice_ticks(xmin, xmax)))
    ax.yaxis.set_major_locator(mticker.FixedLocator(nice_ticks(ymin, ymax)))
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(mticker.FormatStrFormatter("%g"))
        axis.set_minor_formatter(mticker.NullFormatter())
        axis.set_minor_locator(mticker.NullLocator())

    # etiquetas de cuadrante (esquinas)
    corner_kw = dict(fontsize=7.3, color=MUTED, style="italic", zorder=4)
    ax.text(xmax * 0.97, ymax * 0.90, "Estrategico", ha="right", va="top", **corner_kw)
    ax.text(xmin * 1.03, ymax * 0.90, "Distribuidor", ha="left", va="top", **corner_kw)
    ax.text(xmax * 0.97, ymin * 1.12, "Demandante", ha="right", va="bottom", **corner_kw)
    ax.text(xmin * 1.03, ymin * 1.12, "Impulsor", ha="left", va="bottom", **corner_kw)

    # anota el sector Estrategico con mayor BL+FL
    estrategicos = [s for s in relevant if TIPO_MAP.get(s["tipo"], s["tipo"]) == "Estrategico"]
    top = max(estrategicos, key=lambda s: s["bl"] + s["fl"])
    name = top["nombre"].split(";")[0].split(".")[0]
    if len(name) > 38:
        name = name[:36].rstrip() + "..."
    ax.annotate(name, xy=(top["bl"], top["fl"]),
                xytext=(8, 8), textcoords="offset points",
                fontsize=7.2, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.7))

    ax.set_xlabel("BL — encadenamiento hacia atras (escala log)")
    ax.set_ylabel("FL — encadenamiento hacia adelante (escala log)")
    ax.set_title(f"{pais}, {foco} — mapa de encadenamientos (Rasmussen)",
                 fontsize=10.5, color=INK, pad=10)

    handles = [Line2D([0], [0], marker=MARKER[t], color="w", markerfacecolor=COLOR[t],
                       markersize=7, label=LABEL_TIPO[t]) for t in ORDER]
    leg = ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.14),
                     ncol=4, frameon=False, fontsize=8)

    fig.tight_layout()
    out = os.path.join(HERE, f"mapa_{pais.lower()}.png")
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out)


def senda(pais, d):
    serie = d["serie"]
    anios = [s["anio"] for s in serie]
    mult = [s["mult_medio"] for s in serie]
    va = [s["va_sobre_vbp"] * 100 for s in serie]
    imp = [s["part_importada"] * 100 for s in serie]

    def index_series(vals):
        base = vals[0]
        return [100.0 * v / base for v in vals]

    idx_mult = index_series(mult)
    idx_va = index_series(va)
    idx_imp = index_series(imp)

    def split_segments(anios, vals, max_gap=2):
        segs = []
        cur_x, cur_y = [anios[0]], [vals[0]]
        for i in range(1, len(anios)):
            if anios[i] - anios[i - 1] > max_gap:
                segs.append((cur_x, cur_y))
                cur_x, cur_y = [], []
            cur_x.append(anios[i])
            cur_y.append(vals[i])
        segs.append((cur_x, cur_y))
        return segs

    fig, ax = plt.subplots(figsize=(6.5, 3.9), dpi=300)

    series_specs = [
        ("Multiplicador medio", idx_mult, "#2a78d6", "o"),
        ("VA / VBP", idx_va, "#eb6834", "s"),
        ("Insumo importado", idx_imp, "#1baf7a", "^"),
    ]
    for label, vals, color, marker in series_specs:
        for si, (sx, sy) in enumerate(split_segments(anios, vals)):
            ax.plot(sx, sy, color=color, linewidth=1.8, marker=marker, markersize=4.5,
                    label=label if si == 0 else None, zorder=3)

    ax.axhline(100, color=MUTED, linestyle=":", linewidth=0.8, zorder=1)
    ax.grid(True, axis="y", color=GRID, linewidth=0.6, zorder=0)
    ax.set_xticks(anios)
    ax.set_xticklabels([str(a) for a in anios], rotation=35, ha="right")
    ax.tick_params(axis="x", labelsize=8)
    ax.set_xlabel("Ano")
    ax.set_ylabel(f"Indice (base {anios[0]} = 100)")
    ax.set_title(f"{pais} — senda de indicadores estructurales, {anios[0]}–{anios[-1]}",
                 fontsize=10.5, color=INK, pad=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, frameon=False, fontsize=8)

    fig.tight_layout()
    out = os.path.join(HERE, f"senda_{pais.lower()}.png")
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out)


NAME_ASCII = {
    "Argentina": "argentina",
    "Brasil": "brasil",
    "Uruguay": "uruguay",
    "México": "mexico",
    "Colombia": "colombia",
}

for pais, d in PAISES.items():
    ascii_name = NAME_ASCII.get(pais, pais.lower())
    quadrant_map(pais if pais != "México" else "Mexico", d)
    if len(d["serie"]) >= 3:
        senda(pais if pais != "México" else "Mexico", d)

print("done")
