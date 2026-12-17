"""
Análisis complementarios del capítulo de resultados (se llaman desde metodologia_resultados_salidas.generar):

  K  rutas estructurales (SPA), extracción hipotética y responsabilidad del proveedor (Ghosh)
  S  sensibilidad: clave alternativa, Monte Carlo de las asociaciones C, hogares en el autotransporte ±25 %, sin flotas
     propias, tipo de cambio de mercado frente a PPA y PCG del AR6 (aproximado por categoría)
  W  emisiones y empleo (los cinco países; Uruguay con los ocupados de la ECH 2017)
  P  fichas por país

Todo en el último año de cada país (ULTIMO), salvo las series de las fichas.
"""

from __future__ import annotations

import re
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import matplotlib.pyplot as plt
from metodologia_resultados import MACRO, NOMBRE, ULTIMO, UMBRAL_X
from metodologia_resultados_salidas import (CAT, COL_MACRO, CORTO, GRIS, PAISES, TXT, TXT2, corta, esc, guardar_fig,
                                            guardar_tex, n, pct, serie, ult)
from src.ambiental_reparto import leer_trazas

CLAVE = {"Argentina": "argentina", "Brasil": "brasil", "Colombia": "colombia", "Mexico": "mexico", "Uruguay": "uruguay"}
RNG = np.random.default_rng(20261127)


def _norm(code: str) -> str:
    return str(code).replace(".", "").replace(" ", "").upper()


def _m(r: dict, e_sect: np.ndarray) -> np.ndarray:
    """Multiplicador en t/M int$ para un vector de emisiones de las industrias (Gg) dado."""
    x = r["act"].x.to_numpy()
    eps = np.divide(e_sect, x, out=np.zeros_like(e_sect), where=x != 0)
    return eps @ r["L"] * 1e3 / r["k_ppp"]


# ═══════════════════════════════════════ K. rutas, extracción, Ghosh ═══════════════════════════════════════
def _spa(r: dict, umbral: float = 0.002, prof: int = 5) -> tuple[list, list]:
    """Rutas estructurales desde la demanda final hacia atrás (Lenzen y Crawford, 2009). Devuelve las rutas cuyo valor
    supera `umbral` × huella total y la huella por orden (ε A^k f)."""
    a = r["act"]
    A, L = r["A"], r["L"]
    x = a.x.to_numpy()
    eps = np.divide(a.e.to_numpy(), x, out=np.zeros(len(x)), where=x != 0)
    f = a.f.to_numpy()
    mtot = eps @ L
    H = float(mtot @ f)
    thr = umbral * H
    ordenes, v = [], f.copy()
    for _ in range(8):
        ordenes.append(float(eps @ v))
        v = A @ v
    rutas = []

    def visitar(nodo: int, valor: float, camino: list) -> None:
        directo = valor * eps[nodo]
        if directo >= thr:
            rutas.append((directo / H, [nodo] + camino))
        if len(camino) >= prof:
            return
        hijos = A[:, nodo] * valor                      # insumos de cada proveedor i que van al nodo
        for i in np.nonzero(hijos * mtot >= thr)[0]:
            visitar(int(i), float(hijos[i]), [nodo] + camino)

    for j in np.nonzero(f * mtot >= thr)[0]:
        visitar(int(j), float(f[j]), [])
    rutas.sort(key=lambda t: -t[0])
    return rutas, [o / H for o in ordenes]


def _hem(r: dict) -> np.ndarray:
    """Extracción hipotética completa: caída de las emisiones de las industrias si la actividad j desaparece (fila,
    columna y demanda final)."""
    a = r["act"]
    A = r["A"]
    x = a.x.to_numpy()
    eps = np.divide(a.e.to_numpy(), x, out=np.zeros(len(x)), where=x != 0)
    f = a.f.to_numpy()
    E = float(eps @ r["L"] @ f)
    out = np.zeros(len(x))
    idx = np.arange(len(x))
    for j in idx:
        k = idx != j
        Lk = np.linalg.inv(np.eye(len(x) - 1) - A[np.ix_(k, k)])
        out[j] = E - float(eps[k] @ Lk @ f[k])
    return out


def _ghosh(r: dict) -> tuple[np.ndarray, np.ndarray]:
    """Responsabilidad del proveedor: emisiones habilitadas aguas abajo por los insumos primarios de cada actividad,
    s_i = v_i (G ε)_i con G = (I − B)⁻¹, B = x̂⁻¹ Z. Σ s = Σ e."""
    a = r["act"]
    x = a.x.to_numpy()
    Z = r["A"] * x[None, :]
    B = np.divide(Z, x[:, None], out=np.zeros_like(Z), where=x[:, None] != 0)
    G = np.linalg.inv(np.eye(len(x)) - B)
    eps = np.divide(a.e.to_numpy(), x, out=np.zeros(len(x)), where=x != 0)
    v = x - Z.sum(axis=0)
    g = G @ eps
    return v * g, g


