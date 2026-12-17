"""
Tablas (.tex) y figuras (PDF) del capítulo de resultados de la nota metodológica ambiental.
Las calcula `metodologia_resultados.py`; este módulo sólo resume y dibuja.
"""

from __future__ import annotations

import json
import re
from itertools import pairwise

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from metodologia_resultados import FIG, MACRO, NOMBRE, RES, ULTIMO, UMBRAL_X  # noqa: E402

PAISES = ["Argentina", "Brasil", "Colombia", "Mexico", "Uruguay"]
# Paleta categórica de referencia (modo claro), en orden fijo: país y macrosector conservan su color en todo el capítulo
CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
COL_PAIS = dict(zip(PAISES, CAT))
COL_MACRO = dict(zip(MACRO, CAT))
GRIS, TXT, TXT2 = "#b5b5b5", "#191919", "#666666"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
CORTO = {"Agropecuario": "Agro", "Minería e hidrocarburos": "Minería", "Refinación": "Refinación",
         "Manufactura y construcción": "Manufactura", "Electricidad y gas": "Electricidad", "Agua y residuos": "Residuos",
         "Transporte": "Transporte", "Comercio y servicios": "Servicios"}
FUENTE_CORTA = ["Ind. energía", "Manufactura", "Transporte", "Comb. resid./com./agro", "Fugitivas", "Procesos", "Agropecuario", "Residuos"]

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Latin Modern Roman", "CMU Serif", "DejaVu Serif"], "mathtext.fontset": "cm",
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "legend.fontsize": 8, "axes.edgecolor": "#c8c8c8", "axes.linewidth": 0.6, "axes.labelcolor": TXT,
    "xtick.color": TXT2, "ytick.color": TXT2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "savefig.bbox": "tight", "pdf.fonttype": 42,
})


