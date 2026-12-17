"""
Tablas (.tex) y figuras (PDF) del documento «Análisis estructural y multiplicadores de las MIP», y el JSON del informe HTML.

    py -3 scripts/estructural_resultados.py

Lee reports/estructural/_cache.pkl, reports/aperturas/_aperturas.pkl y reports/aperturas/_encuestas.pkl.
Escribe reports/metodologia_estructural/{resultados/*.tex, figuras/*.pdf, datos.json}.
"""

from __future__ import annotations

import json
import pickle
import re
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import estructural as E  # noqa: E402

DOC = ROOT / "reports" / "metodologia_estructural"
TAB = DOC / "resultados"
FIG = DOC / "figuras"
ORDEN = ["argentina", "brasil", "colombia", "mexico", "uruguay"]
CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
COL = dict(zip(ORDEN, CAT))
TIPOS = ["Clave", "Impulsor (atrás)", "Base (adelante)", "Independiente"]
COL_TIPO = dict(zip(TIPOS, ["#ec4647", "#257de0", "#00b894", "#b0b0b0"]))
NO_HOG = r"hogares|doméstic|domestic|servicio doméstico|serviços domésticos"

plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#888888", "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
                     "axes.axisbelow": True, "legend.frameon": False, "figure.dpi": 150})


def n(v, d=0):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "---"
    v = float(v)
    if round(v, d) == 0:
        v = 0.0
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", "{,}").replace("X", ".")


def pct(v, d=1):
    return n(100 * v, d) + r"\,\%"


def esc(s: str, maxlen: int = 60) -> str:
    s = re.sub(r"\s+", " ", str(s)).strip()
    if len(s) > maxlen:
        s = s[:maxlen - 1].rstrip() + "…"
    for a, b in [("\\", ""), ("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#"), ("$", r"\$"), ("{", ""), ("}", "")]:
        s = s.replace(a, b)
    return s


def escribir(nombre: str, txt: str):
    TAB.mkdir(parents=True, exist_ok=True)
    (TAB / f"{nombre}.tex").write_text(txt, encoding="utf-8")


def tabla(nombre, caption, label, cab, filas, spec, nota=None, size=r"\small", larga=False):
    cuerpo = "\n".join(" & ".join(f) + r" \\" for f in filas)
    if larga:
        txt = (f"{{{size}\n\\begin{{longtable}}{{{spec}}}\n\\caption{{{caption}}}\\label{{{label}}}\\\\\n\\toprule\n"
               f"{cab} \\\\\n\\midrule\n\\endfirsthead\n\\toprule\n{cab} \\\\\n\\midrule\n\\endhead\n"
               f"{cuerpo}\n\\bottomrule\n\\end{{longtable}}}}\n")
        if nota:
            txt += f"{{\\footnotesize\\noindent {nota}\\par}}\n"
    else:
        txt = (f"\\begin{{table}}[H]\n\\centering\n{size}\n\\caption{{{caption}}}\\label{{{label}}}\n"
               f"\\begin{{tabular}}{{{spec}}}\n\\toprule\n{cab} \\\\\n\\midrule\n{cuerpo}\n\\bottomrule\n\\end{{tabular}}\n")
        if nota:
            txt += f"\\par\\smallskip{{\\footnotesize\\raggedright {nota}\\par}}\n"
        txt += "\\end{table}\n"
    escribir(nombre, txt)


def nom(c):
    return E.PAISES[c]["nombre"]


# ───────────────────────────────────── tablas ─────────────────────────────────────

def t_fuentes(ES, AP, EN):
    filas = []
    for c in ORDEN:
        r, a = ES[c], AP[c]
        emp = "sí" if "e_tot" in r["T"] else "no"
        enc = {"mexico": "ENIGH 2018", "argentina": "EPH 2018 + ENGHo 2017-18", "brasil": "PNAD-C 2018 + POF 2017-18",
               "colombia": "GEIH 2017 + ENPH 2016-17", "uruguay": "ECH 2017"}[c]
        filas.append([nom(c), str(r["P"]["anio"]), str(r["tot"]["n"]) + (" (oficial)" if "OFICIAL" in r["P"]["libro"] else ""),
                      emp, enc, str(len(a["G"])) if len(a["G"]) > 1 else "1 (agregado)"])
    tabla("tab_fuentes", "Año, matriz, empleo y encuestas por país", "tab:fuentes",
          r"País & Año & Actividades & Empleo & Encuestas de hogares & Grupos de ingreso", filas,
          "@{}lrlclr@{}", size=r"\footnotesize")