def rutas_extraccion(R: dict, D: dict) -> None:
    out = {}
    for p in PAISES:
        r = ult(R, p)
        a = r["act"]
        nom = [corta(s, 44) for s in a.actividad]
        rutas, ordenes = _spa(r)
        hem = _hem(r)
        sup, g = _ghosh(r)
        E = a.e.sum()
        top_r = [(v, " $\\to$ ".join(esc(nom[i]) for i in c), len(c) - 1) for v, c in rutas[:12]]
        cobertura = sum(v for v, _ in rutas)
        a = a.assign(hem=hem / E, sup=sup / E, se=a.e / E, sh=a.h / a.h.sum())
        out[p] = dict(ordenes=ordenes, n_rutas=len(rutas), cobertura=cobertura, top=top_r,
                      hem=a.nlargest(10, "hem")[["actividad", "hem", "se", "sh"]].values.tolist(),
                      sup=a.nlargest(10, "sup")[["actividad", "sup", "se", "sh"]].values.tolist(),
                      hem_sum10=float(a.nlargest(10, "hem").hem.sum()))
    D["rutas"] = out

    # tabla: huella por orden
    tex = [r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
           r"País & Orden 0 & 1 & 2 & 3 & 4 & 5 o más & Rutas $\geq$ 0,2\,\% \\", r"\midrule"]
    for p in PAISES:
        o = out[p]["ordenes"]
        resto = 1 - sum(o[:5])
        tex.append(f"{NOMBRE[p]} & " + " & ".join(pct(v, 0) for v in o[:5]) + f" & {pct(resto,0)} & {out[p]['n_rutas']} ({pct(out[p]['cobertura'],0)}) \\\\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_spa_ordenes", "\n".join(tex))

    # tabla: rutas principales por país
    tex = [r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{13.2cm}r@{}}",
           r"\caption{Las doce rutas estructurales de mayor valor en cada país (\% de la huella total). Cada ruta va del sector "
           r"que emite al producto final cuya demanda la provoca; una sola actividad indica emisión directa del producto final.}\label{tab:spa}\\",
           r"\toprule", r"Ruta: emisor $\to$ \ldots{} $\to$ producto final & \% \\", r"\midrule\endfirsthead",
           r"\toprule", r"Ruta: emisor $\to$ \ldots{} $\to$ producto final & \% \\", r"\midrule\endhead", r"\bottomrule\endfoot"]
    for p in PAISES:
        tex.append(rf"\multicolumn{{2}}{{@{{}}l}}{{\textbf{{{NOMBRE[p]} {ULTIMO[p]}}}}} \\*[2pt]")
        for v, s, k in out[p]["top"]:
            tex.append(f"{s} & {n(100*v,1)} \\\\")
        tex.append(r"\midrule")
    tex[-1] = r"\end{longtable}"
    guardar_tex("tab_spa", "\n".join(tex))

    # tabla: extracción hipotética y proveedor, 5 mayores
    tex = [r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{6.3cm}rrr>{\raggedright\arraybackslash}p{4.3cm}r@{}}",
           r"\caption{Extracción hipotética (caída de las emisiones de las industrias si la actividad desaparece) y responsabilidad "
           r"del proveedor (emisiones habilitadas aguas abajo por sus insumos primarios, modelo de Ghosh). Cinco mayores de cada "
           r"criterio; \% de las emisiones de las industrias.}\label{tab:hem}\\",
           r"\toprule", r"Extracción hipotética & \% & \% $e$ & \% $h$ & Proveedor (Ghosh) & \% \\", r"\midrule\endfirsthead",
           r"\toprule", r"Extracción hipotética & \% & \% $e$ & \% $h$ & Proveedor (Ghosh) & \% \\", r"\midrule\endhead", r"\bottomrule\endfoot"]
    for p in PAISES:
        tex.append(rf"\multicolumn{{6}}{{@{{}}l}}{{\textbf{{{NOMBRE[p]} {ULTIMO[p]}}}}} \\*[2pt]")
        for (ah, vh, se, sh), (as_, vs, _, _) in zip(out[p]["hem"][:5], out[p]["sup"][:5]):
            tex.append(f"{esc(corta(ah, 48))} & {n(100*vh,1)} & {n(100*se,1)} & {n(100*sh,1)} & {esc(corta(as_, 34))} & {n(100*vs,1)} \\\\")
        tex.append(r"\midrule")
    tex[-1] = r"\end{longtable}"
    guardar_tex("tab_hem", "\n".join(tex))

    # figura: huella por orden de la cadena
    fig, ax = plt.subplots(figsize=(5.8, 2.5))
    for k, p in enumerate(PAISES[::-1]):
        o = out[p]["ordenes"]
        vals = [*o[:4], 1 - sum(o[:4])]
        izq = 0
        for i, v in enumerate(vals):
            ax.barh(k, 100 * v, left=izq, color=CAT[i] if i < 4 else GRIS, height=0.62, edgecolor="white", linewidth=1)
            if v > 0.07:
                ax.text(izq + 50 * v, k, f"{100*v:.0f}", ha="center", va="center", fontsize=7, color="white" if i in (0,) else TXT)
            izq += 100 * v
    ax.set_yticks(range(5))
    ax.set_yticklabels([NOMBRE[p] for p in PAISES[::-1]])
    ax.set_xlim(0, 100)
    ax.set_xlabel("% de la huella total")
    ax.grid(axis="y", visible=False)
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in CAT[:4] + [GRIS]],
              ["Orden 0 (directa)", "Orden 1", "Orden 2", "Orden 3", "4 o más"], ncol=5, loc="upper center",
              bbox_to_anchor=(0.45, 1.2), handlelength=1, columnspacing=0.9)
    guardar_fig(fig, "fig_spa_ordenes")


