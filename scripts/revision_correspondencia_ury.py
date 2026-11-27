"""Uruguay 2012, 2016 y 2017 — reglas oficiales de correspondencia INGEI ↔ MIP. Las ejecuta scripts/ambiental_vectores.py."""

from __future__ import annotations

import re
import sys

import pandas as pd

import revision_comun as rc
import ambiental_ury as au
from src.ambiental_reparto import Reparto
from src import ambiental_hfc as hfc
from src import ambiental_cierre as cierre

PAIS = "uruguay"
ANIOS = [2012, 2016, 2017]
ENCUESTA = rc.ROOT / "data" / "ambiental" / "energia" / "ury" / "encuesta_ind_2013.csv"
# Folleto INGEI 1990-2022, p. 8. El texto dice «78,5 % de las emisiones de N2O del sector», cifra incompatible con que fertilizantes,
# residuos y mineralización sólo pesen el resto del directo, porque la urea sola (3.C.3) ya implica más. Se aplica a las directas de suelos.
S_FPRP = 0.785
# PNUD URU/18/G31, Producto 2, Tabla 2 (DINACEA, Inventario 2018): metano emitido en efluentes industriales por rama
EFLUENTES = {"carnica": 0.658, "lactea": 0.159, "alimenticia": 0.072, "textil": 0.046, "avicola": 0.038, "otras": 0.0282}
GRP_ENC = {1: "frig", 2: "lact", 3: "mol", 4: "oali", 5: "beb", 6: "tex", 7: "cue", 8: "mad", 9: "pap", 10: "qui", 11: "cem", 12: "otr"}


def encuesta() -> pd.DataFrame:
    """CO2 (Gg) por subsector y combustible en la Encuesta Industrial del MIEM 2013, con factores IPCC."""
    e = pd.read_csv(ENCUESTA, sep=";", dtype=str)
    for c in e.columns:
        e[c] = pd.to_numeric(e[c].str.replace(",", "."), errors="coerce").fillna(0.0)
    s = e[["GLP", "GO", "FO"]].multiply(e["peso"], axis=0).groupby(e["codigo_subsector"].astype(int)).sum()
    return s.rename(index=GRP_ENC)


def grupos_ind(nombres: dict) -> dict:
    C = {k: au._n(n) for k, n in nombres.items() if str(k).startswith("C.") and not re.search(r"refinacion de petroleo", au._n(n))}

    def rx(p):
        return [k for k, n in C.items() if re.search(p, n)]

    g = {"frig": rx(r"conservacion de carne"), "lact": rx(r"productos lacteos"), "mol": rx(r"moliner|almidon"),
         "beb": rx(r"destilacion|vinos|malteadas|no alcoholicas|tabaco"), "tex": rx(r"textil|hilanderia|prendas de vestir"),
         "cue": rx(r"cuero|calzado"), "mad": rx(r"madera"), "pap": rx(r"papel"),
         "qui": rx(r"abonos|sustancias quimicas|limpieza|pinturas|farmac|caucho|plastico"), "cem": rx(r"cemento, cal")}
    usados = set(sum(g.values(), []))
    g["oali"] = [k for k, n in C.items() if n.startswith("elaboracion") and k not in usados]
    g["otr"] = [k for k in C if k not in usados and k not in g["oali"]]
    assert all(g.values()), {k: v for k, v in g.items() if not v}
    return g


