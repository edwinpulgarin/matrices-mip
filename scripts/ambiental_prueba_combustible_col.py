"""
Prueba del método «emisiones desde la propia MIP» — Colombia 2018, 61 actividades.

Idea: la MIP ya dice cuánto compra cada actividad de cada combustible (matriz de utilización
a precios de comprador). Emisión de combustión de la actividad j:

    e_j = λ · Σ_p  FE_p · U[p, j]          (p = productos combustibles; FE_p en t CO2/TJ, IPCC 2006)

Supuesto declarado: el valor del combustible es proporcional a su energía (mismo precio por TJ
para todos los usuarios y todos los combustibles) y λ es una escala común.

La verdad de comparación es el DANE (CAEFM-EA): publica CO2 fósil en las MISMAS 61 actividades.

  Variante R (realista): λ único, calibrado sólo al total nacional de CO2 de combustión de EDGAR.
  Variante O (oráculo): una escala por familia (carbón, gases, líquidos) ajustada por mínimos
                        cuadrados no negativos contra el DANE → techo de lo que da el método.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import ambiental_colombia as ac
from src.parsers import colombia as co

ANIO = 2018
# t CO2 / TJ (IPCC 2006, valores por defecto) y familia
FUEL = {
    "110000": ("Carbón de hulla", 94.6, "carbón"),
    "330100": ("Coque y semicoque", 107.0, "carbón"),
    "120002": ("Gas natural", 56.1, "gases"),
    "330206": ("GLP y otros gases de petróleo", 63.1, "gases"),
    "330201": ("Gasolina", 69.3, "líquidos"),
    "330202": ("Gasolina mezclada con etanol (90% fósil)", 69.3 * 0.9, "líquidos"),
    "330203": ("Queroseno, diésel y gasóleos", 74.1, "líquidos"),
    "330204": ("Otros aceites livianos (nafta)", 73.3, "líquidos"),
}
EDGAR_COMB_2018_GG = 73_800.0     # EDGAR (IEA-EDGAR CO2) 1.A, Colombia 2018 ≈ 73.8 Mt


def main() -> None:
    d = co.parse_detallado(ac.RAW, ANIO, verbose=False)
    U = d["U_pc"]
    keys = list(d["ind_code"].keys())
    nombres = [str(d["ind_name"][k])[:60] for k in keys]
    em, _, _, _ = ac.leer_emisiones(ANIO, len(keys))
    verdad = pd.Series(em["Combustibles fósiles (CO2)"], index=keys)          # Gg CO2

    F = pd.DataFrame({c: U.loc[c, keys].astype(float) for c in FUEL}).T          # producto × actividad
    base = F.mul(pd.Series({c: v[1] for c, v in FUEL.items()}), axis=0)          # FE × uso
    e_bruta = base.sum()

    # R: una escala, total nacional = EDGAR
    lam = EDGAR_COMB_2018_GG / e_bruta.sum()
    e_R = e_bruta * lam
    # O: tres escalas por familia, NNLS contra el DANE
    fam = pd.Series({c: v[2] for c, v in FUEL.items()})
    A = np.column_stack([base.loc[fam[fam == f].index].sum().to_numpy() for f in ("carbón", "gases", "líquidos")])
    esc, _ = nnls(A, verdad.to_numpy())
    e_O = pd.Series(A @ esc, index=keys)

    def metricas(e: pd.Series) -> dict:
        s_hat, s_ver = e / e.sum(), verdad / verdad.sum()
        return {"total_Gg": e.sum(), "total/DANE": e.sum() / verdad.sum(),
                "r_participaciones": float(np.corrcoef(s_hat, s_ver)[0, 1]),
                "desajuste_%": 50 * float((s_hat - s_ver).abs().sum())}

    res = pd.DataFrame({"DANE (verdad)": metricas(verdad) | {"total/DANE": 1.0, "r_participaciones": 1.0, "desajuste_%": 0.0},
                        "R: λ único (EDGAR)": metricas(e_R), "O: 3 escalas (oráculo)": metricas(e_O)}).T
    print(res.round(3).to_string())

    # sin las dos actividades que concentran ~68% del total del DANE (refinación 043, electricidad 058)
    resto = [k for k in keys if k not in ("043", "058")]
    v2 = verdad[resto]
    filas = {}
    for nom, e in (("R: λ único (EDGAR)", e_R), ("O: 3 escalas (oráculo)", e_O)):
        e2 = e[resto]
        sh, sv = e2 / e2.sum(), v2 / v2.sum()
        grande = v2 > 0.01 * v2.sum()
        razon = (e2 / v2.replace(0, np.nan))[grande]
        filas[nom] = {"r_participaciones": float(np.corrcoef(sh, sv)[0, 1]), "desajuste_%": 50 * float((sh - sv).abs().sum()),
                      "actividades_grandes": int(grande.sum()), "dentro_de_x2": int(((razon >= 0.5) & (razon <= 2)).sum()),
                      "total/DANE": float(e2.sum() / v2.sum())}
    print("\nSin 043 y 058 (59 actividades; «grandes» = >1% del resto):")
    print(pd.DataFrame(filas).T.round(3).to_string())
    print("\nEscalas O (carbón, gases, líquidos):", np.round(esc, 3), "  λ de R:", round(lam, 3))

    t = pd.DataFrame({"actividad": nombres, "DANE": verdad.round(0), "R": e_R.round(0), "O": e_O.round(0)}, index=keys)
    t["R/DANE"] = (t.R / t.DANE.replace(0, np.nan)).round(2)
    t["O/DANE"] = (t.O / t.DANE.replace(0, np.nan)).round(2)
    t = t.sort_values("DANE", ascending=False)
    t.to_csv(ROOT / "data" / "ambiental" / "prueba_combustible_colombia_2018.csv", encoding="utf-8")
    print("\nTop 15 actividades por emisión DANE (Gg CO2):")
    print(t.head(15).to_string())
    print("\nActividades con emisión DANE > 0.5% y R/DANE fuera de [0.5, 2]:",
          int(((t.DANE > 0.005 * verdad.sum()) & ((t["R/DANE"] < 0.5) | (t["R/DANE"] > 2))).sum()),
          "de", int((t.DANE > 0.005 * verdad.sum()).sum()))


if __name__ == "__main__":
    main()