# ═══════════════════════════════════════════════ S. sensibilidad ═══════════════════════════════════════════════
def _base(r: dict):
    a = r["act"]
    cod = list(a.codigo)
    pos = {c: i for i, c in enumerate(cod)}
    # una fila por categoría y destino (el reparto puede traer varias filas del mismo par, una por parte)
    rp = r["rp"].groupby(["code", "codigo_mip", "conf"], as_index=False).Gg.sum()
    rp["i"] = rp.codigo_mip.map(pos)
    return a, cod, pos, rp


def _e_desde_rp(rp: pd.DataFrame, n_: int) -> np.ndarray:
    s = rp[rp.codigo_mip != "HOGARES"].groupby("i").Gg.sum()
    e = np.zeros(n_)
    e[s.index.astype(int)] = s.to_numpy()
    return e


def _es_carretero(pais: str, code: str) -> bool:
    c = _norm(code)
    return c.startswith("1A3B") or (pais == "Uruguay" and c.startswith("1A3") and not c.startswith(("1A3A", "1A3C", "1A3D", "1A3E")))


def _ar6(code: str) -> float:
    """Factor PCG AR6/AR5 aproximado para fuentes sin combustión, según la categoría (IPCC 2006). CH4 biogénico 27,0/28;
    CH4 fósil 29,8/28; N2O 273/265; HFC ≈ 1,19 (HFC-134a 1.530/1.300, 143a 5.810/4.800, 32 771/677, 125 3.740/3.170)."""
    c = _norm(code)
    if c.startswith("1B"):
        return 29.8 / 28
    if c.startswith("2F"):
        return 1.19
    if c.startswith(("2G3", "2B2", "2B3")):
        return 273 / 265
    if c.startswith(("3A1", "3C7")):
        return 27.0 / 28
    if c.startswith("3A2"):
        return 0.5 * 27.0 / 28 + 0.5 * 273 / 265
    if c.startswith(("3C4", "3C5", "3C6", "3D")):
        return 273 / 265
    if c.startswith(("4A", "5A", "4B", "5B")):
        return 27.0 / 28
    if c.startswith(("4D", "5D")):
        return 0.8 * 27.0 / 28 + 0.2 * 273 / 265
    return 1.0


