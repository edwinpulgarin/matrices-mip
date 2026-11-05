"""
Método híbrido «balance energético + MIP» — Colombia 2014-2024, 61 actividades (año por argumento; 2018 por defecto).

1. El BECO (UPME) da el CO2 físico de combustión por sector del balance y por combustible (src/energia_col.py).
2. Cada sector del balance se asigna a una o varias actividades de la MIP (tabla GRUPOS). Si es una sola,
   el valor es físico y sin supuestos. Si son varias, el CO2 de cada FAMILIA de combustible se reparte entre
   ellas en proporción a sus compras de ese combustible en la MIP (U a precios de comprador): el supuesto de
   «mismo precio» se aplica SÓLO dentro del grupo y por familia, no en toda la economía.
3. Se compara con el DANE (61 actividades) y con el balance (grupos).
"""

from __future__ import annotations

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

import ambiental_colombia as ac
from src import energia_col as ec
from src.parsers import colombia as co

ANIO = 2018
FAMILIA = {"CM": "carbón", "CQ": "carbón", "GN": "gas natural", "GI": "gas natural", "GL": "GLP",
           "GM": "gasolina", "DO": "diésel y otros", "FO": "diésel y otros", "KJ": "diésel y otros", "PT": "diésel y otros"}
PRODUCTOS = {"carbón": ["110000", "330100"], "gas natural": ["120002"], "GLP": ["330206"],
             "gasolina": ["330201", "330202"], "diésel y otros": ["330203", "330204"]}
ALIM = ["023", "026", "027", "028", "029", "030", "033", "034"]
SERV = ["062", "063+064+066", "065", "070", "071", "076", "077", "I", "J", "K", "089", "M", "N", "O", "100", "101", "Q", "R"]
# rubro(s) del balance → actividades de la MIP  ("HOGARES" = consumo final de los hogares)
GRUPOS = [
    (["ind_10"], ALIM), (["ind_11", "ind_12"], ["036"]), (["ind_13", "ind_14"], ["037"]), (["ind_15"], ["039"]),
    (["ind_16"], ["040"]), (["ind_17"], ["041"]), (["ind_18"], ["042"]), (["ind_19", "propio_hc_transformacion"], ["043"]),
    (["ind_20", "ind_21"], ["045"]), (["ind_22"], ["048"]), (["ind_23"], ["049"]), (["ind_24", "ind_25"], ["050"]),
    (["ind_26", "ind_27"], ["052"]), (["ind_28"], ["053"]), (["ind_29", "ind_30"], ["054"]), (["ind_31"], ["055"]),
    (["ind_32"], ["056"]),
    (["tr_carretero_pub_inter", "tr_carretero_pub_urb", "tr_carga_urb", "tr_carga_inter", "tr_ferroviario"], ["072"]),
    (["tr_aereo"], ["075"]), (["tr_fluvial", "tr_maritimo"], ["073"]),
    (["tr_carretero_priv_inter", "tr_carretero_priv_urb", "res_urbano", "res_rural"], ["HOGARES"]),
    (["agropecuario"], ["A0101-01", "A0101-02", "A0102", "A02", "A03"]),
    (["minero"], ["017", "019", "020", "022"]),
    (["propio_hc_extraccion", "no_aprovechado"], ["018"]),
    (["construcciones"], ["067", "068", "069"]), (["comercial_publico"], SERV), (["ct_termicas"], ["058"]),
]


