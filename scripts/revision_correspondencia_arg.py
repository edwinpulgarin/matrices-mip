"""Argentina 1997, 2004 y 2018-2022 — reglas oficiales de correspondencia INGEI ↔ MIP. Las ejecuta scripts/ambiental_vectores.py."""

from __future__ import annotations

import re
import sys

import pandas as pd

import revision_comun as rc
import ambiental_arg as aa
import ambiental_arg97 as a97
from ambiental_oecd import leer_libro
from src import energia_arg as ea
from src.ambiental_reparto import Reparto
from src import ambiental_hfc as hfc
from src import ambiental_cierre as cierre

PAIS = "argentina"
ANIOS = [1997, 2004, 2018, 2019, 2020, 2021, 2022]
BASICA = ("2B5", "2B7", "2B8", "2B9", "2B6", "2B3", "2B4")


def _gas_residencial(anio: int) -> float:
    b = ea.co2(anio).loc["gas distribuido"]
    return float(b["residencial"] / b.sum())


def _ruta_fuels(anio: int) -> tuple[float, float]:
    t = ea.co2(anio)["transporte"]
    return float(t["motonafta"]), float(t["gasoil"])


def _cat(R, r):
    code, v = str(r["code"]), float(r["Valor"])
    partes = ({"comb_CO2_Mt": r["CO2"], "comb_CH4N2O_Mt": v - r["CO2"]} if code.startswith("1A") else {"no_comb_Mt": v})
    R.categoria(code, r["Categoria"], partes, ref=[{"sumifs": "Valor", "por": "ID Consolidado IBT", "igual": code, "factor": 1000.0}])
    return code, v