def sensibilidad(R: dict, D: dict) -> None:
    out, filas_mc = {}, []
    for p in PAISES:
        r = ult(R, p)
        a, cod, pos, rp = _base(r)
        nact = len(cod)
        x = a.x.to_numpy()
        base_m = a.m_ppp.to_numpy()
        sel = (a.x / a.x.sum() >= UMBRAL_X).to_numpy()
        top = a.assign(sel=sel)[sel].nlargest(15, "h").index.to_numpy()
        rs = rp[rp.codigo_mip != "HOGARES"]
        e0 = _e_desde_rp(rp, nact)
        assert np.allclose(e0, a.e.to_numpy(), atol=1e-6), p
        esc_ = {}

        # S1 clave alternativa: producción dentro del grupo, para las categorías C con más de un receptor
        e1 = e0.copy()
        for c, g in rs[rs.conf == "C"].groupby("code"):
            if len(g) < 2:
                continue
            ii = g.i.astype(int).to_numpy()
            T = g.Gg.sum()
            e1[ii] -= g.Gg.to_numpy()
            w = x[ii] / x[ii].sum() if x[ii].sum() > 0 else np.full(len(ii), 1 / len(ii))
            e1[ii] += T * w
        esc_["Clave alternativa (producción)"] = (e1, r["hogares"])

        # S2 Monte Carlo Dirichlet (κ = 20) sobre las categorías C
        grupos = [(g.i.astype(int).to_numpy(), g.Gg.to_numpy()) for _, g in rs[rs.conf == "C"].groupby("code") if len(g) >= 2 and g.Gg.sum() > 0]
        draws = []
        rhos = []
        for _ in range(300):
            e2 = e0.copy()
            for ii, gg in grupos:
                s = gg / gg.sum()
                e2[ii] += gg.sum() * RNG.dirichlet(20 * s + 1e-9) - gg
            m2 = _m(r, e2)
            draws.append(m2[top])
            rhos.append(spearmanr(m2[sel], base_m[sel]).statistic)
        draws = np.array(draws)
        q05, q95 = np.percentile(draws, 5, axis=0), np.percentile(draws, 95, axis=0)
        for k, j in enumerate(top):
            filas_mc.append(dict(pais=p, actividad=a.actividad[j], m=base_m[j], q05=q05[k], q95=q95[k]))

        # S3 hogares en el autotransporte ±25 %
        for fac, lab in ((0.75, "Hogares en el autotransporte $-25$\\,\\%"), (1.25, "Hogares en el autotransporte $+25$\\,\\%")):
            e3, eh = e0.copy(), r["hogares"]
            for c, g in rp[[_es_carretero(p, k) for k in rp.code]].groupby("code"):
                T = g.Gg.sum()
                hog = g[g.codigo_mip == "HOGARES"].Gg.sum()
                sec = g[g.codigo_mip != "HOGARES"]
                if T <= 0 or hog <= 0 or sec.Gg.sum() <= 0:
                    continue
                nuevo = min(T, hog * fac)
                d = nuevo - hog
                ii = sec.i.astype(int).to_numpy()
                e3[ii] -= d * sec.Gg.to_numpy() / sec.Gg.sum()
                eh += d
            esc_[lab] = (e3, eh)

        # S4 sin flotas propias: el autotransporte asignado a ramas que no son de transporte pasa a las de transporte
        e4 = e0.copy()
        trans = np.array([m_ == "Transporte" for m_ in a.macro])
        for c, g in rs[[_es_carretero(p, k) for k in rs.code]].groupby("code"):
            ii = g.i.astype(int).to_numpy()
            fuera = ~trans[ii]
            mover = g.Gg.to_numpy()[fuera].sum()
            if mover <= 0:
                continue
            e4[ii[fuera]] -= g.Gg.to_numpy()[fuera]
            dentro = ii[~fuera]
            if len(dentro) and g.Gg.to_numpy()[~fuera].sum() > 0:
                e4[dentro] += mover * g.Gg.to_numpy()[~fuera] / g.Gg.to_numpy()[~fuera].sum()
            else:
                jj = np.nonzero(trans)[0]
                e4[jj] += mover * x[jj] / x[jj].sum()
        esc_["Sin flotas propias"] = (e4, r["hogares"])

        # S6 PCG del AR6 (aproximado): sólo cambia la magnitud de cada categoría
        tz = leer_trazas(CLAVE[p], r["anio"])["reparto"]
        tz["fac"] = [_ar6(c) for c in tz.code]
        tz["Gg6"] = (tz.comb_CO2_Mt + tz.comb_CH4N2O_Mt * 1.03 + tz.no_comb_Mt * tz.fac) * 1e3
        t6 = tz[tz.codigo_mip != "HOGARES"].groupby("codigo_mip").Gg6.sum().reindex(cod).fillna(0.0).to_numpy()
        eh6 = float(tz[tz.codigo_mip == "HOGARES"].Gg6.sum())
        esc_["PCG del AR6 (aproximado)"] = (t6, eh6)

        res = {}
        E0 = e0.sum() + r["hogares"]
        trans_ix = [j for j in top if a.macro[j] == "Transporte"]
        for lab, (e_, eh) in esc_.items():
            m_ = _m(r, e_)
            rho = spearmanr(m_[sel], base_m[sel]).statistic
            topm0 = set(a.assign(sel=sel)[sel].nlargest(10, "m_ppp").index)
            topm1 = set(pd.Series(m_, index=a.index)[sel].nlargest(10).index)
            res[lab] = dict(rho=float(rho), dE=(e_.sum() + eh) / E0 - 1, dH=eh / r["hogares"] - 1,
                            m_eco=float((m_ * a.f_ppp.to_numpy()).sum() / a.f_ppp.sum()) / float((base_m * a.f_ppp.to_numpy()).sum() / a.f_ppp.sum()) - 1,
                            top10=len(topm0 & topm1),
                            max_cambio=float(np.nanmax(np.abs(np.divide(m_[top], base_m[top]) - 1))),
                            d_trans=float(np.mean([m_[j] / base_m[j] - 1 for j in trans_ix])) if trans_ix else np.nan)
        res["Monte Carlo (asociaciones C)"] = dict(rho=float(np.median(rhos)), rho05=float(np.percentile(rhos, 5)), dE=0.0, dH=0.0,
                                                   m_eco=0.0, top10=np.nan, max_cambio=float(np.max((q95 - q05) / base_m[top] / 2)), d_trans=np.nan)
        # S5 tipo de cambio de mercado
        k_fx = r["x_en_millones"] / r["tc"]
        m_fx_eco = a.h.sum() * 1e3 / (a.f.sum() * k_fx)
        out[p] = dict(esc=res, m_eco_ppp=a.h.sum() * 1e3 / a.f_ppp.sum(), m_eco_fx=m_fx_eco, ratio_fx=r["k_ppp"] / k_fx)
    D["sensibilidad"] = out
    D["mc"] = filas_mc

    escenarios = ["Clave alternativa (producción)", "Monte Carlo (asociaciones C)", "Hogares en el autotransporte $-25$\\,\\%",
                  "Hogares en el autotransporte $+25$\\,\\%", "Sin flotas propias", "PCG del AR6 (aproximado)"]
    tex = [r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{6.1cm}rrrrr@{}}",
           r"\caption{Escenarios de sensibilidad, último año de cada país. «$\rho$»: correlación de rangos de Spearman de los "
           r"multiplicadores con el caso base (actividades con al menos 0,2\,\% de la producción; Monte Carlo: mediana de 300 "
           r"simulaciones). «Top 10»: cuántas de las diez actividades de mayor multiplicador siguen entre las diez. «Transp.»: cambio "
           r"medio del multiplicador de las ramas de transporte entre las quince de mayor huella. «Inventario»: cambio del total "
           r"(sólo el AR6 lo altera).}\label{tab:sens}\\",
           r"\toprule", r"Escenario & $\rho$ & Top 10 & $\Delta e_H$ & Transp. & Inventario \\", r"\midrule\endfirsthead",
           r"\toprule", r"Escenario & $\rho$ & Top 10 & $\Delta e_H$ & Transp. & Inventario \\", r"\midrule\endhead", r"\bottomrule\endfoot"]
    for p in PAISES:
        tex.append(rf"\multicolumn{{6}}{{@{{}}l}}{{\textbf{{{NOMBRE[p]} {ULTIMO[p]}}}}} \\*[2pt]")
        for e_ in escenarios:
            v = out[p]["esc"][e_]
            t10 = "---" if np.isnan(v["top10"]) else f"{int(v['top10'])}/10"
            rho = n(v["rho"], 3) + (f" ({n(v['rho05'],3)})" if "rho05" in v else "")
            dt = "---" if np.isnan(v["d_trans"]) else pct(v["d_trans"], 0)
            tex.append(f"{e_} & {rho} & {t10} & {pct(v['dH'],1)} & {dt} & {pct(v['dE'],1)} \\\\")
        tex.append(r"\midrule")
    tex[-1] = r"\end{longtable}"
    guardar_tex("tab_sens", "\n".join(tex).replace(" -", " $-$").replace("{-", "{$-$"))

    tex = [r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
           r"País & $\bar m$ con PPA & $\bar m$ a tipo de cambio & Razón & Orden (PPA $\to$ mercado) \\", r"\midrule"]
    o_ppp = sorted(PAISES, key=lambda p: -out[p]["m_eco_ppp"])
    o_fx = sorted(PAISES, key=lambda p: -out[p]["m_eco_fx"])
    for p in PAISES:
        tex.append(f"{NOMBRE[p]} & {n(out[p]['m_eco_ppp'],0)} & {n(out[p]['m_eco_fx'],0)} & {n(out[p]['m_eco_fx']/out[p]['m_eco_ppp'],2)} & "
                   f"{o_ppp.index(p)+1} $\\to$ {o_fx.index(p)+1} \\\\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_fx", "\n".join(tex))

    # figura: bandas Monte Carlo de los multiplicadores de las 15 de mayor huella, un panel por país
    fig, axs = plt.subplots(1, 5, figsize=(6.9, 3.5))
    mc = pd.DataFrame(filas_mc)
    for ax, p in zip(axs, PAISES):
        t = mc[mc.pais == p].sort_values("m").reset_index(drop=True)
        y = np.arange(len(t))
        ax.hlines(y, t.q05, t.q95, color=CAT[PAISES.index(p)], lw=2.2)
        ax.scatter(t.m, y, s=10, color=TXT, zorder=3)
        ax.set_xscale("log")
        ax.set_yticks([])
        ax.set_title(NOMBRE[p])
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="x", labelsize=6.5)
    axs[2].set_xlabel("Multiplicador $m$ (t/M int\\$, escala log.): punto = base; barra = percentiles 5 a 95")
    fig.tight_layout()
    guardar_fig(fig, "fig_mc")