def t_agregados(ES, AP):
    filas = []
    for c in ORDEN:
        r, a = ES[c], AP[c]
        t, T, o = r["tot"], r["T"], a["out"]
        rel = o[o.relevante]
        filas.append([nom(c), n(t["mult_medio"], 3), n(t["mult_pond"], 3), n(t["ghosh_medio"], 3),
                      pct(t["zm"] / (t["zm"] + t["ci_dom"])), pct(t["m_tot_pond"]), pct(t["ex"] / t["x"]),
                      pct(a["d1_tot"] / a["va_tot"]), n(rel.mult_II.mean(), 3), n(rel.ingreso_I.mean(), 3),
                      n(rel.ingreso_II.mean(), 3)])
    tabla("tab_agregados", "Indicadores agregados por país", "tab:agregados",
          r"País & \multicolumn{3}{c}{Multiplicador de producción} & \multicolumn{3}{c}{Comercio exterior} & D.1/VAB & "
          r"Tipo II & \multicolumn{2}{c}{Ingreso laboral} \\ \cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){10-11}"
          r" & Medio & Pond. & Ghosh & Imp./CI & Cont. imp. & X/VBP & & medio & Tipo I & Tipo II", filas,
          "@{}lrrrrrrrrrr@{}", size=r"\footnotesize\setlength{\tabcolsep}{3.2pt}",
          nota=r"Medio: promedio simple de las actividades; Pond.: ponderado por la demanda final. Imp./CI: insumos "
               r"importados sobre el consumo intermedio total. Cont. imp.: contenido importado directo e indirecto de la "
               r"demanda final. X/VBP: exportaciones sobre producción. Tipo II e ingreso laboral: promedio de las "
               r"actividades con al menos 0,2\,\% de la producción. Ingreso laboral: remuneración de asalariados generada en "
               r"toda la economía por unidad de demanda final.")


def t_tipologia(ES):
    filas = []
    for c in ORDEN:
        T = ES[c]["T"]
        f = [nom(c)]
        for tp in TIPOS:
            s = T[T.tipo == tp]
            f += [str(len(s)), pct(s.peso_pib.sum(), 0)]
        coinc = (T.tipo == T.tipo_leontief).mean()
        f.append(pct(coinc, 0))
        filas.append(f)
    tabla("tab_tipologia", "Tipología de Rasmussen: número de actividades y peso en el PIB", "tab:tipologia",
          r"País & \multicolumn{2}{c}{Clave} & \multicolumn{2}{c}{Impulsor} & \multicolumn{2}{c}{Base} & "
          r"\multicolumn{2}{c}{Independiente} & Coincide \\ \cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}"
          r"\cmidrule(lr){8-9} & N.º & PIB & N.º & PIB & N.º & PIB & N.º & PIB & con FL Leontief", filas,
          "@{}lrrrrrrrrr@{}", size=r"\footnotesize",
          nota=r"BL de Leontief y FL de Ghosh. «Coincide»: porcentaje de actividades que quedan en el mismo cuadrante si el "
               r"encadenamiento hacia adelante se mide con la inversa de Leontief.")


def t_top_pais(ES, AP):
    for c in ORDEN:
        T, o = ES[c]["T"], AP[c]["out"]
        df = T.merge(o[["codigo", "mult_II", "ingreso_II"]], on="codigo")
        rel = df[df.relevante]
        # sectores clave por peso en el PIB
        cl = rel[rel.tipo == "Clave"].nlargest(12, "peso_pib")
        filas = [[esc(f"{s.codigo} · {s.actividad}", 58), pct(s.peso_pib), pct(s.peso_export), n(s.BL, 2), n(s.FL_ghosh, 2),
                  n(s.mult_prod, 2), n(s.mult_II, 2), pct(s.m_tot)] for s in cl.itertuples()]
        tabla(f"tab_clave_{c}", f"{nom(c)} {ES[c]['P']['anio']}: sectores clave de mayor peso en el PIB",
              f"tab:clave_{c}", r"Actividad & PIB & Export. & BL & FL & Mult. I & Mult. II & Cont. imp.", filas,
              "@{}p{6.3cm}rrrrrrr@{}", size=r"\footnotesize")
        # top multiplicador tipo II
        tp = rel.nlargest(10, "mult_II")
        filas = [[esc(f"{s.codigo} · {s.actividad}", 58), esc(s.tipo, 16), n(s.mult_prod, 2), n(s.mult_II, 2),
                  n(s.mult_ghosh, 2), n(s.ingreso_II, 3), pct(s.peso_x)] for s in tp.itertuples()]
        tabla(f"tab_mult_{c}", f"{nom(c)} {ES[c]['P']['anio']}: actividades con mayor multiplicador de producción tipo II",
              f"tab:mult_{c}", r"Actividad & Tipología & Mult. I & Mult. II & Ghosh & Ingreso II & Peso VBP", filas,
              "@{}p{5.2cm}lrrrrr@{}", size=r"\footnotesize")


