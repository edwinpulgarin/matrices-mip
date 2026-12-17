"""
Capítulo de resultados de la nota metodológica ambiental (reports/metodologia_ambiental/).

Lee los mismos insumos que los libros (vector oficial, trazas y MIP publicada), rehace ε, m y la huella con la inversa de
Leontief completa y produce los análisis del capítulo «Resultados»:

  A  panorama: inventario, per cápita, intensidad del PIB, fuente IPCC y gases
  B  producción frente a consumo por macrosector y matriz origen → destino  diag(ε) L diag(f)
  C  concentración de las emisiones entre actividades
  D  intensidades y multiplicadores comparables (t por millón de dólares internacionales de 2021, PPA)
  E  parte directa e indirecta
  F  huella por componente de la demanda final (consumo, inversión, exportaciones)
  G  emisiones directas de los hogares
  H  rankings y sectores clave
  I  evolución temporal y descomposición LMDI (escala, estructura, intensidad)
  J  robustez: parte de cada multiplicador que depende de asociaciones con confianza C

Conversión a dólares internacionales de 2021: un deflactor (el implícito del PIB) y el factor PPA del PIB por país-año,
del Banco Mundial (`src/ambiental_bm.py`). Supone que los precios de todos los sectores se mueven igual.

Salidas: reports/metodologia_ambiental/resultados/ (tablas .tex y datos) y reports/metodologia_ambiental/figuras/ (PDF).
Uso:  python scripts/metodologia_resultados.py            (usa la caché si existe)
      python scripts/metodologia_resultados.py --recalcular
"""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import ambiental_resultados as ar  # noqa: E402
from ambiental_libros import PAISES, libro, vector  # noqa: E402
from ambiental_oecd import leer_libro  # noqa: E402
from src import ambiental_bm as bm  # noqa: E402
from src.ambiental_reparto import leer_trazas  # noqa: E402

DIR = ROOT / "reports" / "metodologia_ambiental"
RES = DIR / "resultados"
FIG = DIR / "figuras"
CACHE = RES / "_cache.pkl"
MACRO = ar.MACRO
ISO = {"Argentina": "ARG", "Brasil": "BRA", "Colombia": "COL", "Mexico": "MEX", "Uruguay": "URY"}
NOMBRE = {"Argentina": "Argentina", "Brasil": "Brasil", "Colombia": "Colombia", "Mexico": "México", "Uruguay": "Uruguay"}
ULTIMO = {"Argentina": 2022, "Brasil": 2020, "Colombia": 2024, "Mexico": 2018, "Uruguay": 2017}
UMBRAL_X = 0.002                    # rankings de m e ε: sólo actividades con al menos 0,2 % de la producción

GRUPO_HOG = [("1A3", "Vehículos propios (1.A.3)"), ("1A4", "Vivienda: cocción y calefacción (1.A.4)"),
             ("2F", "Gases fluorados (2.F)"), ("2D", "Lubricantes y parafinas (2.D)"), ("1B", "Fugas de gas tras el medidor (1.B)")]
# el resto: quema de residuos en traspatio o a cielo abierto (4.C.2 / 5.C.2) y categorías menores


def _grupo_hog(code: str) -> str:
    c = code.replace(".", "")
    for p, n in GRUPO_HOG:
        if c.startswith(p):
            return n
    return "Quema de residuos y otros"


def casos() -> list[tuple[str, int]]:
    out = []
    for f in sorted((ROOT / "data" / "ambiental").glob("completo_*_*.csv")):
        pais, anio = f.stem.split("_")[1], int(f.stem.split("_")[2])
        if pais in PAISES:
            out.append((pais, anio))
    return out