# ═══════════════════════════════════════════════ W. emisiones y empleo ═══════════════════════════════════════════════
def empleo(R: dict, D: dict) -> None:
    import empleo_multiplicadores as em
    out = {}
    for p in PAISES:
        r = ult(R, p)
        a = r["act"].copy()
        T = em.calcular(CLAVE[p], r["anio"])["T"].set_index("codigo")
        emp = T.empleo.reindex(a.codigo).fillna(0.0).to_numpy()
        prio = T.prioritario.reindex(a.codigo).fillna(False).astype(bool).to_numpy() if "prioritario" in T else np.zeros(len(a), bool)
        x = a.x.to_numpy()
        l = np.divide(emp, x, out=np.zeros(len(x)), where=x != 0)
        lam = l @ r["L"] / r["k_ppp"]                          # puestos por millón de int$ de demanda final
        a["empleo"], a["lam"], a["prio"] = emp, lam, prio
        a["t_job"] = np.divide(a.m_ppp, lam, out=np.full(len(a), np.nan), where=lam > 0)
        a["e_trab"] = np.divide(a.e * 1e3, emp, out=np.full(len(a), np.nan), where=emp > 0)
        lam_eco = float((lam * a.f_ppp).sum() / a.f_ppp.sum())
        m_eco = float(a.h.sum() * 1e3 / a.f_ppp.sum())
        g = a[(a.x / a.x.sum() >= UMBRAL_X)]
        doble = g[(g.lam >= lam_eco) & (g.m_ppp <= m_eco)].sort_values("lam", ascending=False)
        tension = g[(g.lam >= lam_eco) & (g.m_ppp > m_eco)].sort_values("m_ppp", ascending=False)
        comp = {}
        for k in ("P3", "P5", "P6"):
            jobs = float((lam * a[f"f_{k}"]).sum())
            comp[k] = dict(jobs=jobs, t_job=float(a[f"h_{k}"].sum() * 1e3 / jobs) if jobs > 0 else np.nan)
        pr = a[a.prio]
        out[p] = dict(anio=r["anio"], empleo=float(emp.sum()), lam_eco=lam_eco, m_eco=m_eco, t_job_eco=m_eco / lam_eco,
                      t_trab=float(a.e.sum() * 1e3 / emp.sum()), comp=comp,
                      doble=doble[["actividad", "lam", "m_ppp", "empleo"]].head(10).values.tolist(), n_doble=len(doble),
                      emp_doble=float(doble.empleo.sum() / emp.sum()),
                      tension=tension[["actividad", "lam", "m_ppp", "empleo"]].head(8).values.tolist(),
                      prio_n=int(len(pr)), prio_alto=int((pr.m_ppp > m_eco).sum()),
                      prio=pr.sort_values("m_ppp", ascending=False)[["actividad", "lam", "m_ppp", "t_job"]].values.tolist(),
                      fuente=str(em.calcular.__module__))
        R[(p, r["anio"])]["act_emp"] = a
    D["empleo"] = out

    tex = [r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
           r"& & \multicolumn{2}{c}{Multiplicador medio} & & \multicolumn{3}{c}{t CO\textsubscript{2}eq por puesto, según destino} \\",
           r"\cmidrule(lr){3-4}\cmidrule(l){6-8}",
           r"País & Puestos (M) & Puestos/M int\$ & t/M int\$ & t/puesto & Consumo & Inversión & Exportación \\", r"\midrule"]
    for p, o in out.items():
        tex.append(f"{NOMBRE[p]} {o['anio']} & {n(o['empleo']/1e6,1)} & {n(o['lam_eco'],1)} & {n(o['m_eco'],0)} & {n(o['t_job_eco'],1)} & "
                   + " & ".join(n(o["comp"][k]["t_job"], 1) for k in ("P3", "P5", "P6")) + r" \\")
    tex += [r"\bottomrule", r"\end{tabular}"]
    guardar_tex("tab_empleo", "\n".join(tex))

    tex = [r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{8.4cm}rrr@{}}",
           r"\caption{Actividades de «doble dividendo»: multiplicador de empleo igual o mayor que el medio y multiplicador de emisiones "
           r"igual o menor que el medio (actividades con al menos 0,2\,\% de la producción). Diez de mayor multiplicador de empleo.}\label{tab:doble}\\",
           r"\toprule", r"Actividad & Puestos/M int\$ & t/M int\$ & t/puesto \\", r"\midrule\endfirsthead",
           r"\toprule", r"Actividad & Puestos/M int\$ & t/M int\$ & t/puesto \\", r"\midrule\endhead", r"\bottomrule\endfoot"]
    for p, o in out.items():
        tex.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textbf{{{NOMBRE[p]} {o['anio']}}} --- {o['n_doble']} actividades, {pct(o['emp_doble'],0)} del empleo}} \\*[2pt]")
        for act, lam, m_, _ in o["doble"]:
            tex.append(f"{esc(corta(act, 70))} & {n(lam,1)} & {n(m_,0)} & {n(m_/lam,1)} \\\\")
        tex.append(r"\midrule")
    tex[-1] = r"\end{longtable}"
    guardar_tex("tab_doble", "\n".join(tex))

    tex = [r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{8.4cm}rrr@{}}",
           r"\caption{Sectores prioritarios del estudio de empleo (criterio de la MIP) y su multiplicador de emisiones, de mayor a menor. "
           r"En negrita, los que superan el multiplicador medio de emisiones de la economía.}\label{tab:prio}\\",
           r"\toprule", r"Actividad prioritaria & Puestos/M int\$ & t/M int\$ & t/puesto \\", r"\midrule\endfirsthead",
           r"\toprule", r"Actividad prioritaria & Puestos/M int\$ & t/M int\$ & t/puesto \\", r"\midrule\endhead", r"\bottomrule\endfoot"]
    for p, o in out.items():
        tex.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textbf{{{NOMBRE[p]} {o['anio']}}} --- {o['prio_n']} prioritarios; {o['prio_alto']} por encima del multiplicador medio de emisiones ({n(o['m_eco'],0)})}} \\*[2pt]")
        for act, lam, m_, tj in o["prio"]:
            nom = esc(corta(act, 70))
            if m_ > o["m_eco"]:
                nom = r"\textbf{" + nom + "}"
            tex.append(f"{nom} & {n(lam,1)} & {n(m_,0)} & {n(tj,1)} \\\\")
        tex.append(r"\midrule")
    tex[-1] = r"\end{longtable}"
    guardar_tex("tab_prio", "\n".join(tex))

    # figura: λ frente a m, un panel por país, cuadrantes por las medias
    fig, axs = plt.subplots(2, 3, figsize=(6.8, 4.9))
    axs[1, 2].axis("off")
    for ax, (p, o) in zip(axs.ravel(), out.items()):
        a = R[(p, o["anio"])]["act_emp"]
        a = a[(a.x / a.x.sum() >= UMBRAL_X / 4) & (a.lam > 0) & (a.m_ppp > 0)]
        col = np.where((a.lam >= o["lam_eco"]) & (a.m_ppp <= o["m_eco"]), CAT[2],
                       np.where((a.lam >= o["lam_eco"]) & (a.m_ppp > o["m_eco"]), CAT[1], GRIS))
        ax.scatter(a.lam, a.m_ppp, s=np.clip(a.empleo / a.empleo.max() * 120, 6, 120), c=col, edgecolor="white", linewidth=0.5, zorder=2)
        ax.axvline(o["lam_eco"], color="#9a9a9a", lw=0.7, ls=(0, (3, 2)))
        ax.axhline(o["m_eco"], color="#9a9a9a", lw=0.7, ls=(0, (3, 2)))
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{NOMBRE[p]} {o['anio']}")
    for ax in (axs[1, 0], axs[1, 1], axs[0, 2]):
        ax.set_xlabel("Puestos por millón de int\\$")
    for ax in axs[:, 0]:
        ax.set_ylabel("t CO$_2$eq por millón de int\\$")
    fig.legend([plt.Line2D([], [], marker="o", ls="", color=c) for c in (CAT[2], CAT[1], GRIS)],
               ["Más empleo y menos emisión que la media", "Más empleo y más emisión", "Menos empleo que la media"],
               ncol=3, loc="upper center", bbox_to_anchor=(0.5, 0.0), fontsize=7)
    fig.tight_layout()
    guardar_fig(fig, "fig_empleo")


