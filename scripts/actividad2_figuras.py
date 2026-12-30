"""
Figuras del informe de la Actividad 2 (PDF para LaTeX y PNG para Word), con la paleta del informe final.

    py -3 scripts/actividad2_figuras.py   → reports/actividad2/figuras/*.pdf|png
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import actividad2_datos as D  # noqa: E402
from informe_final import AZ, CIE, COLOR, GRI, MAR, NAR, QCOL, _mpl, es  # noqa: E402

FIG = ROOT / "reports" / "actividad2" / "figuras"
PA, GRUPOS = D.PA, D.GRUPOS
TXT = "#1B2733"
GCOL = dict(zip(GRUPOS, QCOL))
SEXO_COL = {"Hombre urbano": MAR, "Hombre rural": CIE, "Mujer urbano": NAR, "Mujer rural": "#F4C88E", "Hombre": MAR, "Mujer": NAR}


def guardar(fig, nombre: str):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{nombre}.pdf", bbox_inches="tight")
    fig.savefig(FIG / f"{nombre}.png", dpi=300, bbox_inches="tight")


def limpio(ax, izq=True):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    if not izq:
        ax.spines["left"].set_visible(False)


def pct(v, d=0):
    return es(100 * v, d) + " %"


# ═══════════════════════════════════════════ estructura ═══════════════════════════════════════════

def fig_pib_export():
    """Las seis actividades que más exportan en cada país: su parte en las exportaciones y en el PIB."""
    plt = _mpl()
    fig, axs = plt.subplots(3, 2, figsize=(7.2, 7.6))
    for ax, p in zip(axs.flat, PA):
        R = D.rel(p).nlargest(6, "peso_export").iloc[::-1]
        y = np.arange(len(R))
        ax.barh(y + 0.18, R.peso_export, height=0.34, color=COLOR[p], label="Exportaciones")
        ax.barh(y - 0.18, R.peso_pib, height=0.34, color="#B8C5D1", label="PIB")
        for yy, v in zip(y, R.peso_export):
            ax.text(v + 0.004, yy + 0.18, pct(v), va="center", fontsize=7, color=TXT)
        for yy, v in zip(y, R.peso_pib):
            ax.text(v + 0.004, yy - 0.18, pct(v, 1 if v < 0.1 else 0), va="center", fontsize=6.6, color=GRI)
        ax.set_yticks(y, R.nombre, fontsize=7.4)
        ax.set_xlim(0, max(R.peso_export.max(), R.peso_pib.max()) * 1.28)
        ax.set_xticks([])
        ax.set_title(f"{p} {D.ANIO[p]}", loc="left", fontsize=9.5, fontweight="bold", color=COLOR[p])
        limpio(ax)
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", length=0)
    ax = axs.flat[-1]
    ax.axis("off")
    from matplotlib.patches import Patch
    ax.legend([Patch(color=AZ), Patch(color="#B8C5D1")], ["Parte en las exportaciones del país", "Parte en el PIB del país"],
              loc="center left", frameon=False, fontsize=8.4)
    fig.tight_layout(h_pad=1.6, w_pad=1.2)
    guardar(fig, "fig_pib_export")
    plt.close(fig)


def fig_encadenamientos():
    """Encadenamientos hacia atrás (BL) y hacia adelante (FL de Ghosh) de cada actividad, por país."""
    plt = _mpl()
    fig, axs = plt.subplots(3, 2, figsize=(7.2, 8.4))
    for ax, p in zip(axs.flat, PA):
        R = D.rel(p)
        x, y = R.BL.clip(0.55, 1.7), R.FL_ghosh.clip(0.45, 2.0)
        ax.axvspan(1, 1.7, ymin=0, ymax=1, color="#F7F9FB", zorder=0)
        ax.axhline(1, color="#9AA9B7", lw=0.7, zorder=1)
        ax.axvline(1, color="#9AA9B7", lw=0.7, zorder=1)
        s = 12 + 900 * R.peso_pib
        ax.scatter(x, y, s=s, c=[GCOL[g] for g in R.grupo], alpha=0.85, edgecolor="white", linewidth=0.6, zorder=3)
        top = R[R.grupo == "Clave"].nlargest(3, "peso_pib").sort_values("FL_ghosh", ascending=False)
        ys = []
        for _, r in top.iterrows():                       # etiquetas separadas al menos 0,09 en el eje vertical
            yl = min(r.FL_ghosh, 2.0) + 0.05
            for y0 in ys:
                if abs(yl - y0) < 0.09:
                    yl = y0 - 0.09
            ys.append(yl)
            ax.annotate(r.nombre, (min(r.BL, 1.7), min(r.FL_ghosh, 2.0)), xytext=(1.36, yl), textcoords="data",
                        fontsize=6.6, color=TXT, zorder=4, va="center",
                        arrowprops=dict(arrowstyle="-", color="#9AA9B7", lw=0.5, shrinkA=0, shrinkB=2))
        ax.set_xlim(0.55, 1.7)
        ax.set_ylim(0.45, 2.0)
        ax.set_title(f"{p} {D.ANIO[p]}", loc="left", fontsize=9.5, fontweight="bold", color=COLOR[p])
        n = D.RES[p]["n_tipo"]["Clave"]
        ax.text(0.98, 0.97, f"{n} clave de {len(R)}", transform=ax.transAxes, ha="right", va="top", fontsize=7.4, color=NAR,
                fontweight="bold")
        ax.tick_params(labelsize=7)
        limpio(ax)
    for ax in axs[:, 0]:
        ax.set_ylabel("Hacia adelante (FL, Ghosh)", fontsize=7.8)
    for ax in (axs[2, 0], axs[1, 1]):
        ax.set_xlabel("Hacia atrás (BL)", fontsize=7.8)
    ax = axs.flat[-1]
    ax.axis("off")
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker="o", ls="", ms=7, color=c) for c in QCOL]
    et = ["Clave: BL ≥ 1 y FL ≥ 1", "Impulsor: solo BL ≥ 1", "Base: solo FL ≥ 1", "Independiente: ambos < 1"]
    ax.legend(h, et, loc="center left", frameon=False, fontsize=8.2, title="Tamaño: peso en el PIB", title_fontsize=7.6)
    fig.tight_layout(h_pad=1.4, w_pad=1.0)
    guardar(fig, "fig_encadenamientos")
    plt.close(fig)


def fig_tipologia():
    """Peso de cada grupo de la tipología en el PIB y en las exportaciones."""
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    y, yt, yl, yp = 0.0, [], [], []
    for p in PA:
        ini = y
        for k, et in (("pib_tipo", "PIB"), ("exp_tipo", "Exportaciones")):
            izq = 0.0
            for q in GRUPOS:
                v = D.RES[p][k][q]
                ax.barh(y, v, left=izq, height=0.74, color=GCOL[q], edgecolor="white", linewidth=0.8)
                if v >= 0.055:
                    ax.text(izq + v / 2, y, es(100 * v, 0), ha="center", va="center", fontsize=7.4,
                            color="white" if q != "Independiente" else "#22313F")
                izq += v
            yt.append(y)
            yl.append(et)
            y += 1
        yp.append(((ini + y - 1) / 2, p))
        y += 0.6
    ax.set_yticks(yt, yl, fontsize=7.8)
    ax.invert_yaxis()
    for yc, p in yp:
        ax.text(-0.2, yc, p, ha="right", va="center", fontsize=9, fontweight="bold", color=COLOR[p], transform=ax.get_yaxis_transform())
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "25", "50", "75", "100 %"])
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    from matplotlib.patches import Patch
    ax.legend([Patch(color=c) for c in QCOL], GRUPOS, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.42, 1.1),
              fontsize=8.2, handlelength=1.0, columnspacing=1.4)
    fig.subplots_adjust(left=0.25, right=0.98, top=0.9, bottom=0.08)
    guardar(fig, "fig_tipologia")
    plt.close(fig)


def fig_importados():
    """Contenido importado total de cada actividad (puntos) y promedio de la economía (barra)."""
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    rng = np.random.default_rng(7)
    for i, p in enumerate(PA):
        R = D.rel(p)
        yy = i + rng.uniform(-0.22, 0.22, len(R))
        ax.scatter(R.m_tot, yy, s=10 + 500 * R.peso_pib, color=COLOR[p], alpha=0.55, edgecolor="white", linewidth=0.4)
        m = D.RES[p]["cont_imp"]
        ax.plot([m, m], [i - 0.34, i + 0.34], color=TXT, lw=1.6)
        ax.text(m, i - 0.42, f"promedio {pct(m, 1)}", ha="center", va="bottom", fontsize=7, color=TXT)
    ax.set_yticks(range(len(PA)), [f"{p} {D.ANIO[p]}" for p in PA], fontsize=8.4)
    ax.invert_yaxis()
    ax.set_xlim(0, 0.82)
    ax.set_xticks(np.arange(0, 0.81, 0.1), [f"{int(100 * v)}" for v in np.arange(0, 0.81, 0.1)])
    ax.set_xlabel("Insumos importados directos e indirectos por unidad de demanda final (%)", fontsize=8)
    ax.grid(axis="x", color="#E4EAF0", lw=0.6)
    ax.set_axisbelow(True)
    limpio(ax)
    ax.tick_params(axis="y", length=0)
    fig.tight_layout()
    guardar(fig, "fig_importados")
    plt.close(fig)


# ═══════════════════════════════════════════ remuneraciones por sexo ═══════════════════════════════════════════

def fig_sexo():
    """Reparto de la remuneración de los asalariados por sexo y área; el punto es la parte de las mujeres en el empleo."""
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(7.0, 3.3))
    orden = ["Hombre urbano", "Hombre rural", "Hombre", "Mujer urbano", "Mujer rural", "Mujer"]
    usados = []
    for i, p in enumerate(PA):
        W = D.A[D.KE[p]]["W"]
        s = W.sum() / W.values.sum()
        izq = 0.0
        for c in orden:
            if c not in s.index:
                continue
            v = s[c]
            ax.barh(i, v, left=izq, height=0.62, color=SEXO_COL[c], edgecolor="white", linewidth=0.8)
            if v >= 0.06:
                ax.text(izq + v / 2, i, es(100 * v, 0), ha="center", va="center", fontsize=7.6,
                        color="white" if c in ("Hombre urbano", "Hombre", "Mujer urbano", "Mujer") else TXT)
            izq += v
            if c not in usados:
                usados.append(c)
    ax.set_yticks(range(len(PA)), [f"{p} {D.ANIO[p]}" for p in PA], fontsize=8.4)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "25", "50", "75", "100 %"])
    for s_ in ("top", "right", "left"):
        ax.spines[s_].set_visible(False)
    ax.tick_params(axis="y", length=0)
    from matplotlib.patches import Patch
    ley = ["Hombre urbano", "Hombre rural", "Mujer urbano", "Mujer rural"]
    et = {"Hombre urbano": "Hombres, urbano", "Hombre rural": "Hombres, rural", "Mujer urbano": "Mujeres, urbano", "Mujer rural": "Mujeres, rural"}
    ax.legend([Patch(color=SEXO_COL[c]) for c in ley], [et[c] for c in ley], ncol=4, frameon=False, loc="upper center",
              bbox_to_anchor=(0.45, 1.2), fontsize=7.6, handlelength=1.0, columnspacing=1.2)
    fig.subplots_adjust(left=0.17, right=0.98, top=0.8, bottom=0.1)
    guardar(fig, "fig_sexo")
    plt.close(fig)


def fig_brecha():
    """Parte de las mujeres en la remuneración y en el empleo, por grupo de la tipología."""
    plt = _mpl()
    fig, axs = plt.subplots(1, 5, figsize=(7.2, 2.7), sharey=True)
    for ax, p in zip(axs, PA):
        R = D.rel(p)
        vals = []
        for q in GRUPOS:
            g = R[R.grupo == q]
            w = g[[c for c in g.columns if c.startswith("W_")]].to_numpy().sum()
            wf = g[[c for c in g.columns if c.startswith("W_Mujer")]].to_numpy().sum()
            vals.append(wf / w if w else np.nan)
        ax.bar(range(4), vals, color=QCOL, width=0.7)
        for k, v in enumerate(vals):
            ax.text(k, v + 0.012, es(100 * v, 0), ha="center", fontsize=7, color=TXT)
        ax.axhline(D.RES[p]["fem_rem"], color=TXT, lw=0.8, ls=(0, (3, 2)))
        ax.set_xticks(range(4), ["Cl.", "Imp.", "Base", "Ind."], fontsize=7.2)
        ax.set_title(p, fontsize=8.6, fontweight="bold", color=COLOR[p])
        ax.set_ylim(0, 0.62)
        limpio(ax)
        ax.tick_params(axis="x", length=0)
    axs[0].set_yticks([0, 0.2, 0.4, 0.6], ["0", "20", "40", "60 %"], fontsize=7)
    fig.text(0.5, -0.04, "Línea punteada: parte de las mujeres en la remuneración de toda la economía", ha="center", fontsize=7.4, color=GRI)
    fig.tight_layout(w_pad=0.6)
    guardar(fig, "fig_brecha")
    plt.close(fig)


# ═══════════════════════════════════════════ hogares por grupo de ingreso ═══════════════════════════════════════════

def fig_deciles():
    """Parte de cada grupo de ingreso en el consumo de los hogares y propensión media a consumir."""
    plt = _mpl()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 3.1))
    for p in ("Argentina", "Colombia", "México"):
        r = D.RES[p]
        x = np.arange(1, len(r["grupos"]) + 1)
        a1.plot(x, [r["c_grupo"][g] for g in r["grupos"]], marker="o", ms=3.5, color=COLOR[p], lw=1.6, label=p)
        a2.plot(x, [r["apc"][g] for g in r["grupos"]], marker="o", ms=3.5, color=COLOR[p], lw=1.6, label=p)
    a1.axhline(0.1, color="#9AA9B7", lw=0.7, ls=(0, (3, 2)))
    a1.text(1.1, 0.104, "reparto igual (10 %)", fontsize=6.8, color=GRI)
    a1.set_xticks(range(1, 11), [f"D{i}" for i in range(1, 11)], fontsize=7)
    a1.set_yticks([0, 0.1, 0.2, 0.3], ["0", "10", "20", "30 %"], fontsize=7)
    a1.set_title("Parte en el consumo de los hogares", loc="left", fontsize=8.8, fontweight="bold", color=MAR)
    a2.axhline(1, color="#9AA9B7", lw=0.7, ls=(0, (3, 2)))
    a2.set_xticks(range(1, 11), [f"D{i}" for i in range(1, 11)], fontsize=7)
    a2.tick_params(axis="y", labelsize=7)
    a2.set_title("Gasto / ingreso (propensión media)", loc="left", fontsize=8.8, fontweight="bold", color=MAR)
    for a in (a1, a2):
        limpio(a)
        a.grid(axis="y", color="#EEF2F6", lw=0.6)
        a.set_axisbelow(True)
    a1.legend(frameon=False, fontsize=7.6)
    fig.tight_layout(w_pad=2.0)
    guardar(fig, "fig_deciles")
    plt.close(fig)


CONCEPTO = {"alimentos": "Alimentos", "vivienda": "Vivienda y servicios", "transporte": "Transporte", "restaurantes": "Restaurantes y hoteles",
            "salud": "Salud", "educacion": "Educación", "educación": "Educación"}


def composicion(p: str) -> pd.DataFrame:
    """Composición del consumo de cada grupo por categoría de gasto (concepto de la actividad)."""
    T = D.EST[p]
    cols = [c for c in T.columns if c.startswith("C_")]
    g = T.groupby(T.concepto.fillna("otros"))[cols].sum()
    g = g / g.sum()
    g.columns = [c[2:] for c in cols]
    return g


BR_CLASE = {"Hasta 1 908": "≤1,9", "1 908 a 2 862": "1,9–2,9", "2 862 a 5 724": "2,9–5,7", "5 724 a 9 540": "5,7–9,5",
            "9 540 a 14 310": "9,5–14,3", "14 310 a 23 850": "14,3–23,9", "Más de 23 850": ">23,9"}


def fig_composicion():
    plt = _mpl()
    paises = ["Argentina", "Brasil", "Colombia", "México"]
    todos = sorted({c for p in paises for c in composicion(p).index})
    peso = {c: np.mean([composicion(p).loc[c].mean() if c in composicion(p).index else 0 for p in paises]) for c in todos}
    top = [c for c in sorted(todos, key=lambda c: -peso[c]) if c != "otros"][:6]
    pal = [MAR, AZ, CIE, NAR, "#F4C88E", "#1B8A74", "#B8C5D1"]
    fig, axs = plt.subplots(2, 2, figsize=(7.2, 5.6))
    for ax, p in zip(axs.flat, paises):
        c = composicion(p)
        filas = top + ["resto"]
        c.loc["resto"] = 1 - c.loc[[t for t in top if t in c.index]].sum()
        x = np.arange(c.shape[1])
        base = np.zeros(c.shape[1])
        for k, f in enumerate(filas):
            v = c.loc[f].to_numpy() if f in c.index else np.zeros(c.shape[1])
            ax.bar(x, v, bottom=base, color=pal[k], width=0.78, edgecolor="white", linewidth=0.5)
            base += v
        et = [g if len(g) <= 4 else BR_CLASE.get(g, g) for g in c.columns]
        ax.set_xticks(x, et, fontsize=6.4 if p != "Brasil" else 6.0)
        ax.set_yticks([0, 0.5, 1], ["0", "50", "100 %"], fontsize=7)
        ax.set_title(p if p != "Brasil" else "Brasil (ingreso familiar mensual, miles de R$)", loc="left", fontsize=8.6, fontweight="bold", color=COLOR[p])
        limpio(ax)
    from matplotlib.patches import Patch
    nombres = [CONCEPTO.get(t, t.capitalize()) for t in top] + ["Resto"]
    fig.legend([Patch(color=c) for c in pal], nombres, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.04), fontsize=7.6)
    fig.tight_layout(h_pad=1.6)
    guardar(fig, "fig_composicion")
    plt.close(fig)


# ═══════════════════════════════════════════ multiplicadores ═══════════════════════════════════════════

def fig_multiplicadores():
    """Descomposición del multiplicador medio de producción: efecto inicial, directo, indirecto e inducido."""
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(7.0, 3.2))
    partes = [("Inicial", "#B8C5D1"), ("Directo", CIE), ("Indirecto", AZ), ("Inducido por el consumo", NAR)]
    for i, p in enumerate(PA):
        r = D.RES[p]
        vals = [1.0, r["mdir"], r["mI"] - 1 - r["mdir"], r["mII"] - r["mI"]]
        izq = 0.0
        for (et, c), v in zip(partes, vals):
            ax.barh(i, v, left=izq, height=0.6, color=c, edgecolor="white", linewidth=0.8)
            if v >= 0.12:
                ax.text(izq + v / 2, i, es(v, 2), ha="center", va="center", fontsize=7.4, color="white" if c in (AZ, NAR) else TXT)
            izq += v
        ax.text(r["mI"], i - 0.42, f"tipo I {es(r['mI'], 2)}", ha="right", fontsize=6.8, color=TXT)
        ax.text(izq + 0.03, i, f"tipo II {es(r['mII'], 2)}", va="center", fontsize=7.4, color=TXT, fontweight="bold")
    ax.set_yticks(range(len(PA)), [f"{p} {D.ANIO[p]}" for p in PA], fontsize=8.4)
    ax.invert_yaxis()
    ax.set_xlim(0, 3.2)
    ax.set_xlabel("Producción de toda la economía por unidad de demanda final", fontsize=8)
    for s_ in ("top", "right", "left"):
        ax.spines[s_].set_visible(False)
    ax.tick_params(axis="y", length=0)
    from matplotlib.patches import Patch
    ax.legend([Patch(color=c) for _, c in partes], [e for e, _ in partes], ncol=4, frameon=False, loc="upper center",
              bbox_to_anchor=(0.45, 1.16), fontsize=7.8, handlelength=1.0)
    fig.subplots_adjust(left=0.17, right=0.98, top=0.86, bottom=0.17)
    guardar(fig, "fig_multiplicadores")
    plt.close(fig)


def fig_leontief_ghosh():
    """Multiplicador de Leontief (demanda) frente al de Ghosh (oferta), por actividad."""
    plt = _mpl()
    fig, axs = plt.subplots(1, 5, figsize=(7.2, 2.6), sharex=True, sharey=True)
    for ax, p in zip(axs, PA):
        R = D.rel(p)
        ax.plot([1, 3.6], [1, 3.6], color="#9AA9B7", lw=0.7, ls=(0, (3, 2)))
        ax.scatter(R.mult_I, R.mult_ghosh.clip(upper=3.6), s=8 + 300 * R.peso_pib, color=COLOR[p], alpha=0.7, edgecolor="white", lw=0.4)
        ax.set_title(p, fontsize=8.6, fontweight="bold", color=COLOR[p])
        limpio(ax)
        ax.tick_params(labelsize=6.8)
        rho = R[["mult_I", "mult_ghosh"]].corr(method="spearman").iloc[0, 1]
        ax.text(0.04, 0.95, f"ρ = {es(rho, 2)}", transform=ax.transAxes, va="top", fontsize=7, color=TXT)
    axs[0].set_ylabel("Ghosh", fontsize=7.8)
    axs[2].set_xlabel("Leontief (tipo I)", fontsize=7.8)
    ax.set_xlim(1, 2.7)
    ax.set_ylim(1, 3.6)
    fig.tight_layout(w_pad=0.5)
    guardar(fig, "fig_leontief_ghosh")
    plt.close(fig)


def fig_ingreso_grupo():
    """Producción que genera una unidad de ingreso de cada grupo, al gastarse."""
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(7.0, 2.9))
    for p in ("Argentina", "Colombia", "México"):
        g = D.A[D.KE[p]]["grupos"]
        ax.plot(range(1, 11), g.mult_prod_ingreso, marker="o", ms=3.5, lw=1.6, color=COLOR[p], label=p)
    ax.set_xticks(range(1, 11), [f"D{i}" for i in range(1, 11)], fontsize=7.4)
    ax.tick_params(axis="y", labelsize=7.4)
    ax.set_ylabel("Producción por unidad de ingreso", fontsize=7.8)
    ax.grid(axis="y", color="#EEF2F6", lw=0.6)
    ax.set_axisbelow(True)
    limpio(ax)
    ax.legend(frameon=False, fontsize=7.8)
    fig.tight_layout()
    guardar(fig, "fig_ingreso_grupo")
    plt.close(fig)


# ═══════════════════════════════════════════ empleo ═══════════════════════════════════════════

def fig_ocupaciones():
    """Las ocupaciones con más empleo en los sectores prioritarios y su peso en el resto de la economía."""
    plt = _mpl()
    fig, axs = plt.subplots(3, 2, figsize=(7.2, 8.2))
    for ax, p in zip(axs.flat, PA):
        o = D.OCU[p].nlargest(6, "prio").iloc[::-1]
        y = np.arange(len(o))
        ax.barh(y + 0.18, o.p_prio, height=0.34, color=COLOR[p])
        ax.barh(y - 0.18, o.p_resto, height=0.34, color="#B8C5D1")
        for yy, v in zip(y, o.p_prio):
            ax.text(v + 0.004, yy + 0.18, pct(v), va="center", fontsize=6.8, color=TXT)
        for yy, v in zip(y, o.p_resto):
            ax.text(v + 0.004, yy - 0.18, pct(v), va="center", fontsize=6.4, color=GRI)
        et = [D.corta_ocup(s) for s in o.nombre]
        ax.set_yticks(y, et, fontsize=6.9)
        ax.set_xlim(0, max(o.p_prio.max(), o.p_resto.max()) * 1.3)
        ax.set_xticks([])
        ax.set_title(f"{p} {D.FOCO[p]}", loc="left", fontsize=9.5, fontweight="bold", color=COLOR[p])
        limpio(ax)
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", length=0)
    ax = axs.flat[-1]
    ax.axis("off")
    from matplotlib.patches import Patch
    ax.legend([Patch(color=AZ), Patch(color="#B8C5D1")], ["Parte en el empleo de los sectores prioritarios",
              "Parte en el empleo del resto de la economía"], loc="center left", frameon=False, fontsize=8.2)
    fig.tight_layout(h_pad=1.6, w_pad=1.0)
    guardar(fig, "fig_ocupaciones")
    plt.close(fig)


def fig_mult_empleo():
    """Multiplicador de empleo del país en cada año (los 35 país-año)."""
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    for p in PA:
        d = D.PMULT[D.PMULT.pais == p]
        ax.plot(d.anio, d.M, marker="o", ms=3.4, lw=1.6, color=COLOR[p], label=p)
        f = d[d.anio == D.FOCO[p]].iloc[0]
        ax.scatter([f.anio], [f.M], s=46, facecolor="white", edgecolor=COLOR[p], lw=1.6, zorder=4)
    ax.set_ylim(1.38, 1.72)
    ax.tick_params(labelsize=7.4)
    ax.yaxis.set_major_formatter(lambda v, _: es(v, 2))
    ax.grid(axis="y", color="#EEF2F6", lw=0.6)
    ax.set_axisbelow(True)
    limpio(ax)
    ax.legend(frameon=False, fontsize=7.6, ncol=5, loc="upper center", bbox_to_anchor=(0.5, 1.15))
    fig.text(0.99, 0.01, "Círculo blanco: año foco del empleo", ha="right", fontsize=6.8, color=GRI)
    fig.tight_layout()
    guardar(fig, "fig_mult_empleo")
    plt.close(fig)


def figuras():
    for f in (fig_pib_export, fig_encadenamientos, fig_tipologia, fig_importados, fig_sexo, fig_brecha, fig_deciles,
              fig_composicion, fig_multiplicadores, fig_leontief_ghosh, fig_ingreso_grupo, fig_ocupaciones, fig_mult_empleo):
        f()


if __name__ == "__main__":
    figuras()
    print("figuras →", FIG.relative_to(ROOT), len(list(FIG.glob("*.pdf"))))