def t_import(ES):
    filas = []
    for c in ORDEN:
        T = ES[c]["T"]
        rel = T[T.relevante]
        for i, s in enumerate(rel.nlargest(5, "m_tot").itertuples()):
            filas.append([nom(c) if i == 0 else "", esc(f"{s.codigo} · {s.actividad}", 62), pct(s.m_dir), pct(s.m_ci),
                          pct(s.m_tot), pct(s.peso_x, 2)])
    tabla("tab_import", "Las cinco actividades con mayor contenido importado total por país", "tab:import",
          r"País & Actividad & Imp./VBP & Imp./CI & Cont. total & Peso VBP", filas, "@{}lp{6.6cm}rrrr@{}",
          size=r"\footnotesize", larga=True)


def t_demanda(ES):
    filas = []
    for c in ORDEN:
        comp = ES[c]["comp"]
        for i, (k, v) in enumerate((k, v) for k, v in comp.items() if abs(v["f"]) > 0.01 * sum(abs(w["f"]) for w in comp.values())):
            et = k.split("·")[-1].strip()
            filas.append([nom(c) if i == 0 else "", esc(et, 36), pct(v["f"] / sum(w["f"] for w in comp.values())),
                          n(v["x"] / v["f"], 3), pct(v["va"] / v["f"]), pct(v["m"] / v["f"])])
    tabla("tab_demanda", "Qué activa cada componente de la demanda final", "tab:demanda",
          r"País & Componente & Peso en $f$ & Producción/$f$ & VAB/$f$ & Importado/$f$", filas, "@{}llrrrr@{}",
          size=r"\footnotesize", larga=True,
          nota=r"Por unidad de demanda final de producción doméstica: VAB + importaciones intermedias + impuestos inducidos = 1.")


def t_remu(AP):
    filas = []
    for c in ORDEN:
        a = AP[c]
        if a["K"] == ["Total"]:
            filas.append([nom(c), n(a["d1_tot"] / a["va_tot"] * 100, 1) + r"\,\%", "---", "---", "---", "---", "sin encuesta"])
            continue
        W = a["W"].sum()
        sh = W / W.sum()
        if len(a["K"]) == 2:
            filas.append([nom(c), pct(a["d1_tot"] / a["va_tot"]), pct(sh["Hombre"]), "---", pct(sh["Mujer"]), "---",
                          "sólo urbana"])
        else:
            filas.append([nom(c), pct(a["d1_tot"] / a["va_tot"]), pct(sh["Hombre urbano"]), pct(sh["Hombre rural"]),
                          pct(sh["Mujer urbano"]), pct(sh["Mujer rural"]), ""])
    tabla("tab_remu", "Remuneración de asalariados por sexo y área", "tab:remu",
          r"País & D.1/VAB & Hombre urbano & Hombre rural & Mujer urbana & Mujer rural & Nota", filas, "@{}lrrrrrl@{}",
          size=r"\footnotesize",
          nota=r"Argentina: la EPH cubre sólo los aglomerados urbanos; las columnas de hombre y mujer urbanos son el total "
               r"por sexo. Uruguay: rural = zona rural de la ECH.")