def main(anio: int = ANIO) -> pd.Series:
    """Escribe `hibrido_colombia_{anio}.csv` y devuelve el CO2 de combustión (Gg) por actividad + HOGARES."""
    d = co.parse_detallado(ac.RAW, anio, verbose=False)
    U = d["U_pc"]
    keys = list(d["ind_code"].keys())
    nombres = {k: str(d["ind_name"][k])[:55] for k in keys}
    try:                                                 # el DANE publica 2014-2023: sólo para comparar
        em, hog, _, _ = ac.leer_emisiones(anio, len(keys))
        dane = pd.Series(em["Combustibles fósiles (CO2)"], index=keys)
        dane_hog = hog["Combustibles fósiles (CO2)"]
    except (KeyError, AssertionError):
        dane, dane_hog = pd.Series(np.nan, index=keys), np.nan

    B = ec.co2(anio)                                     # rubro × combustible (Gg CO2)
    ct = ec.consumo(anio)
    # autoproducción: su CO2 va a las ramas industriales en proporción a su consumo de AUT COG
    ramas = [r for r in B.index if r.startswith("ind_")]
    w = ct.loc[ramas, "AUT COG"].clip(lower=0)
    aut = B.loc["ct_autocogeneracion"]
    for r in ramas:
        B.loc[r] = B.loc[r] + aut * (w[r] / w.sum())
    B = B.drop(index=["ct_autocogeneracion", "ct_refinerias", "no_identificado", "propio_electrico", "propio_otros"], errors="ignore")

    out = pd.Series(0.0, index=keys + ["HOGARES"])
    usados = set()
    for rubros, acts in GRUPOS:
        usados |= set(rubros)
        fam_co2 = pd.Series({f: sum(B.loc[r, c] for r in rubros for c in B.columns if FAMILIA.get(c) == f) for f in PRODUCTOS})
        for f, e_f in fam_co2.items():
            if e_f == 0:
                continue
            if len(acts) == 1:
                out[acts[0]] += e_f
                continue
            compra = pd.Series({a: float(U.loc[PRODUCTOS[f], a].sum()) if a in U.columns else 0.0 for a in acts})
            if compra.sum() <= 0:
                compra = pd.Series({a: float(U[a].sum()) for a in acts})      # sin compras del combustible: por consumo intermedio
            out[acts] += e_f * compra / compra.sum()
    sin_asignar = float(B.drop(index=[r for r in B.index if r in usados]).sum().sum())

    print(f"CO2 del balance asignado a las 61 actividades + hogares: {out.sum():,.0f} Gg  (sin asignar: {sin_asignar:,.0f} Gg)")
    acts = out.drop("HOGARES")
    print(f"  hogares: híbrido {out['HOGARES']:,.0f} Gg   DANE {dane_hog:,.0f} Gg")
    print(f"  actividades: híbrido {acts.sum():,.0f} Gg   DANE {dane.sum():,.0f} Gg  (ratio {acts.sum() / dane.sum():.2f})")

    # cuántas actividades salen de UN rubro del balance (sin reparto por compras) y cuánto CO2 representan
    directas = [a for _, ac_ in GRUPOS if len(ac_) == 1 and ac_[0] != "HOGARES" for a in ac_]
    print(f"  asignación directa (1 rubro ↔ 1 actividad): {len(directas)} actividades, {acts[directas].sum() / acts.sum():.0%} del CO2")

    t = pd.DataFrame({"actividad": [nombres[k] for k in keys], "DANE": dane.round(0), "hibrido": acts.round(0)})
    t["h/DANE"] = (t.hibrido / t.DANE.replace(0, np.nan)).round(2)
    t = t.sort_values("hibrido", ascending=False)
    t.to_csv(ROOT / "data" / "ambiental" / f"hibrido_colombia_{anio}.csv", encoding="utf-8")
    print("\nTop 14 por CO2 híbrido (Gg):")
    print(t.head(14).to_string())

    # comparación con el DANE sin las dos actividades donde el DANE se aparta del balance
    resto = [k for k in keys if k not in ("043", "058")]
    sh, sv = acts[resto] / acts[resto].sum(), dane[resto] / dane[resto].sum()
    print(f"\nResto (59 act.): r de participaciones híbrido vs DANE = {np.corrcoef(sh, sv)[0, 1]:.3f};  desajuste = {50 * (sh - sv).abs().sum():.1f}%")
    print(f"043 refinación: híbrido {acts['043']:,.0f} vs DANE {dane['043']:,.0f};  058 electricidad: híbrido {acts['058']:,.0f} vs DANE {dane['058']:,.0f}")
    return out


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else ANIO)
