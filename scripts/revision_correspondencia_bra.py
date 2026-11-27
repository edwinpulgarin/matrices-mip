"""Brasil 2010-2020 — reglas oficiales de correspondencia MCTI ↔ MIP. Las ejecuta scripts/ambiental_vectores.py."""

from __future__ import annotations

import sys

import pandas as pd

import revision_comun as rc
import ambiental_bra as ab
import ambiental_bra_mcti as am
from ambiental_oecd import leer_libro
from src.ambiental_reparto import Reparto
from src import ambiental_hfc as hfc
from src import ambiental_cierre as cierre

PAIS = "brasil"
ANIOS = am.ANIOS
# Estimativas Anuais, 6ª ed., pp. 52-53 (2020): leite cru 39,4 %, abate de bovinos 22,5 %, abate de suínos 16,7 %, celulose 13,8 %;
# cerveja, leite pasteurizado y abate de aves 7,6 %. Azúcar y alcohol no se ven en la Figura 2.5.12. Cerveza leída de la figura: ~1 %.
S_CELULOSE, S_CERVEJA = 0.138, 0.01


def calcular(anio: int, W: pd.DataFrame) -> dict:
    m = leer_libro(rc.ROOT / "matrices" / "Brasil" / f"MIP_Brasil_{anio}_LIBRO.xlsx")
    keys = m["codes"]
    x = m["x"].reindex(keys).fillna(0.0)
    k = ab.combustion(anio)
    wcomb = k["out"].reindex(keys).fillna(0.0)
    d, B, B0 = k["d"], k["B"], k["B0"]
    U = d["U_pc"].astype(float)
    Y = d["Y_pc"] if "Y_pc" in d else d["Y_dom"].add(d["Y_imp"], fill_value=0)
    hog = [c for c in Y.columns if "fam" in str(c).lower()][0]
    E = am.categorias(anio, W)

    def fila(prods) -> pd.Series:
        return U.loc[[p for p in prods if p in U.index]].sum(axis=0).reindex(keys).fillna(0.0)

    def hh(prods) -> float:
        return float(Y.loc[[p for p in prods if p in Y.index], hog].sum())

    # Misma base de precios para hogares e industrias: en los años con MIP (2010, 2015) no hay Y a precios de comprador y
    # la demanda de los hogares viene a precios básicos; las compras de las industrias se toman entonces también a básicos.
    Ub = U if "Y_pc" in d else d["U_dom"].add(d["U_imp"], fill_value=0).astype(float)
    fila_b = lambda prods: Ub.loc[[p for p in prods if p in Ub.index]].sum(axis=0).reindex(keys).fillna(0.0)
    gasol, dies = fila_b(["19912"]), fila_b(["19915"])
    rod = B0.loc["rodoviario"]
    Gq = float(rod[["gasolina", "gas natural"]].sum())
    Dq = float(rod["diésel"])
    serv = [a for a in am.SERV if a in keys]
    sf = [a for a in serv if a != "6800"]                            # 6800: rentas inmobiliarias, no operan flotas
    fon = rc.fondos_ruta(Gq, Dq, hh(["19912"]), gasol[["4900"]], dies[["4900"]], rc.poda(gasol[sf]), rc.poda(dies[sf]), h_d=hh(["19915"]))

    # 1.A.2.g: «outras indústrias» del BEN por familia de combustible, incluida la construcción (que el reparto entregado dejaba en cero)
    otras = [a for a in am.OUTRAS if a in keys]
    w_otras = pd.Series(0.0, index=otras)
    for fuente, e in B.loc["outros_industria"].items():
        if e <= 0:
            continue
        pr = [p for p in ab.PROD[ab.FAM[fuente]] if p in U.index]
        c = U.loc[pr, otras].sum(axis=0)
        if c.sum() > 0:
            w_otras += float(e) * c / c.sum()

    r_otros = fila(["19916"])
    no_lub = {"1991", "1992", "2091", "2092", "2093", "4180", "2200"}
    usos = [a for a in keys if a[:2] in ("05", "06", "07", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23",
                                         "24", "25", "26", "27", "28", "29", "30", "31", "33", "35", "49", "50", "51") and a not in no_lub]
    w_lub = rc.poda(r_otros[usos])

    R = Reparto(keys, m["names"])
    pend_2f = []
    txt = {"comb": "CO2 de combustión del BEN (EPE) por actividad", "x": "producción de la MIP"}
    for _, r in E.iterrows():
        code = r["code"]
        partes = ({"comb_CO2_Mt": r["CO2"], "comb_CH4N2O_Mt": r["total"] - r["CO2"]} if code.startswith("1.A") else {"no_comb_Mt": r["total"]})
        R.categoria(code, r["categoria"], partes, ref=r["ref"])
        if abs(r["total"]) < 1e-12:
            continue                                                 # sin emisión: no genera ninguna fila
        g, clave = am._regla(code)
        if g == "ESP_1A1c":
            coq = float(B0.loc["sector_energetico", am.COQUE].sum()) / 1e3
            f_coq = min(coq / r["CO2"], 1.0) if r["CO2"] > 0 else 0.0
            R.asignar(code, ["2491"], frac=f_coq, solo=("comb_CO2_Mt",), regla=f"coquerías: CO2 del BEN por gas de coquería, coque, carbón y alquitrán ({coq:.2f} Mt)")
            R.asignar(code, ["0680"], frac=1 - f_coq, solo=("comb_CO2_Mt",), regla="resto del CO2: autoconsumo de E&P")
            R.asignar(code, ["0280", "1992"], x[["0280", "1992"]], solo=("comb_CH4N2O_Mt",), regla="CH4+N2O de carvoarias y destilerías, por producción de la MIP")
        elif code == "1.A.3.b":
            R.hogares(code, fon["s_hog"], f"dos fondos por combustible del BEN: consumo de las familias ({fon['s_hog']:.1%})")
            R.asignar(code, list(fon["w"].index), fon["w"], frac=1 - fon["s_hog"], regla="diésel y gasolina: transporte terrestre y flotas de comercio y servicios, por compras de cada combustible")
        elif code == "1.A.2.g":
            R.asignar(code, otras, w_otras, regla="BEN «outras indústrias» por familia de combustible, compras de la MIP, incluida la construcción")
        elif code == "1.A.4.a":
            w = rc.poda(wcomb[serv])
            R.asignar(code, list(w.index), w, regla=txt["comb"])
        elif code == "2.D":
            R.asignar(code, list(w_lub.index), w_lub, regla="compras de la fila 19916 Otros productos de refino (incluye lubricantes), en producción de bienes y transporte, sin refino, química, caucho y construcción (asfalto)")
        elif code == "5.D.2":
            R.asignar(code, ["1700"], frac=S_CELULOSE, regla="celulose (MCTI 2020: 13,8 %)")
            R.asignar(code, ["1100"], frac=S_CERVEJA, regla="cerveja (Figura 2.5.12: ~1 %)")
            R.asignar(code, ["1091"], frac=1 - S_CELULOSE - S_CERVEJA, regla="leche y mataderos: la rama 1091 incluye abate, carnes y lácteos (MCTI 2020)")
        elif code.startswith("2.F"):
            pend_2f.append(code)                                     # gases fluorados: al final, cuando 1A3b ya está repartido
        elif code.startswith("1.A.5"):
            cierre.no_especificado(R, "brasil", anio, code)
        elif g is None:
            raise KeyError(f"brasil {anio} {code}: categoría sin regla")
        elif g == "HOGARES":
            R.hogares(code)
        else:
            acts = [a for a in g if a in keys]
            w = (wcomb if clave == "comb" else x)[acts]
            regla = txt[clave]
            if len(acts) > 1 and w.sum() <= 0:
                w, regla = x[acts], "producción de la MIP (el balance no tiene CO2 en el grupo)"
            R.asignar(code, acts, w, regla=regla)
    hfc.repartir(R, "brasil", anio, pend_2f, hfc.gases_brasil(anio))
    R.verificar()
    return dict(R=R, aux=dict(s_hog=fon["s_hog"], sin_flotas=fon["s_hog_sin_flotas"], s_antes=k["s_hog_rod"], precio_g=fon["precio_g"], precio_d=fon["precio_d"], Gq=Gq / 1e3, Dq=Dq / 1e3))


def corrida(anios=None):
    W = am.fuente_ancha()
    est, ctrl = [], []
    for y in anios or ANIOS:
        r = calcular(y, W)
        R = r["R"]
        est.append(rc.estado(PAIS, y, R))
        ctrl.append(rc.controles(PAIS, y, R, float(R.puente().total_Mt.sum())))
        if y == 2018 or len(anios or ANIOS) == 1:
            print(rc.cambios(PAIS, y, R, 16).to_string())
            print({k: round(float(v), 3) for k, v in r["aux"].items()}, {k: round(v, 2) for k, v in R.totales().items()})
    return pd.concat(est), pd.DataFrame(ctrl)


if __name__ == "__main__":
    a = [int(v) for v in sys.argv[1:]] or None
    e, c = corrida(a)
    print(c.round(3).to_string())
    print(e.groupby(["anio", "estado"]).size().unstack().to_string())