def calcular(anio: int) -> dict:
    f, hoja, det = au.FUENTES[anio]
    d = au.parse(f, anio, hoja=hoja, carpeta_detalle=det)
    U, Y = d["U_pc"].astype(float), d["Y_pc"].astype(float)
    keys = list(d["ind_code"])
    x = d["V_pi"].sum(axis=0).astype(float).reindex(keys).fillna(0.0)
    nombres = {k: d["ind_name"][k] for k in keys}
    G = au.grupos(nombres)
    # El filtro oficial «^cultivo» dejaba fuera a «Otros cultivos de cereales» (maíz, sorgo…)
    G["CULT"] = [k for k in keys if str(k).startswith("A.") and "cultivo" in au._n(nombres[k])]
    hog = [c for c in Y.columns if "hogar" in au._n(c)][0]
    pnom = {p: au._n(d["prod_name"].get(p, p)) for p in U.index}
    M = au.co2_miem(anio)
    nn = {k: au._n(v) for k, v in nombres.items()}
    rx = lambda p: [k for k in keys if re.search(p, nn[k])]

    def fila(pref):
        pp = [p for p in U.index if pnom[p].startswith(pref)]
        return U.loc[pp].sum(axis=0).reindex(keys).fillna(0.0), float(Y.loc[pp, hog].sum())

    compra = pd.Series(0.0, index=keys)
    for pref in sorted({v[1] for v in au.EF.values()}):
        it, hh = fila(pref)
        e = float(M.loc[[c for c, v in au.EF.items() if v[1] == pref]].values.sum())
        tot = float(it.sum()) + hh
        if tot > 0:
            compra += it * (e / tot)
    r47, h47 = fila("gasolina para motores")
    r49, h49 = fila("combustibles para calderas")
    r50, _ = fila("otros aceites")
    r52, _ = fila("abonos")

    F = au.ingei_filas(anio)
    E = au.ingei(F)
    me = au._csv("emisiones_co2_sector").loc[anio]
    tr = M["transporte"]
    ruta = float(tr[["Ga", "Do", "Go", "GN"]].sum())
    noruta = float(tr[["GAv", "Q", "T", "Fo"]].sum())
    s_noruta = noruta / (ruta + noruta)

    # Autotransporte: dos fondos
    h_tr = G["RUTA"]
    serv = [k for k in G["SERV"] if not str(k).startswith("H.")]
    sf = [k for k in serv if not str(k).startswith("L.")]            # L: rentas inmobiliarias, no operan flotas
    fl_g, fl_d = rc.poda(r47[sf]), rc.poda(r49[[k for k in sf if k not in G["ELEC"]]])
    fon = rc.fondos_ruta(float(tr[["Ga", "GN"]].sum()), float(tr[["Do", "Go"]].sum()), h47, r47[h_tr], r49[h_tr], fl_g, fl_d, h_d=h49)

    # Especie: el archivo trae una fila por especie sin rótulo, en orden IPCC. Se verificó con factores implícitos (ver ficha).
    def filas_gas(sub, gas):
        t = F[F["Subcategoría"].astype(str).str.startswith(sub) & (F["GEI"] == gas) & F["Tipo de GEI"].astype(str).str.startswith("Directo")]
        return t["Gg CO2-eq (GWP) [número]"].tolist()
    ent = filas_gas("3.A.1", "CH4")
    man = filas_gas("3.A.2", "CH4")
    man_n = filas_gas("3.A.2", "N2O")
    leche, ganado, otros = rx(r"^produccion de leche"), rx(r"^cria de ganado vacuno"), rx(r"^cria de otros animales")
    w_ent = pd.Series({leche[0]: ent[0], ganado[0]: sum(ent[1:6]), otros[0]: ent[6]})
    w_man = pd.Series({leche[0]: man[0] + man_n[0], ganado[0]: sum(man[1:6]) + sum(man_n[1:]), otros[0]: sum(man[6:])})
    w_mann = pd.Series({leche[0]: man_n[0], ganado[0]: sum(man_n[1:])})
    w_prp = w_ent[[leche[0], ganado[0]]]
    usa_fert = G["CULT"] + G["GANADO"]
    soja = rx(r"^cultivo de soja")
    usa_urea = [k for k in usa_fert if k not in soja]               # la soja fija nitrógeno: no recibe urea; sus compras de la fila son plaguicidas

    GI = grupos_ind(nombres)
    enc = encuesta()
    usos_lub = [k for k in keys if not str(k).startswith(("G.", "M.", "N.", "O.", "P.", "Q.", "R.", "S.", "T.", "K.", "L.", "J.", "I.", "U.")) and k not in G["REFIN"] + rx(r"abonos|sustancias quimicas")]
    w_lub = rc.poda(r50[usos_lub])
    ef_liq = {"GLP": 63.1, "GO": 74.1, "FO": 77.4}
    co2_enc = sum(enc[c] * ef_liq[c] for c in ef_liq)                 # sin gas natural ni coque de petróleo, que la encuesta no pregunta
    ind = M["industrial"]
    # Coque de petróleo → cemento (única industria que lo usa); gas natural y demás, según la encuesta de líquidos
    cp = float(ind["CP"] + ind["CC"] + ind["CM"])
    resto = float(ind.sum()) - cp
    w_gr = co2_enc / co2_enc.sum() * resto
    w_gr["cem"] += cp
    w_gr = w_gr / w_gr.sum()

    mapa_efl = {"carnica": rx(r"^elaboracion y conservacion de carne y productos carnicos"), "lactea": GI["lact"],
                "alimenticia": [k for k in GI["mol"] + GI["oali"] if "pescados" not in nn[k]], "textil": GI["tex"],
                "avicola": rx(r"^elaboracion y conservacion de carne de aves"),
                "otras": GI["cue"] + rx(r"pescados|vinos|malteadas|no alcoholicas|sustancias quimicas basicas")}
    assert all(mapa_efl.values()), {k: v for k, v in mapa_efl.items() if not v}

    R = Reparto(keys, {k: " ".join(str(d["ind_name"][k]).split()) for k in keys})
    pend_2f = []
    txt = {"comb": "compras de combustibles de la MIP ponderadas por CO2 del balance del MIEM", "x": "producción de la MIP"}

    def poner(code, g, clave, frac=1.0, regla=""):
        acts = G[g] if isinstance(g, str) else g
        w = (compra if clave == "comb" else x)[acts].clip(lower=0)
        rg = txt[clave]
        if len(acts) > 1 and w.sum() <= 0:
            w, rg = x[acts], "producción de la MIP (sin compras de combustibles en el grupo)"
        R.asignar(code, acts, w, frac=frac, regla=(regla + " · " if regla else "") + rg)

    for _, r in E.iterrows():
        code, v = r["code"], float(r["v"])
        partes = ({"comb_CO2_Mt": r["co2"], "comb_CH4N2O_Mt": v - r["co2"]} if code.startswith("1.A") else {"no_comb_Mt": v})
        R.categoria(code, r["nombre"], partes, ref=[{"sumifs": "Gg CO2-eq (GWP) [número]", "factor": 1.0,
                                                     "criterios": [("Subcategoría", r["sub"]), ("Tipo de GEI", "Directo")]}])
        if abs(v) < 1e-12:
            continue
        if code.startswith("3.B"):
            R.excluida(code, "uso de la tierra (3.B en IPCC 2006), fuera del alcance, igual en los cinco países")
            continue
        g, clave = au._regla(code)
        if g == "ESP_1A1":
            tot = me["CE_SP"] + me["CP"]
            poner(code, "ELEC", "comb", me["CE_SP"] / tot, f"generación eléctrica: {me['CE_SP'] / tot:.1%} del CO2 del MIEM")
            poner(code, "REFIN", "comb", me["CP"] / tot, f"refinería: {me['CP'] / tot:.1%} del CO2 del MIEM")
        elif code == "1.A.2":
            for grp, s in w_gr.items():
                acts = [k for k in GI[grp] if compra[k] > 0] or GI[grp]
                w = compra[acts] if compra[acts].sum() > 0 else x[acts]
                R.asignar(code, acts, w, frac=float(s), regla=f"Encuesta Industrial MIEM 2013, subsector {grp} ({s:.1%}), dentro por compras de combustibles")
        elif g == "ESP_1A3":
            poner(code, "NORUTA", "comb", s_noruta, f"aéreo y fluvial: {s_noruta:.1%} del consumo del transporte (MIEM)")
            vr = 1 - s_noruta
            R.hogares(code, vr * fon["s_hog"], f"carretero: consumo de las familias por combustible ({fon['s_hog']:.1%} del carretero)")
            R.asignar(code, list(fon["w"].index), fon["w"], frac=vr * (1 - fon["s_hog"]), regla="dos fondos: diésel a carga y pasajeros, gasolina a taxis, flotas de comercio y servicios en ambos")
        elif g == "ESP_1A4":
            tot = me["R"] + me["C_S_SP"] + me["AP"]
            R.hogares(code, me["R"] / tot, f"residencial: {me['R'] / tot:.1%} del CO2 del MIEM")
            poner(code, list(rc.poda(compra[serv]).index), "comb", me["C_S_SP"] / tot, f"comercial y servicios: {me['C_S_SP'] / tot:.1%}, sin ramas de transporte")
            poner(code, "AGRO", "comb", me["AP"] / tot, f"actividades primarias: {me['AP'] / tot:.1%}")
        elif code == "3.A.1":
            R.asignar(code, list(w_ent.index), w_ent, regla="metano por especie del propio inventario: lechero a producción de leche; vacuno de carne, ovino, equino a cría; porcino a otros animales")
        elif code == "3.A.2":
            R.asignar(code, list(w_man.index), w_man, regla="estiércol por especie del propio inventario")
        elif code == "3.C.6":
            R.asignar(code, list(w_mann.index), w_mann, regla="N2O indirecto del estiércol gestionado, por especie del propio inventario")
        elif code in ("3.C.4", "3.C.5"):
            R.asignar(code, list(w_prp.index), w_prp, frac=S_FPRP, regla="orina y heces en pastoreo (Folleto INGEI p. 8), por metano entérico de lechero y de cría")
            R.asignar(code, usa_fert, r52[usa_fert], frac=1 - S_FPRP, regla="fertilizantes, residuos y mineralización: compras de la fila Abonos, en cultivos y ganadería con pasturas")
        elif code == "3.C.3":
            R.asignar(code, usa_urea, r52[usa_urea], regla="compras de la fila Abonos, en cultivos y ganadería con pasturas, sin soja (fija nitrógeno)")
        elif code == "4.D.2":
            for gr_, s in EFLUENTES.items():
                acts = mapa_efl[gr_]
                R.asignar(code, acts, x[acts], frac=s / sum(EFLUENTES.values()), regla=f"metano emitido por rama, DINACEA 2018 ({gr_}: {s:.1%}); dentro por producción")
        elif code == "2.D.1":
            R.asignar(code, list(w_lub.index), w_lub, regla="compras de la fila «Otros aceites» (incluye lubricantes), en producción de bienes y transporte")
        elif code == "2.D.2":
            cierre.parafina(R, code)
        elif code == "2.G.1":
            R.asignar(code, G["ELEC"], regla="SF6 de equipos eléctricos: empresa eléctrica (mismo criterio en todos los países)")
        elif code.startswith("2.A.4"):
            cierre.carbonatos(R, "uruguay", anio, code)
        elif code.startswith("2.F"):
            pend_2f.append(code)                                     # gases fluorados: al final, cuando 1A3b ya está repartido
        elif code.startswith("1.A.5"):
            cierre.no_especificado(R, "uruguay", anio, code)
        elif code.startswith("2.G.3"):
            cierre.n2o_productos(R, "uruguay", anio, code)
        elif g is None:
            raise KeyError(f"uruguay {anio} {code}: categoría sin regla")
        else:
            poner(code, g, clave)
    hfc.repartir(R, "uruguay", anio, pend_2f, hfc.gases_uruguay(F))
    R.verificar()
    return dict(R=R, aux=dict(s_hog=fon["s_hog"], sin_flotas=fon["s_hog_sin_flotas"], s_noruta=s_noruta, precio_g=fon["precio_g"], precio_d=fon["precio_d"], leche_ent=w_ent[leche[0]] / w_ent.sum()),
                w_gr=w_gr)


def corrida(anios=None):
    est, ctrl = [], []
    for y in anios or ANIOS:
        r = calcular(y)
        R = r["R"]
        est.append(rc.estado(PAIS, y, R))
        ctrl.append(rc.controles(PAIS, y, R, float(R.puente().total_Mt.sum())))
        if y == 2017 or len(anios or ANIOS) == 1:
            print(rc.cambios(PAIS, y, R, 18).to_string())
            print({k: round(float(v), 3) for k, v in r["aux"].items()}, {k: round(v, 3) for k, v in R.totales().items()})
            print(r["w_gr"].round(3).to_dict())
    return pd.concat(est), pd.DataFrame(ctrl)


if __name__ == "__main__":
    a = [int(v) for v in sys.argv[1:]] or None
    e, c = corrida(a)
    print(c.round(3).to_string())
    print(e.groupby(["anio", "estado"]).size().unstack().to_string())