def calcular(pais: str, anio: int) -> dict:
    P = PAISES[pais]
    m = leer_libro(libro(P, anio))
    cod = list(m["codes"])
    E, hog, no_asig, _ = vector(pais, anio, cod)
    e = E["total_Mt"].reindex(cod).fillna(0.0).to_numpy()          # Gg
    x = m["x"].reindex(cod).to_numpy(dtype=float)
    f = m["f"].reindex(cod).to_numpy(dtype=float)
    Y = m["Y"].reindex(cod)
    A = m["Z"].reindex(index=cod, columns=cod).to_numpy() / np.where(x == 0, np.nan, x)[None, :]
    L = np.linalg.inv(np.eye(len(cod)) - np.nan_to_num(A))
    eps = np.divide(e, x, out=np.zeros_like(e), where=x != 0)
    mult = eps @ L
    h = mult * f

    if P == "Argentina":
        mc = ar.macro_argentina(anio, cod, m["names"])
    else:
        fn = {"Colombia": ar.macro_colombia, "Brasil": ar.macro_brasil, "Mexico": ar.macro_mexico, "Uruguay": ar.macro_uruguay}[P]
        mc = {c: fn(c, m["names"][c]) for c in cod}
    mac = np.array([mc[c] for c in cod])
    G = np.array([[1.0 if mac[i] == g else 0.0 for g in MACRO] for i in range(len(cod))])   # n × 8

    # matriz origen (dónde se emite) → destino (producto final que la arrastra)
    OD = (eps[:, None] * L) * f[None, :]
    od_macro = G.T @ OD @ G
    diag_act = float(np.trace(OD))

    comp = {"P3": [c for c in Y.columns if c.startswith("P.3")], "P5": [c for c in Y.columns if c.startswith("P.5")],
            "P6": [c for c in Y.columns if c.startswith("P.6")]}
    comp["Otros"] = [c for c in Y.columns if c not in sum(comp.values(), [])]
    fc = {k: Y[v].sum(axis=1).to_numpy(dtype=float) if v else np.zeros(len(cod)) for k, v in comp.items()}
    hc = {k: mult * v for k, v in fc.items()}

    # trazas: fuente IPCC, hogares y confianza
    tz = leer_trazas(pais, anio)
    pu = tz["puente"]
    rp = tz["reparto"].copy()
    rp["Gg"] = rp[["comb_CO2_Mt", "comb_CH4N2O_Mt", "no_comb_Mt"]].sum(axis=1) * 1e3
    ficha = pd.read_csv(ROOT / "data" / "ambiental" / "trazas" / f"ficha_{pais}_{anio}.csv", dtype=str).set_index("code").confianza
    rp["conf"] = rp.code.map(ficha).fillna("?")
    pu_in = pu[pu.excluida_Mt == 0]
    fuente = (pu_in.assign(g=[ar.ipcc_grupo(P, c) for c in pu_in.code]).groupby("g").total_Mt.sum() * 1e3).reindex(ar.FUENTE_IPCC).fillna(0.0)
    rh = rp[rp.codigo_mip == "HOGARES"]
    hog_comp = rh.groupby(rh.code.map(_grupo_hog)).Gg.sum()
    rs = rp[rp.codigo_mip != "HOGARES"]
    e_conf = rs.pivot_table(index="codigo_mip", columns="conf", values="Gg", aggfunc="sum").reindex(cod).fillna(0.0)
    conf_tot = rp[rp.codigo_mip != "HOGARES"].groupby("conf").Gg.sum()
    m_C = (np.divide(e_conf.get("C", pd.Series(0.0, index=cod)).to_numpy(), x, out=np.zeros(len(cod)), where=x != 0)) @ L

    # unidades comparables
    iso = ISO[P]
    k_ppp = bm.factor_a_int_millones(iso, anio, m["x_en_millones"])          # M int$2021 por unidad de x
    t = bm.tabla()
    pob = float(t.loc[(iso, anio), "poblacion"])
    pib_ppp = float(t.loc[(iso, anio), "pib_nominal"]) / 1e6 * (t.loc[(iso, bm.BASE), "deflactor"] / t.loc[(iso, anio), "deflactor"]) / t.loc[(iso, bm.BASE), "ppa"]

    act = pd.DataFrame({
        "codigo": cod, "actividad": [" ".join(str(m["names"][c]).split()) for c in cod], "macro": mac,
        "e": e, "x": x, "f": f, "x_ppp": x * k_ppp, "f_ppp": f * k_ppp,
        "eps_ppp": np.divide(e * 1e3, x * k_ppp, out=np.zeros_like(e), where=x != 0),
        "m_ppp": mult * 1e3 / k_ppp, "m_C_ppp": m_C * 1e3 / k_ppp,
        "directa": np.divide(eps, mult, out=np.zeros_like(e), where=mult > 0),
        "h": h, **{f"h_{k}": v for k, v in hc.items()}, **{f"f_{k}": v * k_ppp for k, v in fc.items()},
        "od_diag": np.diag(OD),
    })
    for g in ("A", "B", "C"):
        act[f"e_{g}"] = e_conf[g].to_numpy() if g in e_conf else 0.0
    extra = {}
    if anio == ULTIMO[P]:                       # matrices y reparto para rutas, extracción, Ghosh y escenarios
        extra = dict(A=np.nan_to_num(A), L=L, rp=rp[["code", "codigo_mip", "Gg", "conf"]].copy(),
                     tc=float(t.loc[(iso, anio), "tc_oficial"]) if "tc_oficial" in t.columns else np.nan,
                     x_en_millones=m["x_en_millones"])
    return dict(**extra,pais=P, anio=anio, n=len(cod), act=act, od_macro=pd.DataFrame(od_macro, index=MACRO, columns=MACRO),
                diag_act=diag_act, hogares=float(hog["total_Mt"]), hog_comp=hog_comp, fuente=fuente,
                gases={"co2": float(E["comb_CO2_Mt"].sum() + hog["comb_CO2_Mt"]),
                       "ch4n2o": float(E["comb_CH4N2O_Mt"].sum() + hog["comb_CH4N2O_Mt"]),
                       "nocomb": float(E["no_comb_Mt"].sum() + hog["no_comb_Mt"])},
                conf_tot=conf_tot, lulucf=float(pu.excluida_Mt.sum() * 1e3), no_asig=no_asig,
                pob=pob, pib_ppp=pib_ppp, k_ppp=k_ppp, cierre=float(h.sum() - e.sum()))


def cargar(recalcular: bool = False) -> dict:
    if CACHE.exists() and not recalcular:
        return pickle.loads(CACHE.read_bytes())
    R = {}
    for pais, anio in casos():
        r = calcular(pais, anio)
        R[(r["pais"], anio)] = r
        print(f"{r['pais']} {anio}: {r['n']} act. · e {r['act'].e.sum()/1e3:,.1f} Mt · hogares {r['hogares']/1e3:,.1f} · cierre {r['cierre']:.1e}")
    RES.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps(R))
    return R


if __name__ == "__main__":
    R = cargar("--recalcular" in sys.argv)
    if "--solo-calculo" not in sys.argv:
        import metodologia_resultados_salidas as sal
        sal.generar(R)
