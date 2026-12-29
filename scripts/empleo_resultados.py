"""
Tablas (.tex) y figuras del documento «MIP con cuenta satélite de empleo» a partir de los libros de
empleo/MIP_con_empleo/ (scripts/empleo_mip.py).

    py -3 scripts/empleo_resultados.py   → reports/metodologia_empleo/{resultados,figuras}/
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
BASE = ROOT / "empleo" / "MIP_con_empleo"
DOC = ROOT / "reports" / "metodologia_empleo"
RES, FIG = DOC / "resultados", DOC / "figuras"
FOCO = {"México": 2018, "Brasil": 2015, "Argentina": 2023, "Colombia": 2023, "Uruguay": 2017}
CARPETA = {"México": "Mexico", "Brasil": "Brasil", "Argentina": "Argentina", "Colombia": "Colombia", "Uruguay": "Uruguay"}
COLOR = {"Argentina": "#2a78d6", "Brasil": "#1f9e76", "Colombia": "#d9822b", "México": "#c4466b", "Uruguay": "#7a5cc4"}
ORDEN = ["Argentina", "Brasil", "Colombia", "México", "Uruguay"]


def num(v, d=1):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", "{,}").replace("X", r"\,")


def pct(v, d=1):
    return num(100 * v, d) + r"\,\%"


def tex_esc(s: str) -> str:
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_")):
        s = s.replace(a, b)
    return s


def corta(s: str, n: int = 60) -> str:
    """Recorta en un límite de palabra."""
    if s.isupper():
        s = s.capitalize()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0].rstrip(" ,;.-") + "…"


def actividades(pais, anio) -> pd.DataFrame:
    f = BASE / CARPETA[pais] / f"MIP_empleo_{CARPETA[pais]}_{anio}.xlsx"
    d = pd.read_excel(f, sheet_name="Empleo por actividad", header=3, dtype={"Código": str})
    return d


def tablas_correspondencia():
    """Cuadros del puente rama de la encuesta → sector: peso de cada tipo de asignación y sensibilidad al ponderador."""
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
    import empleo_correspondencias as ec
    import empleo_mip as mm
    import empleo_puente as pu
    from ambiental_oecd import leer_libro
    tipos = [pu.DIRECTA, pu.CONDICIONAL, pu.REPARTO, pu.INCOMPLETO, pu.SIN]
    fil = []
    for clave in ("argentina", "brasil", "colombia", "mexico", "uruguay"):
        nombre, anio_enc, anio, enc = ec.FOCO[clave][:4]
        codes = list(leer_libro(ec.libro(clave, anio))["codes"])
        res = mm.encuesta(clave, anio_enc, codes, anio)[4]
        fil.append(f"{nombre} & {enc.split(' (')[0]} & {len(pu.tabla(clave))} & " +
                   " & ".join(pct(res.get(t, 0.0)) for t in tipos) + r" \\")
    (RES / "tab_puente.tex").write_text(
        "\\begin{table}[H]\\centering\\small\n\\caption{Asignación de los ocupados de la encuesta a los sectores de la MIP, por "
        "tipo (año foco, \\% de los ocupados)}\\label{tab:puente}\n\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{@{}l l r r r r r r@{}}\n"
        "\\toprule\nPaís & Encuesta & Códigos & Directa & Condic. & Reparto & Incompl. & Sin sector \\\\\n\\midrule\n"
        + "\n".join(fil) + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n", encoding="utf-8")
    ag, _ = ec.sens_argentina(2023)
    fil = [" & ".join([r.iloc[0].replace("(elegido)", "(adoptado)"), num(r.iloc[2], 4), num(r.iloc[3], 3), str(int(r.iloc[4])),
                       str(int(r.iloc[5])), num(r.iloc[6], 3)]) + r" \\" for _, r in ag.iterrows()]
    (RES / "tab_sens.tex").write_text(
        "\\begin{table}[H]\\centering\\small\n\\caption{Argentina 2023: multiplicador de empleo según el ponderador del reparto}"
        "\\label{tab:sens}\n\\begin{tabular}{@{}l r r r r r@{}}\n\\toprule\n"
        "Ponderador & Mult. medio & Mediano & Prioritarios & En común & Corr. de rangos \\\\\n\\midrule\n"
        + "\n".join(fil) + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n", encoding="utf-8")


def tipo2() -> list[dict]:
    """Multiplicador de empleo tipo I y tipo II, ponderado por el empleo, del año del análisis estructural
    (reports/estructural/, scripts/estructural_libro.py). Sale de los mismos vectores de empleo."""
    out = []
    for p in ORDEN:
        f = next((ROOT / "reports" / "estructural").glob(f"MIP_analisis_{CARPETA[p]}_*.xlsx"))
        s = pd.read_excel(f, sheet_name="Sectores", header=3, dtype={"Código": str}).dropna(subset=["Actividad"]).set_index("Código")
        m = pd.read_excel(f, sheet_name="Multiplicadores tipo II", header=3, dtype={"Código": str}).dropna(subset=["Actividad"]).set_index("Código")
        E, l = s["Empleo"].astype(float), s["Empleo directo por millón"].astype(float)
        k = E[(E > 0) & (l > 0)].index
        pond = lambda e: float((E[k] * e[k].astype(float) / l[k]).sum() / E[k].sum())
        t1, t2 = pond(m["Empleo por millón, tipo I"]), pond(m["Empleo por millón, tipo II"])
        out.append(dict(pais=p, anio=int(f.stem[-4:]), tipo1=t1, tipo2=t2, d1_va=float("nan")))
    est = json.loads((ROOT / "reports" / "metodologia_estructural" / "datos.json").read_text(encoding="utf-8"))
    for r in out:
        r["d1_va"] = est[CARPETA[r["pais"]].lower()]["d1_va"]
    return out


def main():
    RES.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    P = pd.read_csv(BASE / "resumen_panel.csv")
    datos = {"panel": P.to_dict(orient="records")}

    # 0. tipo II
    datos["tipo2"] = T2 = tipo2()
    (RES / "tab_tipo2.tex").write_text(
        "\\begin{table}[H]\\centering\\small\n\\caption{Multiplicador de empleo tipo I y tipo II, media ponderada por el empleo}"
        "\\label{tab:tipo2}\n\\begin{tabular}{@{}l r r r r r@{}}\n\\toprule\n"
        "País & Año & Tipo I & Tipo II & Efecto inducido & Remun./VAB \\\\\n\\midrule\n" +
        "\n".join(f"{r['pais']} & {r['anio']} & {num(r['tipo1'], 2)} & {num(r['tipo2'], 2)} & {num(r['tipo2'] - r['tipo1'], 2)} & "
                  f"{pct(r['d1_va'], 0)} \\\\" for r in T2) +
        "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n", encoding="utf-8")

    # 1. cobertura
    cob = P.groupby("pais").agg(desde=("anio", "min"), hasta=("anio", "max"), n=("anio", "size"), lista=("anio", lambda s: ", ".join(str(v) for v in sorted(s))),
                                act=("actividades", lambda s: "/".join(str(v) for v in sorted(set(s)))), unidad=("unidad", "first"), enc=("encuesta", lambda s: sorted(set(s))))
    enc_txt = {"México": "ENIGH 2018", "Brasil": "PNAD Contínua 2015", "Argentina": "EPH del mismo año",
               "Colombia": "GEIH 2023 + Matriz de Trabajo (sexo $\\times$ categoría)", "Uruguay": "ECH del mismo año"}
    fil = []
    for p in ORDEN:
        if p not in cob.index:
            continue
        r = cob.loc[p]
        fil.append(f"{p} & {f"{r.desde}--{r.hasta}" if r.n == r.hasta - r.desde + 1 > 1 else r.lista} ({r.n}) & {r.act} & {tex_esc(r.unidad)} & {enc_txt[p]} \\\\")
    (RES / "tab_cobertura.tex").write_text(
        "\\begin{table}[H]\\centering\\small\n\\caption{Libros generados: años, actividades, unidad del empleo y encuesta de "
        "las aperturas}\\label{tab:cobertura}\n\\begin{tabularx}{\\linewidth}{@{}l l r L L@{}}\n\\toprule\n"
        "País & Años (libros) & Activ. & Unidad del empleo & Encuesta para las aperturas \\\\\n\\midrule\n" + "\n".join(fil) +
        "\n\\bottomrule\n\\end{tabularx}\n\\end{table}\n", encoding="utf-8")

    # 2. panel: último año y año foco
    fil = []
    for p in ORDEN:
        sub = P[P.pais == p].sort_values("anio")
        if sub.empty:
            continue
        for _, r in sub.iterrows():
            fil.append(f"{p if r.anio == sub.anio.min() else ''} & {r.anio} & {num(r.empleo / 1e6, 2)} & {pct(r.mujeres)} & "
                       f"{pct(r.asalariados)} & {pct(r.calif_alta)} & {pct(r.calif_baja)} & {num(r.mult_empleo, 2)} & "
                       f"{pct(r.empleo_exportaciones)} \\\\")
        fil.append("\\addlinespace[2pt]")
    (RES / "tab_panel.tex").write_text(
        "{\\small\\setlength{\\tabcolsep}{4pt}\n\\begin{longtable}{@{}l r r r r r r r r@{}}\n"
        "\\caption{Empleo por país y año: total (millones), composición y multiplicador}\\label{tab:panel}\\\\\n\\toprule\n"
        "País & Año & Empleo & Mujeres & Asalar. & Calif. alta & Calif. baja & Mult. & Por export. \\\\\n\\midrule\n\\endfirsthead\n"
        "\\toprule País & Año & Empleo & Mujeres & Asalar. & Calif. alta & Calif. baja & Mult. & Por export. \\\\\\midrule\n\\endhead\n"
        + "\n".join(fil[:-1]) +
        "\n\\bottomrule\n\\end{longtable}\n}\n\n\\noindent Nota. Mult.: multiplicador de empleo tipo I, media "
        "ponderada por el empleo. Por export.: parte del empleo total contenido en las exportaciones, $\\mathrm{diag}(\\vect{l})"
        "\\mat{L}\\vect{y}_{\\mathrm{exp}}$. En los años distintos al de la encuesta, las aperturas suponen la estructura "
        "interna de cada actividad estable.\n\n", encoding="utf-8")

    # 3. prioritarios por país (año foco)
    for p, a in FOCO.items():
        d = actividades(p, a)
        pr = d[d["Prioritario"] == "sí"].sort_values(next(c for c in d.columns if str(c).startswith("e total")), ascending=False).head(15)
        fil = [f"{tex_esc(str(r['Código']))} & {tex_esc(corta(str(r['Actividad'])))} & {num(r['Empleo'] / 1e3, 0)} & "
               f"{num(r['Multiplicador de empleo'], 2)} & {pct(r['% mujeres'], 0)} & {pct(r['% asalariados'], 0)} & "
               f"{pct(r['% calificación alta'], 0)} & {pct(r['% baja'], 0)} \\\\" for _, r in pr.iterrows()]
        n_pr = int((d["Prioritario"] == "sí").sum())
        (RES / f"tab_prio_{CARPETA[p].lower()}.tex").write_text(
            "{\\small\\setlength{\\tabcolsep}{3.5pt}\n\\begin{longtable}{@{}l >{\\raggedright\\arraybackslash}p{4.2cm} r r r r r r@{}}\n"
            f"\\caption{{{p} {a}: sectores prioritarios ({min(15, n_pr)} de {n_pr}, por requerimiento total de empleo)}}"
            f"\\label{{tab:prio_{CARPETA[p].lower()}}}\\\\\n\\toprule\n"
            "Cód. & Actividad & Empleo (miles) & Mult. & Mujeres & Asalar. & Calif. alta & Calif. baja \\\\\n\\midrule\n\\endfirsthead\n"
            + "\n".join(fil) + "\n\\bottomrule\n\\end{longtable}}\n", encoding="utf-8")

    # 4. perfil prioritarios vs resto (año foco)
    fil = []
    for p, a in FOCO.items():
        d = actividades(p, a)
        for nombre, m in (("prioritarios", d["Prioritario"] == "sí"), ("resto", d["Prioritario"] != "sí")):
            s = d[m]
            E = s["Empleo"].sum()
            w = lambda c: float((s[c] * s["Empleo"]).sum() / E)
            fil.append(f"{p if nombre == 'prioritarios' else ''} & {nombre} & {num(E / 1e6, 2)} & {pct(w('% mujeres'))} & "
                       f"{pct(w('% asalariados'))} & {pct(w('% calificación alta'))} & {pct(w('% media'))} & "
                       f"{pct(w('% baja'))} \\\\")
        fil.append("\\addlinespace[2pt]")
    (RES / "tab_perfil.tex").write_text(
        "\\begin{table}[H]\\centering\\small\n\\caption{Perfil del empleo: sectores prioritarios frente al resto (año foco)}"
        "\\label{tab:perfil}\n\\begin{tabular}{@{}l l r r r r r r@{}}\n\\toprule\n"
        "País & Grupo & Empleo (M) & Mujeres & Asalar. & Calif. alta & Media & Baja \\\\\n\\midrule\n" + "\n".join(fil[:-1]) +
        "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n", encoding="utf-8")

    tablas_correspondencia()

    # figuras
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.color": "#e5e5e5", "grid.linewidth": 0.6, "axes.edgecolor": "#888"})
    # (a) multiplicador de empleo en el tiempo
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    for p in ORDEN:
        s = P[P.pais == p].sort_values("anio")
        if s.empty:
            continue
        ax.plot(s.anio, s.mult_empleo, color=COLOR[p], lw=2, marker="o", ms=4)
        solo = len(s) == 1                                  # un único año: rótulo encima del punto
        ax.annotate(p, (s.anio.iloc[-1], s.mult_empleo.iloc[-1]), xytext=(0, 10) if solo else (5, -9 if p == "Brasil" else 0),
                    textcoords="offset points", ha="center" if solo else "left", va="center", color="#333", fontsize=8.5)
    ax.set_ylabel("multiplicador de empleo tipo I")
    ax.set_xlim(P.anio.min() - 0.5, P.anio.max() + 2.2)
    ax.set_xticks(range(int(P.anio.min()), int(P.anio.max()) + 1, 2))
    fig.tight_layout()
    fig.savefig(FIG / "fig_mult_tiempo.png", dpi=200)
    fig.savefig(FIG / "fig_mult_tiempo.pdf")
    plt.close(fig)
    # (b) composición del empleo, año foco: mujeres, asalariados, calificación
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.9), gridspec_kw={"width_ratios": [1, 1.4]})
    paises = list(FOCO)
    sel = pd.concat([P[(P.pais == p) & (P.anio == a)] for p, a in FOCO.items()]).set_index("pais").loc[paises]
    y = np.arange(len(paises))
    ax = axes[0]
    ax.barh(y + 0.18, sel.mujeres * 100, 0.34, color="#c4466b", label="mujeres")
    ax.barh(y - 0.18, sel.asalariados * 100, 0.34, color="#2a78d6", label="asalariados")
    ax.set_yticks(y, [f"{p} {FOCO[p]}" for p in paises])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("% del empleo")
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.17))
    ax = axes[1]
    left = np.zeros(len(paises))
    for k, c, lab in (("calif_alta", "#1f4e78", "alta"), ("calif_media", "#7fa7d0", "media"), ("calif_baja", "#d9822b", "baja")):
        v = sel[k].to_numpy() * 100
        ax.barh(y, v, 0.6, left=left, color=c, label=lab, edgecolor="white", linewidth=1.5)
        for yi, (l0, vi) in enumerate(zip(left, v)):
            if vi > 9:
                ax.text(l0 + vi / 2, yi, f"{vi:.0f}", ha="center", va="center", color="white", fontsize=8)
        left += v
    ax.set_yticks(y, [""] * len(paises))
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("calificación, % del empleo")
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.17))
    fig.tight_layout()
    fig.savefig(FIG / "fig_composicion.png", dpi=200)
    fig.savefig(FIG / "fig_composicion.pdf")
    plt.close(fig)
    # texto de resultados (cifras del panel)
    f = {p: P[(P.pais == p) & (P.anio == a)].iloc[0] for p, a in FOCO.items()}
    orden_m = sorted(FOCO, key=lambda p: -f[p].mult_empleo)
    txt = [
        r"\subsection{Panorama}",
        rf"La tabla~\ref{{tab:panel}} resume los {len(P)} libros. En el año foco, el multiplicador de empleo tipo I medio es "
        + ", ".join(f"{p} {num(f[p].mult_empleo, 2)}" for p in orden_m)
        + ": por cada empleo directo hay entre " + num(min(f[p].mult_empleo for p in FOCO), 2) + " y "
        + num(max(f[p].mult_empleo for p in FOCO), 2) + " en toda la economía. Las mujeres son entre "
        + pct(min(f[p].mujeres for p in FOCO), 0) + " y " + pct(max(f[p].mujeres for p in FOCO), 0)
        + " del empleo, y los asalariados entre " + pct(min(f[p].asalariados for p in FOCO), 0) + f" ({min(FOCO, key=lambda p: f[p].asalariados)}) y "
        + pct(max(f[p].asalariados for p in FOCO), 0) + f" ({max(FOCO, key=lambda p: f[p].asalariados)}). Las exportaciones sostienen entre "
        + pct(min(f[p].empleo_exportaciones for p in FOCO), 0) + " y " + pct(max(f[p].empleo_exportaciones for p in FOCO), 0)
        + " del empleo total.",
        r"\begin{figure}[H]\centering\includegraphics[width=0.92\linewidth]{fig_mult_tiempo}"
        r"\caption{Multiplicador de empleo tipo I medio (ponderado por el empleo), por país y año}\label{fig:tiempo}\end{figure}",
        r"\begin{figure}[H]\centering\includegraphics[width=0.95\linewidth]{fig_composicion}"
        r"\caption{Composición del empleo en el año foco: mujeres, asalariados y calificación}\label{fig:comp}\end{figure}",
        r"\input{resultados/tab_panel}",
        r"\subsection{Sectores prioritarios}",
        r"La tabla~\ref{tab:perfil} compara el empleo de los sectores prioritarios con el del resto de la economía; las "
        "tablas siguientes listan los prioritarios de cada país con su perfil laboral. Las tres ocupaciones principales de "
        "cada uno están en la hoja «Prioritarios y ocupaciones» de cada libro.",
        r"\input{resultados/tab_perfil}",
    ] + [rf"\input{{resultados/tab_prio_{CARPETA[p].lower()}}}" for p in FOCO]
    (RES / "resultados_texto.tex").write_text("\n\n".join(txt) + "\n", encoding="utf-8")
    datos["mexico_estimada"] = tabla_mexico_estimada(P)
    (DOC / "datos.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print("tablas y figuras en", DOC.relative_to(ROOT))


def tabla_mexico_estimada(P: pd.DataFrame) -> list[dict]:
    """Serie aparte (MIP estimadas por el INEGI) junto a los años oficiales de México, que prevalecen."""
    f = BASE / "resumen_panel_mexico_estimada_INEGI.csv"
    if not f.exists():
        (RES / "tab_mexico_estimada.tex").write_text("% sin serie estimada\n", encoding="utf-8")
        return []
    E = pd.read_csv(f).sort_values("anio")
    O = P[P.pais == "México"].set_index("anio")
    fil = []
    for _, r in E.iterrows():
        o = O.loc[r.anio] if r.anio in O.index else None
        fil.append(f"{r.anio} & {num(r.empleo / 1e6, 2)} & {pct(r.mujeres)} & {pct(r.asalariados)} & "
                   f"{num(r.mult_empleo, 2)} & {int(r.prioritarios)} & "
                   + (f"{num(o.mult_empleo, 2)} & {num(o.empleo / 1e6, 2)}" if o is not None else "& ") + " \\\\")
    (RES / "tab_mexico_estimada.tex").write_text(
        "{\\small\\setlength{\\tabcolsep}{4pt}\n\\begin{longtable}{@{}r r r r r r r r@{}}\n"
        "\\caption{México, serie con MIP estimadas por el INEGI (258 ramas) y, en los años de referencia, la MIP oficial}"
        "\\label{tab:mxest}\\\\\n\\toprule\n"
        "& \\multicolumn{5}{c}{MIP estimada por el INEGI} & \\multicolumn{2}{c}{MIP oficial} \\\\\n"
        "\\cmidrule(lr){2-6}\\cmidrule(l){7-8}\n"
        "Año & Puestos (mill.) & Mujeres & Asalar. & Mult. & Priorit. & Mult. & Puestos (mill.) \\\\\n\\midrule\n\\endfirsthead\n"
        + "\n".join(fil) +
        "\n\\bottomrule\n\\end{longtable}}\n\n\\noindent Nota. Mult.: multiplicador de empleo tipo I, media ponderada por el "
        "empleo. Serie estimada: puestos remunerados y no dependientes (Cuenta de Bienes y Servicios, base 2013). MIP oficial: "
        "puestos de la propia MIP (2008 y 2012 en año base 2008; 2013 y 2018 incluyen trabajo no remunerado), por lo que los "
        "niveles no se comparan entre columnas.\n\n", encoding="utf-8")
    return E.to_dict(orient="records")


if __name__ == "__main__":
    main()
