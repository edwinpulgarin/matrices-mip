"""
Datos de la Actividad 2 (análisis económico y social de la estructura productiva), para el informe y el HTML.

Reúne, por país, los resultados ya calculados por el proyecto y los deja en tablas con nombres cortos en español:

    reports/estructural/_cache.pkl     análisis estructural (año de la encuesta de gasto)
    reports/aperturas/_aperturas.pkl   remuneraciones por sexo y área, hogares por grupo de ingreso, RAS, tipo II
    reports/aperturas/_encuestas.pkl   lo que se tomó de cada encuesta
    reports/empleo/_ocupaciones.pkl    empleo, ocupaciones y sectores prioritarios (año foco del empleo)
    empleo/MIP_con_empleo/resumen_panel.csv y el libro de multiplicadores de empleo (los 35 país-año)

Nada se recalcula aquí salvo agregados y participaciones; los controles de `validar()` comprueban que las tablas
cierran con sus fuentes.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import informe_final as IF  # noqa: E402
from actividad2_nombres import NOMBRES, acortar  # noqa: E402

PA, KE, FOCO, UNIDAD, COLOR = IF.PA, IF.KE, IF.FOCO, IF.UNIDAD, IF.COLOR
PANEL = IF.PANEL
GRUPOS = ["Clave", "Impulsor", "Base", "Independiente"]
TIPO = {"Clave": "Clave", "Impulsor (atrás)": "Impulsor", "Base (adelante)": "Base", "Independiente": "Independiente"}

S = pickle.loads((ROOT / "reports" / "estructural" / "_cache.pkl").read_bytes())
A = pickle.loads((ROOT / "reports" / "aperturas" / "_aperturas.pkl").read_bytes())
E = pickle.loads((ROOT / "reports" / "aperturas" / "_encuestas.pkl").read_bytes())
O = pickle.loads((ROOT / "reports" / "empleo" / "_ocupaciones.pkl").read_bytes())
QD = IF.QD

ANIO = {p: int(S[KE[p]]["P"]["anio"]) for p in PA}                 # año del análisis estructural
ENC_GASTO = {p: S[KE[p]]["P"]["encuesta"] for p in PA}
MONEDA = {"Argentina": "pesos", "Brasil": "reales", "Colombia": "pesos", "México": "pesos", "Uruguay": "pesos uruguayos"}
ENC_EMPLEO = {"Argentina": "EPH 2018", "Brasil": "PNAD Contínua 2018", "Colombia": "GEIH 2017", "México": "ENIGH 2018",
              "Uruguay": "ECH 2017"}
ENC_EMPLEO_FOCO = {"Argentina": "EPH 2023", "Brasil": "PNAD Contínua 2015", "Colombia": "GEIH 2023",
                   "México": "ENIGH 2018", "Uruguay": "ECH 2017"}
SIN_GASTO = {"Uruguay"}                                            # sin encuesta de gasto disponible


# ═══════════════════════════════════════════ nombres ═══════════════════════════════════════════

def _cortos_presentacion() -> dict:
    out = {}
    for p in PA:
        for d in QD[p]["mip"]["puntos"]:
            n = d["n"]
            if "…" not in n and not n.isupper():
                out[(KE[p], str(d["c"]))] = n
    return out


_CORTOS = _cortos_presentacion()


def nombre(p: str, codigo, actividad) -> str:
    k = (KE[p], str(codigo))
    return NOMBRES.get(k) or _CORTOS.get(k) or acortar(actividad)


# ═══════════════════════════════════════════ análisis estructural (año de la encuesta de gasto) ═══════════════════════

def _estructural(p: str) -> pd.DataFrame:
    k = KE[p]
    T = S[k]["T"].copy()
    T["codigo"] = T.codigo.astype(str)
    T["nombre"] = [nombre(p, c, a) for c, a in zip(T.codigo, T.actividad)]
    T["grupo"] = T.tipo.map(TIPO)
    a = A[k]
    out = a["out"].copy()
    out["codigo"] = out.codigo.astype(str)
    cols = ["codigo", "concepto", "categoria", "d1", "hh", "w", "mult_I", "mult_II", "inducido", "ratio_II_I", "ingreso_I",
            "ingreso_II", "empleo_I", "empleo_II"] + [c for c in out.columns if c.startswith(("ingI_", "ingII_"))]
    r = T.merge(out[cols], on="codigo", how="left", validate="one_to_one")
    assert r.mult_I.notna().all(), p
    assert np.allclose(r.mult_I, r.mult_prod, atol=1e-9), p
    W = a["W"].copy()
    W.index = W.index.astype(str)
    W = W.reindex(r.codigo)
    tot = W.sum(axis=1).to_numpy()
    fem = [c for c in W.columns if c.startswith("Mujer")]
    rur = [c for c in W.columns if c.endswith("rural")]
    with np.errstate(invalid="ignore", divide="ignore"):
        r["fem_rem"] = np.where(tot > 0, W[fem].sum(axis=1).to_numpy() / tot, np.nan)
        r["rur_rem"] = np.where(tot > 0, W[rur].sum(axis=1).to_numpy() / tot, np.nan) if rur else np.nan
    for c in W.columns:
        r["W_" + c] = W[c].to_numpy()
    C = a["C"].copy()
    C.index = C.index.astype(str)
    C = C.reindex(r.codigo)
    for g in C.columns:
        r["C_" + g] = C[g].to_numpy()
    return r


EST = {p: _estructural(p) for p in PA}


def rel(p: str) -> pd.DataFrame:
    """Actividades con al menos 0,2 % de la producción: las que entran en rankings, conteos y promedios."""
    return EST[p][EST[p].relevante].copy()


def _resumen(p: str) -> dict:
    k = KE[p]
    T, R, tot, a = EST[p], rel(p), S[k]["tot"], A[k]
    g = {q: R[R.grupo == q] for q in GRUPOS}
    W = a["W"]
    fem = [c for c in W.columns if c.startswith("Mujer")]
    rur = [c for c in W.columns if c.endswith("rural")]
    C = a["C"]
    cg = C.sum() / C.values.sum()
    gr = a["grupos"].set_index("grupo")
    pan = PANEL[(PANEL.pais == p) & (PANEL.anio == ANIO[p])].iloc[0]
    C0 = a["C0"]
    pre = (C0.sum() / C.sum() - 1).abs().max()                                   # desvío de columnas antes del RAS
    cambio = float((np.abs(C.values - C0.values).sum()) / (2 * C.values.sum()))  # parte del consumo que el RAS mueve
    return dict(
        pais=p, anio=ANIO[p], n=len(T), n_rel=len(R), pib_rel=R.peso_pib.sum(),
        x=tot["x"], va=tot["va"], ex=tot["ex"], zm=tot["zm"], ci_dom=tot["ci_dom"],
        top10_pib=R.peso_pib.nlargest(10).sum(), top10_exp=R.peso_export.nlargest(10).sum(),
        x_vbp=tot["ex"] / tot["x"], imp_ci=tot["zm"] / (tot["zm"] + tot["ci_dom"]), cont_imp=tot["m_tot_pond"],
        d1_vab=a["d1_tot"] / a["va_tot"],
        mI=R.mult_I.mean(), mI_min=R.mult_I.min(), mI_max=R.mult_I.max(), mI_med=R.mult_I.median(),
        mdir=R.mult_directo.mean(), mind=R.mult_indirecto.mean(),
        gh=R.mult_ghosh.mean(), gh_max=R.mult_ghosh.max(),
        mII=R.mult_II.mean(), ind=R.inducido.mean(), ratio=R.mult_II.mean() / R.mult_I.mean(),
        ingI=R.ingreso_I.mean(), ingII=R.ingreso_II.mean(),
        n_tipo={q: len(g[q]) for q in GRUPOS}, pib_tipo={q: g[q].peso_pib.sum() / R.peso_pib.sum() for q in GRUPOS},
        exp_tipo={q: g[q].peso_export.sum() / R.peso_export.sum() for q in GRUPOS},
        fem_rem=W[fem].values.sum() / W.values.sum(), rur_rem=(W[rur].values.sum() / W.values.sum()) if rur else None,
        fem_emp=float(pan.mujeres), asal=float(pan.asalariados),
        grupos=list(C.columns), c_grupo=cg.to_dict(), apc=gr.apc.to_dict(),
        d10_d1=(cg.iloc[-1] / cg.iloc[0]) if len(cg) > 1 else None,
        ras_it=int(a["ctrl"]["RAS iteraciones"]), ras_err=float(a["ctrl"]["RAS error"]), ras_pre=float(pre),
        ras_mueve=cambio, radio=float(a["ctrl"]["radio espectral A*"]),
        mult_emp=float(R.mult_empleo.mul(R.empleo).sum() / R.empleo.sum()),
        mult_emp_todas=float((T.mult_empleo.fillna(0) * T.empleo).sum() / T.empleo.sum()),
        empleo=float(T.empleo.sum()),
    )


RES = {p: _resumen(p) for p in PA}


# ═══════════════════════════════════════════ empleo (año foco) ═══════════════════════════════════════════

def _empleo(p: str) -> pd.DataFrame:
    T = O[KE[p]]["T"].copy()
    T["codigo"] = T.codigo.astype(str)
    T["nombre"] = [nombre(p, c, a) for c, a in zip(T.codigo, T.actividad)]
    pf = O[KE[p]]["perf"].copy()
    pf.index = pf.index.astype(str)
    T = T.join(pf[["mujeres", "asalariados", "nivel_alta", "nivel_media", "nivel_baja"]], on="codigo")
    return T


EMP = {p: _empleo(p) for p in PA}


def _ocupaciones(p: str) -> pd.DataFrame:
    """Empleo por ocupación (subgrupo principal), en los sectores prioritarios y en el resto."""
    g = O[KE[p]]["agg"].copy()
    g["ocup"] = g.ocup.astype(str)
    piv = g.pivot_table(index=["ocup", "nombre"], columns="prioritario", values="empleo_cn", aggfunc="sum").fillna(0)
    piv.columns = ["resto" if c is False or c == 0 else "prio" for c in piv.columns]
    piv = piv.reset_index()
    for c in ("prio", "resto"):
        piv["p_" + c] = piv[c] / piv[c].sum()
    piv["sobre"] = piv.p_prio / piv.p_resto.replace(0, np.nan)
    return piv.sort_values("prio", ascending=False)


OCU = {p: _ocupaciones(p) for p in PA}

OCUP_CORTA = {
    "Ocupaciones de la construcción edilicia, de obras de infraestructura y de redes de distribución de energía, agua potable, gas, telefonía y petróleo": "Construcción e infraestructura",
    "Ocupaciones de la gestión administrativa, planificación y control de gestión": "Gestión administrativa",
    "Agricultores y trabajadores agropecuarios calificados (mercado)": "Agricultores calificados",
    "Conductores de vehículos y operadores de equipos pesados móviles": "Conductores y operadores de equipo móvil",
    "Operarios de alimentos, confección, ebanistería y otros oficios": "Operarios de alimentos, confección y otros oficios",
    "Peones de la minería, la construcción, la manufactura y el transporte": "Peones de minería, construcción e industria",
    "Gerentes de hoteles, restaurantes, comercios y otros servicios": "Gerentes de hoteles, comercios y servicios",
    "Trabajadores en actividades agrícolas, ganaderas, forestales, caza y pesca": "Trabajadores agropecuarios y pesqueros",
    "Operadores de maquinaria industrial, ensambladores, choferes y conductores de transporte": "Operadores, ensambladores y choferes",
    "Trabajadores artesanales, en la construcción y otros oficios": "Artesanos, construcción y oficios",
    "Comerciantes, empleados en ventas y agentes de ventas": "Comerciantes y vendedores",
    "Trabajadores auxiliares en actividades administrativas": "Auxiliares administrativos",
    "Oficiales y operarios de la metalurgia, la mecánica y afines": "Operarios de la metalurgia y la mecánica",
    "Técnicos en operaciones financieras y administrativas": "Técnicos financieros y administrativos",
    "Ocupaciones de la producción industrial y artesanal": "Producción industrial y artesanal",
    "Ocupaciones de la reparación de bienes de consumo": "Reparación de bienes de consumo",
    "Ocupaciones del cuidado y la atención de personas": "Cuidado y atención de personas",
    "Ocupaciones de servicios de limpieza no domésticos": "Limpieza no doméstica",
    "Trabajadores en actividades elementales y de apoyo": "Actividades elementales y de apoyo",
    "Trabajadores en servicios personales y vigilancia": "Servicios personales y vigilancia",
}


def corta_ocup(s: str) -> str:
    s = OCUP_CORTA.get(s, s)
    if s.startswith("Ocupaciones de"):
        s = s.replace("Ocupaciones de los ", "").replace("Ocupaciones de la ", "").replace("Ocupaciones del ", "").replace("Ocupaciones de ", "")
        s = s[0].upper() + s[1:]
    return s

SEC = IF.sectores_empleo()                                   # 35 país-año del libro de multiplicadores de empleo
SEC["codigo"] = SEC.codigo.astype(str)


def foco_sec(p: str) -> pd.DataFrame:
    d = SEC[(SEC.pais == p) & (SEC.anio == FOCO[p])].copy()
    d["nombre"] = [nombre(p, c, a) for c, a in zip(d.codigo, d.actividad)]
    return d


def panel_mult() -> pd.DataFrame:
    """Numerador, denominador y multiplicador del país en cada año (los 35 país-año)."""
    rows = []
    for (p, an), d in SEC.groupby(["pais", "anio"]):
        den = d.E.sum()
        num = (d.E * d.m).sum()
        rows.append(dict(pais=p, anio=int(an), den=den, num=num, M=num / den, n=len(d), prio=int((d.prio == "sí").sum())))
    r = pd.DataFrame(rows)
    r["orden"] = r.pais.map({p: i for i, p in enumerate(PA)})
    return r.sort_values(["orden", "anio"]).drop(columns="orden").reset_index(drop=True)


PMULT = panel_mult()


def escala_l(p: str) -> tuple[float, str]:
    """Factor y texto para leer l_j y e_j: empleos por cada X unidades de moneda (valores entre 1 y 1.000)."""
    d = foco_sec(p)
    med = float(np.nanmedian(d.l[d.l > 0]))
    for f, t in ((1, "millón"), (1e3, "1.000 millones"), (1e6, "billón")):
        if med * f >= 1:
            return f, t
    return 1e6, "billón"


# ═══════════════════════════════════════════ controles ═══════════════════════════════════════════

def validar() -> list[str]:
    """Cada tabla cierra con su fuente. Devuelve la lista de controles cumplidos; detiene el armado si uno falla."""
    ok = []
    for p in PA:
        k, T, a = KE[p], EST[p], A[KE[p]]
        assert abs(T.peso_pib.sum() - 1) < 1e-9 and abs(T.peso_export.sum() - 1) < 1e-9, p
        W = a["W"]
        assert np.allclose(W.sum(axis=1).to_numpy(), a["out"].set_index("codigo").d1.reindex(W.index).to_numpy(), rtol=1e-9, atol=1e-6), p
        C = a["C"]
        assert np.allclose(C.sum(axis=1).to_numpy(), a["out"].set_index("codigo").hh.reindex(C.index).fillna(0).to_numpy(), rtol=1e-8, atol=1e-4), p
        assert a["ctrl"]["RAS error"] < 1e-9, p
        assert (T.mult_II >= T.mult_I - 1e-9).all(), p
        R = rel(p)
        assert RES[p]["n_rel"] == QD[p]["n_relevantes"], p
        assert all(RES[p]["n_tipo"][q] == QD[p]["mip"]["resumen"][q]["n"] for q in GRUPOS), p
        e = EMP[p]
        c = e[e.empleo > 0]                                          # sin empleo directo no hay multiplicador
        assert np.allclose(c.e_total, c.l_directo * c.multiplicador, rtol=1e-9), p
        f = PMULT[(PMULT.pais == p) & (PMULT.anio == FOCO[p])].iloc[0]
        pf = PANEL[(PANEL.pais == p) & (PANEL.anio == FOCO[p])].iloc[0]
        assert abs(f.M - pf.mult_empleo) < 5e-4, (p, f.M, pf.mult_empleo)
        assert abs(f.den - pf.empleo) / pf.empleo < 1e-6, p
        o = OCU[p]
        assert abs(o.prio.sum() + o.resto.sum() - e.empleo.sum()) / e.empleo.sum() < 0.02, p
        ok.append(f"{p}: participaciones, aperturas (W y C), RAS, tipo II ≥ tipo I, tipología, empleo y multiplicador")
    return ok


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for s in validar():
        print("OK", s)
    for p in PA:
        r = RES[p]
        print(p, r["anio"], f"rel {r['n_rel']}/{r['n']}", f"mI {r['mI']:.3f} mII {r['mII']:.3f} gh {r['gh']:.3f}",
              f"fem {r['fem_rem']:.3f}/{r['fem_emp']:.3f}", f"ras {r['ras_it']} pre {r['ras_pre']:.3f} mueve {r['ras_mueve']:.3f}",
              f"memp {r['mult_emp']:.3f}", escala_l(p))
