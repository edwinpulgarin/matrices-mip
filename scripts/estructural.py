"""
Análisis estructural y multiplicadores de la MIP doméstica, todos los sectores, un año por país.

    py -3 scripts/estructural.py [pais ...]          # calcula y deja reports/estructural/_cache.pkl
    py -3 scripts/estructural.py --solo-calculo

Año por país: el que se puede vincular con la encuesta de presupuesto de los hogares (para la apertura por decil que viene
después): Argentina 2018 (ENGHo 2017-18), Brasil 2018 (POF 2017-18), Colombia 2017 (ENPH 2016-17), México 2018
(ENIGH 2018), Uruguay 2017 (ENGIH 2016-17).

Notación (industria × industria, precios básicos, doméstico; todo sale del libro publicado de cada país):
    Z          consumo intermedio doméstico                x   producción bruta
    zm_j       consumo intermedio importado de j           va_j valor agregado bruto     t_j impuestos netos s/ productos
    f          demanda final doméstica (P.3, P.5, P.6…)    ex_j exportaciones (P.6) de producción doméstica
    A = Z x̂⁻¹   L = (I − A)⁻¹                               B = x̂⁻¹ Z    G = (I − B)⁻¹     (Ghosh)
Identidad de columna: i'A + m' + v' + τ' = i'  ⇒  (m + v + τ)' L = i'  ⇒  el contenido total de valor agregado
doméstico de una unidad de demanda final es 1 − contenido importado − impuestos (deja de ser la identidad trivial = 1
que daba la MIP con el VA agregado; ver docstring de src/analisis.py).

Indicadores por sector j:
    peso_pib     va_j / Σ va                       peso_x   x_j / Σ x
    peso_export  ex_j / Σ ex                       orient_export  ex_j / x_j
    CW_atras     Σ_i z_ij / x_j                    (Chenery-Watanabe, directo hacia atrás)
    CW_adelante  Σ_k z_jk / x_j                    (directo hacia adelante: parte de la producción que va a uso intermedio)
    BL           (Σ_i L_ij / n) / (Σ L / n²)       Rasmussen hacia atrás
    FL           (Σ_k L_jk / n) / (Σ L / n²)       Rasmussen hacia adelante con Leontief (versión clásica)
    FL_ghosh     (Σ_k G_jk / n) / (Σ G / n²)       hacia adelante con Ghosh (recomendado: Miller y Blair 2009, §12.2)
    CV_atras     dispersión de la columna de L (alto = arrastra mucho a pocos sectores)
    mult_prod    Σ_i L_ij      = 1 (inicial) + Σ_i A_ij (directo) + resto (indirecto)
    mult_ghosh   Σ_k G_jk      producción total que habilita una unidad de insumo primario en j
    m_dir        zm_j / x_j    insumo importado por unidad producida;  m_ci = zm_j / (Σ_i z_ij + zm_j)
    m_tot        (m' L)_j      contenido importado directo + indirecto por unidad de demanda final de j
    v_tot        (v' L)_j      contenido de valor agregado doméstico por unidad de demanda final de j
    empleo: l_j = E_j / x_j, e_j = (l' L)_j, multiplicador tipo I = e_j / l_j (donde hay vector de empleo)
Tipología (Rasmussen con BL y FL_ghosh): clave (≥1, ≥1), impulsor/atrás (≥1, <1), base/adelante (<1, ≥1), independiente.
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from ambiental_oecd import _hoja, leer_libro  # noqa: E402

OUT = ROOT / "reports" / "estructural"
CACHE = OUT / "_cache.pkl"
UMBRAL_X = 0.002            # sectores con < 0,2 % de la producción: se calculan pero no entran a los rankings

PAISES = {
    "argentina": dict(pais="Argentina", nombre="Argentina", anio=2018, libro="MIP_Argentina_2018_LIBRO.xlsx",
                      moneda="pesos", encuesta="ENGHo 2017-18 (INDEC)"),
    "brasil": dict(pais="Brasil", nombre="Brasil", anio=2018, libro="MIP_Brasil_2018_LIBRO.xlsx",
                   moneda="reales", encuesta="POF 2017-18 (IBGE)"),
    "colombia": dict(pais="Colombia", nombre="Colombia", anio=2017, libro="MIP_Colombia_2017_LIBRO.xlsx",
                     moneda="pesos", encuesta="ENPH 2016-17 (DANE)"),
    "mexico": dict(pais="Mexico", nombre="México", anio=2018, libro="MIP_Mexico_2018_LIBRO_OFICIAL.xlsx",
                   moneda="pesos", encuesta="ENIGH 2018 (INEGI)"),
    "uruguay": dict(pais="Uruguay", nombre="Uruguay", anio=2017, libro="MIP_Uruguay_2017_LIBRO.xlsx",
                    moneda="pesos uruguayos", encuesta="ENGIH 2016-17 (INE)"),
}

TIPO = {(True, True): "Clave", (True, False): "Impulsor (atrás)", (False, True): "Base (adelante)",
        (False, False): "Independiente"}


def _vectores(ruta: Path, codes: list[str]) -> pd.DataFrame:
    """Lee la hoja de vectores completa (VAB, impuestos, zm) por nombre de columna."""
    wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    ws = _hoja(wb, r"Vectores")
    filas = list(ws.iter_rows(values_only=True))
    wb.close()
    h = next(i for i, r in enumerate(filas) if r[0] == "Código")
    col = {str(v): j for j, v in enumerate(filas[h]) if v}

    def j(prefijo):
        return next(i for k, i in col.items() if k.startswith(prefijo))
    d = {str(r[0]): r for r in filas[h + 1:h + 1 + len(codes)]}
    return pd.DataFrame({
        "va": [float(d[c][j("Valor Agregado Bruto")] or 0) for c in codes],
        "t": [float(d[c][j("Impuestos netos")] or 0) for c in codes],
        "zm": [float(d[c][j("Consumo intermedio importado")] or 0) for c in codes],
    }, index=codes)


def _empleo(clave: str, anio: int) -> tuple[pd.Series | None, str]:
    """Vector de empleo por actividad (puestos), reutilizando scripts/empleo_multiplicadores.py."""
    import empleo_multiplicadores as em
    if clave not in em.FUENTES:
        return None, "sin vector de empleo"
    try:
        R = em.calcular(clave, anio)
    except (SystemExit, Exception) as e:                           # noqa: BLE001
        return None, f"sin vector de empleo ({type(e).__name__}: {e})"
    T = R["T"].set_index("codigo")
    return T["empleo"].astype(float), R["fuente"]


def calcular(clave: str) -> dict:
    P = PAISES[clave]
    ruta = ROOT / "matrices" / P["pais"] / P["libro"]
    m = leer_libro(ruta)
    codes, k = m["codes"], m["x_en_millones"]
    n = len(codes)
    Z = m["Z"].loc[codes, codes].to_numpy(float) * k
    x = m["x"].reindex(codes).to_numpy(float) * k
    f = m["f"].reindex(codes).to_numpy(float) * k
    Y = m["Y"].reindex(codes).fillna(0.0).astype(float) * k
    vec = _vectores(ruta, codes) * k
    va, t, zm = vec.va.to_numpy(), vec.t.to_numpy(), vec.zm.to_numpy()
    col_ex = next(c for c in Y.columns if "Exportaciones" in c)
    ex = Y[col_ex].to_numpy()

    xs = np.where(x > 0, x, np.nan)
    A = np.nan_to_num(Z / xs[None, :])
    B = np.nan_to_num(Z / xs[:, None])
    I = np.eye(n)
    L = np.linalg.inv(I - A)
    G = np.linalg.inv(I - B)

    # controles de la MIP
    ctrl = {
        "fila": float(np.nanmax(np.abs(Z.sum(1) + f - x) / np.where(x > 0, x, 1))),
        "columna": float(np.nanmax(np.abs(Z.sum(0) + zm + va + t - x) / np.where(x > 0, x, 1))),
        "Lf=x": float(np.max(np.abs(L @ f - x)) / x.max()),
    }
    m_dir = np.nan_to_num(zm / xs)
    v_dir = np.nan_to_num(va / xs)
    t_dir = np.nan_to_num(t / xs)
    m_tot, v_tot, t_tot = m_dir @ L, v_dir @ L, t_dir @ L
    ctrl["m+v+t=1"] = float(np.max(np.abs(np.where(x > 0, m_tot + v_tot + t_tot - 1, 0))))
    # Ghosh: x' = v_prim' G, con v_prim = va + t + zm (insumos primarios). Control: (zm+va+t)' G = x'
    prim = zm + va + t
    ctrl["Ghosh"] = float(np.max(np.abs(prim @ G - x)) / x.max())

    colL, filL, filG = L.sum(0), L.sum(1), G.sum(1)
    bl = colL / n / (L.sum() / n ** 2)
    fl = filL / n / (L.sum() / n ** 2)
    flg = filG / n / (G.sum() / n ** 2)
    cv = np.std(L, axis=0, ddof=0) / (colL / n)
    ci_dom = Z.sum(0)
    T = pd.DataFrame({
        "codigo": codes, "actividad": [m["names"][c] for c in codes],
        "x": x, "va": va, "zm": zm, "ex": ex, "f": f,
        "peso_x": x / x.sum(), "peso_pib": va / va.sum(), "peso_export": ex / ex.sum() if ex.sum() else 0.0,
        "orient_export": np.nan_to_num(ex / xs), "va_x": v_dir,
        "CW_atras": np.nan_to_num(ci_dom / xs), "CW_adelante": np.nan_to_num(Z.sum(1) / xs),
        "BL": bl, "FL": fl, "FL_ghosh": flg, "CV_atras": cv,
        "mult_prod": colL, "mult_directo": A.sum(0), "mult_indirecto": colL - 1 - A.sum(0),
        "mult_ghosh": filG,
        "m_dir": m_dir, "m_ci": np.nan_to_num(zm / np.where(ci_dom + zm > 0, ci_dom + zm, np.nan)),
        "m_tot": m_tot, "v_tot": v_tot, "t_tot": t_tot,
        "import_inducidas": m_tot * f,          # importaciones intermedias que activa la demanda final de j
    })
    T["tipo"] = [TIPO[(b >= 1, g >= 1)] for b, g in zip(T.BL, T.FL_ghosh)]
    T["tipo_leontief"] = [TIPO[(b >= 1, g >= 1)] for b, g in zip(T.BL, T.FL)]
    T["relevante"] = T.peso_x >= UMBRAL_X
    T["tipo_CW"] = [("Manufactura intermedia" if a >= .5 and d >= .5 else "Manufactura final" if a >= .5 else
                     "Primario intermedio" if d >= .5 else "Primario final")
                    for a, d in zip(T.CW_atras, T.CW_adelante)]

    # empleo
    E, fuente_emp = _empleo(clave, P["anio"])
    if E is not None:
        E = E.reindex(codes).fillna(0.0).to_numpy()
        l = np.nan_to_num(E / xs)
        e = l @ L
        T["empleo"] = E
        T["l_dir"] = l
        T["e_tot"] = e
        T["mult_empleo"] = np.where(l > 0, e / np.where(l > 0, l, 1), np.nan)
        T["empleo_sostenido"] = e * f
        ctrl["empleo"] = float(T.empleo_sostenido.sum() / E.sum() - 1)

    # descomposición de la demanda final por componente: producción, VA, importaciones y empleo que sostiene
    comp = {}
    for c in Y.columns:
        y = Y[c].to_numpy()
        if not np.abs(y).sum():
            continue
        xc = L @ y
        comp[c] = dict(f=float(y.sum()), x=float(xc.sum()), va=float(v_dir @ xc), m=float(m_dir @ xc),
                       empleo=float(T.l_dir.to_numpy() @ xc) if E is not None else np.nan)

    tot = dict(x=float(x.sum()), va=float(va.sum()), zm=float(zm.sum()), ex=float(ex.sum()), f=float(f.sum()),
               t=float(t.sum()), ci_dom=float(Z.sum()), n=n,
               mult_medio=float(colL.mean()), mult_pond=float(colL @ f / f.sum()),
               ghosh_medio=float(filG.mean()), m_tot_pond=float(m_tot @ f / f.sum()),
               empleo=float(E.sum()) if E is not None else np.nan)
    return dict(P=P, clave=clave, T=T, comp=comp, tot=tot, ctrl=ctrl, fuente_emp=fuente_emp, unidad=m["unidad"],
                A=A, L=L, G=G, codes=codes)


def calcular_todo(claves: list[str] | None = None, recalcular: bool = False) -> dict:
    R = {}
    if CACHE.exists() and not recalcular:
        R = pickle.loads(CACHE.read_bytes())
    for c in claves or list(PAISES):
        if c not in R or recalcular:
            print(f"· {PAISES[c]['nombre']} {PAISES[c]['anio']}")
            R[c] = calcular(c)
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps(R))
    return R


def resumen(R: dict) -> None:
    for c, r in R.items():
        T, t = r["T"], r["tot"]
        print(f"\n{r['P']['nombre']} {r['P']['anio']}  n={t['n']}  controles " +
              "  ".join(f"{k}={v:.1e}" for k, v in r["ctrl"].items()))
        print(f"  mult. medio {t['mult_medio']:.3f}  ponderado {t['mult_pond']:.3f}  Ghosh medio {t['ghosh_medio']:.3f}  "
              f"contenido importado (pond. f) {t['m_tot_pond']:.1%}  empleo: {r['fuente_emp'][:50]}")
        print("  tipos:", T[T.relevante].tipo.value_counts().to_dict())


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    R = calcular_todo(args or None, recalcular="--recalcular" in sys.argv or bool(args))
    resumen(R)