def t_remu_sect(AP, ES):
    """Actividades con mayor y menor participación femenina en la remuneración (≥ 0,5 % de D.1)."""
    filas = []
    for c in ORDEN:
        a = AP[c]
        if a["K"] == ["Total"]:
            continue
        W = a["W"]
        muj = W[[k for k in a["K"] if k.startswith("Mujer")]].sum(1)
        sh = muj / W.sum(1)
        peso = W.sum(1) / W.sum().sum()
        df = pd.DataFrame({"act": ES[c]["T"].actividad.values, "cod": W.index, "sh": sh.values, "peso": peso.values})
        df = df[df.peso >= 0.005]
        alto, bajo = df.nlargest(4, "sh"), df.nsmallest(3, "sh")
        for i, s in enumerate(pd.concat([alto, bajo]).itertuples()):
            filas.append([nom(c) if i == 0 else "", "mayor" if i < 4 else "menor", esc(f"{s.cod} · {s.act}", 60), pct(s.sh),
                          pct(s.peso)])
    tabla("tab_remu_sect", "Participación de las mujeres en la remuneración: actividades extremas", "tab:remu_sect",
          r"País & & Actividad & \% mujeres & Peso en D.1", filas, "@{}llp{7.6cm}rr@{}", size=r"\footnotesize", larga=True,
          nota=r"Actividades con al menos 0,5\,\% de la remuneración total del país.")


def t_grupos(AP):
    filas = []
    for c in ORDEN:
        a = AP[c]
        if len(a["G"]) == 1:
            continue
        g = a["grupos"]
        for i, s in enumerate(g.itertuples()):
            filas.append([nom(c) if i == 0 else "", esc(s.grupo, 20), n(s.apc, 2), pct(s.consumo_dom / g.consumo_dom.sum()),
                          pct(s.ingreso_laboral_cn / g.ingreso_laboral_cn.sum()), pct(s.lab_sobre_ingreso),
                          n(s.mult_prod_gasto, 3)])
    tabla("tab_grupos", "Grupos de ingreso de los hogares: consumo, ingreso laboral y multiplicador", "tab:grupos",
          r"País & Grupo & Prop. media & \% consumo & \% ingreso lab. & Lab./ingreso & Mult. del ingreso",
          filas, "@{}llrrrrr@{}", size=r"\footnotesize", larga=True,
          nota=r"Prop. media: gasto/ingreso en la encuesta. Mult. del ingreso: producción doméstica total "
               r"(directa, indirecta e inducida) que genera una unidad adicional de ingreso del grupo (columna de $L^*$). "
               r"Brasil: las siete clases de rendimiento familiar mensual de la POF (R\$ de 2018).")


def t_empleo(ES, AP):
    filas = []
    for c in ORDEN:
        T, o = ES[c]["T"], AP[c]["out"]
        if "e_tot" not in T:
            continue
        df = T.merge(o[["codigo", "empleo_II"]], on="codigo")
        rel = df[df.relevante & ~df.actividad.str.contains(NO_HOG, case=False)]
        for i, s in enumerate(rel.nlargest(5, "e_tot").itertuples()):
            filas.append([nom(c) if i == 0 else "", esc(f"{s.codigo} · {s.actividad}", 60), n(s.l_dir, 3 if c != "colombia" else 4),
                          n(s.e_tot, 3 if c != "colombia" else 4), n(s.mult_empleo, 2), n(s.empleo_II, 3 if c != "colombia" else 4)])
    tabla("tab_empleo", "Actividades con mayor requerimiento total de empleo por millón de demanda final", "tab:empleo",
          r"País & Actividad & Directo & Total (I) & Mult. I & Total (II)", filas, "@{}lp{7.4cm}rrrr@{}",
          size=r"\footnotesize", larga=True,
          nota=r"Puestos (Argentina, Brasil, México) o trabajos equivalentes a tiempo completo (Colombia) o personas ocupadas (Uruguay) por millón de "
               r"moneda nacional; no comparable entre países. Sin servicio doméstico.")


# ───────────────────────────────────── figuras ─────────────────────────────────────

def f_cuadrantes(ES):
    fig, ax = plt.subplots(1, 5, figsize=(10.5, 2.6), sharey=False)
    for k, c in enumerate(ORDEN):
        T = ES[c]["T"]
        T = T[T.relevante]
        for tp in TIPOS:
            s = T[T.tipo == tp]
            ax[k].scatter(s.BL, s.FL_ghosh, s=8 + 400 * s.peso_pib, color=COL_TIPO[tp], alpha=0.75,
                          edgecolor="white", linewidth=0.4, label=tp)
        ax[k].axvline(1, color="#555", lw=0.6)
        ax[k].axhline(1, color="#555", lw=0.6)
        ax[k].set_title(nom(c), fontsize=9)
        ax[k].set_xlabel("BL (atrás)")
        if k == 0:
            ax[k].set_ylabel("FL Ghosh (adelante)")
    ax[0].legend(loc="upper center", bbox_to_anchor=(2.9, -0.28), ncol=4, fontsize=8, markerscale=1)
    fig.tight_layout()
    fig.savefig(FIG / "fig_cuadrantes.pdf", bbox_inches="tight")
    plt.close(fig)


