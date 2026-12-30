"""
Informe interactivo de la Actividad 2 (Argentina, Brasil, Colombia, México y Uruguay): un solo archivo HTML, sin
dependencias externas, con los mismos datos y la misma paleta que el informe en Word y PDF.

    py -3 scripts/actividad2_html.py   → output/informes_html/actividad2.html

Cada número sale de actividad2_datos (las mismas tablas del informe). Antes de escribir el archivo, controles() recalcula
desde el JSON embebido los indicadores que el informe publica y detiene el armado si alguno no coincide.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import actividad2_datos as D  # noqa: E402
import actividad2_figuras as F  # noqa: E402
from informe_final import COLOR, QCOL  # noqa: E402

OUT = ROOT / "output" / "informes_html" / "actividad2.html"
FECHA = "29 de diciembre de 2026"
PA, GRUPOS = D.PA, D.GRUPOS
DECIL = ["Argentina", "Brasil", "Colombia", "México"]          # países con apertura del consumo por grupo de ingreso


def r6(v):
    """Redondea a 6 cifras significativas para el JSON; NaN e infinitos van como null."""
    if v is None:
        return None
    v = float(v)
    if not math.isfinite(v):
        return None
    if v == 0:
        return 0
    return float(f"{v:.6g}")


def lst(xs):
    return [r6(x) for x in xs]


# ═══════════════════════════════════════════ datos ═══════════════════════════════════════════

def actividades(p: str) -> list[dict]:
    T = D.EST[p]
    W = [c for c in T.columns if c.startswith("W_")]
    d1tot = T.d1.sum()
    hom = T[[c for c in T.columns if c.startswith("ingI_Hombre")]].sum(axis=1)
    muj = T[[c for c in T.columns if c.startswith("ingI_Mujer")]].sum(axis=1)
    rows = []
    for i, r in T.reset_index(drop=True).iterrows():
        rows.append(dict(
            c=r.codigo, n=r.nombre, g=r.grupo, r=int(bool(r.relevante)),
            x=r6(r.x), pib=r6(r.peso_pib), exp=r6(r.peso_export), oe=r6(r.orient_export), f=r6(r.f),
            bl=r6(r.BL), fl=r6(r.FL_ghosh), cw=r.tipo_CW, cwa=r6(r.CW_atras), cwd=r6(r.CW_adelante), cv=r6(r.CV_atras),
            mI=r6(r.mult_I), md=r6(r.mult_directo), mi=r6(r.mult_indirecto), gh=r6(r.mult_ghosh),
            mII=r6(r.mult_II), ind=r6(r.inducido),
            zx=r6(r.m_dir), zci=r6(r.m_ci), mu=r6(r.m_tot),
            fem=r6(r.fem_rem), rur=r6(r.rur_rem), d1=r6(r.d1 / d1tot),
            W=[r6(r[c]) for c in W], ih=r6(hom.iloc[i]), im=r6(muj.iloc[i]),
        ))
    return rows


def hogares(p: str) -> dict:
    a = D.A[D.KE[p]]
    g = a["grupos"]
    C = a["C"]
    etiquetas = [F.BR_CLASE.get(x, x) for x in C.columns]
    comp = F.composicion(p)
    orden = comp.mean(axis=1).sort_values(ascending=False).index.tolist()
    K = a["Kmiy"]
    C0 = a["C0"]
    return dict(
        grupos=etiquetas,
        hogares=lst(g.hogares * (1e3 if g.hogares.sum() < 1e6 else 1)), cons=lst(C.sum() / C.values.sum()), cons0=lst(C0.sum() / C0.values.sum()),
        lab=lst(g.ingreso_laboral_cn / g.ingreso_laboral_cn.sum()), apc=lst(g.apc),
        mpi=lst(g.mult_prod_ingreso), K=[lst(K.iloc[i]) for i in range(K.shape[0])],
        comp=[dict(cat=c, v=lst(comp.loc[c])) for c in orden],
        ras=dict(it=D.RES[p]["ras_it"], err=r6(D.RES[p]["ras_err"]), pre=r6(D.RES[p]["ras_pre"]),
                 mueve=r6(D.RES[p]["ras_mueve"])),
    )


def empleo() -> dict:
    sec = {}
    for (p, an), d in D.SEC.groupby(["pais", "anio"]):
        sec[f"{p}|{int(an)}"] = [dict(c=c, n=D.nombre(p, c, a), E=r6(E), x=r6(x), l=r6(l), e=r6(e), m=r6(m),
                                      part=r6(pt), prio=int(pr == "sí"))
                                 for c, a, E, x, l, e, m, pt, pr in
                                 zip(d.codigo, d.actividad, d.E, d.x, d.l, d.e, d.m, d.part, d.prio)]
    panel = [dict(p=r.pais, a=int(r.anio), den=r6(r.den), num=r6(r.num), M=r6(r.M), n=int(r.n), prio=int(r.prio))
             for r in D.PMULT.itertuples()]
    prio, perfil, ocu, esc = {}, {}, {}, {}
    for p in PA:
        e = D.EMP[p]
        pr = e[e.prioritario].sort_values("e_total", ascending=False)
        prio[p] = [dict(n=r.nombre, mot=("Clave y empleo" if r.clave and r.top_empleo else "Clave" if r.clave else "Empleo"),
                        E=r6(r.empleo), l=r6(r.l_directo), e=r6(r.e_total), m=r6(r.multiplicador), muj=r6(r.mujeres),
                        asal=r6(r.asalariados), alta=r6(r.nivel_alta), media=r6(r.nivel_media), baja=r6(r.nivel_baja))
                   for r in pr.itertuples()]
        perfil[p] = {}
        for k, flag in (("prio", True), ("resto", False)):
            g = e[e.prioritario == flag]
            w = g.empleo
            perfil[p][k] = {c: r6((g[c] * w).sum() / w.sum()) for c in ("mujeres", "asalariados", "nivel_alta", "nivel_media",
                                                                       "nivel_baja")} | {"E": r6(w.sum()), "n": int(len(g))}
        o = D.OCU[p].head(10)
        ocu[p] = [dict(n=D.corta_ocup(r.nombre), prio=r6(r.p_prio), resto=r6(r.p_resto)) for r in o.itertuples()]
        f, t = D.escala_l(p)
        esc[p] = dict(f=f, t=t)
    return dict(sec=sec, panel=panel, prio=prio, perfil=perfil, ocu=ocu, esc=esc)


def resumen() -> dict:
    out = {}
    for p in PA:
        r = D.RES[p]
        out[p] = dict(
            anio=r["anio"], n=r["n"], n_rel=r["n_rel"], top10_pib=r6(r["top10_pib"]), top10_exp=r6(r["top10_exp"]),
            x_vbp=r6(r["x_vbp"]), imp_ci=r6(r["imp_ci"]), cont_imp=r6(r["cont_imp"]), d1_vab=r6(r["d1_vab"]),
            mI=r6(r["mI"]), mdir=r6(r["mdir"]), mind=r6(r["mind"]), gh=r6(r["gh"]), gh_max=r6(r["gh_max"]),
            mII=r6(r["mII"]), ind=r6(r["ind"]), ratio=r6(r["ratio"]), radio=r6(r["radio"]),
            ingI=r6(r["ingI"]), ingII=r6(r["ingII"]),
            n_tipo=r["n_tipo"], pib_tipo={k: r6(v) for k, v in r["pib_tipo"].items()},
            exp_tipo={k: r6(v) for k, v in r["exp_tipo"].items()},
            fem_rem=r6(r["fem_rem"]), rur_rem=r6(r["rur_rem"]), fem_emp=r6(r["fem_emp"]), asal=r6(r["asal"]),
            d10_d1=r6(r["d10_d1"]), wcols=[c[2:] for c in D.EST[p].columns if c.startswith("W_")],
        )
    return out


def construir() -> dict:
    return dict(
        meta=dict(fecha=FECHA, paises=PA, grupos=GRUPOS, color=COLOR, gcol=dict(zip(GRUPOS, QCOL)), anio=D.ANIO,
                  foco=D.FOCO, moneda=D.MONEDA, unidad=D.UNIDAD, enc_gasto=D.ENC_GASTO, enc_empleo=D.ENC_EMPLEO,
                  enc_foco=D.ENC_EMPLEO_FOCO, decil=DECIL),
        res=resumen(),
        act={p: actividades(p) for p in PA},
        hog={p: hogares(p) for p in DECIL},
        emp=empleo(),
    )


# ═══════════════════════════════════════════ controles ═══════════════════════════════════════════

def controles(d: dict) -> list[str]:
    """Recalcula desde el JSON lo que publica el informe. Falla si algo no coincide (tolerancia de redondeo)."""
    ok = []

    def igual(a, b, tol=1e-4, que=""):
        assert a is not None and b is not None and abs(a - b) <= tol * max(1, abs(b)), f"{que}: {a} ≠ {b}"

    for p in PA:
        A = [r for r in d["act"][p] if r["r"]]
        R = D.RES[p]
        assert len(d["act"][p]) == R["n"] and len(A) == R["n_rel"], p
        igual(np.mean([r["mI"] for r in A]), R["mI"], que=f"{p} mI")
        igual(np.mean([r["gh"] for r in A]), R["gh"], que=f"{p} Ghosh")
        igual(np.mean([r["mII"] for r in A]), R["mII"], que=f"{p} tipo II")
        igual(sum(sorted((r["pib"] for r in A), reverse=True)[:10]), R["top10_pib"], que=f"{p} top10 PIB")
        igual(sum(sorted((r["exp"] for r in A), reverse=True)[:10]), R["top10_exp"], que=f"{p} top10 exp")
        for q in GRUPOS:
            assert sum(r["g"] == q for r in A) == R["n_tipo"][q], (p, q)
            igual(sum(r["pib"] for r in A if r["g"] == q) / sum(r["pib"] for r in A), R["pib_tipo"][q], que=f"{p} PIB {q}")
            # tipología recalculada desde BL y FL (Ghosh)
            for r in A:
                g = ("Clave" if r["bl"] >= 1 and r["fl"] >= 1 else "Impulsor" if r["bl"] >= 1 else
                     "Base" if r["fl"] >= 1 else "Independiente")
                assert g == r["g"], (p, r["n"], g, r["g"])
        w = np.array([r["W"] for r in d["act"][p]], dtype=float)
        fem = [i for i, c in enumerate(d["res"][p]["wcols"]) if c.startswith("Mujer")]
        igual(w[:, fem].sum() / w.sum(), R["fem_rem"], que=f"{p} mujeres")
        mu = sum(r["mu"] * r["f"] for r in d["act"][p]) / sum(r["f"] for r in d["act"][p])
        igual(mu, R["cont_imp"], tol=2e-4, que=f"{p} contenido importado")
    ok.append("estructura, tipología, multiplicadores, sexo e importados cierran con el informe en los cinco países")
    for p in DECIL:
        h = d["hog"][p]
        igual(sum(h["cons"]), 1, que=f"{p} consumo")
        if len(h["cons"]) > 1:
            igual(h["cons"][-1] / h["cons"][0], D.RES[p]["d10_d1"], que=f"{p} D10/D1")
    ok.append("consumo por grupo de ingreso cierra y reproduce D10/D1")
    for r in d["emp"]["panel"]:
        s = d["emp"]["sec"][f"{r['p']}|{r['a']}"]
        den = sum(x["E"] for x in s)
        num = sum(x["E"] * x["m"] for x in s if x["m"] is not None)
        igual(den, r["den"], tol=1e-5, que=f"{r['p']} {r['a']} denominador")
        igual(num / den, r["M"], tol=1e-5, que=f"{r['p']} {r['a']} multiplicador")
        igual(sum(x["part"] for x in s), 1, tol=1e-5, que=f"{r['p']} {r['a']} partes")
    assert len(d["emp"]["panel"]) == 35
    ok.append("los 35 país-año del multiplicador de empleo cierran: numerador / denominador = multiplicador")
    for p in PA:
        foco = next(r for r in d["emp"]["panel"] if r["p"] == p and r["a"] == D.FOCO[p])
        igual(foco["M"], float(D.PMULT[(D.PMULT.pais == p) & (D.PMULT.anio == D.FOCO[p])].M.iloc[0]), que=p)
        assert len(d["emp"]["prio"][p]) == int(D.EMP[p].prioritario.sum()), p
    ok.append("sectores prioritarios y año foco coinciden con el capítulo de empleo")
    return ok


# ═══════════════════════════════════════════ página ═══════════════════════════════════════════

HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>Actividad 2 · Estructura productiva de cinco países</title>
<style>
:root {
  --az: #036BAA; --mar: #023E66; --cie: #6FB8E0; --pal: #E8F1F8; --nar: #E08A1E; --gri: #5F7080; --txt: #1B2733;
  --bg: #F6F8FA; --panel: #FFFFFF; --rule: #D9E1E8; --grid: #E6ECF1; --axis: #B7C3CE; --soft: #F3F7FA;
  --f-head: Calibri, "Segoe UI", Carlito, system-ui, sans-serif; --f-body: Cambria, Georgia, "Times New Roman", serif;
  --f-data: Calibri, "Segoe UI", system-ui, sans-serif;
}
* { box-sizing: border-box }
html { scroll-behavior: smooth }
body { margin: 0; background: var(--bg); color: var(--txt); font: 15px/1.55 var(--f-body) }
header.portada { background: var(--mar); color: #fff }
header.portada .in { max-width: 1240px; margin: 0 auto; padding: 26px 24px 22px; display: grid; grid-template-columns: 1fr auto; gap: 24px; align-items: end }
header.portada .eyebrow { font: 600 12px var(--f-head); letter-spacing: .1em; text-transform: uppercase; color: var(--cie) }
header.portada h1 { font: 700 clamp(24px, 3.2vw, 34px)/1.15 var(--f-head); margin: 6px 0 6px; text-wrap: balance }
header.portada p { margin: 0; font: 15px/1.45 var(--f-head); color: #D5E6F3; max-width: 70ch }
header.portada .fecha { font: 13px var(--f-head); color: #A9C9E2; text-align: right; white-space: nowrap }
.motivo { display: grid; grid-template-columns: repeat(6, 11px); gap: 3px; margin-bottom: 10px; justify-content: end }
.motivo i { width: 11px; height: 11px; border-radius: 2px; background: #2C6E9E }
.motivo i.o { background: var(--nar) } .motivo i.c { background: var(--cie) }
nav.barra { position: sticky; top: 0; z-index: 20; background: var(--panel); border-bottom: 1px solid var(--rule); box-shadow: 0 1px 0 rgba(2,62,102,.04) }
nav.barra .in { max-width: 1240px; margin: 0 auto; padding: 0 24px; display: flex; gap: 2px; overflow-x: auto; scrollbar-width: thin }
nav.barra button { font: 600 14px var(--f-head); color: var(--gri); background: none; border: 0; border-bottom: 3px solid transparent; padding: 13px 13px 10px; cursor: pointer; white-space: nowrap }
nav.barra button:hover { color: var(--mar) }
nav.barra button[aria-selected="true"] { color: var(--mar); border-bottom-color: var(--az) }
nav.barra button:focus-visible, .pills button:focus-visible, .chips button:focus-visible, th button:focus-visible { outline: 2px solid var(--az); outline-offset: 2px }
main { max-width: 1240px; margin: 0 auto; padding: 22px 24px 64px }
.controles { display: flex; flex-wrap: wrap; gap: 14px 22px; align-items: center; margin: 0 0 18px; padding: 12px 16px; background: var(--panel); border: 1px solid var(--rule); border-radius: 8px }
.controles .et { font: 600 12px var(--f-head); color: var(--gri); text-transform: uppercase; letter-spacing: .06em; margin-right: 8px }
.pills, .chips { display: inline-flex; flex-wrap: wrap; gap: 6px; vertical-align: middle }
.pills button, .chips button { font: 600 13.5px var(--f-head); border: 1px solid var(--rule); background: var(--panel); color: var(--txt); padding: 5px 13px; border-radius: 999px; cursor: pointer; display: inline-flex; align-items: center; gap: 7px }
.pills button .pt, .chips button .pt { width: 9px; height: 9px; border-radius: 50% }
.pills button[aria-pressed="true"] { background: var(--mar); border-color: var(--mar); color: #fff }
.chips button[aria-pressed="false"] { color: var(--gri); background: var(--soft) }
.chips button[aria-pressed="false"] .pt { opacity: .35 }
select { font: 600 13.5px var(--f-head); color: var(--txt); border: 1px solid var(--rule); border-radius: 6px; padding: 5px 8px; background: var(--panel) }
input[type=search] { font: 14px var(--f-head); border: 1px solid var(--rule); border-radius: 6px; padding: 6px 10px; min-width: 220px; background: var(--panel); color: var(--txt) }
label.chk { font: 13.5px var(--f-head); display: inline-flex; gap: 6px; align-items: center; cursor: pointer }
section.vista { display: none } section.vista.activa { display: block }
h2 { font: 700 26px/1.2 var(--f-head); color: var(--mar); margin: 6px 0 4px; padding-bottom: 8px; border-bottom: 1px solid var(--az) }
h3 { font: 700 18px/1.3 var(--f-head); color: var(--mar); margin: 30px 0 6px }
h3 .n { color: var(--az); margin-right: 8px }
p { max-width: 80ch; margin: 8px 0 }
.lede { font-size: 15.5px }
.nota { font: 12.5px/1.45 var(--f-head); color: var(--gri); margin: 6px 0 0; max-width: 100ch }
.recuadro { background: var(--pal); border-radius: 8px; padding: 14px 18px; margin: 14px 0; max-width: 92ch }
.recuadro b { color: var(--mar) }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 14px 0 }
.kpi { background: var(--panel); border: 1px solid var(--rule); border-radius: 8px; padding: 12px 14px }
.kpi .v { font: 700 25px/1.1 var(--f-head); color: var(--mar); font-variant-numeric: tabular-nums }
.kpi .l { font: 13px/1.35 var(--f-head); color: var(--gri); margin-top: 4px }
.grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); gap: 16px }
@media (max-width: 560px) { .grid2 { grid-template-columns: minmax(0, 1fr) } input[type=search] { min-width: 0; width: 100% } }
.tarjeta { background: var(--panel); border: 1px solid var(--rule); border-radius: 8px; padding: 14px 16px 10px; margin: 12px 0; min-width: 0 }
.tarjeta .tit { font: 700 14.5px/1.3 var(--f-head); color: var(--mar); margin: 0 0 2px }
.tarjeta .sub { font: 12.5px var(--f-head); color: var(--gri); margin: 0 0 6px }
.leyenda { display: flex; flex-wrap: wrap; gap: 4px 16px; font: 12.5px var(--f-head); color: var(--txt); margin: 4px 0 6px }
.leyenda span { display: inline-flex; align-items: center; gap: 6px }
.leyenda i { width: 11px; height: 11px; border-radius: 3px; display: inline-block }
svg { display: block; width: 100%; height: auto; overflow: visible }
svg text { font-family: var(--f-data); fill: var(--txt) }
svg .ax text { fill: var(--gri); font-size: 11px }
svg .ax line, svg .ax path { stroke: var(--axis) }
svg .gr line { stroke: var(--grid) }
.tbl { overflow: auto; border: 1px solid var(--rule); border-radius: 8px; background: var(--panel); margin: 10px 0 }
.tbl.alto { max-height: 560px }
table { border-collapse: collapse; width: 100%; font: 13.5px/1.35 var(--f-head) }
caption { text-align: left; font: 700 14px var(--f-head); color: var(--mar); padding: 10px 12px 2px; caption-side: top }
caption .az { color: var(--az) }
th, td { padding: 6px 10px; border-bottom: 1px solid var(--grid); text-align: left; vertical-align: top }
thead th { position: sticky; top: 0; background: var(--soft); color: var(--mar); font-weight: 700; font-size: 12.5px; border-bottom: 1px solid var(--axis); z-index: 1 }
th button { all: unset; cursor: pointer; display: inline-flex; gap: 4px; align-items: center }
th button .fl { color: var(--axis); font-size: 10px }
th[aria-sort="ascending"] .fl, th[aria-sort="descending"] .fl { color: var(--az) }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap }
tbody tr:hover { background: #F7FAFC }
tr.sub td { font-weight: 700; color: var(--mar); background: var(--soft) }
tr.tot td { font-weight: 700; border-top: 1px solid var(--axis) }
td .tag { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap }
td .tag i { width: 9px; height: 9px; border-radius: 50% }
td .barra { display: inline-block; height: 7px; border-radius: 2px; vertical-align: middle; margin-right: 6px; background: var(--cie) }
.acciones { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; margin: 10px 0 0 }
.acciones .cuenta { font: 13px var(--f-head); color: var(--gri) }
button.csv { font: 600 13px var(--f-head); border: 1px solid var(--az); color: var(--az); background: var(--panel); border-radius: 6px; padding: 5px 12px; cursor: pointer }
button.csv:hover { background: var(--pal) }
.formula { font: 16px/1.9 Cambria, "Cambria Math", Georgia, serif; background: var(--panel); border: 1px solid var(--rule); border-radius: 8px; padding: 12px 16px; margin: 10px 0; overflow-x: auto; white-space: nowrap }
.formula var, .ec var { font-style: italic } .formula b, .ec b { font-weight: 700; font-style: normal }
.formula .eq { color: var(--gri); float: right; font: 13px var(--f-head); margin-left: 24px }
.fr { display: inline-flex; flex-direction: column; vertical-align: middle; text-align: center; margin: 0 2px }
.fr > span:first-child { border-bottom: 1px solid var(--txt); padding: 0 3px }
.fr > span:last-child { padding: 0 3px }
#tip { position: fixed; z-index: 50; pointer-events: none; background: var(--mar); color: #fff; font: 12.5px/1.4 var(--f-head); padding: 8px 10px; border-radius: 6px; max-width: 320px; box-shadow: 0 4px 14px rgba(2,30,50,.25); opacity: 0; transition: opacity .08s }
#tip b { color: #fff } #tip .t { color: var(--cie); font-weight: 700; display: block; margin-bottom: 2px }
footer { max-width: 1240px; margin: 0 auto; padding: 18px 24px 40px; font: 12.5px/1.5 var(--f-head); color: var(--gri); border-top: 1px solid var(--rule) }
.vacio { font: 14px var(--f-head); color: var(--gri); padding: 18px; text-align: center }
@media print { nav.barra, .controles, .acciones { display: none } section.vista { display: block !important; break-before: page } .tbl.alto { max-height: none } }
</style>
</head>
<body>
<header class="portada"><div class="in">
  <div>
    <div class="eyebrow">Actividad 2 · Informe interactivo</div>
    <h1>Análisis económico y social de la estructura productiva</h1>
    <p>Estructura productiva, remuneraciones por sexo, hogares por decil, multiplicadores y empleo en Argentina, Brasil, Colombia, México y Uruguay.</p>
  </div>
  <div><div class="motivo" aria-hidden="true"></div><div class="fecha" id="fecha"></div></div>
</div></header>
<nav class="barra" aria-label="Secciones"><div class="in" role="tablist" id="tabs"></div></nav>
<main>
  <div class="controles" id="ctl-pais"><span><span class="et">País</span><span class="pills" id="pills"></span></span><span id="ctl-extra"></span></div>
  <section class="vista" id="v-resumen" role="tabpanel"></section>
  <section class="vista" id="v-estructura" role="tabpanel"></section>
  <section class="vista" id="v-encadenamientos" role="tabpanel"></section>
  <section class="vista" id="v-importados" role="tabpanel"></section>
  <section class="vista" id="v-sexo" role="tabpanel"></section>
  <section class="vista" id="v-hogares" role="tabpanel"></section>
  <section class="vista" id="v-multiplicadores" role="tabpanel"></section>
  <section class="vista" id="v-empleo" role="tabpanel"></section>
  <section class="vista" id="v-metodo" role="tabpanel"></section>
</main>
<footer id="pie"></footer>
<div id="tip" role="status" aria-live="polite"></div>
<script id="datos" type="application/json">__DATOS__</script>
<script>
"use strict";
window.__errores = [];
window.addEventListener("error", e => { window.__errores.push(String(e.message)); document.body.setAttribute("data-errores", window.__errores.length); });
const DATA = JSON.parse(document.getElementById("datos").textContent);
const M = DATA.meta, PA = M.paises, GR = M.grupos;
const CWN = { "Manufactura intermedia": "Manufactura intermedia", "Manufactura final": "Manufactura final", "Primario intermedio": "Primaria intermedia", "Primario final": "Primaria final" };
const GPL = { Clave: "Clave", Impulsor: "Impulsores", Base: "Base", Independiente: "Independientes" };
const ST = { pais: "Colombia", vista: "resumen", grupos: new Set(GR), rel: true, q: "", anio: {} };
PA.forEach(p => ST.anio[p] = M.foco[p]);

/* ───────────── formato (coma decimal, punto de miles) ───────────── */
const NF = {};
function fmt(v, d = 2) {
  if (v === null || v === undefined || !isFinite(v)) return "–";
  const k = d; if (!NF[k]) NF[k] = new Intl.NumberFormat("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d });
  const s = NF[k].format(v); return s === "-0" || /^-0,0*$/.test(s) ? s.slice(1) : s;
}
function sci(v) { const e = Math.floor(Math.log10(v)), m = v / Math.pow(10, e); return `${fmt(m, 0)}\u202f·\u202f10<sup>−${-e}</sup>`; }
const pcs = v => (v !== null && isFinite(v) && Math.abs(v) < 0.001) ? pc(v, 2) : pc(v, 1);
const pc = (v, d = 1) => (v === null || v === undefined || !isFinite(v)) ? "–" : fmt(100 * v, d) + "\u202f%";
const mill = v => fmt(v / 1e6, 2);
const miles = v => fmt(v / 1e3, 0);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const el = (tag, attrs = {}, html = "") => { const e = document.createElement(tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (html) e.innerHTML = html; return e; };
const sum = a => a.reduce((s, x) => s + (x || 0), 0);
const mean = a => a.length ? sum(a) / a.length : NaN;
const median = a => { const s = a.filter(x => x !== null && isFinite(x)).sort((x, y) => x - y); const n = s.length; return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : NaN; };
const wmean = (a, v, w) => sum(a.map(r => r[v] * r[w])) / sum(a.map(r => r[w]));
const gtag = g => `<span class="tag"><i style="background:${M.gcol[g]}"></i>${g}</span>`;
const ptag = p => `<span class="tag"><i style="background:${M.color[p]}"></i>${p}</span>`;
const rel = p => DATA.act[p].filter(r => r.r);

/* ───────────── tooltip ───────────── */
const TIP = document.getElementById("tip");
function tipOn(ev, html) { TIP.innerHTML = html; TIP.style.opacity = 1; tipMove(ev); }
function tipMove(ev) { const w = TIP.offsetWidth, h = TIP.offsetHeight; let x = ev.clientX + 14, y = ev.clientY + 14; if (x + w > innerWidth - 8) x = ev.clientX - w - 14; if (y + h > innerHeight - 8) y = ev.clientY - h - 14; TIP.style.left = x + "px"; TIP.style.top = y + "px"; }
function tipOff() { TIP.style.opacity = 0; }
function bindTip(node, html) { node.addEventListener("mouseenter", e => tipOn(e, html)); node.addEventListener("mousemove", tipMove); node.addEventListener("mouseleave", tipOff); node.addEventListener("focus", e => { const b = node.getBoundingClientRect(); tipOn({ clientX: b.right, clientY: b.top }, html); }); node.addEventListener("blur", tipOff); }

/* ───────────── SVG ───────────── */
const NS = "http://www.w3.org/2000/svg";
function S(tag, a = {}, parent) { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); if (parent) parent.appendChild(e); return e; }
function svgBox(w, h, label) { const s = S("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": label, style: `max-width:${Math.round(w * 1.25)}px` }); return s; }
function ticks(lo, hi, n = 5) { const span = hi - lo || 1, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0))); const st = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= step0); const t = []; for (let v = Math.ceil(lo / st) * st; v <= hi + 1e-9; v += st) t.push(+v.toFixed(10)); return { t, st }; }
const dec = st => st >= 1 ? 0 : st >= 0.1 ? 1 : 2;

function scatter(o) {
  const W = o.w || 560, H = o.h || 380, m = { l: 52, r: 14, t: 14, b: 42 };
  const s = svgBox(W, H, o.label);
  const xs = o.pts.map(p => p.x), ys = o.pts.map(p => p.y);
  let x0 = o.xmin ?? Math.min(...xs), x1 = o.xmax ?? Math.max(...xs), y0 = o.ymin ?? Math.min(...ys), y1 = o.ymax ?? Math.max(...ys);
  const px = (x1 - x0) * 0.05 || 0.1, py = (y1 - y0) * 0.06 || 0.1; x0 -= px; x1 += px; y0 -= py; y1 += py;
  const X = v => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r), Y = v => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b);
  const g = S("g", { class: "gr" }, s), ax = S("g", { class: "ax" }, s);
  const tx = ticks(x0, x1), ty = ticks(y0, y1);
  tx.t.forEach(v => { S("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b }, g); const t = S("text", { x: X(v), y: H - m.b + 16, "text-anchor": "middle" }, ax); t.textContent = fmt(v, dec(tx.st)); });
  ty.t.forEach(v => { S("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }, g); const t = S("text", { x: m.l - 7, y: Y(v) + 4, "text-anchor": "end" }, ax); t.textContent = fmt(v, dec(ty.st)); });
  const tl = S("text", { x: (m.l + W - m.r) / 2, y: H - 6, "text-anchor": "middle", style: "font-size:12px;fill:var(--gri)" }, ax); tl.textContent = o.xlab;
  const yl = S("text", { x: 12, y: (m.t + H - m.b) / 2, transform: `rotate(-90 12 ${(m.t + H - m.b) / 2})`, "text-anchor": "middle", style: "font-size:12px;fill:var(--gri)" }, ax); yl.textContent = o.ylab;
  if (o.xline !== undefined) S("line", { x1: X(o.xline), x2: X(o.xline), y1: m.t, y2: H - m.b, stroke: "var(--gri)", "stroke-dasharray": "4 3", "stroke-width": 1 }, s);
  if (o.yline !== undefined) S("line", { x1: m.l, x2: W - m.r, y1: Y(o.yline), y2: Y(o.yline), stroke: "var(--gri)", "stroke-dasharray": "4 3", "stroke-width": 1 }, s);
  if (o.diag) S("line", { x1: X(Math.max(x0, y0)), y1: Y(Math.max(x0, y0)), x2: X(Math.min(x1, y1)), y2: Y(Math.min(x1, y1)), stroke: "var(--axis)", "stroke-dasharray": "4 3" }, s);
  const rmax = Math.max(...o.pts.map(p => p.r || 0)) || 1;
  [...o.pts].sort((a, b) => (b.r || 0) - (a.r || 0)).forEach(p => {
    const r = o.rfix || 3.5 + 11 * Math.sqrt((p.r || 0) / rmax);
    const c = S("circle", { cx: X(p.x), cy: Y(p.y), r, fill: p.color, "fill-opacity": .78, stroke: "#fff", "stroke-width": 1.2, tabindex: 0 }, s);
    bindTip(c, p.tip);
  });
  /* etiquetas sin choques: prueba cuatro posiciones y usa la primera libre */
  const cajas = [];
  const choca = b => cajas.some(c => b.x < c.x + c.w && b.x + b.w > c.x && b.y < c.y + c.h && b.y + b.h > c.y) || b.x < m.l || b.x + b.w > W - 2 || b.y < 0;
  (o.labels || []).forEach(p => {
    const w = 6.2 * p.n.length, h = 13, cx = X(p.x), cy = Y(p.y);
    const op = [[cx + 9, cy - 16], [cx + 9, cy + 4], [cx - 9 - w, cy - 16], [cx - 9 - w, cy + 4], [cx - w / 2, cy - 30], [cx - w / 2, cy + 18]];
    const b = op.map(([x, y]) => ({ x, y, w, h })).find(b => !choca(b));
    if (!b) return;
    cajas.push(b);
    const t = S("text", { x: b.x, y: b.y + 10, style: "font-size:11px;font-weight:600;paint-order:stroke;stroke:#fff;stroke-width:3px" }, s); t.textContent = p.n;
  });
  return s;
}

function hbars(o) {
  /* barras horizontales agrupadas: o.cats [{n, v:[...]}], o.series [{n, color}] */
  const W = o.w || 560, rowH = o.rowH || (o.series.length > 1 ? 10 * o.series.length + 12 : 22), m = { l: o.ml || 210, r: 48, t: 6, b: 24 };
  const H = m.t + m.b + rowH * o.cats.length, s = svgBox(W, H, o.label);
  const vmax = o.max || Math.max(...o.cats.flatMap(c => c.v.map(x => x || 0))) * 1.08 || 1;
  const X = v => m.l + v / vmax * (W - m.l - m.r);
  const g = S("g", { class: "gr" }, s), ax = S("g", { class: "ax" }, s), tk = ticks(0, vmax, 4);
  if (o.entero) tk.t = tk.t.filter(v => Number.isInteger(v));
  const vf = v => o.pct ? pc(v, v < 0.1 ? 1 : 0) : o.entero ? fmt(v, 0) : fmt(v, 2);
  tk.t.forEach(v => { S("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b }, g); const t = S("text", { x: X(v), y: H - m.b + 15, "text-anchor": "middle" }, ax); t.textContent = o.pct ? fmt(100 * v, 0) + "\u202f%" : fmt(v, o.entero ? 0 : dec(tk.st)); });
  const bh = (rowH - 8) / o.series.length;
  o.cats.forEach((c, i) => {
    const y = m.t + i * rowH;
    const lab = S("text", { x: m.l - 8, y: y + rowH / 2 + 4, "text-anchor": "end", style: "font-size:12px" }, s); lab.textContent = c.n.length > 34 ? c.n.slice(0, 33) + "…" : c.n;
    if (c.n.length > 34) { const tt = S("title", {}, lab); tt.textContent = c.n; }
    c.v.forEach((v, k) => {
      const yy = y + 4 + k * bh, w = Math.max(0, X(v || 0) - m.l);
      const r = S("rect", { x: m.l, y: yy, width: w, height: bh - 2, rx: 2, fill: o.series[k].color, tabindex: 0 }, s);
      bindTip(r, `<span class="t">${esc(c.n)}</span>${esc(o.series[k].n)}: <b>${o.pct ? pc(v, 1) : o.entero ? fmt(v, 0) : fmt(v, 2)}</b>`);
      if (o.values !== false) { const t = S("text", { x: m.l + w + 4, y: yy + bh / 2 + 3.5, style: "font-size:10.5px;fill:var(--gri)" }, s); t.textContent = vf(v); }
    });
  });
  return s;
}

function stacked(o) {
  /* barras 100 % apiladas: o.rows [{n, v:[...]}], o.series [{n,color}] */
  const W = o.w || 620, rowH = 30, m = { l: o.ml || 120, r: 12, t: 4, b: 24 };
  const H = m.t + m.b + rowH * o.rows.length, s = svgBox(W, H, o.label);
  const X = v => m.l + v * (W - m.l - m.r);
  const g = S("g", { class: "gr" }, s), ax = S("g", { class: "ax" }, s);
  [0, .25, .5, .75, 1].forEach(v => { S("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b }, g); const t = S("text", { x: X(v), y: H - m.b + 15, "text-anchor": "middle" }, ax); t.textContent = fmt(100 * v, 0) + "\u202f%"; });
  o.rows.forEach((r, i) => {
    const y = m.t + i * rowH + 5, tot = sum(r.v) || 1; let acc = 0;
    const lab = S("text", { x: m.l - 8, y: y + 14, "text-anchor": "end", style: "font-size:12px;font-weight:600" }, s); lab.textContent = r.n;
    r.v.forEach((v, k) => {
      const f = (v || 0) / tot, x = X(acc), w = Math.max(0, X(acc + f) - x - (f > 0 ? 1.5 : 0));
      const rc = S("rect", { x, y, width: w, height: rowH - 10, fill: o.series[k].color, tabindex: 0 }, s);
      bindTip(rc, `<span class="t">${esc(r.n)}</span>${esc(o.series[k].n)}: <b>${pc(f, 1)}</b>`);
      if (f >= 0.07) { const t = S("text", { x: x + w / 2, y: y + 14, "text-anchor": "middle", style: `font-size:11px;font-weight:600;fill:${o.series[k].ink || "#fff"}` }, s); t.textContent = fmt(100 * f, 0); }
      acc += f;
    });
  });
  return s;
}

function lines(o) {
  /* o.x: categorías o años; o.series [{n,color,v:[...], marks:[idx]}] */
  const W = o.w || 620, H = o.h || 300, m = { l: 48, r: 18, t: 12, b: 34 };
  const s = svgBox(W, H, o.label);
  const all = o.series.flatMap(r => r.v).filter(v => v !== null && isFinite(v));
  let y0 = o.ymin ?? Math.min(...all), y1 = o.ymax ?? Math.max(...all); const pad = (y1 - y0) * 0.08 || 0.05; y0 -= pad; y1 += pad;
  const num = typeof o.x[0] === "number", xv = num ? o.x : o.x.map((_, i) => i);
  const xa = Math.min(...xv), xb = Math.max(...xv);
  const X = v => m.l + (xb === xa ? 0.5 : (v - xa) / (xb - xa)) * (W - m.l - m.r), Y = v => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b);
  const g = S("g", { class: "gr" }, s), ax = S("g", { class: "ax" }, s), ty = ticks(y0, y1, 5);
  ty.t.forEach(v => { S("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v) }, g); const t = S("text", { x: m.l - 7, y: Y(v) + 4, "text-anchor": "end" }, ax); t.textContent = o.pct ? fmt(100 * v, 0) + "\u202f%" : fmt(v, dec(ty.st)); });
  if (num) { const st = Math.max(1, Math.ceil((xb - xa) / 8)); for (let v = Math.ceil(xa / st) * st; v <= xb; v += st) { const t = S("text", { x: X(v), y: H - m.b + 17, "text-anchor": "middle" }, ax); t.textContent = v; } }
  else o.x.forEach((x, i) => { const t = S("text", { x: X(xv[i]), y: H - m.b + 17, "text-anchor": "middle" }, ax); t.textContent = x; });
  if (o.yline !== undefined) S("line", { x1: m.l, x2: W - m.r, y1: Y(o.yline), y2: Y(o.yline), stroke: "var(--gri)", "stroke-dasharray": "4 3" }, s);
  o.series.forEach(r => {
    let d = "", pen = false;
    r.v.forEach((v, i) => { if (v === null || !isFinite(v)) { if (!o.unir) pen = false; return; } d +=(pen ? "L" : "M") + X(xv[i]).toFixed(1) + "," + Y(v).toFixed(1); pen = true; });
    S("path", { d, fill: "none", stroke: r.color, "stroke-width": 2, "stroke-linejoin": "round" }, s);
    r.v.forEach((v, i) => {
      if (v === null || !isFinite(v)) return;
      const big = r.marks && r.marks.includes(i);
      const c = S("circle", { cx: X(xv[i]), cy: Y(v), r: big ? 5.5 : 3.6, fill: big ? "#fff" : r.color, stroke: r.color, "stroke-width": big ? 2.4 : 1.2, tabindex: 0 }, s);
      bindTip(c, `<span class="t">${esc(r.n)} · ${o.x[i]}</span>${esc(o.ylab || "")}: <b>${o.pct ? pc(v, 1) : fmt(v, o.d ?? 2)}</b>${r.extra ? r.extra[i] : ""}`);
    });
  });
  return s;
}

function heat(o) {
  const n = o.rows.length, c = 34, m = { l: 44, t: 26 }, W = m.l + c * n + 8, H = m.t + c * n + 8, s = svgBox(W, H, o.label);
  const all = o.rows.flat(), lo = Math.min(...all), hi = Math.max(...all);
  const col = v => { const t = (v - lo) / (hi - lo || 1); const a = [232, 241, 248], b = [2, 62, 102]; return `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * t)).join(",")})`; };
  o.lab.forEach((l, i) => { const t = S("text", { x: m.l + i * c + c / 2, y: m.t - 8, "text-anchor": "middle", style: "font-size:10.5px;fill:var(--gri)" }, s); t.textContent = l; const u = S("text", { x: m.l - 6, y: m.t + i * c + c / 2 + 4, "text-anchor": "end", style: "font-size:10.5px;fill:var(--gri)" }, s); u.textContent = l; });
  o.rows.forEach((r, i) => r.forEach((v, j) => {
    const t = (v - lo) / (hi - lo || 1);
    const rc = S("rect", { x: m.l + j * c, y: m.t + i * c, width: c - 2, height: c - 2, rx: 3, fill: col(v), tabindex: 0 }, s);
    bindTip(rc, `<span class="t">${o.lab[i]} ← ${o.lab[j]}</span>Ingreso que recibe ${o.lab[i]} cuando ${o.lab[j]} recibe una unidad y la gasta: <b>${fmt(v, 3)}</b>`);
    const tx = S("text", { x: m.l + j * c + (c - 2) / 2, y: m.t + i * c + c / 2 + 3, "text-anchor": "middle", style: `font-size:9.5px;fill:${t > .55 ? "#fff" : "var(--txt)"}` }, s); tx.textContent = fmt(v, 2);
  }));
  return s;
}

function leyenda(items) { return `<div class="leyenda">${items.map(i => `<span><i style="background:${i.color}"></i>${esc(i.n)}</span>`).join("")}</div>`; }
function tarjeta(tit, sub, node, extra = "") { const d = el("div", { class: "tarjeta" }); d.innerHTML = `<p class="tit">${tit}</p>${sub ? `<p class="sub">${sub}</p>` : ""}${extra}`; if (node) d.appendChild(node); return d; }

/* ───────────── tablas con orden, búsqueda y CSV ───────────── */
function tabla(o) {
  /* o.cols [{k, h, f, n(numérica), w}], o.rows, o.caption, o.id, o.alto, o.csv (nombre), o.sort {k, dir} */
  const wrap = el("div"), box = el("div", { class: "tbl" + (o.alto ? " alto" : "") }), t = el("table");
  if (o.caption) t.appendChild(el("caption", {}, o.caption));
  const thead = el("thead"), tr = el("tr"); thead.appendChild(tr); t.appendChild(thead);
  const tb = el("tbody"); t.appendChild(tb);
  let sk = o.sort ? o.sort.k : null, sd = o.sort ? o.sort.dir : -1;
  o.cols.forEach(c => {
    const th = el("th", { class: c.n ? "n" : "", scope: "col" });
    if (o.ordenable === false || c.noSort) th.innerHTML = c.h;
    else { const b = el("button", { type: "button" }, `${c.h}<span class="fl">↕</span>`); b.addEventListener("click", () => { if (sk === c.k) sd = -sd; else { sk = c.k; sd = c.n ? -1 : 1; } pintar(); }); th.appendChild(b); }
    if (c.title) th.title = c.title;
    th.dataset.k = c.k; tr.appendChild(th);
  });
  function val(r, c) { return c.v ? c.v(r) : r[c.k]; }
  function pintar() {
    let rows = o.rows.filter(r => !r._cls); const fijas = o.rows.filter(r => r._cls);
    const csk = sk && o.cols.find(c => c.k === sk); if (csk) { const c = csk; rows.sort((a, b) => { const x = val(a, c), y = val(b, c); if (x === y) return 0; if (x === null || x === undefined || (typeof x === "number" && !isFinite(x))) return 1; if (y === null || y === undefined || (typeof y === "number" && !isFinite(y))) return -1; return (typeof x === "number" ? x - y : String(x).localeCompare(String(y), "es")) * sd; }); }
    tr.querySelectorAll("th").forEach(th => th.setAttribute("aria-sort", th.dataset.k === sk ? (sd > 0 ? "ascending" : "descending") : "none"));
    tr.querySelectorAll("th .fl").forEach(f => f.textContent = f.parentNode.parentNode.dataset.k === sk ? (sd > 0 ? "▲" : "▼") : "↕");
    const n = rows.length; rows = rows.concat(fijas);
    tb.innerHTML = n ? rows.map(r => `<tr class="${r._cls || ""}">${o.cols.map(c => `<td class="${c.n ? "n" : ""}">${c.f ? c.f(val(r, c), r) : esc(val(r, c) ?? "")}</td>`).join("")}</tr>`).join("")
      : `<tr><td colspan="${o.cols.length}" class="vacio">Ninguna actividad cumple los filtros.</td></tr>`;
    if (cuenta) cuenta.textContent = o.cuenta ? o.cuenta(n) : "";
    wrap._rows = rows;
  }
  box.appendChild(t); wrap.appendChild(box);
  let cuenta = null;
  if (o.csv) {
    const ac = el("div", { class: "acciones" }); cuenta = el("span", { class: "cuenta" }); const b = el("button", { class: "csv", type: "button" }, "Descargar CSV");
    b.addEventListener("click", () => descargar(o.csv, o.cols, wrap._rows, val)); ac.appendChild(cuenta); ac.appendChild(b); wrap.appendChild(ac);
  }
  if (o.nota) wrap.appendChild(el("p", { class: "nota" }, o.nota));
  pintar();
  return wrap;
}
function descargar(nombre, cols, rows, val) {
  const txt = c => String(c).replace(/<[^>]+>/g, "").replace(/&nbsp;|\u202f/g, " ");
  const cel = v => typeof v === "number" ? (isFinite(v) ? String(v).replace(".", ",") : "") : '"' + txt(v ?? "").replace(/"/g, '""') + '"';
  const lines = [cols.map(c => '"' + txt(c.csvh || c.h) + '"').join(";")].concat(rows.filter(r => !r._cls).map(r => cols.map(c => cel(c.csv ? c.csv(r) : val(r, c))).join(";")));
  const blob = new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const a = el("a", { href: URL.createObjectURL(blob), download: nombre + ".csv" }); document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}

/* ───────────── filtros comunes de actividades ───────────── */
function filtros(onchange) {
  const d = el("div", { class: "controles" });
  d.innerHTML = `<span><span class="et">Tipología</span><span class="chips"></span></span>
    <input type="search" placeholder="Buscar actividad…" aria-label="Buscar actividad" value="${esc(ST.q)}">
    <label class="chk"><input type="checkbox" ${ST.rel ? "checked" : ""}> Solo actividades relevantes (≥ 0,2 % de la producción)</label>`;
  const ch = d.querySelector(".chips");
  GR.forEach(g => { const b = el("button", { type: "button", "aria-pressed": ST.grupos.has(g) }, `<span class="pt" style="background:${M.gcol[g]}"></span>${GPL[g]}`); b.addEventListener("click", () => { if (ST.grupos.has(g)) { if (ST.grupos.size > 1) ST.grupos.delete(g); } else ST.grupos.add(g); onchange(); }); ch.appendChild(b); });
  const q = d.querySelector("input[type=search]"); q.addEventListener("input", () => { ST.q = q.value; onchange(true); });
  d.querySelector("input[type=checkbox]").addEventListener("change", e => { ST.rel = e.target.checked; onchange(); });
  return d;
}
const norm = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
function filtrar(p) { const q = norm(ST.q.trim()); return DATA.act[p].filter(r => (!ST.rel || r.r) && ST.grupos.has(r.g) && (!q || norm(r.n).includes(q) || norm(r.c).includes(q))); }

/* ───────────── vistas ───────────── */
const VISTAS = [
  ["resumen", "Resumen"], ["estructura", "PIB y exportaciones"], ["encadenamientos", "Encadenamientos"], ["importados", "Insumos importados"],
  ["sexo", "Remuneraciones por sexo"], ["hogares", "Hogares por decil"], ["multiplicadores", "Multiplicadores"], ["empleo", "Empleo"], ["metodo", "Método"]
];
const SIN_PAIS = new Set(["resumen", "metodo"]);

function cab(sec, n, tit, lede) { sec.innerHTML = `<h2>${tit}</h2>${lede ? `<p class="lede">${lede}</p>` : ""}`; }

function vResumen(sec) {
  cab(sec, "", "Resumen de los cinco países", "La Actividad 2 mira la estructura productiva de cada país con las matrices insumo-producto del proyecto: qué actividades sostienen el PIB y las exportaciones, cuáles están más encadenadas, cuánto dependen de insumos importados, quién recibe los salarios según su sexo, cómo gastan los hogares según su ingreso y cuánta producción y empleo mueve cada compra final. Elija una sección arriba; en cada una puede cambiar de país, filtrar por tipología, buscar actividades, ordenar las tablas y descargarlas.");
  const rows = PA.map(p => { const r = DATA.res[p], f = DATA.emp.panel.find(x => x.p === p && x.a === M.foco[p]); return { p, a: r.anio, n: r.n_rel, nt: r.n, cl: r.n_tipo.Clave, t10: r.top10_pib, imp: r.cont_imp, mI: r.mI, gh: r.gh, mII: r.mII, fem: r.fem_rem, d10: r.d10_d1, M: f.M, af: M.foco[p] }; });
  sec.appendChild(tabla({
    caption: "Indicadores principales de la Actividad 2, por país", ordenable: true, sort: null,
    cols: [{ k: "p", h: "País", f: v => ptag(v) }, { k: "a", h: "Año", n: 1, f: v => v }, { k: "n", h: "Activ.", n: 1, f: (v, r) => `${v} / ${r.nt}`, title: "Actividades relevantes / total" },
      { k: "cl", h: "Clave", n: 1, f: v => v }, { k: "t10", h: "Top 10 PIB", n: 1, f: v => pc(v, 0) }, { k: "imp", h: "Cont. imp.", title: "Contenido importado de la demanda final", n: 1, f: v => pc(v, 1) },
      { k: "mI", h: "Tipo I", title: "Multiplicador de Leontief tipo I", n: 1, f: v => fmt(v) }, { k: "gh", h: "Ghosh", n: 1, f: v => fmt(v) }, { k: "mII", h: "Tipo II", n: 1, f: v => fmt(v) },
      { k: "fem", h: "Mujeres", title: "Parte de las mujeres en la remuneración de los asalariados", n: 1, f: v => pc(v, 0) }, { k: "d10", h: "D10/D1", title: "Consumo del decil más rico sobre el del más pobre", n: 1, f: (v, r) => r.p === "Uruguay" ? "–" : fmt(v, 1) },
      { k: "M", h: "Empleo", title: "Multiplicador de empleo del país en su año foco", n: 1, f: v => fmt(v) }, { k: "af", h: "Año foco", n: 1, f: v => v }],
    rows, csv: "actividad2_resumen",
    nota: "Actividades: relevantes (al menos 0,2 % de la producción) sobre el total; sobre ellas se calculan conteos y promedios. Contenido importado: insumos importados directos e indirectos por unidad de demanda final, ponderado por la demanda final. Multiplicadores de producción: promedios simples de las actividades relevantes. Consumo D10/D1: consumo del decil más rico sobre el del más pobre (Brasil: clase de ingreso más alta sobre la más baja; Uruguay no tiene encuesta de gasto). Empleo: multiplicador del país en su año foco."
  }));
  const k = el("div", { class: "grid2" });
  k.appendChild(tarjeta("Multiplicadores de producción", "Leontief tipo I, Ghosh y tipo II (promedio de las actividades relevantes)",
    hbars({ cats: PA.map(p => ({ n: p, v: [DATA.res[p].mI, DATA.res[p].gh, DATA.res[p].mII] })), series: [{ n: "Leontief tipo I", color: "#036BAA" }, { n: "Ghosh", color: "#6FB8E0" }, { n: "Tipo II (con hogares)", color: "#E08A1E" }], ml: 90, label: "Multiplicadores por país" }),
    leyenda([{ n: "Leontief tipo I", color: "#036BAA" }, { n: "Ghosh", color: "#6FB8E0" }, { n: "Tipo II (con hogares)", color: "#E08A1E" }])));
  k.appendChild(tarjeta("Peso de cada grupo de la tipología en el PIB", "Actividades relevantes, año del análisis estructural",
    stacked({ rows: PA.map(p => ({ n: p, v: GR.map(g => DATA.res[p].pib_tipo[g]) })), series: GR.map(g => ({ n: GPL[g], color: M.gcol[g], ink: g === "Independiente" ? "#1B2733" : "#fff" })), ml: 84, label: "PIB por tipología" }),
    leyenda(GR.map(g => ({ n: GPL[g], color: M.gcol[g] })))));
  sec.appendChild(k);
  const t = el("div", { class: "recuadro" });
  const ext = (f, fm) => { const v = PA.map(p => [p, f(p)]).sort((a, b) => a[1] - b[1]); return `entre ${fm(v[0][1])} (${v[0][0]}) y ${fm(v[4][1])} (${v[4][0]})`; };
  t.innerHTML = `<b>En una línea por tema.</b> Una unidad de demanda final mueve ${ext(p => DATA.res[p].mI, v => fmt(v))} unidades de producción. El contenido importado de la demanda final va ${ext(p => DATA.res[p].cont_imp, v => pc(v, 1))}. Las mujeres reciben ${ext(p => DATA.res[p].fem_rem, v => pc(v, 1))} de la remuneración de los asalariados. Por cada empleo directo hay ${ext(p => DATA.emp.panel.find(x => x.p === p && x.a === M.foco[p]).M, v => fmt(v))} empleos en toda la economía.`;
  sec.appendChild(t);
}

function vEstructura(sec) {
  const p = ST.pais, R = rel(p), r = DATA.res[p];
  cab(sec, "", `Aporte al PIB y a las exportaciones · ${p} ${r.anio}`, "El aporte al PIB es la parte de cada actividad en el valor agregado; el aporte a las exportaciones, su parte en las ventas al exterior; la orientación exportadora, la parte de su producción que se exporta.");
  const k = el("div", { class: "kpis" });
  const top = [...R].sort((a, b) => b.pib - a.pib)[0], tope = [...R].sort((a, b) => b.exp - a.exp)[0];
  k.innerHTML = [[pc(r.top10_pib, 0), "del PIB en las diez actividades que más aportan"], [pc(r.top10_exp, 0), "de las exportaciones en las diez que más exportan"], [pc(r.x_vbp, 1), "de la producción se exporta"],
    [esc(top.n), `mayor aporte al PIB (${pc(top.pib, 1)})`], [esc(tope.n), `mayor exportador (${pc(tope.exp, 1)} de las exportaciones)`]].map(x => `<div class="kpi"><div class="v" style="${x[0].length > 12 ? "font-size:17px" : ""}">${x[0]}</div><div class="l">${x[1]}</div></div>`).join("");
  sec.appendChild(k);
  const g = el("div", { class: "grid2" });
  const t8 = [...R].sort((a, b) => b.pib - a.pib).slice(0, 8);
  g.appendChild(tarjeta("Las ocho actividades que más aportan al PIB", "Parte en el PIB y en las exportaciones del país",
    hbars({ cats: t8.map(x => ({ n: x.n, v: [x.pib, x.exp] })), series: [{ n: "PIB", color: M.color[p] }, { n: "Exportaciones", color: "#B8C5D1" }], pct: 1, label: "Aporte al PIB" }), leyenda([{ n: "Parte en el PIB", color: M.color[p] }, { n: "Parte en las exportaciones", color: "#B8C5D1" }])));
  const e8 = [...R].sort((a, b) => b.exp - a.exp).slice(0, 8);
  g.appendChild(tarjeta("Las ocho actividades que más exportan", "Parte en las exportaciones y en el PIB del país",
    hbars({ cats: e8.map(x => ({ n: x.n, v: [x.exp, x.pib] })), series: [{ n: "Exportaciones", color: M.color[p] }, { n: "PIB", color: "#B8C5D1" }], pct: 1, label: "Aporte a las exportaciones" }), leyenda([{ n: "Parte en las exportaciones", color: M.color[p] }, { n: "Parte en el PIB", color: "#B8C5D1" }])));
  sec.appendChild(g);
  const cont = el("div");
  const pintar = () => {
    cont.innerHTML = ""; cont.appendChild(filtros(pintar));
    cont.appendChild(tabla({
      caption: `Actividades de ${p} ${r.anio}`, alto: 1, csv: `actividad2_pib_exportaciones_${p}`, sort: { k: "pib", dir: -1 },
      cuenta: n => `${n} actividades`, rows: filtrar(p),
      cols: [{ k: "c", h: "Código" }, { k: "n", h: "Actividad" }, { k: "g", h: "Tipología", f: v => gtag(v) },
        { k: "pib", h: "PIB", n: 1, f: v => pc(v, 1) }, { k: "exp", h: "Exportaciones", n: 1, f: v => pc(v, 1) }, { k: "oe", h: "Export. / prod.", n: 1, f: v => pc(v, 1) },
        { k: "mu", h: "Contenido importado", n: 1, f: v => pc(v, 0) }],
      nota: "PIB: parte en el valor agregado bruto. Exportaciones: parte en las exportaciones del país. Export./prod.: parte de la producción que se exporta. Contenido importado: insumos importados directos e indirectos por unidad de demanda final (μ)."
    }));
  };
  pintar(); sec.appendChild(cont);
}

function vEncadenamientos(sec) {
  const p = ST.pais, R = rel(p), r = DATA.res[p];
  cab(sec, "", `Eslabonamientos y sectores más encadenados · ${p} ${r.anio}`, "Hacia atrás (BL, Leontief): cuánto compra la actividad a sus proveedores frente al promedio. Hacia adelante (FL, Ghosh): cuánto se usa su producción como insumo frente al promedio. Clave: ambos ≥ 1; impulsor: solo BL ≥ 1; base: solo FL ≥ 1; independiente: ambos < 1.");
  const k = el("div", { class: "kpis" });
  k.innerHTML = GR.map(g => `<div class="kpi"><div class="v" style="color:${M.gcol[g] === "#8A99A8" ? "#5F7080" : M.gcol[g]}">${r.n_tipo[g]}</div><div class="l">${GPL[g].toLowerCase()} · ${pc(r.pib_tipo[g], 0)} del PIB · ${pc(r.exp_tipo[g], 0)} de las exportaciones</div></div>`).join("");
  sec.appendChild(k);
  const cont = el("div");
  const pintar = () => {
    cont.innerHTML = ""; cont.appendChild(filtros(pintar));
    const rows = filtrar(p);
    const clave = rows.filter(x => x.g === "Clave").map(x => ({ ...x, ind: (x.bl + x.fl) / 2 })).sort((a, b) => b.ind - a.ind).slice(0, 4);
    const pts = rows.map(x => ({ x: x.bl, y: x.fl, r: x.pib, color: M.gcol[x.g], tip: `<span class="t">${esc(x.n)}</span>BL ${fmt(x.bl)} · FL ${fmt(x.fl)}<br>${x.g} · ${pc(x.pib, 1)} del PIB` }));
    const g = el("div", { class: "grid2" });
    g.appendChild(tarjeta("Mapa de encadenamientos", "Cada círculo es una actividad; su tamaño, el peso en el PIB. Pase el cursor para ver el detalle.",
      rows.length ? scatter({ pts, xline: 1, yline: 1, xlab: "Hacia atrás (BL)", ylab: "Hacia adelante (FL, Ghosh)", labels: clave.map(x => ({ x: x.bl, y: x.fl, n: x.n })), label: "Encadenamientos" }) : el("p", { class: "vacio" }, "Sin actividades con estos filtros."),
      leyenda(GR.map(q => ({ n: GPL[q], color: M.gcol[q] })))));
    const cw = ["Manufactura intermedia", "Manufactura final", "Primario intermedio", "Primario final"].map(c => ({ c, n: rows.filter(x => x.cw === c).length }));
    const cwrows = cw.map(x => ({ n: CWN[x.c], v: [x.n] }));
    g.appendChild(tarjeta("Clasificación de Chenery-Watanabe", "Número de actividades según sus encadenamientos directos (umbral 0,5). «Primario» se refiere al destino de la producción, no al sector.",
      hbars({ cats: cwrows, series: [{ n: "Actividades", color: "#036BAA" }], ml: 160, entero: 1, rowH: 34, label: "Chenery-Watanabe" })));
    cont.appendChild(g);
    cont.appendChild(tabla({
      caption: `Encadenamientos de ${p} ${r.anio}`, alto: 1, csv: `actividad2_encadenamientos_${p}`, sort: { k: "ind", dir: -1 }, cuenta: n => `${n} actividades`,
      rows: rows.map(x => ({ ...x, ind: (x.bl + x.fl) / 2 })),
      cols: [{ k: "n", h: "Actividad" }, { k: "g", h: "Tipología", f: v => gtag(v) }, { k: "bl", h: "BL", n: 1, f: v => fmt(v) }, { k: "fl", h: "FL", n: 1, f: v => fmt(v) },
        { k: "ind", h: "Promedio", n: 1, f: v => fmt(v) }, { k: "cwa", h: "Directo atrás", n: 1, f: v => fmt(v) }, { k: "cwd", h: "Directo adelante", n: 1, f: v => fmt(v) },
        { k: "cw", h: "Chenery-Watanabe", f: v => CWN[v] || esc(v) }, { k: "cv", h: "Dispersión (CV)", n: 1, f: v => fmt(v) }, { k: "pib", h: "PIB", n: 1, f: v => pc(v, 1) }],
      nota: "Promedio: (BL + FL)/2, con el que se ordenan los sectores más encadenados. Directo atrás y adelante: Σᵢ zᵢⱼ/xⱼ y Σₖ zⱼₖ/xⱼ. Dispersión: coeficiente de variación de la columna de L; baja quiere decir que el arrastre se reparte entre muchos proveedores."
    }));
  };
  pintar(); sec.appendChild(cont);
}

function vImportados(sec) {
  const p = ST.pais, r = DATA.res[p];
  cab(sec, "", `Insumos importados · ${p} ${r.anio}`, "Tres medidas, de la más directa a la más completa: el insumo importado por unidad producida, la parte importada del consumo intermedio y el contenido importado total (directo e indirecto) por unidad de demanda final.");
  const R = rel(p);
  const k = el("div", { class: "kpis" });
  k.innerHTML = [[pc(r.imp_ci, 1), "del consumo intermedio es importado"], [pc(r.cont_imp, 1), "de cada unidad de demanda final se va en importaciones (promedio ponderado)"]].concat(
    GR.map(g => { const a = R.filter(x => x.g === g); return [a.length ? pc(wmean(a, "mu", "f"), 1) : "–", `contenido importado de los sectores ${GPL[g].toLowerCase()}`]; })).map(x => `<div class="kpi"><div class="v">${x[0]}</div><div class="l">${x[1]}</div></div>`).join("");
  sec.appendChild(k);
  const g = el("div", { class: "grid2" });
  g.appendChild(tarjeta("Contenido importado por país", "Promedio ponderado por la demanda final",
    hbars({ cats: PA.map(q => ({ n: q, v: [DATA.res[q].cont_imp] })), series: [{ n: "Contenido importado", color: "#036BAA" }], pct: 1, ml: 90, label: "Contenido importado por país" })));
  const t6 = [...R].sort((a, b) => b.mu - a.mu).slice(0, 8);
  g.appendChild(tarjeta(`Las ocho actividades con mayor contenido importado · ${p}`, "Directo e indirecto, por unidad de demanda final",
    hbars({ cats: t6.map(x => ({ n: x.n, v: [x.mu] })), series: [{ n: "Contenido importado", color: M.color[p] }], pct: 1, label: "Actividades más importadoras" })));
  sec.appendChild(g);
  const cont = el("div");
  const pintar = () => {
    cont.innerHTML = ""; cont.appendChild(filtros(pintar));
    cont.appendChild(tabla({
      caption: `Insumos importados de ${p} ${r.anio}`, alto: 1, csv: `actividad2_importados_${p}`, sort: { k: "mu", dir: -1 }, cuenta: n => `${n} actividades`, rows: filtrar(p),
      cols: [{ k: "n", h: "Actividad" }, { k: "g", h: "Tipología", f: v => gtag(v) }, { k: "zx", h: "Importado / producción", csvh: "Importado / producción", n: 1, f: v => pc(v, 1) },
        { k: "zci", h: "Sobre el CI", n: 1, f: v => pc(v, 1) }, { k: "mu", h: "Contenido total μ<sub>j</sub>", csvh: "Contenido importado total", n: 1, f: v => pc(v, 1) }, { k: "pib", h: "PIB", n: 1, f: v => pc(v, 1) }],
      nota: "z<sup>M</sup><sub>j</sub>/x<sub>j</sub>: insumo importado por unidad producida. Sobre el CI: parte importada del consumo intermedio de la actividad. μ<sub>j</sub>: contenido importado directo e indirecto por unidad de demanda final."
    }));
  };
  pintar(); sec.appendChild(cont);
}

function vSexo(sec) {
  const p = ST.pais, r = DATA.res[p], T = DATA.act[p];
  cab(sec, "", `Remuneraciones por sexo · ${p} ${r.anio}`, "La fila de remuneración de los asalariados de la matriz se abre por sexo (y por área urbana o rural, donde la encuesta lo permite) con las encuestas de hogares: la encuesta dice cómo se reparte el ingreso laboral dentro de cada actividad y las cuentas nacionales dicen cuánto paga la actividad en total.");
  const k = el("div", { class: "kpis" });
  const R = rel(p);
  k.innerHTML = [[pc(r.d1_vab, 1), "remuneración de los asalariados sobre el valor agregado"], [pc(r.fem_rem, 1), "de la remuneración va a mujeres"], [pc(r.fem_emp, 1), "de los ocupados son mujeres"], [r.rur_rem === null ? "–" : pc(r.rur_rem, 1), r.rur_rem === null ? "sin apertura por área (la EPH cubre los aglomerados urbanos)" : "de la remuneración va al área rural"]]
    .map(x => `<div class="kpi"><div class="v">${x[0]}</div><div class="l">${x[1]}</div></div>`).join("");
  sec.appendChild(k);
  const SC = { "Hombre urbano": "#023E66", "Hombre rural": "#6FB8E0", "Mujer urbano": "#E08A1E", "Mujer rural": "#F4C88E", "Hombre": "#023E66", "Mujer": "#E08A1E" };
  const g = el("div", { class: "grid2" });
  const allc = ["Hombre urbano", "Hombre rural", "Mujer urbano", "Mujer rural"];
  const rowsS = PA.map(q => { const c = DATA.res[q].wcols, w = c.map((_, i) => sum(DATA.act[q].map(x => x.W[i]))); const v = allc.map(n => c.includes(n) ? w[c.indexOf(n)] : (n === "Hombre urbano" && c.includes("Hombre") ? w[c.indexOf("Hombre")] : n === "Mujer urbano" && c.includes("Mujer") ? w[c.indexOf("Mujer")] : 0)); return { n: q, v }; });
  g.appendChild(tarjeta("Reparto de la remuneración por sexo y área", "Argentina: solo por sexo",
    stacked({ rows: rowsS, series: allc.map(n => ({ n, color: SC[n], ink: n === "Mujer rural" || n === "Hombre rural" ? "#1B2733" : "#fff" })), ml: 84, label: "Remuneración por sexo" }), leyenda(allc.map(n => ({ n, color: SC[n] })))));
  g.appendChild(tarjeta(`Parte de las mujeres por grupo de la tipología · ${p}`, "Remuneración de las mujeres sobre la del grupo (actividades relevantes)",
    hbars({ cats: GR.map(q => { const a = R.filter(x => x.g === q), ws = sum(a.map(x => sum(x.W))), fi = DATA.res[p].wcols.map((c, i) => c.startsWith("Mujer") ? i : -1).filter(i => i >= 0); return { n: GPL[q], v: [ws ? sum(a.map(x => sum(fi.map(i => x.W[i])))) / ws : null] }; }), series: [{ n: "Mujeres", color: "#E08A1E" }], pct: 1, ml: 120, max: 1, label: "Mujeres por grupo" })));
  sec.appendChild(g);
 const cont = el("div");
  const pintar = () => {
    cont.innerHTML = ""; cont.appendChild(filtros(pintar));
    const rows = filtrar(p).map(x => ({ ...x, d1s: x.d1 }));
    cont.appendChild(tabla({
      caption: `Remuneración por sexo en cada actividad · ${p} ${r.anio}`, alto: 1, csv: `actividad2_sexo_${p}`, sort: { k: "fem", dir: -1 }, cuenta: n => `${n} actividades`, rows,
      cols: [{ k: "n", h: "Actividad" }, { k: "g", h: "Tipología", f: v => gtag(v) }, { k: "fem", h: "Mujeres", n: 1, f: v => `<span class="barra" style="width:${Math.round(60 * (v || 0))}px;background:#E08A1E"></span>${pc(v, 0)}` },
        { k: "rur", h: "Rural", n: 1, f: v => v === null ? "–" : pc(v, 0) }, { k: "d1s", h: "Parte en D.1", n: 1, f: v => pc(v, 1) },
        { k: "im", h: "Ingreso mujeres / demanda", n: 1, f: v => fmt(v, 3), title: "Ingreso laboral de las mujeres por unidad de demanda final (tipo I)" }, { k: "ih", h: "Ingreso hombres / demanda", n: 1, f: v => fmt(v, 3) }],
      nota: `Mujeres y rural: parte en la remuneración de los asalariados de la actividad. Parte en D.1: peso de la actividad en la remuneración total. Ingreso por unidad de demanda: remuneración que genera, en toda la cadena, una unidad de demanda final de la actividad (tipo I), en unidades de moneda por unidad de demanda.`
    }));
  };
  pintar(); sec.appendChild(cont);
}

function vHogares(sec) {
  let p = ST.pais;
  if (!M.decil.includes(p)) {
    cab(sec, "", `Hogares por decil · ${p}`, "");
    sec.appendChild(el("div", { class: "recuadro" }, `<b>Uruguay no tiene encuesta de gastos disponible.</b> La Encuesta de Gastos e Ingresos de los Hogares 2016-17 no está publicada en microdatos, así que sus hogares quedan como un solo grupo y el modelo tipo II supone una propensión a consumir igual a uno. Elija Argentina, Brasil, Colombia o México para ver la apertura por grupo de ingreso.`));
    return;
  }
  const h = DATA.hog[p], r = DATA.res[p], br = p === "Brasil";
  const gl = br ? "clase de ingreso familiar" : "decil";
  cab(sec, "", `Hogares por ${br ? "clase de ingreso" : "decil"} · ${p} ${r.anio}`, `El consumo de los hogares de la matriz se abre por ${br ? "las siete clases de rendimiento familiar de la POF (que no publica deciles)" : "decil de ingreso"} con la encuesta de presupuestos (${esc(M.enc_gasto[p])}) y se balancea con RAS para que respete a la vez los totales de las cuentas nacionales (por actividad) y los de la encuesta (por grupo).`);
  const k = el("div", { class: "kpis" });
  k.innerHTML = [[fmt(r.d10_d1, 1) + " veces", `consume el grupo más rico frente al más pobre`], [String(h.ras.it), "iteraciones del RAS"], [sci(h.ras.err), "error final del RAS (relativo)"], [pc(h.ras.mueve, 1), "del consumo que el RAS reasigna frente a la estructura inicial"]]
    .map(x => `<div class="kpi"><div class="v">${x[0]}</div><div class="l">${x[1]}</div></div>`).join("");
  sec.appendChild(k);
  const g = el("div", { class: "grid2" });
  g.appendChild(tarjeta(`Parte de cada ${gl} en el consumo y en el ingreso laboral`, "Consumo balanceado con RAS e ingreso laboral de las cuentas nacionales",
    lines({ x: h.grupos, series: [{ n: "Consumo de los hogares", color: M.color[p], v: h.cons }, { n: "Ingreso laboral", color: "#023E66", v: h.lab }], pct: 1, ylab: "Parte", label: "Consumo e ingreso por grupo" }),
    leyenda([{ n: "Consumo de los hogares", color: M.color[p] }, { n: "Ingreso laboral", color: "#023E66" }])));
  g.appendChild(tarjeta("Propensión media a consumir", "Gasto sobre ingreso según la encuesta",
    lines({ x: h.grupos, series: [{ n: "Gasto / ingreso", color: M.color[p], v: h.apc }], yline: 1, ylab: "Gasto / ingreso", label: "Propensión a consumir" })));
  sec.appendChild(g);
  const cats = h.comp.slice(0, 7), pal = ["#023E66", "#036BAA", "#6FB8E0", "#E08A1E", "#F4C88E", "#1B8A74", "#8A99A8", "#B8C5D1"];
  const resto = h.grupos.map((_, j) => 1 - sum(cats.map(c => c.v[j])));
  const rowsC = h.grupos.map((gname, j) => ({ n: gname, v: cats.map(c => c.v[j]).concat([resto[j]]) }));
  const g2 = el("div", { class: "grid2" });
  g2.appendChild(tarjeta(`Composición del consumo de cada ${gl}`, "Categoría de gasto de la actividad. El comercio son los márgenes comerciales del consumo.",
    stacked({ rows: rowsC, series: cats.map((c, i) => ({ n: c.cat, color: pal[i], ink: i === 2 || i === 4 ? "#1B2733" : "#fff" })).concat([{ n: "resto", color: pal[7], ink: "#1B2733" }]), ml: br ? 86 : 50, label: "Composición del consumo" }),
    leyenda(cats.map((c, i) => ({ n: c.cat, color: pal[i] })).concat([{ n: "resto", color: pal[7] }]))));
  g2.appendChild(tarjeta("Miyazawa: ingreso que genera cada grupo al gastar", "Fila: grupo que recibe; columna: grupo que gasta una unidad de ingreso (incluye la unidad inicial)",
    heat({ rows: h.K, lab: br ? h.grupos.map((_, i) => "C" + (i + 1)) : h.grupos, label: "Matriz de Miyazawa" }), br ? `<p class="sub">C1 a C7: clases de ingreso familiar, de la más baja a la más alta.</p>` : ""));
  sec.appendChild(g2);
  const rows = h.grupos.map((n, j) => ({ n, hog: h.hogares[j], c0: h.cons0[j], c: h.cons[j], lab: h.lab[j], apc: h.apc[j], mpi: h.mpi[j], k: sum(h.K.map(row => row[j])) }));
  sec.appendChild(tabla({
    caption: `Consumo, ingreso y efecto multiplicador por ${gl} · ${p}`, csv: `actividad2_hogares_${p}`, sort: null, rows,
    cols: [{ k: "n", h: br ? "Clase (miles de R$)" : "Decil", noSort: 1 }, { k: "hog", h: br ? "Familias (miles)" : "Hogares (miles)", n: 1, f: v => fmt(v / 1e3, 0) }, { k: "c0", h: "Consumo inicial", n: 1, f: v => pc(v, 1) }, { k: "c", h: "Consumo (RAS)", n: 1, f: v => pc(v, 1) },
      { k: "lab", h: "Ingreso laboral", n: 1, f: v => pcs(v) }, { k: "apc", h: "Gasto / ingreso", n: 1, f: v => fmt(v) }, { k: "mpi", h: "Producción por unidad de ingreso", n: 1, f: v => fmt(v) }, { k: "k", h: "Ingreso total (Miyazawa)", n: 1, f: v => fmt(v) }],
    nota: "Consumo inicial: estructura de la encuesta antes del RAS. Producción por unidad de ingreso: producción doméstica que genera una unidad de ingreso del grupo al gastarse (modelo tipo II). Ingreso total: suma de la columna de la matriz de Miyazawa, ingreso que se genera en todos los grupos cuando el grupo recibe y gasta una unidad (incluye la unidad inicial)."
  }));
}

function vMultiplicadores(sec) {
  const p = ST.pais, r = DATA.res[p];
  cab(sec, "", `Multiplicadores de Leontief y de Ghosh · ${p} ${r.anio}`, "Leontief (tipo I) mira desde la demanda: cuánto hay que producir en toda la cadena para entregar una unidad a la demanda final. Ghosh mira desde la oferta: cuánta producción aguas abajo habilita una unidad de insumo primario. El tipo II cierra el modelo con los hogares: los salarios que paga la cadena se gastan y vuelven a pedir producción.");
  const k = el("div", { class: "kpis" });
  k.innerHTML = [[fmt(r.mI), "Leontief tipo I (promedio)"], [fmt(r.mdir) + " / " + fmt(r.mind), "efecto directo / indirecto"], [fmt(r.gh), `Ghosh (promedio; máximo ${fmt(r.gh_max)})`], [fmt(r.mII), "tipo II, con los hogares"], [pc(r.ratio - 1, 0), "aumento al cerrar con los hogares"], [fmt(r.radio), "radio espectral de la matriz ampliada"]]
    .map(x => `<div class="kpi"><div class="v">${x[0]}</div><div class="l">${x[1]}</div></div>`).join("");
  sec.appendChild(k);
  const cont = el("div");
  const pintar = () => {
    cont.innerHTML = ""; cont.appendChild(filtros(pintar));
    const rows = filtrar(p);
    const g = el("div", { class: "grid2" });
    g.appendChild(tarjeta("Leontief frente a Ghosh", "Cada actividad; la línea punteada es la diagonal",
      rows.length ? scatter({ pts: rows.map(x => ({ x: x.mI, y: x.gh, r: x.pib, color: M.gcol[x.g], tip: `<span class="t">${esc(x.n)}</span>Leontief ${fmt(x.mI)} · Ghosh ${fmt(x.gh)}<br>${x.g}` })), diag: 1, xlab: "Leontief (tipo I)", ylab: "Ghosh", label: "Leontief y Ghosh" }) : el("p", { class: "vacio" }, "Sin actividades con estos filtros."),
      leyenda(GR.map(q => ({ n: GPL[q], color: M.gcol[q] })))));
    const t6 = [...rows].sort((a, b) => b.mI - a.mI).slice(0, 8);
    g.appendChild(tarjeta("Descomposición del multiplicador tipo I y efecto inducido", "Ocho actividades con mayor multiplicador tipo I",
      (() => { const W = 560, rowH = 26, ml = 200, H = 30 + rowH * t6.length, s = svgBox(W, H, "Descomposición"); const vmax = Math.max(...t6.map(x => x.mII)) * 1.05 || 1, X = v => ml + v / vmax * (W - ml - 40); const ser = [["Inicial", "#B8C5D1"], ["Directo", "#6FB8E0"], ["Indirecto", "#036BAA"], ["Inducido", "#E08A1E"]];
        t6.forEach((x, i) => { const y = 4 + i * rowH, parts = [1, x.md, x.mi, x.ind]; let acc = 0; const lab = S("text", { x: ml - 8, y: y + 15, "text-anchor": "end", style: "font-size:12px" }, s); lab.textContent = x.n.length > 30 ? x.n.slice(0, 29) + "…" : x.n;
          parts.forEach((v, k) => { const r = S("rect", { x: X(acc), y, width: Math.max(0, X(acc + v) - X(acc) - 1), height: rowH - 8, fill: ser[k][1], tabindex: 0 }, s); bindTip(r, `<span class="t">${esc(x.n)}</span>${ser[k][0]}: <b>${fmt(v)}</b><br>Tipo I ${fmt(x.mI)} · Tipo II ${fmt(x.mII)}`); acc += v; });
          const t = S("text", { x: X(acc) + 4, y: y + 14, style: "font-size:10.5px;fill:var(--gri)" }, s); t.textContent = fmt(x.mII); });
        const ax = S("g", { class: "ax" }, s); ticks(0, vmax, 4).t.forEach(v => { const t = S("text", { x: X(v), y: H - 6, "text-anchor": "middle" }, ax); t.textContent = fmt(v, 1); }); return s; })(),
      leyenda([["Inicial", "#B8C5D1"], ["Directo", "#6FB8E0"], ["Indirecto", "#036BAA"], ["Inducido por el consumo", "#E08A1E"]].map(x => ({ n: x[0], color: x[1] })))));
    cont.appendChild(g);
    cont.appendChild(tabla({
      caption: `Multiplicadores de producción de ${p} ${r.anio}`, alto: 1, csv: `actividad2_multiplicadores_${p}`, sort: { k: "mI", dir: -1 }, cuenta: n => `${n} actividades`, rows,
      cols: [{ k: "n", h: "Actividad" }, { k: "g", h: "Tipología", f: v => gtag(v) }, { k: "mI", h: "Tipo I", n: 1, f: v => fmt(v) }, { k: "md", h: "Directo", n: 1, f: v => fmt(v) }, { k: "mi", h: "Indirecto", n: 1, f: v => fmt(v) },
        { k: "ind", h: "Inducido", n: 1, f: v => fmt(v) }, { k: "mII", h: "Tipo II", n: 1, f: v => fmt(v) }, { k: "gh", h: "Ghosh", n: 1, f: v => fmt(v) }, { k: "pib", h: "PIB", n: 1, f: v => pc(v, 1) }],
      nota: "Tipo I: suma de la columna de L = 1 (unidad inicial) + directo (Σᵢ Aᵢⱼ) + indirecto. Inducido: lo que agrega el consumo de los hogares (tipo II − tipo I). Ghosh: suma de la fila de G."
    }));
  };
  pintar(); sec.appendChild(cont);
}

function vEmpleo(sec) {
  const p = ST.pais, E = DATA.emp, an = ST.anio[p], key = `${p}|${an}`, s = E.sec[key], pm = E.panel.find(x => x.p === p && x.a === an), es = E.esc[p];
  const años = E.panel.filter(x => x.p === p).map(x => x.a);
  cab(sec, "", `Multiplicador del empleo · ${p} ${an}`, "");
  const ctl = el("div", { class: "controles" });
  ctl.innerHTML = `<span><span class="et">Año</span><select aria-label="Año del multiplicador de empleo">${años.map(a => `<option value="${a}" ${a === an ? "selected" : ""}>${a}${a === M.foco[p] ? " (año foco)" : ""}</option>`).join("")}</select></span><span class="nota" style="margin:0">Unidad de empleo: ${esc(M.unidad[p])}. ${años.length} años disponibles.</span>`;
  ctl.querySelector("select").addEventListener("change", e => { ST.anio[p] = +e.target.value; render(); });
  sec.appendChild(ctl);
  sec.appendChild(el("div", { class: "recuadro" }, `<b>Qué quiere decir ${fmt(pm.M)}.</b> Por cada empleo directo de un sector que vende a la demanda final hay ${fmt(pm.M)} empleos en toda la economía: el propio y ${fmt(pm.M - 1)} en la cadena de proveedores. No son ${fmt(pm.M)} empleos nuevos. El número del país es un cociente: el <b>numerador</b> (${mill(pm.num)} millones) suma el empleo directo de cada sector multiplicado por su multiplicador; el <b>denominador</b> (${mill(pm.den)} millones) es el empleo directo total.`));
  const k = el("div", { class: "kpis" });
  k.innerHTML = [[fmt(pm.M), "multiplicador de empleo del país"], [mill(pm.num), "numerador, Σ E<sub>j</sub> m<sub>j</sub> (millones)"], [mill(pm.den), "denominador, Σ E<sub>j</sub>: empleo directo (millones)"], [String(pm.prio), "sectores prioritarios en el año"]]
    .map(x => `<div class="kpi"><div class="v">${x[0]}</div><div class="l">${x[1]}</div></div>`).join("");
  sec.appendChild(k);
  const g = el("div", { class: "grid2" });
  const yrs = [...new Set(E.panel.map(x => x.a))].sort((a, b) => a - b);
  g.appendChild(tarjeta("Multiplicador de empleo de cada país en el tiempo", "Círculo blanco: año foco de cada país",
    lines({ x: yrs, series: PA.map(q => ({ n: q, color: M.color[q], v: yrs.map(y => { const z = E.panel.find(x => x.p === q && x.a === y); return z ? z.M : null; }), marks: [yrs.indexOf(M.foco[q])] })), unir: 1, ylab: "Multiplicador", label: "Multiplicador de empleo en el tiempo" }),
    leyenda(PA.map(q => ({ n: q, color: M.color[q] })))));
  const ap = [...s].map(x => ({ ...x, ap: x.part * x.m })).sort((a, b) => b.ap - a.ap);
  const top = ap.slice(0, 7), resto = ap.slice(7);
  g.appendChild(tarjeta(`Cómo se suma el ${fmt(pm.M)} · ${p} ${an}`, "Aporte = parte en el empleo × multiplicador del sector. La suma de los aportes es el multiplicador del país.",
    hbars({ cats: top.map(x => ({ n: x.n, v: [x.ap] })).concat([{ n: `Resto (${resto.length} sectores)`, v: [sum(resto.map(x => x.ap))] }]), series: [{ n: "Aporte", color: M.color[p] }], label: "Aportes al multiplicador" })));
  sec.appendChild(g);
  const f = es.f;
  const cont = el("div");
  let soloP = false, q2 = "";
  const pintar = () => {
    cont.innerHTML = "";
    const c = el("div", { class: "controles" });
    c.innerHTML = `<input type="search" placeholder="Buscar sector…" aria-label="Buscar sector" value="${esc(q2)}"><label class="chk"><input type="checkbox" ${soloP ? "checked" : ""}> Solo sectores prioritarios</label>`;
    c.querySelector("input[type=search]").addEventListener("input", e => { q2 = e.target.value; pintarT(); });
    c.querySelector("input[type=checkbox]").addEventListener("change", e => { soloP = e.target.checked; pintarT(); });
    cont.appendChild(c);
    const tb = el("div"); cont.appendChild(tb);
    function pintarT() {
      const q = norm(q2.trim());
      const rows = ap.filter(x => (!soloP || x.prio) && (!q || norm(x.n).includes(q)));
      const tot = { n: `Total ${p} ${an}`, E: sum(s.map(x => x.E)), num: sum(s.map(x => x.E * x.m)), part: 1, ap: pm.M, m: pm.M, _cls: "tot" };
      tb.innerHTML = "";
      tb.appendChild(tabla({
        caption: `Empleo directo, numerador, denominador y multiplicador por sector · ${p} ${an}`, alto: 1, csv: `actividad2_empleo_${p}_${an}`, sort: { k: "E", dir: -1 }, cuenta: n => `${n} sectores`,
        rows: rows.map(x => ({ ...x, num: x.E * x.m, lf: x.l * f, ef: x.e * f })).concat(soloP || q ? [] : [tot]),
        cols: [{ k: "n", h: "Sector", f: v => `<span style="display:inline-block;min-width:190px">${esc(v)}</span>` }, { k: "prio", h: "Prior.", title: "Sector prioritario", f: (v, r) => r._cls ? "" : v ? "sí" : "no", csvh: "Prioritario", csv: r => r.prio ? "sí" : "no" },
          { k: "E", h: "E<sub>j</sub>", title: "Empleo directo", csvh: "Empleo directo", n: 1, f: v => fmt(v, 0) }, { k: "x", h: "x<sub>j</sub>", title: "Producción, millones de moneda corriente", csvh: "Producción (millones)", n: 1, f: v => v === undefined ? "" : fmt(v, 0) },
          { k: "lf", h: "l<sub>j</sub>", title: `Empleo directo por ${es.t}`, csvh: `l_j por ${es.t}`, n: 1, f: v => v === undefined ? "" : fmt(v, 2) }, { k: "ef", h: "e<sub>j</sub>", title: `Empleo total por ${es.t} de demanda final`, csvh: `e_j por ${es.t}`, n: 1, f: v => v === undefined ? "" : fmt(v, 2) },
          { k: "m", h: "m<sub>j</sub>", title: "Multiplicador del sector", csvh: "Multiplicador", n: 1, f: v => fmt(v) }, { k: "num", h: "E<sub>j</sub>·m<sub>j</sub>", title: "Aporte al numerador", csvh: "Numerador (E x m)", n: 1, f: v => fmt(v, 0) },
          { k: "part", h: "Parte", title: "Parte en el empleo directo", csvh: "Parte en el empleo", n: 1, f: v => pc(v, 1) }, { k: "ap", h: "Aporte", title: "Aporte al multiplicador del país", csvh: "Aporte al multiplicador", n: 1, f: v => fmt(v, 3) }],
        nota: `E<sub>j</sub>: empleo directo del sector (${esc(M.unidad[p])}). x<sub>j</sub>: producción, en millones de ${esc(M.moneda[p])} corrientes. l<sub>j</sub> = E<sub>j</sub>/x<sub>j</sub>: empleo directo por unidad producida; e<sub>j</sub> = Σᵢ lᵢ Lᵢⱼ: empleo de toda la economía por unidad de demanda final del sector, ambos por ${esc(es.t)} de ${esc(M.moneda[p])}. m<sub>j</sub> = e<sub>j</sub>/l<sub>j</sub>. E<sub>j</sub>·m<sub>j</sub>: aporte del sector al numerador. Parte: E<sub>j</sub>/ΣE<sub>j</sub>. Aporte = parte × m<sub>j</sub>. Multiplicador del país: M = Σ E<sub>j</sub> m<sub>j</sub> / Σ E<sub>j</sub>, la suma de la columna de aportes.`
      }));
    }
    pintarT();
  };
  pintar(); sec.appendChild(cont);
  if (an === M.foco[p]) {
    sec.appendChild(el("h3", {}, `Sectores prioritarios y sus ocupaciones · ${p} ${an}`));
    sec.appendChild(el("p", {}, "Son prioritarios los sectores clave (BL &gt; 1 y FL &gt; 1 con la inversa de Leontief del año) y las diez actividades de mayor requerimiento total de empleo e<sub>j</sub>. Se excluye el servicio doméstico, que no es un sector de política."));
    const pf = E.perfil[p];
    sec.appendChild(tabla({
      caption: "Perfil del empleo: sectores prioritarios frente al resto", sort: null, ordenable: false,
      rows: [["Prioritarios", pf.prio], ["Resto de la economía", pf.resto]].map(([grupo, v]) => ({ ...v, grupo })),
      cols: [{ k: "grupo", h: "Grupo" }, { k: "n", h: "Sectores", n: 1, f: v => v }, { k: "E", h: "Empleo (millones)", n: 1, f: v => mill(v) }, { k: "mujeres", h: "Mujeres", n: 1, f: v => pc(v, 1) }, { k: "asalariados", h: "Asalariados", n: 1, f: v => pc(v, 1) },
        { k: "nivel_alta", h: "Calif. alta", n: 1, f: v => pc(v, 1) }, { k: "nivel_media", h: "Media", n: 1, f: v => pc(v, 1) }, { k: "nivel_baja", h: "Baja", n: 1, f: v => pc(v, 1) }],
      nota: "Calificación armonizada: alta = directivos, profesionales y técnicos; media = administrativos, servicios, ventas, agro calificado, oficios y operarios; baja = ocupaciones elementales."
    }));
    const oc = E.ocu[p];
    sec.appendChild(tarjeta("Ocupaciones con más empleo en los sectores prioritarios", "Parte en el empleo de los prioritarios y del resto de la economía",
      hbars({ cats: oc.map(x => ({ n: x.n, v: [x.prio, x.resto] })), series: [{ n: "Sectores prioritarios", color: M.color[p] }, { n: "Resto de la economía", color: "#B8C5D1" }], pct: 1, ml: 330, w: 1100, label: "Ocupaciones" }),
      leyenda([{ n: "Sectores prioritarios", color: M.color[p] }, { n: "Resto de la economía", color: "#B8C5D1" }])));
    sec.appendChild(tabla({
      caption: `Sectores prioritarios de ${p} ${an}, por requerimiento total de empleo`, alto: 1, csv: `actividad2_prioritarios_${p}`, sort: { k: "ef", dir: -1 }, cuenta: n => `${n} sectores prioritarios`,
      rows: E.prio[p].map(x => ({ ...x, lf: x.l * f, ef: x.e * f })),
      cols: [{ k: "n", h: "Actividad" }, { k: "mot", h: "Motivo" }, { k: "E", h: "Empleo (miles)", n: 1, f: v => miles(v) }, { k: "lf", h: `l<sub>j</sub>`, csvh: "l_j", n: 1, f: v => fmt(v, 1) }, { k: "ef", h: `e<sub>j</sub>`, csvh: "e_j", n: 1, f: v => fmt(v, 1) },
        { k: "m", h: "Mult.", n: 1, f: v => fmt(v) }, { k: "muj", h: "Mujeres", n: 1, f: v => pc(v, 0) }, { k: "asal", h: "Asalariados", n: 1, f: v => pc(v, 0) }, { k: "alta", h: "Calif. alta", n: 1, f: v => pc(v, 0) }],
      nota: `l<sub>j</sub> y e<sub>j</sub> por ${esc(es.t)} de ${esc(M.moneda[p])}. Motivo: «Clave» por sus encadenamientos, «Empleo» por estar entre las diez de mayor e<sub>j</sub>.`
    }));
  } else {
    sec.appendChild(el("p", { class: "nota" }, `El perfil y las ocupaciones de los sectores prioritarios se calculan para el año foco (${M.foco[p]}), el más reciente con encuesta de empleo.`));
  }
}

function vMetodo(sec) {
  cab(sec, "", "Método y notación", "Todas las matrices son actividad × actividad, a precios básicos y de origen doméstico: los insumos importados se registran aparte, de modo que los multiplicadores miden lo que ocurre dentro de cada país. Las actividades relevantes son las que tienen al menos 0,2 % de la producción.");
  const F = (eq, n, txt) => `<div class="formula">${eq}<span class="eq">(${n})</span></div>${txt ? `<p>${txt}</p>` : ""}`;
  const fr = (a, b) => `<span class="fr"><span>${a}</span><span>${b}</span></span>`;
  sec.insertAdjacentHTML("beforeend", `
  <h3><span class="n">1</span>Las dos inversas</h3>
  ${F(`<b>A</b> = <b>Z</b> <b>x̂</b><sup>−1</sup>,&emsp; <b>L</b> = (<b>I</b> − <b>A</b>)<sup>−1</sup> &emsp;(Leontief);&emsp;&emsp; <b>B</b> = <b>x̂</b><sup>−1</sup><b>Z</b>,&emsp; <b>G</b> = (<b>I</b> − <b>B</b>)<sup>−1</sup> &emsp;(Ghosh)`, "1", "<var>A<sub>ij</sub></var> es lo que la actividad <var>j</var> compra a la <var>i</var> por unidad que produce; <var>L<sub>ij</sub></var>, la producción de <var>i</var> que hace falta, directa e indirectamente, para entregar una unidad de <var>j</var> a la demanda final. <var>G<sub>ij</sub></var> es la producción de <var>j</var> que habilita una unidad de insumo primario en <var>i</var>.")}
  <h3><span class="n">2</span>Aportes y encadenamientos</h3>
  ${F(`aporte al PIB<sub><var>j</var></sub> = ${fr("<var>v<sub>j</sub></var>", "Σ<sub><var>i</var></sub> <var>v<sub>i</sub></var>")},&emsp; aporte a las exportaciones<sub><var>j</var></sub> = ${fr("<var>ex<sub>j</sub></var>", "Σ<sub><var>i</var></sub> <var>ex<sub>i</sub></var>")}`, "2")}
  ${F(`<var>BL<sub>j</sub></var> = ${fr("(1/<var>n</var>) Σ<sub><var>i</var></sub> <var>L<sub>ij</sub></var>", "(1/<var>n</var><sup>2</sup>) Σ<sub><var>i,k</var></sub> <var>L<sub>ik</sub></var>")},&emsp; <var>FL<sub>i</sub></var> = ${fr("(1/<var>n</var>) Σ<sub><var>j</var></sub> <var>G<sub>ij</sub></var>", "(1/<var>n</var><sup>2</sup>) Σ<sub><var>k,j</var></sub> <var>G<sub>kj</sub></var>")}`, "3", "Clave: <var>BL</var> ≥ 1 y <var>FL</var> ≥ 1. Impulsor: solo <var>BL</var> ≥ 1. Base: solo <var>FL</var> ≥ 1. Independiente: ambos menores que 1. Los sectores más encadenados son los clave, ordenados por (<var>BL</var> + <var>FL</var>)/2.")}
  <h3><span class="n">3</span>Insumos importados</h3>
  ${F(`${fr("<var>z</var><sup>M</sup><sub><var>j</var></sub>", "<var>x<sub>j</sub></var>")},&emsp; ${fr("<var>z</var><sup>M</sup><sub><var>j</var></sub>", "Σ<sub><var>i</var></sub> <var>z<sub>ij</sub></var> + <var>z</var><sup>M</sup><sub><var>j</var></sub>")},&emsp; <var>μ<sub>j</sub></var> = (<b>z</b><sup>M T</sup> <b>x̂</b><sup>−1</sup> <b>L</b>)<sub><var>j</var></sub>`, "4", "La primera es el insumo importado por unidad producida; la segunda, la parte importada del consumo intermedio; la tercera, el contenido importado total por unidad de demanda final.")}
  <h3><span class="n">4</span>Remuneraciones por sexo</h3>
  ${F(`<var>W<sub>kj</sub></var> = <var>d<sub>j</sub></var> <var>π<sub>jk</sub></var>,&emsp; Σ<sub><var>k</var></sub> <var>W<sub>kj</sub></var> = <var>d<sub>j</sub></var>,&emsp;&emsp; <b>ω</b><sub><var>k</var></sub><sup>T</sup> = <b>W</b><sub><var>k</var></sub> <b>x̂</b><sup>−1</sup> <b>L</b>`, "5", "<var>π<sub>jk</sub></var> es la parte del grupo de trabajadores <var>k</var> (sexo y área) en el ingreso laboral de la actividad <var>j</var> según la encuesta; <var>d<sub>j</sub></var>, la remuneración de los asalariados de las cuentas nacionales. <b>ω</b><sub><var>k</var></sub> es el ingreso del grupo por unidad de demanda final.")}
  <h3><span class="n">5</span>Hogares por decil y RAS</h3>
  ${F(`<var>C</var><sup>0</sup><sub><var>jg</var></sub> = <var>h<sub>j</sub></var> ${fr("<var>Q</var><sub><var>κ</var>(<var>j</var>),<var>g</var></sub>", "Σ<sub><var>g′</var></sub> <var>Q</var><sub><var>κ</var>(<var>j</var>),<var>g′</var></sub>")},&emsp;&emsp; <b>C</b> = <b>r̂</b> <b>C</b><sup>0</sup> <b>ŝ</b>,&emsp; <b>C ı</b> = <b>h</b>,&emsp; <b>ı</b><sup>T</sup><b>C</b> = <b>θ</b><sup>T</sup>`, "6", "<var>h<sub>j</sub></var> es el consumo de los hogares de cuentas nacionales; <var>Q<sub>κg</sub></var>, el gasto del grupo <var>g</var> en la categoría <var>κ</var> según la encuesta; <var>θ<sub>g</sub></var>, el consumo total del grupo. El RAS alterna el ajuste de filas y columnas hasta cumplir los dos totales.")}
  <h3><span class="n">6</span>Tipo II y Miyazawa</h3>
  ${F(`<var>Y<sub>g</sub></var> = ${fr("<var>θ<sub>g</sub></var> / <var>δ</var>", "<var>apc<sub>g</sub></var>")},&emsp; <var>c<sub>jg</sub></var> = ${fr("<var>C<sub>jg</sub></var>", "<var>Y<sub>g</sub></var>")},&emsp;&emsp; <b>A</b><sup>*</sup> = [ <b>A</b> &nbsp;<b>c</b> ; <b>V</b> &nbsp;<b>0</b> ],&emsp; <b>L</b><sup>*</sup> = (<b>I</b> − <b>A</b><sup>*</sup>)<sup>−1</sup>`, "7", "<var>apc<sub>g</sub></var> es la propensión media a consumir del grupo y <var>δ</var> la parte doméstica a precios básicos del consumo; <b>V</b> el ingreso laboral de cada grupo por unidad producida. La suma de la columna <var>j</var> del bloque <b>L</b><sup>*</sup><sub>11</sub> es el multiplicador tipo II; el bloque <b>L</b><sup>*</sup><sub>22</sub> es la matriz de Miyazawa.")}
  <h3><span class="n">7</span>Multiplicador del empleo</h3>
  ${F(`<var>l<sub>j</sub></var> = ${fr("<var>E<sub>j</sub></var>", "<var>x<sub>j</sub></var>")},&emsp; <var>e<sub>j</sub></var> = Σ<sub><var>i</var></sub> <var>l<sub>i</sub></var> <var>L<sub>ij</sub></var>,&emsp; <var>m<sub>j</sub></var> = ${fr("<var>e<sub>j</sub></var>", "<var>l<sub>j</sub></var>")},&emsp;&emsp; <var>M</var> = ${fr("Σ<sub><var>j</var></sub> <var>E<sub>j</sub></var> <var>m<sub>j</sub></var>", "Σ<sub><var>j</var></sub> <var>E<sub>j</sub></var>")}`, "8", "<var>l<sub>j</sub></var> es el vector de requerimientos directos de empleo; <var>e<sub>j</sub></var>, el requerimiento total. El multiplicador del país pondera el de cada sector por su empleo directo: el numerador suma el empleo de cada sector multiplicado por su multiplicador; el denominador es el empleo total.")}
  <h3><span class="n">8</span>Notación</h3>`);
  sec.appendChild(tabla({
    ordenable: false, sort: null, rows: [
      ["<b>Z</b>", "Consumo intermedio doméstico entre actividades"], ["<b>x</b>, <b>x̂</b>", "Producción y su matriz diagonal"], ["<b>v</b>, <b>z</b><sup>M</sup>, <b>τ</b>", "Valor agregado, consumo intermedio importado e impuestos netos sobre los productos"],
      ["<b>A</b>, <b>L</b>", "Coeficientes técnicos e inversa de Leontief"], ["<b>B</b>, <b>G</b>", "Coeficientes de distribución e inversa de Ghosh"], ["<var>BL<sub>j</sub></var>, <var>FL<sub>j</sub></var>", "Encadenamientos de Rasmussen hacia atrás y hacia adelante"],
      ["<var>μ<sub>j</sub></var>", "Contenido importado total por unidad de demanda final"], ["<b>d</b>, <b>W</b>", "Remuneración de los asalariados y su apertura por sexo y área"], ["<b>h</b>, <b>C</b><sup>0</sup>, <b>C</b>", "Consumo de los hogares, estructura inicial y balanceada por grupo de ingreso"],
      ["<b>r</b>, <b>s</b>", "Factores de ajuste de filas y columnas del RAS"], ["<var>θ<sub>g</sub></var>, <var>Y<sub>g</sub></var>", "Consumo e ingreso del grupo de hogares <var>g</var>"], ["<var>apc<sub>g</sub></var>", "Propensión media a consumir del grupo <var>g</var>"],
      ["<b>A</b><sup>*</sup>, <b>L</b><sup>*</sup>", "Matriz ampliada con los hogares y su inversa (Miyazawa)"], ["<var>E<sub>j</sub></var>, <var>l<sub>j</sub></var>, <var>e<sub>j</sub></var>", "Empleo, requerimiento directo y requerimiento total de empleo"], ["<var>m<sub>j</sub></var>, <var>M</var>", "Multiplicador de empleo del sector y del país"],
      ["<b>ı</b>", "Vector de unos"], ["<sup>T</sup>", "Traspuesta (un vector sin traspuesta es columna)"]].map(([s, t]) => ({ s, t })),
    cols: [{ k: "s", h: "Símbolo", f: v => `<span style="font-family:Cambria,'Cambria Math',Georgia,serif;font-size:15px">${v}</span>` }, { k: "t", h: "Significado", f: v => v }]
  }));
  sec.insertAdjacentHTML("beforeend", `<h3><span class="n">9</span>Fuentes por país</h3>`);
  sec.appendChild(tabla({
    ordenable: false, sort: null, rows: PA.map(p => ({ p, a: M.anio[p], g: M.enc_gasto[p] || "no disponible", e: M.enc_empleo[p], f: M.foco[p], ef: M.enc_foco[p], u: M.unidad[p] })),
    cols: [{ k: "p", h: "País", f: v => ptag(v) }, { k: "a", h: "Año estructural", n: 1, f: v => v }, { k: "e", h: "Encuesta de empleo (aperturas)" }, { k: "g", h: "Encuesta de gasto" }, { k: "f", h: "Año foco del empleo", n: 1, f: v => v }, { k: "ef", h: "Encuesta de empleo (año foco)" }, { k: "u", h: "Unidad de empleo" }],
    nota: "El análisis estructural, las aperturas por sexo y por decil y los multiplicadores de producción usan la matriz del año de la encuesta de presupuestos de los hogares. El multiplicador del empleo y las ocupaciones usan el año foco, el más reciente con matriz y encuesta de empleo."
  }));
}

const RENDER = { resumen: vResumen, estructura: vEstructura, encadenamientos: vEncadenamientos, importados: vImportados, sexo: vSexo, hogares: vHogares, multiplicadores: vMultiplicadores, empleo: vEmpleo, metodo: vMetodo };

/* ───────────── armado ───────────── */
function render() {
  const sec = document.getElementById("v-" + ST.vista);
  document.querySelectorAll("section.vista").forEach(s => s.classList.toggle("activa", s === sec));
  document.querySelectorAll("#tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.v === ST.vista));
  document.querySelectorAll("#pills button").forEach(b => b.setAttribute("aria-pressed", b.dataset.p === ST.pais));
  document.getElementById("ctl-pais").style.display = SIN_PAIS.has(ST.vista) ? "none" : "";
  sec.innerHTML = ""; tipOff();
  RENDER[ST.vista](sec);
  const h = `#${ST.vista}${SIN_PAIS.has(ST.vista) ? "" : "/" + encodeURIComponent(ST.pais)}`;
  if (location.hash !== h) history.replaceState(null, "", h);
}
function init() {
  document.getElementById("fecha").textContent = M.fecha;
  const mot = document.querySelector(".motivo"); for (let i = 0; i < 36; i++) { const c = i % 7 === 0 ? "o" : (i * 5 % 3 === 0 ? "c" : ""); mot.appendChild(el("i", { class: c })); }
  const tabs = document.getElementById("tabs");
  VISTAS.forEach(([v, n]) => { const b = el("button", { type: "button", role: "tab", "data-v": v, "aria-controls": "v-" + v }, n); b.addEventListener("click", () => { ST.vista = v; render(); window.scrollTo({ top: 0 }); }); tabs.appendChild(b); });
  const pills = document.getElementById("pills");
  PA.forEach(p => { const b = el("button", { type: "button", "data-p": p }, `<span class="pt" style="background:${M.color[p]}"></span>${p}`); b.addEventListener("click", () => { ST.pais = p; render(); }); pills.appendChild(b); });
  document.getElementById("pie").innerHTML = `Actividad 2 · Análisis económico y social de la estructura productiva de Argentina, Brasil, Colombia, México y Uruguay · ${M.fecha}. Matrices insumo-producto del proyecto (actividad × actividad, precios básicos, origen doméstico) y encuestas de hogares de cada país. Las cifras son las mismas del informe en Word y PDF.`;
  const m = location.hash.slice(1).split("/"); if (m[0] && RENDER[m[0]]) ST.vista = m[0]; if (m[1] && PA.includes(decodeURIComponent(m[1]))) ST.pais = decodeURIComponent(m[1]);
  render();
  if (/[?&]prueba=1/.test(location.search)) prueba();
}
function prueba() {
  /* recorre todas las vistas, países y años; deja el resultado en <body data-prueba> */
  let n = 0;
  try {
    for (const [v] of VISTAS) for (const p of PA) { ST.vista = v; ST.pais = p; render(); n++; if (v === "empleo") for (const r of DATA.emp.panel.filter(x => x.p === p)) { ST.anio[p] = r.a; render(); n++; const txt = document.getElementById("v-empleo").textContent; if (!txt.includes(fmt(r.M))) window.__errores.push(`empleo ${p} ${r.a}: no aparece ${fmt(r.M)}`); } ST.anio[p] = M.foco[p]; }
    ST.grupos = new Set(["Clave"]); ST.q = "a"; ST.vista = "encadenamientos"; render(); n++; ST.grupos = new Set(GR); ST.q = ""; ST.rel = false; ST.vista = "multiplicadores"; render(); n++; ST.rel = true;
    ST.vista = "resumen"; render();
  } catch (e) { window.__errores.push("prueba: " + e.message); }
  document.body.setAttribute("data-prueba", `${n} vistas; errores: ${window.__errores.length}${window.__errores.length ? " · " + window.__errores.join(" | ") : ""}`);
}
init();
</script>
</body>
</html>
"""


def escribir() -> Path:
    d = construir()
    for c in controles(d):
        print("✓", c)
    js = json.dumps(d, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(HTML.replace("__DATOS__", js), encoding="utf-8")
    print(f"escrito {OUT.relative_to(ROOT)} · {OUT.stat().st_size / 1e6:.2f} MB")
    return OUT


if __name__ == "__main__":
    escribir()
