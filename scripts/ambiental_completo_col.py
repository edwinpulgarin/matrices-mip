"""
Vector completo de emisiones de GEI para las 61 actividades de la MIP Colombia 2018 + hogares.

 · Combustión CO2: balance energético UPME (BECO) asignado a las actividades (scripts/ambiental_hibrido_col.py).
 · Combustión CH4 y N2O: relación EDGAR (CH4+N2O)/CO2 de 1.A aplicada en la misma distribución.
 · Fugitivas, procesos industriales, agro y residuos: EDGAR (IPCC 2006, PCG AR5) asignadas DIRECTO a la
   actividad que las genera (tabla NO_COMB); sólo la agricultura reparte entre cultivos por valor de producción.
 · F-gases (2.F, refrigerantes) y 5.A: no tienen una actividad generadora única → partida «no asignada».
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
import ambiental_hibrido_col as hb
from src.parsers import colombia as co

ANIO = 2018
EDGAR_AR5 = ROOT / "data" / "ambiental" / "edgar" / "ar5" / "x" / "EDGAR_AR5_GHG_1970_2024.xlsx"
EDGAR_CO2 = ROOT / "data" / "ambiental" / "edgar" / "co2" / "x" / "IEA_EDGAR_CO2_1970_2024.xlsx"
# código IPCC 2006 → actividades de la MIP (None = no asignada)
NO_COMB = {
    "1.B.1": ["017"], "1.B.2": ["018"],
    "2.A.1": ["049"], "2.A.2": ["049"], "2.A.3": ["049"], "2.A.4": ["049"], "2.B": ["045"], "2.C": ["050"],
    "2.D": ["056"], "2.G": ["056"], "2.F": None,
    "3.A.1": ["A0102"], "3.A.2": ["A0102"], "3.C.6": ["A0102"],
    "3.C.2": ["A0101-01", "A0101-02"], "3.C.3": ["A0101-01", "A0101-02"], "3.C.4": ["A0101-01", "A0101-02", "A0102"],
    "3.C.5": ["A0101-01", "A0101-02", "A0102"], "3.C.7": ["A0101-01"], "5.A": None,
    "4.A": ["063+064+066"], "4.B": ["063+064+066"], "4.C": ["063+064+066"], "4.D": ["063+064+066"], "4.E": ["063+064+066"],
}


def main(anio: int = ANIO) -> None:
    d = co.parse_detallado(ac.RAW, anio, verbose=False)
    keys = list(d["ind_code"].keys())
    x = d["V_pi"].sum(axis=0).astype(float).reindex(keys).fillna(0.0)   # producción por actividad

    # 1) combustión CO2 (balance) — reutiliza el cálculo del híbrido
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        out = hb.main(anio)
    comb = out.reindex(keys).fillna(0.0) / 1e3                                                 # Mt
    hog_comb = float(out["HOGARES"]) / 1e3                                                      # Mt (BECO: residencial + vehículos privados)

    # 2) EDGAR
    a = pd.read_excel(EDGAR_AR5, "IPCC 2006", header=9)
    a = a[(a.Country_code_A3 == "COL") & (a.fossil_bio == "fossil")].set_index("ipcc_code_2006_for_standard_report")[f"Y_{anio}"] / 1e3
    c = pd.read_excel(EDGAR_CO2, "IPCC 2006", header=9)
    c = c[(c.Country_code_A3 == "COL") & (c.fossil_bio == "fossil")].set_index("ipcc_code_2006_for_standard_report")[f"Y_{anio}"] / 1e3
    codes_1A = [i for i in a.index if str(i).startswith("1.A")]
    ch4n2o_1A = float(a[codes_1A].sum() - c.reindex(codes_1A).fillna(0).sum())
    k_gas = 1 + ch4n2o_1A / float(c.reindex(codes_1A).fillna(0).sum())
    comb_tot = comb * k_gas
    hog_tot = hog_comb * k_gas

    # 3) no combustión
    nocomb = pd.Series(0.0, index=keys); no_asig = 0.0
    for code, acts in NO_COMB.items():
        v = float(np.nan_to_num(a.get(code, 0)))
        if not acts:
            no_asig += v
            continue
        w = x[acts].clip(lower=0)
        if len(acts) > 1 and w.sum() <= 0:
            raise SystemExit(f'sin producción para repartir {code}: {acts}')
        nocomb[acts] += v * (w / w.sum() if len(acts) > 1 else 1.0)

    tot = comb_tot + nocomb
    res = pd.DataFrame({"actividad": [str(d["ind_name"][k])[:60] for k in keys], "comb_CO2_Mt": comb.round(3),
                        "comb_CH4N2O_Mt": (comb_tot - comb).round(3), "no_comb_Mt": nocomb.round(3), "total_Mt": tot.round(3)}, index=keys)
    res.loc["HOGARES"] = ["Hogares (residencial + vehículos privados)", hog_comb, hog_tot - hog_comb, 0.0, hog_tot]
    res.loc["NO_ASIGNADA"] = ["F-gases y deposición atmosférica (sin actividad única)", 0.0, 0.0, no_asig, no_asig]
    # Método anterior (EDGAR). No escribe sobre el vector oficial, que sale de scripts/ambiental_vectores.py.
    res.to_csv(ROOT / "data" / "ambiental" / "_descartados" / f"completo_edgar_colombia_{anio}.csv", encoding="utf-8")

    edgar_total = float(np.nansum(a))
    print(f"Σ vector = {res.total_Mt.sum():.1f} Mt   |   EDGAR total sin UTCUTS = {edgar_total:.1f} Mt   |   razón {res.total_Mt.sum() / edgar_total:.3f}")
    print(f"  combustión (con CH4+N2O ×{k_gas:.3f}): actividades {comb_tot.sum():.1f} + hogares {hog_tot:.1f} Mt")
    print(f"  no combustión: {nocomb.sum():.1f} Mt asignadas + {no_asig:.1f} Mt no asignadas")
    print(f"  actividades con emisión > 0: {int((tot > 0).sum())} de {len(keys)}")
    print("\nTop 12 actividades:")
    print(res.drop(["HOGARES", "NO_ASIGNADA"]).sort_values("total_Mt", ascending=False).head(12).to_string())


if __name__ == "__main__":
    for y in ([int(v) for v in sys.argv[1:]] or [ANIO]):
        print(f"\n══ Colombia {y} ══")
        main(y)
