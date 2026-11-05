"""
Brasil — emisiones de GEI por actividad de la MIP (67/68 actividades) con el método híbrido «balance energético + MIP».

 · Combustión CO2: Balanço Energético Nacional (EPE), por rubro (ramas industriales, transporte, sector energético, hogares…)
   y combustible, con factores IPCC (src/energia_bra.py).
 · Un rubro del BEN → una actividad de la MIP: valor físico, sin reparto. Un rubro → varias actividades: el CO2 de cada
   familia de combustible se reparte por las compras de ese combustible de cada actividad en la MIP.
 · Transporte carretero: parte a los hogares (vehículos privados) según la relación consumo de las familias / consumo
   intermedio de ese combustible en la MIP; el resto a transporte terrestre.
 · Autoproducción eléctrica: a las ramas industriales según su consumo final de electricidad.
 · CH4 y N2O de combustión: razón EDGAR (CH4+N2O)/CO2 de 1.A. Fugitivas, procesos, agro y residuos: EDGAR directo.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src import energia_bra as eb
from src.parsers.brasil import parse
from src.parsers.brasil_mip import parse as parse_mip

RAW = Path(r"c:/Users/edwin/Documents/MIP V2/data/raw/brasil")
AR5 = ROOT / "data" / "ambiental" / "edgar" / "ar5" / "x" / "EDGAR_AR5_GHG_1970_2024.xlsx"
CO2F = ROOT / "data" / "ambiental" / "edgar" / "co2" / "x" / "IEA_EDGAR_CO2_1970_2024.xlsx"

FAM = {"petróleo": "petroleo", "gas natural": "gas", "gas de ciudad y coquería": "gas", "carbón vapor": "carbon",
       "carbón metalúrgico": "carbon", "coque de carbón": "carbon", "diésel": "diesel", "óleo combustible": "oleo",
       "gasolina": "gasolina", "GLP": "otros_ref", "nafta": "nafta", "querosene": "qav",
       "otras secundarias de petróleo": "otros_ref", "alcatrán": "otros_ref"}
PROD = {"petroleo": ["06801"], "gas": ["35001", "06801"], "carbon": ["05801"], "diesel": ["19915"], "oleo": ["19914"],
        "gasolina": ["19912"], "nafta": ["19913"], "qav": ["19911"], "otros_ref": ["19916"]}
FAM_HOGAR_RUTA = ("gasolina", "diesel", "gas", "otros_ref")
SERV = ["4500", "4680", "5280", "5500", "5600", "5800", "5980", "6100", "6280", "6480", "6800", "6980", "7180", "7380", "7700",
        "7880", "8000", "8400", "8591", "8592", "8691", "8692", "9080", "9480"]
RAMAS = {                                              # rama industrial del BEN → actividades de la MIP
    "cimento": ["2300"], "ceramica": ["2300"], "ferro_gusa": ["2491"], "ferro_ligas": ["2491"], "nao_ferrosos": ["2492"],
    "mineracao": ["0580", "0791", "0792"], "quimica": ["2091", "2092", "2093", "2100"],
    "alimentos": ["1091", "1092", "1093", "1100"], "textil": ["1300", "1400", "1500"], "papel": ["1700"],
    "outros_industria": ["1200", "1600", "1800", "2200", "2500", "2600", "2700", "2800", "2991", "2992", "3000", "3180", "3300"],
}
OTROS = {                                              # rubro no industrial → actividades
    "sector_energetico": ["0680", "1991", "1992", "3500"], "centrales_publicas": ["3500"], "agropecuario": ["0191", "0192", "0280"],
    "comercial": SERV, "publico": SERV, "aereo": ["5100"], "hidroviario": ["5000"], "ferroviario": ["4900"],
}
NO_COMB = {
    "1.B.1": ["0580"], "1.B.2": ["0680"], "2.A.1": ["2300"], "2.A.2": ["2300"], "2.A.3": ["2300"], "2.A.4": ["2300"],
    "2.B": ["2091"], "2.C": ["2491", "2492"], "2.D": None, "2.G": None, "2.F": None, "5.A": None,
    "3.A.1": ["0192"], "3.A.2": ["0192"], "3.C.6": ["0192"], "3.C.2": ["0191"], "3.C.3": ["0191"], "3.C.7": ["0191"],
    "3.C.4": ["0191", "0192"], "3.C.5": ["0191", "0192"],
    "4.A": ["3680"], "4.B": ["3680"], "4.C": ["3680"], "4.D": ["3680"], "4.E": ["3680"],
}


def _edgar(anio: int):
    a = pd.read_excel(AR5, "IPCC 2006", header=9)
    a = a[(a.Country_code_A3 == "BRA") & (a.fossil_bio == "fossil")].set_index("ipcc_code_2006_for_standard_report")[f"Y_{anio}"] / 1e3
    c = pd.read_excel(CO2F, "IPCC 2006", header=9)
    c = c[(c.Country_code_A3 == "BRA") & (c.fossil_bio == "fossil")].set_index("ipcc_code_2006_for_standard_report")[f"Y_{anio}"] / 1e3
    return a.fillna(0.0), c.fillna(0.0)


def combustion(anio: int) -> dict:
    """CO2 de combustión del BEN (Gg) asignado a las actividades de la MIP y a los hogares, sin EDGAR.
    `scripts/ambiental_bra_mcti.py` lo usa sólo como clave de reparto dentro de las categorías del inventario."""
    try:
        d = parse_mip(RAW, anio)
    except Exception:
        d = parse(RAW, anio)
    U = d["U_pc"]
    Y = d["Y_pc"] if "Y_pc" in d else d["Y_dom"].add(d["Y_imp"], fill_value=0)
    keys = list(d["ind_code"].keys())
    x = d["V_pi"].sum(axis=0).astype(float).reindex(keys).fillna(0.0)
    hog_col = [c_ for c_ in Y.columns if "fam" in str(c_).lower()][0]
    B = eb.co2(anio)
    B0 = B.copy()
    ele = eb.electricidad_final(anio)

    # autoproducción → ramas industriales
    ramas = list(RAMAS)
    ramas_ben = ["cimento", "ferro_gusa", "ferro_ligas", "mineracao", "nao_ferrosos", "quimica", "alimentos", "textil", "papel", "ceramica", "outros_industria"]
    w = ele.reindex(ramas_ben).fillna(0).clip(lower=0)
    B = B.copy()
    for r in ramas_ben:
        B.loc[r] = B.loc[r] + B.loc["centrales_autoprodutoras"] * (w[r] / w.sum())

    # parte de hogares en el transporte carretero, por familia
    share_hog = {}
    for f in FAM_HOGAR_RUTA:
        pr = [p for p in PROD[f] if p in U.index]
        hh = float(Y.loc[pr, hog_col].sum()); it = float(U.loc[pr].to_numpy().sum())
        share_hog[f] = hh / (hh + it) if hh + it > 0 else 0.0

    out = pd.Series(0.0, index=keys + ["HOGARES"])

    def repartir(co2_f: dict, acts: list):
        acts = [k for k in acts if k in keys]
        for f, e in co2_f.items():
            if e == 0:
                continue
            if len(acts) == 1:
                out[acts[0]] += e
                continue
            pr = [p for p in PROD[f] if p in U.index]
            compra = pd.Series({k: float(U.loc[pr, k].sum()) for k in acts})
            if compra.sum() <= 0:
                compra = pd.Series({k: float(U[k].sum()) for k in acts})
            out[acts] += e * compra / compra.sum()

    def por_familia(rubro: str) -> dict:
        r = {}
        for fuente, e in B.loc[rubro].items():
            r[FAM[fuente]] = r.get(FAM[fuente], 0.0) + float(e)
        return r

    directas = 0.0
    for rama, acts in RAMAS.items():
        repartir(por_familia(rama), acts)
        if len([k for k in acts if k in keys]) == 1:
            directas += B.loc[rama].sum()
    for rub, acts in OTROS.items():
        repartir(por_familia(rub), acts)
        if len([k for k in acts if k in keys]) == 1:
            directas += B.loc[rub].sum()
    fam_rod = por_familia("rodoviario")
    rod_hog = {f: e * share_hog.get(f, 0.0) for f, e in fam_rod.items()}
    out["HOGARES"] += sum(rod_hog.values()) + B.loc["residencial"].sum()
    repartir({f: e - rod_hog[f] for f, e in fam_rod.items()}, ["4900"])
    directas += sum(fam_rod.values()) - sum(rod_hog.values())
    sin_ident = float(B.loc["nao_identificado"].sum())
    return {"out": out, "d": d, "keys": keys, "x": x, "B": B, "B0": B0, "directas": directas, "sin_ident": sin_ident,
            "s_hog_rod": sum(rod_hog.values()) / sum(fam_rod.values()), "ramas_ben": ramas_ben}


def calcular(anio: int, a=None, c=None) -> dict:
    k = combustion(anio)
    out, d, keys, x, B, B0 = k["out"], k["d"], k["keys"], k["x"], k["B"], k["B0"]
    directas, sin_ident, ramas_ben = k["directas"], k["sin_ident"], k["ramas_ben"]
    if a is None:
        a, c = _edgar(anio)

    comb = out / 1e3                                                                  # Gg → Mt
    cod_1A = [i for i in a.index if str(i).startswith("1.A")]
    k_gas = 1 + float(a[cod_1A].sum() - c.reindex(cod_1A).fillna(0).sum()) / float(c.reindex(cod_1A).fillna(0).sum())
    nocomb = pd.Series(0.0, index=keys); no_asig = 0.0
    for code, acts in NO_COMB.items():
        v = float(a.get(code, 0.0))
        acts = [k for k in (acts or []) if k in keys]
        if not acts:
            no_asig += v
            continue
        wv = x[acts].clip(lower=0)
        nocomb[acts] += v * (wv / wv.sum() if len(acts) > 1 else 1.0)
    total = comb.copy(); total[keys] = comb[keys] * k_gas + nocomb; total["HOGARES"] = comb["HOGARES"] * k_gas

    # triangulación BEN vs EDGAR (CO2 de combustión, Mt)
    s = B0.sum(axis=1) / 1e3
    ind = sum(s[r] for r in ramas_ben)
    cent = s["centrales_publicas"] + s["centrales_autoprodutoras"]
    tri = pd.DataFrame([
        ("Electricidad y calor (centrales)", cent, c.get("1.A.1.a", 0)),
        ("Industria (ramas)", ind, c.get("1.A.2", 0)),
        ("  Centrales + industria", cent + ind, c.get("1.A.1.a", 0) + c.get("1.A.2", 0)),
        ("Sector energético / refinación", s["sector_energetico"], c.get("1.A.1.bc", 0)),
        ("Transporte carretero", s["rodoviario"], c.get("1.A.3.b_noRES", 0)),
        ("Aire + agua + ferrocarril", s["aereo"] + s["hidroviario"] + s["ferroviario"], c.get("1.A.3.a", 0) + c.get("1.A.3.c", 0) + c.get("1.A.3.d", 0) + c.get("1.A.3.e", 0)),
        ("Residencial, comercial, público, agro", s["residencial"] + s["comercial"] + s["publico"] + s["agropecuario"], c.get("1.A.4", 0) + c.get("1.A.5", 0)),
    ], columns=["bloque", "BEN_Mt", "EDGAR_Mt"]).set_index("bloque")
    tri.loc["TOTAL"] = tri.drop(index="  Centrales + industria").sum()
    tri["BEN/EDGAR"] = tri.BEN_Mt / tri.EDGAR_Mt
    res = {"anio": anio, "n_act": len(keys), "total_Mt": float(total.sum() + no_asig), "edgar_Mt": float(a.sum()),
           "comb_Mt": float(comb.sum()), "directa_%": directas / float(B.drop(index=["nao_identificado"]).sum().sum()) * 100,
           "sin_identificar_Mt": sin_ident / 1e3, "hogares_Mt": float(total["HOGARES"]), "no_asignada_Mt": no_asig}
    return {"res": res, "tri": tri, "vector": total, "d": d, "nocomb": nocomb, "comb": comb, "k_gas": k_gas}


def main() -> None:
    anios = [2018] if len(sys.argv) < 2 else [int(v) for v in sys.argv[1:]]
    filas, tris = [], []
    for y in anios:
        r = calcular(y)
        filas.append(r["res"])
        t = r["tri"].reset_index(); t.insert(0, "anio", y); tris.append(t)
        v = r["vector"]
        nombres = {k: str(r["d"]["ind_name"][k])[:60] for k in r["d"]["ind_code"]}
        v2 = pd.DataFrame({"actividad": pd.Series(nombres), "total_Mt": v.drop("HOGARES").round(4)})
        v2.loc["HOGARES"] = ["Hogares", round(float(v["HOGARES"]), 4)]
        if len(anios) == 1:
            print(r["tri"].round(2).to_string())
            print("\nTop 14 actividades:")
            print(v2.drop("HOGARES").sort_values("total_Mt", ascending=False).head(14).to_string())
    R = pd.DataFrame(filas).set_index("anio")
    T = pd.concat(tris)
    T.to_csv(ROOT / "data" / "ambiental" / "triangulacion_ben_edgar_brasil.csv", index=False)
    print("\nResumen por año:")
    print(R.round(1).to_string())
    if len(anios) > 1:
        print("\nBEN/EDGAR por bloque (mín, mediana, máx de los años):")
        print(T.groupby("bloque")["BEN/EDGAR"].agg(["min", "median", "max"]).round(2).to_string())


if __name__ == "__main__":
    main()