def calcular(anio: int, I: pd.DataFrame) -> dict:
    d = aa.parse(aa.RAW / aa.ANIOS[anio], anio)
    U, Y = d["U_pc"].astype(float), d["Y_pc"].astype(float)
    keys = list(d["ind_code"])
    x = d["V_pi"].sum(axis=0).astype(float).reindex(keys).fillna(0.0)
    nom = {k: d["ind_name"][k] for k in keys}
    nn = {k: aa._n(v) for k, v in nom.items()}
    cod = {k: str(d["ind_code"][k]) for k in keys}
    G = aa.grupos(nom)
    rx = lambda p: [k for k in keys if re.search(p, nn[k])]
    # Correcciones a los filtros por nombre: «fabricacion de gas» atrapaba «gases comprimidos» y «tuberias» atrapaba la distribución.
    G["GASDIST"] = [k for k in keys if nn[k].startswith("fabricacion de gas") and "comprimidos" not in nn[k] and not cod[k].startswith("2411")]
    G["PIPE"] = [k for k in keys if re.search(r"transporte por tuberias|transporte por gasoductos|oleoductos", nn[k]) and k not in G["GASDIST"]]
    assert G["GASDIST"] and G["PIPE"], "grupos de gas vacíos"
    basica = [k for k in keys if cod[k].startswith("2411")]
    cem = rx(r"elaboracion de cemento") or rx(r"productos minerales no metalicos")
    cera = rx(r"ceramica") or cem
    vid = rx(r"vidrio")
    silv = rx(r"^silvicultura")
    feed = basica + G["ABONOS"] + G["PLASTPRIM"]

    pn = {p: aa._n(p) for p in U.index}
    ben = ea.co2(anio)
    fam = {}
    for f, (pref, fuentes) in aa.COMB.items():
        filas = [p for p in U.index if pn[p].startswith(pref)]
        if not filas:
            continue
        it = U.loc[filas].sum(axis=0).reindex(keys).fillna(0.0)
        hh = float(Y.loc[filas, "consumo_hogares"].sum())
        e, tot = float(ben.loc[fuentes].values.sum()), float(it.sum()) + hh
        if tot > 0:
            fam[f] = it * (e / tot)
    compra = sum(fam.values())
    sin_feed = compra.copy()
    sin_feed[feed] = (compra - fam.get("gas", 0.0) - fam.get("glp", 0.0))[feed]   # el gas de amoníaco, metanol y etileno es materia prima

    # Autotransporte: dos fondos
    fila_liq = [p for p in U.index if pn[p].startswith("aceites de petroleo o aceites")]
    liq = U.loc[fila_liq].sum(axis=0).reindex(keys).fillna(0.0)
    h = float(Y.loc[fila_liq, "consumo_hogares"].sum())
    Gq, Dq = _ruta_fuels(anio)
    phi = Dq / (Gq + Dq)
    transp = set(G["ROAD"] + G["RAIL"] + G["PIPE"] + G["WATER"] + G["AIR"])
    flota = rc.poda(liq[[k for k in G["SERV"] if k not in transp and not re.search(r"propiedad de la vivienda|alquiler de los sectores|inmobiliarias", nn[k])]])
    fon = rc.fondos_ruta(Gq, Dq, h, pd.Series(dtype=float), liq[G["ROAD"]], flota * (1 - phi), flota * phi)
    s_gas = h / (h + flota.sum() * (1 - phi))                      # GNC: vehículos livianos

    usos_lub = [k for k in G["INDUSTRIA"] + list(transp) + G["OILGAS"] if k not in feed + G["REFIN"] + G["AIR"]]   # la fila es de derivados: aviación y centrales la compran como combustible
    fv = [p for p in U.index if pn[p].startswith("vaselina")]
    vas = U.loc[fv].sum(axis=0).reindex(keys).fillna(0.0).drop(G["REFIN"]).reindex(keys).fillna(0.0) if fv else None

    E = I[I["Año"] == anio]
    R = Reparto([cod[k] for k in keys], {cod[k]: " ".join(str(nom[k]).split()) for k in keys})
    txt = {"comb": "compras de combustibles de la MIP ponderadas por CO2 del balance energético", "x": "producción de la MIP"}

    def poner(code, acts, w=None, frac=1.0, regla=""):
        if w is not None:
            w = w.copy()
            w.index = [cod[k] for k in w.index]
        R.asignar(code, [cod[k] for k in acts], w, frac=frac, regla=regla)

    gr = _gas_residencial(anio)
    pend_2f = []
    for _, r in E.iterrows():
        code, v = _cat(R, r)
        if abs(v) < 1e-12:
            continue
        if code.startswith("4"):
            R.excluida(code, "uso de la tierra (sector 4), fuera del alcance, igual en los cinco países")
            continue
        g, clave = aa._regla(code, r["Categoria"])
        if code == "1A3biii":
            R.hogares(code, s_gas, f"la categoría es el GNC (coincide con el gas del balance): vehículos livianos, consumo de las familias ({s_gas:.1%})")
            poner(code, list(flota.index), flota, frac=1 - s_gas, regla="flotas propias: compras de combustibles líquidos de comercio y servicios")
        elif code == "1A3bv3":
            w = fon["w"]
            R.hogares(code, fon["s_hog"], f"motonafta del balance × consumo de las familias en el fondo de gasolina ({fon['s_hog']:.1%})")
            poner(code, list(w.index), w, frac=1 - fon["s_hog"], regla="gasoil a transporte automotor; flotas propias de comercio y servicios en ambos fondos")
        elif code == "1A3ei":
            poner(code, G["PIPE"], x[G["PIPE"]], regla="transporte por tuberías (excluye la distribución, según la definición de la categoría)")
        elif code == "1B2biv":
            acts = rx(r"gasoductos") or G["PIPE"]
            poner(code, acts, x[acts], regla="transporte de gas por gasoductos (excluye la distribución, según la definición de la categoría)")
        elif code == "1B2bv":
            poner(code, G["GASDIST"], regla="distribución de gas por redes")
        elif code.startswith("1B2bvi"):
            R.hogares(code, gr, f"fugas tras el medidor: parte residencial del gas distribuido en el balance ({gr:.1%})")
            cierre.fugas_usuarios(R, "argentina", anio, code, frac=1 - gr)
        elif code == "1B1bi":
            poner(code, silv, x[silv], regla="producción de carbón vegetal (la define así el INGEI), no coque siderúrgico")
        elif code in ("2A1", "2A2"):
            poner(code, cem, x[cem], regla="el INGEI remite a ISIC D2694: cemento y cal")
        elif code == "2A3":
            poner(code, vid, x[vid], regla="vidrio")
        elif code == "2A4a":
            poner(code, cera, x[cera], regla="ladrillos y cerámica: el INGEI remite a ISIC D2691-D2693")
        elif code == "2A4b":
            cierre.sosa(R, "argentina", anio, code)
        elif code == "2A4d":
            cierre.carbonatos(R, "argentina", anio, code)
        elif code.startswith(BASICA):
            poner(code, basica, regla="sustancias químicas básicas (CIIU 2411): metanol, etileno, EDC/VCM, negro de humo, carburo, sosa, HCFC-22")
        elif code == "1A2gviii":
            w = rc.poda(sin_feed[G["INDUSTRIA"]].clip(lower=0))
            poner(code, list(w.index), w, regla="compras de combustibles de la MIP sin gas de materia prima (amoníaco, metanol, etileno)")
        elif code == "1A2c":
            poner(code, G["CHEM"], sin_feed[G["CHEM"]].clip(lower=0), regla="compras de combustibles de la MIP sin gas de materia prima")
        elif code == "2D1":
            w = rc.poda(liq[usos_lub])
            poner(code, list(w.index), w, regla="compras de derivados líquidos (la fila incluye lubricantes), en industria y transporte")
        elif code == "2D2":
            cierre.parafina(R, code)
        elif code in ("5D2c", "5D2e"):
            acts = G["CHEM"] if code == "5D2c" else G["FOOD"]
            w = rc.poda(pd.Series({k: x[k] * rc.dqo_nombre(nom[k]) for k in acts}))
            poner(code, list(w.index), w, regla="carga orgánica: producción × kg DQO/t (IPCC 2006, Vol. 5, Cuadro 6.9)")
        elif code.startswith("2F"):
            pend_2f.append(code)                                     # gases fluorados: al final, cuando 1A3b ya está repartido
        elif code.startswith("1A5"):
            cierre.no_especificado(R, "argentina", anio, code)
        elif g is None:
            raise KeyError(f"argentina {anio} {code}: categoría sin regla")
        elif g == "HOGARES":
            R.hogares(code)
        else:
            acts = G[g]
            w = (compra if clave == "comb" else x)[acts].clip(lower=0)
            regla = txt[clave]
            if len(acts) > 1 and w.sum() <= 0:
                w, regla = x[acts], "producción de la MIP (sin compras de combustibles en el grupo)"
            poner(code, acts, w, regla=regla)
    hfc.repartir(R, "argentina", anio, pend_2f)
    R.verificar()
    return dict(R=R, aux=dict(s_hog=fon["s_hog"], sin_flotas=fon["s_hog_sin_flotas"], s_gnc=s_gas, precio_g=fon["precio_g"], precio_d=fon["precio_d"], phi=phi, h=h,
                              v_ruta=float(liq[G["ROAD"]].sum()), flota=float(flota.sum())))