def f_mult(ES, AP):
    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    xs = np.arange(len(ORDEN))
    I = [AP[c]["out"][AP[c]["out"].relevante].mult_I.mean() for c in ORDEN]
    II = [AP[c]["out"][AP[c]["out"].relevante].mult_II.mean() for c in ORDEN]
    ax.bar(xs - 0.18, I, 0.34, color="#257de0", label="Tipo I (Leontief)")
    ax.bar(xs + 0.18, II, 0.34, color="#f47230", label="Tipo II (hogares endógenos)")
    for x_, a, b in zip(xs, I, II):
        ax.text(x_ - 0.18, a + 0.03, n(a, 2).replace("{,}", ","), ha="center", fontsize=7.5)
        ax.text(x_ + 0.18, b + 0.03, n(b, 2).replace("{,}", ","), ha="center", fontsize=7.5)
    ax.set_xticks(xs, [nom(c) for c in ORDEN])
    ax.set_ylabel("Multiplicador medio")
    ax.set_ylim(1, max(II) * 1.12)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig_mult.pdf", bbox_inches="tight")
    plt.close(fig)


def f_remu(AP):
    fig, ax = plt.subplots(figsize=(6.4, 2.4))
    cats = [("Hombre urbano", "#257de0"), ("Hombre rural", "#9cc3f0"), ("Mujer urbano", "#f47230"), ("Mujer rural", "#f8b98f")]
    paises = [c for c in ORDEN if AP[c]["K"] != ["Total"]]
    for i, c in enumerate(paises):
        W = AP[c]["W"].sum()
        sh = W / W.sum()
        if len(AP[c]["K"]) == 2:
            sh = pd.Series({"Hombre urbano": sh["Hombre"], "Hombre rural": 0, "Mujer urbano": sh["Mujer"], "Mujer rural": 0})
        izq = 0
        for k, col in cats:
            v = float(sh.get(k, 0))
            ax.barh(i, v, left=izq, color=col, edgecolor="white", linewidth=1, label=k if i == 0 else None)
            if v > 0.06:
                ax.text(izq + v / 2, i, f"{v:.0%}", ha="center", va="center", fontsize=7.5, color="white" if "rural" not in k else "#222")
            izq += v
    ax.set_yticks(range(len(paises)), [nom(c) + (" (urbana)" if c == "argentina" else "") for c in paises])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=4, fontsize=8)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(FIG / "fig_remu.pdf", bbox_inches="tight")
    plt.close(fig)


def f_grupos(AP):
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 2.9))
    for c in ORDEN:
        a = AP[c]
        if len(a["G"]) == 1:
            continue
        g = a["grupos"]
        h = g.hogares / g.hogares.sum()
        xs = (h.cumsum() - h / 2).values                       # punto medio de la participación acumulada de hogares
        ax[0].plot(xs, g.mult_prod_gasto, marker="o", ms=3.5, lw=1.6, color=COL[c], label=nom(c))
        ax[1].plot(xs, (g.ingreso_laboral_cn / g.ingreso_laboral_cn.sum() / h).values, marker="o", ms=3.5, lw=1.6, color=COL[c])
    ax[0].set_title("Producción por unidad de ingreso del grupo", fontsize=9)
    ax[1].set_title("Ingreso laboral asalariado por hogar (promedio = 1)", fontsize=9)
    ax[1].axhline(1, color="#555", lw=0.6)
    for a_ in ax:
        a_.set_xlabel("Hogares acumulados, de menor a mayor ingreso")
        a_.set_xticks([0, 0.25, 0.5, 0.75, 1])
        a_.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig_grupos.pdf", bbox_inches="tight")
    plt.close(fig)