# ───────────────────────────────────────── utilidades ─────────────────────────────────────────
def n(v: float, d: int = 0) -> str:
    """Número con formato español para LaTeX: punto de miles y coma decimal."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "---"
    v = float(v)
    if round(v, d) == 0:
        v = 0.0                                          # evita «−0,0»
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", "{,}").replace("X", ".")


def pct(v: float, d: int = 1) -> str:
    return n(100 * v, d) + r"\,\%"


def esc(s: str) -> str:
    s = re.sub(r"\s+", " ", str(s)).strip()
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_"),
                 ("{", r"\{"), ("}", r"\}")):
        s = s.replace(a, b)
    return s


def corta(s: str, k: int = 58) -> str:
    s = re.sub(r"\s+", " ", str(s)).strip()
    return s if len(s) <= k else s[: k - 1].rstrip(" ,;") + "…"


def guardar_tex(nombre: str, contenido: str) -> None:
    (RES / f"{nombre}.tex").write_text(contenido, encoding="utf-8")


def guardar_fig(fig, nombre: str) -> None:
    fig.savefig(FIG / f"{nombre}.pdf")
    plt.close(fig)


def ult(R: dict, p: str) -> dict:
    return R[(p, ULTIMO[p])]


def serie(R: dict, p: str) -> list[dict]:
    return [R[k] for k in sorted(k for k in R if k[0] == p)]


def total(r: dict) -> float:
    return r["act"].e.sum() + r["hogares"]


# ───────────────────────────────────────── A. panorama ─────────────────────────────────────────
def panorama(R: dict, D: dict) -> None:
    filas = []
    for p in PAISES:
        r = ult(R, p)
        T = total(r)
        filas.append(dict(pais=p, anio=r["anio"], n=r["n"], total_Mt=T / 1e3, sectores_Mt=r["act"].e.sum() / 1e3,
                          hogares_Mt=r["hogares"] / 1e3, s_hog=r["hogares"] / T, t_pc=T * 1e3 / r["pob"],
                          int_pib=T * 1e3 / r["pib_ppp"], lulucf_Mt=r["lulucf"] / 1e3,
                          co2=r["gases"]["co2"] / T, ch4n2o=r["gases"]["ch4n2o"] / T, nocomb=r["gases"]["nocomb"] / T,
                          **{f"F{i}": r["fuente"].iloc[i] / T for i in range(8)}))
    t = pd.DataFrame(filas)
    D["panorama"] = t.to_dict("records")
    tex = [r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
           r"& & \multicolumn{3}{c}{Mt CO\textsubscript{2}eq} & & \multicolumn{2}{c}{Intensidad} \\ \cmidrule(lr){3-5}\cmidrule(l){7-8}",
           r"País & Año & Inventario & Sectores & Hogares & \% hogares & t/hab. & t/M int\$ PIB \\", r"\midrule"]
    for _, x in t.iterrows():
        tex.append(f"{NOMBRE[x.pais]} & {x.anio} & {n(x.total_Mt,1)} & {n(x.sectores_Mt,1)} & {n(x.hogares_Mt,1)} & "
                   f"{pct(x.s_hog)} & {n(x.t_pc,1)} & {n(x.int_pib,0)} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_panorama", "\n".join(tex))

    cab = ["Ind.\\\\energía", "Manufac-\\\\tura", "Trans-\\\\porte", "Resid., com.\\\\y agro", "Fugi-\\\\tivas",
           "Procesos", "Agrope-\\\\cuario", "Residuos"]
    tex = [r"\begin{tabular}{@{}l" + "r" * 8 + r"@{}}", r"\toprule",
           "País & " + " & ".join(r"\begin{tabular}[b]{@{}r@{}}" + s + r"\end{tabular}" for s in cab) + r" \\", r"\midrule"]
    for _, x in t.iterrows():
        tex.append(NOMBRE[x.pais] + " & " + " & ".join(n(100 * x[f"F{i}"], 1) for i in range(8)) + r" \\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_fuente_ipcc", "\n".join(tex))

    # figura: composición por fuente IPCC (barras 100 % horizontales)
    fig, ax = plt.subplots(figsize=(6.3, 2.5))
    col8 = CAT
    for k, (_, x) in enumerate(t.iloc[::-1].iterrows()):
        izq = 0.0
        for i in range(8):
            v = 100 * x[f"F{i}"]
            ax.barh(k, v, left=izq, color=col8[i], height=0.62, edgecolor="white", linewidth=1.0)
            if v >= 7:
                ax.text(izq + v / 2, k, f"{v:.0f}", ha="center", va="center", fontsize=7, color="white" if i in (0, 5, 6, 7) else TXT)
            izq += v
    ax.set_yticks(range(len(t)))
    ax.set_yticklabels([f"{NOMBRE[p]} {ULTIMO[p]}" for p in t.pais[::-1]])
    ax.set_xlim(0, 100)
    ax.set_xlabel("% del inventario sin LULUCF")
    ax.grid(axis="y", visible=False)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in col8], FUENTE_CORTA, ncol=4, loc="upper center",
              bbox_to_anchor=(0.45, -0.28), handlelength=1.0, columnspacing=1.2)
    guardar_fig(fig, "fig_fuente_ipcc")


# ─────────────────────────────── B. producción frente a consumo ───────────────────────────────
def produccion_consumo(R: dict, D: dict) -> None:
    out = {}
    for p in PAISES:
        r = ult(R, p)
        a = r["act"]
        E = a.groupby("macro").e.sum().reindex(MACRO).fillna(0.0)
        H = a.groupby("macro").h.sum().reindex(MACRO).fillna(0.0)
        od = r["od_macro"]
        out[p] = dict(e=(E / E.sum()).to_dict(), h=(H / H.sum()).to_dict(),
                      od=(od / od.values.sum()).round(5).to_dict(), diag_macro=float(np.trace(od.values) / od.values.sum()),
                      diag_act=r["diag_act"] / a.e.sum(),
                      od_col=(od / od.sum(axis=0)).fillna(0.0).round(4).to_dict())
    D["prod_cons"] = out

    tex = [r"\begin{tabular}{@{}l" + "rr" * 5 + r"@{}}", r"\toprule",
           "& " + " & ".join(r"\multicolumn{2}{c}{" + NOMBRE[p] + "}" for p in PAISES) + r" \\",
           "".join(rf"\cmidrule(lr){{{2+2*i}-{3+2*i}}}" for i in range(5)),
           "Macrosector & " + " & ".join(["$e$ & $h$"] * 5) + r" \\", r"\midrule"]
    for g in MACRO:
        tex.append(esc(g) + " & " + " & ".join(f"{n(100*out[p]['e'][g],1)} & {n(100*out[p]['h'][g],1)}" for p in PAISES) + r" \\")
    tex.append(r"\midrule")
    tex.append(r"Diagonal (macro) & " + " & ".join(r"\multicolumn{2}{c}{" + pct(out[p]["diag_macro"], 0) + "}" for p in PAISES) + r" \\")
    tex.append(r"Diagonal (actividad) & " + " & ".join(r"\multicolumn{2}{c}{" + pct(out[p]["diag_act"], 0) + "}" for p in PAISES) + r" \\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_prod_cons", "\n".join(tex))

    # figura: e frente a h por macrosector (puntos unidos), un panel por país
    fig, axs = plt.subplots(1, 5, figsize=(6.6, 3.0), sharey=True)
    for ax, p in zip(axs, PAISES):
        for i, g in enumerate(MACRO):
            ev, hv = 100 * out[p]["e"][g], 100 * out[p]["h"][g]
            ax.plot([ev, hv], [i, i], color="#d0d0d0", lw=2, solid_capstyle="round", zorder=1)
            ax.scatter([ev], [i], s=22, color=CAT[0], zorder=2, edgecolor="white", linewidth=0.8)
            ax.scatter([hv], [i], s=22, color=CAT[1], zorder=3, edgecolor="white", linewidth=0.8)
        ax.set_title(NOMBRE[p])
        ax.set_xlim(0, max(70, 5 + 100 * max(max(out[p]["e"].values()), max(out[p]["h"].values()))))
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("%")
    axs[0].set_yticks(range(8))
    axs[0].set_yticklabels([CORTO[g] for g in MACRO])
    axs[0].invert_yaxis()
    fig.legend([plt.Line2D([], [], marker="o", ls="", color=CAT[0]), plt.Line2D([], [], marker="o", ls="", color=CAT[1])],
               ["Emisión directa $e$ (producción)", "Huella $h$ (producto final)"], ncol=2, loc="upper center",
               bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout()
    guardar_fig(fig, "fig_prod_cons")

    # figura: matriz origen → destino (participación de cada celda en la huella de su columna)
    fig, axs = plt.subplots(1, 5, figsize=(6.8, 2.35), sharey=True)
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("seq", ["#ffffff"] + SEQ)
    for ax, p in zip(axs, PAISES):
        r = ult(R, p)
        od = r["od_macro"]
        M = (od / od.sum(axis=0)).fillna(0.0).to_numpy() * 100
        im = ax.imshow(M, cmap=cmap, vmin=0, vmax=100, aspect="equal")
        ax.set_xticks(range(8))
        ax.set_xticklabels([CORTO[g] for g in MACRO], rotation=90, fontsize=6.5)
        ax.set_yticks(range(8))
        ax.set_yticklabels([CORTO[g] for g in MACRO], fontsize=6.5)
        ax.set_title(NOMBRE[p], fontsize=8.5)
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
    cb = fig.colorbar(im, ax=axs, fraction=0.012, pad=0.01)
    cb.ax.tick_params(labelsize=6.5)
    cb.outline.set_visible(False)
    cb.set_label("% de la huella del producto", fontsize=7)
    fig.text(0.0, 0.5, "Dónde se emite", rotation=90, va="center", fontsize=7.5, color=TXT2)
    fig.text(0.45, -0.02, "Producto final que arrastra la emisión", ha="center", fontsize=7.5, color=TXT2)
    guardar_fig(fig, "fig_origen_destino")


# ─────────────────────────────────────── C. concentración ───────────────────────────────────────
def _cuantas(v: np.ndarray, q: float) -> int:
    s = np.sort(v)[::-1]
    return int(np.searchsorted(np.cumsum(s) / s.sum(), q) + 1)


def _gini(v: np.ndarray) -> float:
    v = np.sort(np.clip(v, 0, None))
    k = np.arange(1, len(v) + 1)
    return float((2 * (k * v).sum() / (len(v) * v.sum())) - (len(v) + 1) / len(v))


def concentracion(R: dict, D: dict) -> None:
    filas = []
    for p in PAISES:
        a = ult(R, p)["act"]
        e, h = a.e.to_numpy(), a.h.to_numpy()
        filas.append(dict(pais=p, n=len(a), e50=_cuantas(e, .5), e80=_cuantas(e, .8), e90=_cuantas(e, .9),
                          h50=_cuantas(h, .5), h80=_cuantas(h, .8), top5e=np.sort(e)[::-1][:5].sum() / e.sum(),
                          top5h=np.sort(h)[::-1][:5].sum() / h.sum(), gini_e=_gini(e), gini_h=_gini(h)))
    t = pd.DataFrame(filas)
    D["concentracion"] = t.to_dict("records")
    tex = [r"\begin{tabular}{@{}lrrrrrrrrr@{}}", r"\toprule",
           r"& & \multicolumn{3}{c}{Para el \ldots{} de $e$} & \multicolumn{2}{c}{\ldots{} de $h$} & \multicolumn{2}{c}{5 mayores} & \\",
           r"\cmidrule(lr){3-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}",
           r"País & $n$ & 50\,\% & 80\,\% & 90\,\% & 50\,\% & 80\,\% & $e$ & $h$ & Gini $e$ \\", r"\midrule"]
    for _, x in t.iterrows():
        tex.append(f"{NOMBRE[x.pais]} & {x.n} & {x.e50} & {x.e80} & {x.e90} & {x.h50} & {x.h80} & {pct(x.top5e,0)} & {pct(x.top5h,0)} & {n(x.gini_e,2)} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_concentracion", "\n".join(tex))

    fig, ax = plt.subplots(figsize=(4.6, 2.9))
    for p in PAISES:
        a = ult(R, p)["act"]
        s = np.sort(a.e.to_numpy())[::-1]
        y = np.r_[0, np.cumsum(s) / s.sum()] * 100
        xx = np.linspace(0, 100, len(y))
        ax.plot(xx, y, color=COL_PAIS[p], lw=2)
        ax.lines[-1].set_label(NOMBRE[p])
    ax.set_xlabel("% de las actividades de la MIP (de mayor a menor emisión)")
    ax.set_ylabel("% acumulado de $e$")
    ax.set_xlim(0, 60)
    ax.set_ylim(0, 101)
    ax.legend(loc="lower right")
    guardar_fig(fig, "fig_concentracion")


# ─────────────────────── D/E. intensidades y multiplicadores comparables ───────────────────────
def multiplicadores(R: dict, D: dict) -> None:
    filas, out = [], {}
    for p in PAISES:
        a = ult(R, p)["act"]
        g = a.groupby("macro")
        mm = (g.h.sum() * 1e3 / g.f_ppp.sum()).reindex(MACRO)            # multiplicador medio ponderado por f (t/M int$)
        ee = (g.e.sum() * 1e3 / g.x_ppp.sum()).reindex(MACRO)
        dd = (g.apply(lambda t: (t.od_diag.sum() / t.h.sum()) if t.h.sum() > 0 else np.nan, include_groups=False)).reindex(MACRO)
        out[p] = dict(m=mm.to_dict(), eps=ee.to_dict(), m_eco=a.h.sum() * 1e3 / a.f_ppp.sum(), eps_eco=a.e.sum() * 1e3 / a.x_ppp.sum(),
                      ind_eco=1 - a.od_diag.sum() / a.h.sum())
        filas.append(p)
    D["mult"] = out
    tex = [r"\begin{tabular}{@{}l" + "rr" * 5 + r"@{}}", r"\toprule",
           "& " + " & ".join(r"\multicolumn{2}{c}{" + NOMBRE[p] + "}" for p in PAISES) + r" \\",
           "".join(rf"\cmidrule(lr){{{2+2*i}-{3+2*i}}}" for i in range(5)),
           r"Macrosector & " + " & ".join([r"$\bar\varepsilon$ & $\bar m$"] * 5) + r" \\", r"\midrule"]
    for gname in MACRO:
        tex.append(esc(gname) + " & " + " & ".join(f"{n(out[p]['eps'][gname],0)} & {n(out[p]['m'][gname],0)}" for p in PAISES) + r" \\")
    tex.append(r"\midrule")
    tex.append(r"Economía & " + " & ".join(f"{n(out[p]['eps_eco'],0)} & {n(out[p]['m_eco'],0)}" for p in PAISES) + r" \\")
    tex.append(r"Huella indirecta & " + " & ".join(r"\multicolumn{2}{c}{" + pct(out[p]["ind_eco"], 0) + "}" for p in PAISES) + r" \\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_mult_macro", "\n".join(tex))

    # figura: multiplicador medio por macrosector, puntos por país (escala log)
    fig, ax = plt.subplots(figsize=(6.3, 3.0))
    for j, p in enumerate(PAISES):
        y = np.arange(8) + (j - 2) * 0.13
        ax.scatter([out[p]["m"][g] for g in MACRO], y, s=24, color=COL_PAIS[p], edgecolor="white", linewidth=0.7, zorder=3, label=NOMBRE[p])
    ax.set_xscale("log")
    ax.set_yticks(range(8))
    ax.set_yticklabels(MACRO)
    ax.invert_yaxis()
    ax.set_xlabel(r"$\bar m$: t CO$_2$eq por millón de int\$ de 2021 (escala logarítmica)")
    ax.grid(axis="y", visible=False)
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.4, -0.2), handletextpad=0.2, columnspacing=1.0)
    guardar_fig(fig, "fig_mult_macro")

    # figura: ε frente a m por actividad (log-log), un panel por país; etiquetas en las de mayor huella
    fig, axs = plt.subplots(2, 3, figsize=(6.6, 4.9))
    axs = axs.ravel()
    lista = []
    for ax, p in zip(axs, PAISES):
        a = ult(R, p)["act"]
        a = a[(a.x / a.x.sum() >= UMBRAL_X / 4) & (a.eps_ppp > 0)]
        ax.scatter(a.eps_ppp, a.m_ppp, s=9, color=GRIS, edgecolor="none", zorder=2)
        top = a.nlargest(3, "h")
        ax.scatter(top.eps_ppp, top.m_ppp, s=16, color=COL_PAIS[p], edgecolor="white", linewidth=0.6, zorder=3)
        lo, hi = 1, 3e5
        ax.plot([lo, hi], [lo, hi], color="#9a9a9a", lw=0.8, ls=(0, (3, 2)), zorder=1)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(10, hi)
        ax.set_title(NOMBRE[p])
        nombres = []
        for i, (_, t) in enumerate(top.sort_values("m_ppp", ascending=False).iterrows()):
            ax.annotate(str(i + 1), (t.eps_ppp, t.m_ppp), xytext=(-8 if i % 2 == 0 else 8, 0), textcoords="offset points", fontsize=7,
                        fontweight="bold", color=TXT, ha="center", va="center")
            nombres.append(f"{i + 1} {corta(t.actividad, 34)}")
        lista.append(f"{NOMBRE[p]}: " + "; ".join(nombres))
    for ax in axs[3:5]:
        ax.set_xlabel(r"$\varepsilon$ (t/M int\$)")
    for ax in (axs[0], axs[3]):
        ax.set_ylabel(r"$m$ (t/M int\$)")
    axs[5].axis("off")
    axs[5].text(-0.05, 1.0, "Cada punto es una actividad. Línea punteada:\n$m=\\varepsilon$ (sin arrastre indirecto). En color y\n"
                "numeradas, las tres de mayor huella $h$:\n\n" + "\n".join(
                    "\n   ".join([s.split(": ")[0] + ":"] + s.split(": ")[1].split("; ")) for s in lista),
                fontsize=6.4, color=TXT2, va="top", transform=axs[5].transAxes)
    fig.tight_layout()
    guardar_fig(fig, "fig_eps_m")


# ─────────────────────────────────── F. demanda final ───────────────────────────────────
def demanda_final(R: dict, D: dict) -> None:
    out = {}
    for p in PAISES:
        a = ult(R, p)["act"]
        H = a.h.sum()
        Ft = sum(a[f"f_{k}"].sum() for k in ("P3", "P5", "P6", "Otros"))
        d = {}
        for k in ("P3", "P5", "P6"):
            d[k] = dict(sh=a[f"h_{k}"].sum() / H, sf=a[f"f_{k}"].sum() / Ft,
                        int=a[f"h_{k}"].sum() * 1e3 / a[f"f_{k}"].sum() if a[f"f_{k}"].sum() > 0 else np.nan,
                        Mt=a[f"h_{k}"].sum() / 1e3)
        d["inv_share_exp"] = a.h_P6.sum() / (a.e.sum() + ult(R, p)["hogares"])
        top = a.assign(s=a.h_P6 / a.h_P6.sum()).nlargest(5, "h_P6")[["actividad", "s"]]
        d["top_exp"] = top.values.tolist()
        mac = a.groupby("macro").h_P6.sum()
        d["exp_macro"] = (mac / mac.sum()).to_dict()
        out[p] = d
    D["demanda"] = out
    tex = [r"\begin{tabular}{@{}l" + "rrr" * 3 + r"r@{}}", r"\toprule",
           r"& \multicolumn{3}{c}{Consumo final (P.3)} & \multicolumn{3}{c}{Formación de capital (P.5)} & \multicolumn{3}{c}{Exportaciones (P.6)} & \\",
           r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){8-10}",
           r"País & \% $f$ & \% $h$ & t/M\$ & \% $f$ & \% $h$ & t/M\$ & \% $f$ & \% $h$ & t/M\$ & P.6/P.3 \\", r"\midrule"]
    for p in PAISES:
        d = out[p]
        tex.append(NOMBRE[p] + " & " + " & ".join(f"{n(100*d[k]['sf'],0)} & {n(100*d[k]['sh'],0)} & {n(d[k]['int'],0)}" for k in ("P3", "P5", "P6"))
                   + f" & {n(d['P6']['int']/d['P3']['int'],2)} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_demanda", "\n".join(tex))

    fig, ax = plt.subplots(figsize=(5.6, 2.6))
    nom = {"P3": "Consumo final", "P5": "Formación de capital", "P6": "Exportaciones"}
    w = 0.25
    for i, k in enumerate(("P3", "P5", "P6")):
        v = [out[p][k]["int"] for p in PAISES]
        ax.bar(np.arange(5) + (i - 1) * w, v, width=w - 0.03, color=CAT[i], label=nom[k], edgecolor="white", linewidth=0.5)
    ax.set_xticks(range(5))
    ax.set_xticklabels([f"{NOMBRE[p]}\n{ULTIMO[p]}" for p in PAISES])
    ax.set_ylabel("t CO$_2$eq por millón de int\\$ 2021")
    ax.grid(axis="x", visible=False)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.14))
    guardar_fig(fig, "fig_demanda")


# ─────────────────────────────────────── G. hogares ───────────────────────────────────────
def hogares(R: dict, D: dict) -> None:
    from metodologia_resultados import GRUPO_HOG
    grupos = [g for _, g in GRUPO_HOG] + ["Quema de residuos y otros"]
    out = {}
    for p in PAISES:
        r = ult(R, p)
        hc = r["hog_comp"].reindex(grupos).fillna(0.0)
        a = r["act"]
        out[p] = dict(comp=(hc / hc.sum()).to_dict(), Mt=r["hogares"] / 1e3, t_pc=r["hogares"] * 1e3 / r["pob"],
                      p3_Mt=a.h_P3.sum() / 1e3, tot_pc=(r["hogares"] + a.h_P3.sum()) * 1e3 / r["pob"],
                      s_tot=(r["hogares"] + a.h_P3.sum()) / total(r))
    D["hogares"] = out
    tex = [r"\begin{tabular}{@{}l" + "r" * 5 + r"@{}}", r"\toprule", "& " + " & ".join(NOMBRE[p] for p in PAISES) + r" \\", r"\midrule"]
    for g in grupos:
        tex.append(esc(g) + " & " + " & ".join(n(100 * out[p]["comp"][g], 1) for p in PAISES) + r" \\")
    tex.append(r"\midrule")
    tex.append(r"Emisión directa $e_H$ (Mt) & " + " & ".join(n(out[p]["Mt"], 1) for p in PAISES) + r" \\")
    tex.append(r"$e_H$ por habitante (t) & " + " & ".join(n(out[p]["t_pc"], 2) for p in PAISES) + r" \\")
    tex.append(r"Huella del consumo final $h_{P.3}$ (Mt) & " + " & ".join(n(out[p]["p3_Mt"], 1) for p in PAISES) + r" \\")
    tex.append(r"$e_H + h_{P.3}$ por habitante (t) & " + " & ".join(n(out[p]["tot_pc"], 2) for p in PAISES) + r" \\")
    tex.append(r"$e_H + h_{P.3}$, \% del inventario & " + " & ".join(n(100 * out[p]["s_tot"], 0) for p in PAISES) + r" \\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_hogares", "\n".join(tex))


# ─────────────────────────────── H. rankings y sectores clave ───────────────────────────────
def rankings(R: dict, D: dict) -> None:
    out = {}
    partes = []
    for p in PAISES:
        r = ult(R, p)
        a = r["act"].copy()
        a["sx"] = a.x / a.x.sum()
        a["se"] = a.e / a.e.sum()
        a["sh"] = a.h / a.h.sum()
        a["cC"] = np.where(a.m_ppp > 0, a.m_C_ppp / a.m_ppp, 0.0)
        m_eco = a.h.sum() * 1e3 / a.f_ppp.sum()
        a["clave"] = (a.m_ppp >= m_eco) & (a.sh >= 0.02)
        grandes = a[a.sx >= UMBRAL_X]
        out[p] = dict(top_e=a.nlargest(10, "e")[["actividad", "se"]].values.tolist(),
                      top_m=grandes.nlargest(10, "m_ppp")[["actividad", "m_ppp", "directa"]].values.tolist(),
                      top_h=a.nlargest(10, "h")[["actividad", "sh", "se"]].values.tolist(),
                      clave=a[a.clave].sort_values("h", ascending=False)[["actividad", "m_ppp", "sh", "se"]].values.tolist(),
                      m_eco=m_eco)
        # tabla larga por país
        t = a.nlargest(15, "h")
        filas = [rf"\multicolumn{{8}}{{@{{}}l}}{{\textbf{{{NOMBRE[p]} {r['anio']}}} --- {r['n']} actividades; multiplicador medio de la economía {n(m_eco,0)} t/M int\$}} \\*[3pt]"]
        for _, x in t.iterrows():
            filas.append(f"{esc(corta(x.actividad, 52))} & {esc(CORTO[x.macro])} & {n(100*x.se,1)} & {n(100*x.sh,1)} & "
                         f"{n(x.eps_ppp,0)} & {n(x.m_ppp,0)} & {n(100*x.directa,0)} & {n(100*x.cC,0)} \\\\")
        partes.append("\n".join(filas))
    D["rankings"] = out
    cab = (r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{5.6cm}lrrrrrr@{}}" "\n"
           r"\caption{Las quince actividades de mayor huella $h$ en el último año de cada país. $\varepsilon$ y $m$ en t CO\textsubscript{2}eq por millón de dólares internacionales de 2021; «Dir.»: parte directa $d_j=\varepsilon_j/m_j$; «C»: parte de $m_j$ que procede de asociaciones con confianza~C.}\label{tab:top_paises}\\" "\n"
           r"\toprule" "\n" r"Actividad & Macro & \% $e$ & \% $h$ & $\varepsilon$ & $m$ & Dir. & C \\" "\n" r"\midrule\endfirsthead" "\n"
           r"\toprule" "\n" r"Actividad & Macro & \% $e$ & \% $h$ & $\varepsilon$ & $m$ & Dir. & C \\" "\n" r"\midrule\endhead" "\n"
           r"\bottomrule\endfoot" "\n")
    guardar_tex("tab_top_paises", cab + "\n\\midrule\n".join(partes) + "\n\\end{longtable}")

    # tabla: sectores clave (m ≥ media y ≥ 2 % de la huella)
    tex = [r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{7.6cm}rrr@{}}",
           r"\caption{Sectores clave ambientales del último año: multiplicador igual o mayor que el medio de la economía y al menos 2\,\% de la huella. Ordenados por huella.}\label{tab:clave}\\",
           r"\toprule", r"Actividad & $m$ (t/M int\$) & \% $h$ & \% $e$ \\", r"\midrule\endfirsthead",
           r"\toprule", r"Actividad & $m$ (t/M int\$) & \% $h$ & \% $e$ \\", r"\midrule\endhead", r"\bottomrule\endfoot"]
    for p in PAISES:
        tex.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textbf{{{NOMBRE[p]} {ULTIMO[p]}}}}} \\*")
        for act, m_, sh, se in out[p]["clave"]:
            tex.append(f"{esc(corta(act, 70))} & {n(m_,0)} & {n(100*sh,1)} & {n(100*se,1)} \\\\")
        tex.append(r"\midrule")
    tex[-1] = r"\end{longtable}"
    guardar_tex("tab_clave", "\n".join(tex))


# ─────────────────────────────── I. evolución temporal y LMDI ───────────────────────────────
def _L(a: float, b: float) -> float:
    if a <= 0 or b <= 0:
        return 0.0
    return (a - b) / (np.log(a) - np.log(b)) if abs(a - b) > 1e-12 else a


def lmdi(r0: dict, r1: dict) -> dict:
    """LMDI-I aditivo de las emisiones de las industrias por macrosector: E = X · Σ s_k · I_k (X producción real)."""
    g0 = r0["act"].groupby("macro")[["e", "x_ppp"]].sum().reindex(MACRO).fillna(0.0)
    g1 = r1["act"].groupby("macro")[["e", "x_ppp"]].sum().reindex(MACRO).fillna(0.0)
    X0, X1 = g0.x_ppp.sum(), g1.x_ppp.sum()
    esc_, est, inten = 0.0, 0.0, 0.0
    for k in MACRO:
        e0, e1 = g0.e[k], g1.e[k]
        if e0 <= 0 or e1 <= 0:
            continue
        w = _L(e1, e0)
        esc_ += w * np.log(X1 / X0)
        est += w * np.log((g1.x_ppp[k] / X1) / (g0.x_ppp[k] / X0))
        inten += w * np.log((e1 / g1.x_ppp[k]) / (e0 / g0.x_ppp[k]))
    return dict(dE=(g1.e.sum() - g0.e.sum()) / 1e3, escala=esc_ / 1e3, estructura=est / 1e3, intensidad=inten / 1e3,
                hog=(r1["hogares"] - r0["hogares"]) / 1e3, E0=g0.e.sum() / 1e3, X0=X0, X1=X1)


def evolucion(R: dict, D: dict) -> None:
    out, filas_lmdi = {}, []
    for p in PAISES:
        S = serie(R, p)
        anios = [r["anio"] for r in S]
        tot = [total(r) / 1e3 for r in S]
        pc = [total(r) * 1e3 / r["pob"] for r in S]
        xr = [r["act"].x_ppp.sum() for r in S]
        pib = [r["pib_ppp"] for r in S]
        ints = [total(r) * 1e3 / r["pib_ppp"] for r in S]
        mmed = [r["act"].h.sum() * 1e3 / r["act"].f_ppp.sum() for r in S]
        rho = []
        for r0, r1 in pairwise(S):
            a0, a1 = r0["act"].set_index("codigo"), r1["act"].set_index("codigo")
            comunes = a0.index.intersection(a1.index)
            if len(comunes) >= 0.9 * max(len(a0), len(a1)):
                rho.append((r0["anio"], r1["anio"], float(spearmanr(a0.loc[comunes, "m_ppp"], a1.loc[comunes, "m_ppp"]).statistic)))
        out[p] = dict(anios=anios, tot=tot, pc=pc, xr=xr, pib=pib, int=ints, m=mmed, rho=rho,
                      macro={g: [float(r["act"].loc[r["act"].macro == g, "e"].sum() / 1e3) for r in S] for g in MACRO})
        tramos = [(S[0], S[-1])]
        if p == "Argentina":
            tramos = [(R[(p, 1997)], R[(p, 2004)]), (R[(p, 2004)], R[(p, 2018)]), (R[(p, 2018)], R[(p, 2022)])]
        elif p == "Brasil":
            tramos = [(R[(p, 2010)], R[(p, 2014)]), (R[(p, 2014)], R[(p, 2020)])]
        elif p == "Colombia":
            tramos = [(R[(p, 2014)], R[(p, 2019)]), (R[(p, 2019)], R[(p, 2024)])]
        elif p == "Mexico":
            tramos = [(R[(p, 2008)], R[(p, 2013)]), (R[(p, 2013)], R[(p, 2018)])]
        elif p == "Uruguay":
            tramos = [(R[(p, 2012)], R[(p, 2017)])]
        for r0, r1 in tramos:
            filas_lmdi.append(dict(pais=p, a0=r0["anio"], a1=r1["anio"], **lmdi(r0, r1)))
    D["evolucion"] = out
    D["lmdi"] = filas_lmdi

    tex = [r"\begin{tabular}{@{}llrrrrrr@{}}", r"\toprule",
           r"& & & \multicolumn{4}{c}{Industrias: $\Delta e$ y sus efectos (Mt)} & \\ \cmidrule(lr){4-7}",
           r"País & Tramo & $e$ inicial (Mt) & $\Delta e$ & Escala & Estructura & Intensidad & $\Delta e_H$ (Mt) \\", r"\midrule"]
    for x in filas_lmdi:
        tex.append(f"{NOMBRE[x['pais']]} & {x['a0']}--{x['a1']} & {n(x['E0'],1)} & {n(x['dE'],1)} & {n(x['escala'],1)} & "
                   f"{n(x['estructura'],1)} & {n(x['intensidad'],1)} & {n(x['hog'],1)} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_lmdi", "\n".join(tex).replace("{-", "{$-$").replace(" -", " $-$"))

    # tabla de series
    tex = [r"\begin{longtable}{@{}lrrrrrr@{}}",
           r"\caption{Series por país-año. Inventario sin LULUCF; producción y PIB en millones de dólares internacionales de 2021 (PPA); $\bar m$: multiplicador medio de la economía ($\sum h/\sum f$).}\label{tab:series}\\",
           r"\toprule", r"País & Año & Mt CO\textsubscript{2}eq & t/hab. & Producción (miles M int\$) & t/M int\$ PIB & $\bar m$ \\", r"\midrule\endfirsthead",
           r"\toprule", r"País & Año & Mt CO\textsubscript{2}eq & t/hab. & Producción (miles M int\$) & t/M int\$ PIB & $\bar m$ \\", r"\midrule\endhead",
           r"\bottomrule\endfoot"]
    for p in PAISES:
        o = out[p]
        for i, a_ in enumerate(o["anios"]):
            tex.append(f"{NOMBRE[p] if i == 0 else ''} & {a_} & {n(o['tot'][i],1)} & {n(o['pc'][i],2)} & {n(o['xr'][i]/1e3,0)} & {n(o['int'][i],0)} & {n(o['m'][i],0)} \\\\")
        tex.append(r"\midrule")
    tex[-1] = r"\end{longtable}"
    guardar_tex("tab_series", "\n".join(tex))

    # figura: índices (año inicial = 100) de emisiones, producción real e intensidad, un panel por país con serie
    fig, axs = plt.subplots(1, 4, figsize=(6.8, 2.5), sharey=True)
    for ax, p in zip(axs, ["Argentina", "Brasil", "Colombia", "Mexico"]):
        o = out[p]
        sel = [i for i, a_ in enumerate(o["anios"]) if not (p == "Argentina" and a_ < 2018)]
        an = [o["anios"][i] for i in sel]
        b = sel[0]
        for (v, lab, c) in ((o["tot"], "Emisiones", CAT[0]), (o["pib"], "PIB real", CAT[1]), (o["int"], "Intensidad del PIB", CAT[2])):
            ax.plot(an, [100 * v[i] / v[b] for i in sel], color=c, lw=2, marker="o", ms=3.2, label=lab)
        ax.axhline(100, color="#9a9a9a", lw=0.6)
        ax.set_title(NOMBRE[p])
        ax.tick_params(axis="x", rotation=45)
        if len(an) > 6:
            ax.set_xticks(an[::2])
        else:
            ax.set_xticks(an)
    axs[0].set_ylabel("Índice (primer año = 100)")
    axs[0].legend(loc="upper center", bbox_to_anchor=(2.3, -0.32), ncol=3)
    guardar_fig(fig, "fig_evolucion")

    # figura: LMDI
    fig, ax = plt.subplots(figsize=(6.3, 2.9))
    etiquetas = [f"{NOMBRE[x['pais']][:3]}.\n{str(x['a0'])[2:]}–{str(x['a1'])[2:]}" for x in filas_lmdi]
    w = 0.2
    for i, (k, lab) in enumerate((("escala", "Escala"), ("estructura", "Estructura"), ("intensidad", "Intensidad"), ("dE", "Cambio total"))):
        v = [x[k] for x in filas_lmdi]
        ax.bar(np.arange(len(v)) + (i - 1.5) * w, v, width=w - 0.02, color=CAT[i] if k != "dE" else "#555555", label=lab)
    ax.axhline(0, color="#777777", lw=0.7)
    ax.set_xticks(range(len(etiquetas)))
    ax.set_xticklabels(etiquetas, fontsize=7)
    ax.set_ylabel("Mt CO$_2$eq")
    ax.grid(axis="x", visible=False)
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.13))
    guardar_fig(fig, "fig_lmdi")


# ─────────────────────────────────────── J. robustez ───────────────────────────────────────
def robustez(R: dict, D: dict) -> None:
    out = {}
    for p in PAISES:
        a = ult(R, p)["act"]
        tot = a.e.sum()
        sC = a.e_C.sum() / tot
        a = a.assign(cC=np.where(a.m_ppp > 0, a.m_C_ppp / a.m_ppp, 0.0), sh=a.h / a.h.sum())
        grandes = a[a.x / a.x.sum() >= UMBRAL_X]
        top10 = grandes.nlargest(10, "m_ppp")
        out[p] = dict(sC=sC, cC_top10=float((top10.cC * top10.h).sum() / top10.h.sum()),
                      cC_hpond=float((a.cC * a.h).sum() / a.h.sum()),
                      altos=a[(a.cC > 0.5) & (a.sh > 0.01)].sort_values("h", ascending=False)[["actividad", "cC", "sh"]].values.tolist())
    D["robustez"] = out


def generar(R: dict) -> None:
    RES.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    D: dict = {}
    for fn in (panorama, produccion_consumo, concentracion, multiplicadores, demanda_final, hogares, rankings, evolucion, robustez):
        fn(R, D)
        print(f"  {fn.__name__}: listo")
    import metodologia_resultados_extra as extra
    extra.generar_extra(R, D)
    (RES / "datos_resultados.json").write_text(json.dumps(D, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(f"→ {RES} y {FIG}")