def calcular97(I: pd.DataFrame) -> dict:
    anio = 1997
    m = leer_libro(rc.ROOT / "matrices" / "Argentina" / f"MIP_Argentina_{anio}_LIBRO.xlsx")
    keys, x, G = m["codes"], m["x"], a97.G
    Z = m["Z"]
    compra = Z.loc[a97.COMB].sum(axis=0)
    sin_feed = compra.copy()
    feed = ["49", "50", "51"]
    sin_feed[feed] = (compra - Z.loc["12"] - Z.loc["94"])[feed]
    cf = m["Y"][[c for c in m["Y"].columns if c.startswith("P.3")][0]]
    h = float(cf["48"])
    Gq, Dq = _ruta_fuels(anio)
    phi = Dq / (Gq + Dq)
    liq = Z.loc["48"]
    serv = [k for k in G["SERV"] if k not in ("103", "104", "105") and "inmobiliari" not in rc._norm(m["names"][k]) and "vivienda" not in rc._norm(m["names"][k])]
    flota = rc.poda(liq[serv])
    fon = rc.fondos_ruta(Gq, Dq, h, pd.Series(dtype=float), liq[G["ROAD"]], flota * (1 - phi), flota * phi)
    usos_lub = [k for k in G["INDUSTRIA"] + G["ROAD"] + ["103", "104"] if k not in ("48", "49", "50", "51")]
    gr = _gas_residencial(anio)
    E = I[I["Año"] == anio]
    R = Reparto(keys, m["names"])
    txt = {"comb": "compras de combustibles de la MIP 1997 (ramas 12, 48 y 94)", "x": "producción de la MIP"}
    fijo = {"2A1": ["63"], "2A2": ["63"], "2A3": ["60"], "2A4a": ["61", "62"], "1A3ei": ["103"], "1B2biv": ["103"], "1B2bv": ["94"], "1B1bi": ["10"]}
    pend_2f = []
    for _, r in E.iterrows():
        code, v = _cat(R, r)
        if abs(v) < 1e-12:
            continue
        if code.startswith("4"):
            R.excluida(code, "uso de la tierra (sector 4), fuera del alcance, igual en los cinco países")
            continue
        g, clave = aa._regla(code, r["Categoria"])
        rama = a97._rama_ganado(code)
        if rama is not None:
            R.asignar(code, [rama], regla="por especie del código IPCC (porcinos y aves → granja; resto → cría de ganado)")
        elif code == "1A3bv3":
            R.hogares(code, fon["s_hog"], f"motonafta del balance × consumo final de derivados en el fondo de gasolina ({fon['s_hog']:.1%})")
            R.asignar(code, list(fon["w"].index), fon["w"], frac=1 - fon["s_hog"], regla="gasoil a transporte terrestre; flotas propias de comercio y servicios en ambos fondos")
        elif code in fijo:
            acts = fijo[code]
            R.asignar(code, acts, x[acts], regla="rama definida por la categoría (ver ficha)")
        elif code.startswith("1B2bvi"):
            R.hogares(code, gr, f"fugas tras el medidor: parte residencial del gas distribuido en el balance ({gr:.1%})")
            cierre.fugas_usuarios(R, "argentina", anio, code, frac=1 - gr)
        elif code in ("2A4b", "2A4d"):
            cierre.carbonatos(R, "argentina", anio, code)
        elif code.startswith(BASICA):
            R.asignar(code, ["49"], regla="Química básica (CIIU 2411)")
        elif code == "1A2gviii":
            w = rc.poda(sin_feed[G["INDUSTRIA"]].clip(lower=0))
            R.asignar(code, list(w.index), w, regla="compras de combustibles de la MIP sin gas de materia prima")
        elif code == "1A2c":
            R.asignar(code, G["CHEM"], sin_feed[G["CHEM"]].clip(lower=0), regla="compras de combustibles de la MIP sin gas de materia prima")
        elif code == "2D1":
            w = rc.poda(liq[usos_lub])
            R.asignar(code, list(w.index), w, regla="compras de la rama 48 (incluye lubricantes), en industria y transporte")
        elif code == "2D2":
            cierre.parafina(R, code)
        elif code in ("5D2c", "5D2e"):
            acts = G["CHEM"] if code == "5D2c" else G["FOOD"]
            w = rc.poda(pd.Series({k: x[k] * rc.dqo_nombre(m["names"][k]) for k in acts}))
            R.asignar(code, list(w.index), w, regla="carga orgánica: producción × kg DQO/t (IPCC 2006, Vol. 5, Cuadro 6.9)")
        elif code.startswith("2F"):
            pend_2f.append(code)                                     # gases fluorados: al final, cuando 1A3b ya está repartido
        elif code.startswith("1A5"):
            cierre.no_especificado(R, "argentina", anio, code)
        elif g is None:
            raise KeyError(f"argentina {anio} {code}: categoría sin regla")
        elif g == "HOGARES":
            R.hogares(code)
        else:
            acts = G[g]
            w = (compra if clave == "comb" else x)[acts].clip(lower=0)
            regla = txt[clave]
            if len(acts) > 1 and w.sum() <= 0:
                w, regla = x[acts], "producción de la MIP (sin compras de combustibles en el grupo)"
            R.asignar(code, acts, w, regla=regla)
    hfc.repartir(R, "argentina", anio, pend_2f)
    R.verificar()
    return dict(R=R, aux=dict(s_hog=fon["s_hog"], sin_flotas=fon["s_hog_sin_flotas"], precio_g=fon["precio_g"], precio_d=fon["precio_d"], phi=phi, h=h,
                              v_ruta=float(liq[G["ROAD"]].sum()), flota=float(flota.sum())))


def corrida(anios=None):
    I = aa.ingei(aa.ingei_filas())
    est, ctrl = [], []
    for y in anios or ANIOS:
        r = calcular97(I) if y == 1997 else calcular(y, I)
        R = r["R"]
        est.append(rc.estado(PAIS, y, R))
        ctrl.append(rc.controles(PAIS, y, R, float(R.puente().total_Mt.sum())))
        if y in (1997, 2004, 2018) or len(anios or ANIOS) == 1:
            print(f"── {y}")
            print(rc.cambios(PAIS, y, R).to_string())
            print({k: round(float(v), 3) for k, v in r["aux"].items()}, {k: round(v, 2) for k, v in R.totales().items()})
    return pd.concat(est), pd.DataFrame(ctrl)


if __name__ == "__main__":
    a = [int(v) for v in sys.argv[1:]] or None
    e, c = corrida(a)
    print(c.round(3).to_string())
    print(e.groupby(["anio", "estado"]).size().unstack().to_string())