# ═══════════════════════════════════════════════ P. fichas por país ═══════════════════════════════════════════════
def fichas(R: dict, D: dict) -> None:
    out = {}
    for p in PAISES:
        S = serie(R, p)
        r = ult(R, p)
        a = r.get("act_emp", r["act"]).copy()
        # cambios por actividad entre el primer y el último año con la misma clasificación
        c1 = set(r["act"].codigo)
        cmp = [s for s in S if len(set(s["act"].codigo) & c1) >= 0.97 * len(c1)]
        r0 = cmp[0] if len(cmp) > 1 else None
        cambios = None
        if r0 is not None and r0["anio"] != r["anio"]:
            # México: el código 5621 abarca todo el manejo de residuos en 2008 y 2013 y sólo la recolección en 2018
            clave = (lambda c: "562" if str(c).startswith("562") else c) if p == "Mexico" else (lambda c: c)
            g0 = r0["act"].assign(k=r0["act"].codigo.map(clave)).groupby("k")
            g1 = r["act"].assign(k=r["act"].codigo.map(clave)).groupby("k")
            comunes = sorted(set(g0.groups) & set(g1.groups))
            e0 = g0.e.sum().reindex(comunes)
            e1 = g1.e.sum().reindex(comunes)
            d = (e1 - e0) / 1e3
            nm = g1.actividad.first()
            if "562" in nm.index:
                nm["562"] = "Manejo de residuos (5621 + 5622 + 5629)"
            cambios = dict(a0=r0["anio"], sube=[(nm[k], d[k]) for k in d.nlargest(5).index if d[k] > 0],
                           baja=[(nm[k], d[k]) for k in d.nsmallest(5).index if d[k] < 0])
        out[p] = dict(cambios=cambios)

        # tabla: 20 actividades por huella
        tiene_emp = "lam" in a
        cols = "rrrrrr" + ("rr" if tiene_emp else "")
        cab = r"Actividad & \% $e$ & \% $h$ & $\varepsilon$ & $m$ & Dir. & \% exp." + (r" & Puestos/M & t/puesto" if tiene_emp else "") + r" \\"
        tex = [rf"\begin{{longtable}}{{@{{}}>{{\raggedright\arraybackslash}}p{{{'5.0' if tiene_emp else '6.6'}cm}}{cols}@{{}}}}",
               rf"\caption{{{NOMBRE[p]} {r['anio']}: las veinte actividades de mayor huella. $\varepsilon$ y $m$ en t/M int\$ de 2021; «Dir.»: parte directa (\%); «\% exp.»: parte de su huella que va a exportación (puede pasar de 100 cuando la variación de existencias u otro componente de la demanda final es negativo)"
               + (r"; empleo: puestos por millón de int\$ de demanda final y t CO\textsubscript{2}eq por puesto generado" if tiene_emp else "") + rf".}}\label{{tab:ficha_{p}}}\\",
               r"\toprule", cab, r"\midrule\endfirsthead", r"\toprule", cab, r"\midrule\endhead", r"\bottomrule\endfoot"]
        E, H = a.e.sum(), a.h.sum()
        for _, x in a.nlargest(20, "h").iterrows():
            fila = (f"{esc(corta(x.actividad, 44 if tiene_emp else 60))} & {n(100*x.e/E,1)} & {n(100*x.h/H,1)} & {n(x.eps_ppp,0)} & {n(x.m_ppp,0)} & "
                    f"{n(100*x.directa,0)} & {n(100*x.h_P6/x.h,0) if x.h > 0 else '---'}")
            if tiene_emp:
                fila += f" & {n(x.lam,1)} & {n(x.t_job,1) if not np.isnan(x.t_job) else '---'}"
            tex.append(fila + r" \\")
        tex.append(r"\end{longtable}")
        guardar_tex(f"tab_ficha_{p}", "\n".join(tex))

        # figura: (a) e por macrosector en la serie; (b) e frente a h en las 10 de mayor huella
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.8, 2.9), gridspec_kw=dict(width_ratios=[1, 1.35]))
        anios = [s["anio"] for s in S]
        base = np.zeros(len(S))
        for g in MACRO:
            v = np.array([s["act"].loc[s["act"].macro == g, "e"].sum() / 1e3 for s in S])
            ax1.bar(range(len(S)), v, bottom=base, color=COL_MACRO[g], width=0.72, edgecolor="white", linewidth=0.6, label=CORTO[g])
            base += v
        ax1.plot(range(len(S)), [(s["act"].e.sum() + s["hogares"]) / 1e3 for s in S], color=TXT, lw=0, marker="_", ms=10, mew=1.6, label="+ hogares")
        ax1.set_xticks(range(len(S)))
        ax1.set_xticklabels([str(y) if len(S) <= 7 or i % 2 == 0 else "" for i, y in enumerate(anios)], rotation=60, fontsize=7)
        ax1.set_ylabel("Mt CO$_2$eq")
        ax1.grid(axis="x", visible=False)
        ax1.set_title("Emisión directa por macrosector", fontsize=8.5)
        t = a.nlargest(10, "h").iloc[::-1]
        y = np.arange(len(t))
        ax2.barh(y + 0.19, 100 * t.e / E, height=0.36, color=CAT[0], label="% de $e$")
        ax2.barh(y - 0.19, 100 * t.h / H, height=0.36, color=CAT[1], label="% de $h$")
        ax2.set_yticks(y)
        ax2.set_yticklabels([corta(s, 30) for s in t.actividad], fontsize=6.5)
        ax2.grid(axis="y", visible=False)
        ax2.set_title("Diez actividades de mayor huella", fontsize=8.5)
        ax2.legend(loc="lower right", fontsize=7)
        h1, l1 = ax1.get_legend_handles_labels()
        fig.legend(h1, l1, ncol=9, loc="upper center", bbox_to_anchor=(0.5, 0.02), fontsize=6.5, handlelength=0.9, columnspacing=0.8)
        fig.tight_layout()
        guardar_fig(fig, f"fig_ficha_{p}")
    D["fichas"] = out


def generar_extra(R: dict, D: dict) -> None:
    for fn in (rutas_extraccion, sensibilidad, empleo, fichas):
        fn(R, D)
        print(f"  {fn.__name__}: listo")