def f_import(ES):
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    comps = [("Consumo", "Consumo final"), ("Inversión", "Formación bruta"), ("Exportaciones", "Exportaciones")]
    xs = np.arange(len(ORDEN))
    for j, (et, clave) in enumerate(comps):
        v = []
        for c in ORDEN:
            comp = ES[c]["comp"]
            k = next(k for k in comp if clave in k)
            v.append(comp[k]["m"] / comp[k]["f"])
        ax.bar(xs + (j - 1) * 0.26, v, 0.24, color=CAT[j], label=et)
    ax.set_xticks(xs, [nom(c) for c in ORDEN])
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("Contenido importado")
    ax.legend(fontsize=8, ncol=3, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "fig_import.pdf", bbox_inches="tight")
    plt.close(fig)


# ───────────────────────────────────── JSON (informe HTML) ─────────────────────────────────────

def datos_json(ES, AP):
    out = {}
    for c in ORDEN:
        r, a = ES[c], AP[c]
        T = r["T"].merge(a["out"][["codigo", "mult_II", "inducido", "ingreso_I", "ingreso_II"] +
                                  (["empleo_II"] if "empleo_II" in a["out"] else [])], on="codigo")
        cols = ["codigo", "actividad", "tipo", "peso_pib", "peso_export", "BL", "FL_ghosh", "mult_prod", "mult_II", "mult_ghosh",
                "m_tot", "ingreso_I", "ingreso_II", "relevante"] + (["e_tot", "mult_empleo"] if "e_tot" in T else [])
        sect = T[cols].replace([np.inf, -np.inf], np.nan).round(5)
        sect = sect.astype(object).where(sect.notna(), None)
        W = a["W"].sum()
        g = a["grupos"]
        comp = {k.split("·")[-1].strip(): dict(f=v["f"], mult=v["x"] / v["f"], va=v["va"] / v["f"], m=v["m"] / v["f"])
                for k, v in r["comp"].items() if abs(v["f"]) > 0.01 * sum(abs(w["f"]) for w in r["comp"].values())}
        out[c] = dict(nombre=nom(c), anio=r["P"]["anio"], n=r["tot"]["n"], tot={k: (None if isinstance(v, float) and not np.isfinite(v) else v)
                                                                                for k, v in r["tot"].items()},
                      mult1=float(a["out"][a["out"].relevante].mult_I.mean()),
                      mult2=float(a["out"][a["out"].relevante].mult_II.mean()),
                      ing1=float(a["out"][a["out"].relevante].ingreso_I.mean()),
                      ing2=float(a["out"][a["out"].relevante].ingreso_II.mean()),
                      d1_va=a["d1_tot"] / a["va_tot"], remu={k: float(v / W.sum()) for k, v in W.items()},
                      grupos=[dict(grupo=s.grupo, hog=float(s.hogares / g.hogares.sum()), apc=float(s.apc),
                                   consumo=float(s.consumo_dom / g.consumo_dom.sum()),
                                   lab=float(s.ingreso_laboral_cn / g.ingreso_laboral_cn.sum()), mult=float(s.mult_prod_gasto))
                              for s in g.itertuples()] if len(g) > 1 else [],
                      comp=comp, sectores=sect.to_dict(orient="records"),
                      tipos={tp: dict(n=int((r["T"].tipo == tp).sum()), pib=float(r["T"][r["T"].tipo == tp].peso_pib.sum()))
                             for tp in TIPOS})
    (DOC / "datos.json").write_text(json.dumps(out, ensure_ascii=False, default=float), encoding="utf-8")


def main():
    ES = E.calcular_todo()
    AP = pickle.loads((ROOT / "reports" / "aperturas" / "_aperturas.pkl").read_bytes())
    EN = pickle.loads((ROOT / "reports" / "aperturas" / "_encuestas.pkl").read_bytes())
    FIG.mkdir(parents=True, exist_ok=True)
    t_fuentes(ES, AP, EN)
    t_agregados(ES, AP)
    t_tipologia(ES)
    t_top_pais(ES, AP)
    t_import(ES)
    t_demanda(ES)
    t_remu(AP)
    t_remu_sect(AP, ES)
    t_grupos(AP)
    t_empleo(ES, AP)
    f_cuadrantes(ES)
    f_mult(ES, AP)
    f_remu(AP)
    f_grupos(AP)
    f_import(ES)
    datos_json(ES, AP)
    print("tablas:", len(list(TAB.glob("*.tex"))), "figuras:", len(list(FIG.glob("*.pdf"))))


if __name__ == "__main__":
    main()
