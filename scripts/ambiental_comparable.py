"""
Capa comparable de la extensión ambiental: entre años y entre países.

Dos problemas distintos, dos soluciones:

1. ENTRE AÑOS (y países): las MIP están en moneda corriente. Se llevan a MILLONES DE
   DÓLARES INTERNACIONALES DE 2021 (PPA): precios constantes con el deflactor implícito
   del PIB y conversión con el factor PPA del PIB, ambos del Banco Mundial
   (`src/ambiental_bm.py`). Un solo deflactor por país-año: supone que los precios de todos
   los sectores se mueven igual.

2. ENTRE PAÍSES: cada país tiene su sector (OCDE 39-46 sectores; DANE 61; Uruguay 6). Se
   agrega la MIP (suma exacta de flujos) a 6 MACROSECTORES comunes, los de Uruguay, que es
   la resolución más gruesa que existe:
       AGRO  = A01 · ENER = D + C19 · MANU = resto de C + F · RESI = E
       TRAN  = H49-H53 · RESTO = silvicultura, pesca, minería, comercio y servicios
   Un sector fusionado que cruza dos macrosectores (p. ej. refinación+químicos) se asigna al
   macrosector de la actividad con más emisiones, y se informa cuánta emisión quedó del lado
   minoritario (`straddle`).

Salidas (data/ambiental/):  resultados_sectores.csv · resultados_macro.csv ·
resultados_pais_anio.csv · straddle.csv
"""

from __future__ import annotations

import re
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

from src import ambiental_bm as bm
from src.ambiental import extender
from src.ambiental_oecd import emisiones
from src.ambiental_puentes import NOMBRES
from ambiental_oecd import LIBROS, CARPETA, ISO, leer_libro, agregar_mip
import ambiental_uruguay as uy

SAL = ROOT / "data" / "ambiental"
MACRO = {"AGRO": "Agropecuario", "ENER": "Energía y refinación", "MANU": "Manufactura y construcción",
         "RESI": "Agua, saneamiento y residuos", "TRAN": "Transporte", "RESTO": "Resto (minería, silvicultura, pesca, comercio, servicios)"}


def macro_de_grupo(g: str) -> str:
    if g == "A01":
        return "AGRO"
    if g in ("D", "C19"):
        return "ENER"
    if g == "E":
        return "RESI"
    if g.startswith("H"):
        return "TRAN"
    if g == "F" or (g.startswith("C") and g != "C19"):
        return "MANU"
    return "RESTO"


def componente(col: str) -> str:
    for k, n in (("P.3", "consumo"), ("P.5", "inversion"), ("P.6", "exportaciones")):
        if re.search(re.escape(k), col):
            return n
    return "otros"


def a_macro(keys, grupos_por_sector, Za, xa, fa, Ya, ea, straddle_log, ctx):
    """Agrega un IOT ya agregado a los 6 macrosectores."""
    mac = {}
    for k in keys:
        gs = grupos_por_sector[k]
        ms = {g: macro_de_grupo(g) for g in gs}
        if len(set(ms.values())) == 1:
            mac[k] = next(iter(ms.values()))
        else:
            # emisión por grupo no se conoce dentro del sector fusionado: se usa la emisión OCDE por grupo
            em = ctx["em"]
            por_macro = {}
            for g, mg in ms.items():
                por_macro[mg] = por_macro.get(mg, 0.0) + float(em.get(g, 0.0))
            ganador = max(por_macro, key=por_macro.get)
            mac[k] = ganador
            tot = sum(por_macro.values())
            straddle_log.append(dict(pais=ctx["pais"], anio=ctx["anio"], sector=k, macro=ganador,
                                     emision_total=tot, emision_minoritaria=tot - por_macro[ganador]))
    orden = [m for m in MACRO if m in set(mac.values())]
    P = pd.DataFrame(0.0, index=keys, columns=orden)
    for k, m in mac.items():
        P.loc[k, m] = 1.0
    Pn = P.to_numpy()
    return dict(keys=orden, Z=pd.DataFrame(Pn.T @ Za.to_numpy() @ Pn, index=orden, columns=orden),
                x=pd.Series(Pn.T @ xa.to_numpy(), index=orden), f=pd.Series(Pn.T @ fa.to_numpy(), index=orden),
                Y=pd.DataFrame(Pn.T @ Ya.to_numpy(), index=orden, columns=Ya.columns),
                e=pd.Series(Pn.T @ ea.reindex(keys).to_numpy(), index=orden))


def leontief(Z, x):
    A = np.nan_to_num(Z.to_numpy() / x.replace(0, np.nan).to_numpy()[None, :])
    return pd.DataFrame(np.linalg.inv(np.eye(len(x)) - A), index=x.index, columns=x.index)


def metricas(pais, anio, base, nivel, keys, nombres, x, f, Y, e, k_ppp, L=None, Z=None):
    """Convierte a M int$ 2021 y calcula ε, m, h por sector."""
    if L is None:
        L = leontief(Z, x)
    xp, fp, Yp = x * k_ppp, f * k_ppp, Y * k_ppp
    ext = extender(xp, fp, Yp, L, e)
    eps_t = ext.eps * 1000.0           # Gg / M int$  -> t / M int$
    m_t = ext.m * 1000.0
    filas = []
    for k in keys:
        filas.append(dict(pais=pais, anio=anio, base=base, nivel=nivel, sector=k, nombre=nombres[k],
                          e_Gg=float(e[k]), x_Mint=float(xp[k]), f_Mint=float(fp[k]), eps=float(eps_t[k]),
                          m=float(m_t[k]), h_Gg=float(ext.h[k]), directa=float(ext.directo_pct[k])))
    comp = {}
    for c in Y.columns:
        comp.setdefault(componente(c), 0.0)
        comp[componente(c)] += float(ext.h_comp[c].sum())
    return filas, ext, comp


def main():
    sec_rows, mac_rows, tot_rows, straddle = [], [], [], []
    tabla = bm.tabla()

    def tot(pais, anio, base, nivel, e_total, ext, f_tot_int, comp, x_en_millones):
        iso = ISO.get(pais, "COL" if pais == "Colombia" else "URY")
        t = tabla.loc[(iso, anio)]
        b = tabla.loc[(iso, bm.BASE)]
        pib_int = t["pib_nominal"] * (b["deflactor"] / t["deflactor"]) / b["ppa"] / 1e6
        h_tot = float(ext.h.sum())
        s = sum(comp.values()) or 1.0
        return dict(pais=pais, anio=anio, base=base, nivel=nivel, e_Gg=e_total, poblacion=t["poblacion"],
                    t_per_capita=e_total * 1000.0 / t["poblacion"], pib_Mint=pib_int,
                    int_pib=e_total * 1000.0 / pib_int, f_Mint=f_tot_int, huella_por_f=h_tot * 1000.0 / f_tot_int,
                    sh_consumo=comp.get("consumo", 0) / s, sh_inversion=comp.get("inversion", 0) / s,
                    sh_export=comp.get("exportaciones", 0) / s, sh_otros=comp.get("otros", 0) / s,
                    f_sobre_pib=f_tot_int / pib_int)

    # ── A. Base OCDE: Argentina, Brasil, Colombia, México ─────────────────────
    for pais in ("Argentina", "Brasil", "Colombia", "México"):
        iso = ISO[pais]
        for anio in LIBROS[pais]:
            try:
                m = leer_libro(ROOT / "matrices" / CARPETA[pais] / LIBROS[pais][anio])
                em = emisiones(iso, anio)
                g = agregar_mip(m, pais, em)
            except Exception as ex:
                print(f"[salta] {pais} {anio}: {type(ex).__name__}: {ex}")
                continue
            k_ppp = bm.factor_a_int_millones(iso, anio, m["x_en_millones"])
            keys = g["keys"]
            nombres = {k: " + ".join(NOMBRES[a] for a in g["grupos"][k]) for k in keys}
            filas, ext, comp = metricas(pais, anio, "OCDE", "sector", keys, nombres, g["xa"], g["fa"], g["Ya"], g["ea"],
                                        k_ppp, Z=g["Za"])
            sec_rows += filas
            tot_rows.append(tot(pais, anio, "OCDE", "sector", float(g["ea"].sum()), ext, float(g["fa"].sum() * k_ppp), comp, 1))
            # macro
            ctx = dict(pais=pais, anio=anio, em=em)
            mm = a_macro(keys, g["grupos"], g["Za"], g["xa"], g["fa"], g["Ya"], g["ea"], straddle, ctx)
            filas, ext2, comp2 = metricas(pais, anio, "OCDE", "macro", mm["keys"], MACRO, mm["x"], mm["f"], mm["Y"], mm["e"],
                                          k_ppp, Z=mm["Z"])
            mac_rows += filas
            tot_rows.append(tot(pais, anio, "OCDE", "macro", float(mm["e"].sum()), ext2, float(mm["f"].sum() * k_ppp), comp2, 1))
            print(f"[OK] OCDE {pais} {anio}: {len(keys)} sectores → {len(mm['keys'])} macro")

    # ── B. Base nacional de Colombia (DANE, 61 actividades) ───────────────────
    import ambiental_colombia as ac
    for anio in range(2014, 2024):
        m = leer_libro(ROOT / "matrices" / "Colombia" / f"MIP_Colombia_{anio}_LIBRO.xlsx")
        em, hog, cods, noms = ac.leer_emisiones(anio, 61)
        # mismas 61 actividades, en el mismo orden que la MIP
        e = pd.Series(em["Combustibles fósiles (CO2)"] + em["Metano (CH4)"] + em["Oxido nitroso (N2O)"], index=m["codes"])
        k_ppp = bm.factor_a_int_millones("COL", anio, m["x_en_millones"])
        L = leontief(m["Z"], m["x"])
        filas, ext, comp = metricas("Colombia", anio, "DANE", "sector", m["codes"], m["names"], m["x"], m["f"], m["Y"], e, k_ppp, L=L)
        sec_rows += filas
        tot_rows.append(tot("Colombia", anio, "DANE", "sector", float(e.sum()), ext, float(m["f"].sum() * k_ppp), comp, 1))
        print(f"[OK] DANE Colombia {anio}")

    # ── C. Uruguay (inventario, 6 macrosectores) ──────────────────────────────
    for anio in uy.ANIOS:
        m = leer_libro(ROOT / "matrices" / "Uruguay" / f"MIP_Uruguay_{anio}_LIBRO.xlsx")
        inv = uy.inventario(anio)
        sec = {c: uy.sector_de(c) for c in m["codes"]}
        keys = [k for k in uy.SECTORES if k in set(sec.values())]
        P = pd.DataFrame(0.0, index=m["codes"], columns=keys)
        for c, k in sec.items():
            P.loc[c, k] = 1.0
        Pn = P.to_numpy()
        Z = pd.DataFrame(Pn.T @ m["Z"].to_numpy() @ Pn, index=keys, columns=keys)
        x = pd.Series(Pn.T @ m["x"].to_numpy(), index=keys)
        f = pd.Series(Pn.T @ m["f"].to_numpy(), index=keys)
        Y = pd.DataFrame(Pn.T @ m["Y"].to_numpy(), index=keys, columns=m["Y"].columns)
        e = pd.Series({k: inv.get(k, 0.0) for k in keys})
        k_ppp = bm.factor_a_int_millones("URY", anio, m["x_en_millones"])
        nombres = {k: uy.SECTORES[k] for k in keys}
        filas, ext, comp = metricas("Uruguay", anio, "INGEI", "macro", keys, nombres, x, f, Y, e, k_ppp, Z=Z)
        no_asig = sum(v for k, v in inv.items() if k.startswith("no asignable"))
        for r in filas:
            r["no_asignable_Gg"] = no_asig
        mac_rows += filas
        tr = tot("Uruguay", anio, "INGEI", "macro", float(e.sum()), ext, float(f.sum() * k_ppp), comp, 1)
        tr["no_asignable_Gg"] = no_asig
        tot_rows.append(tr)
        print(f"[OK] INGEI Uruguay {anio}")

    SAL.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(sec_rows).to_csv(SAL / "resultados_sectores.csv", index=False)
    pd.DataFrame(mac_rows).to_csv(SAL / "resultados_macro.csv", index=False)
    pd.DataFrame(tot_rows).to_csv(SAL / "resultados_pais_anio.csv", index=False)
    pd.DataFrame(straddle).to_csv(SAL / "straddle.csv", index=False)
    t = pd.DataFrame(tot_rows)
    print(t[t.nivel != "macro" if False else t.nivel == "sector"][["pais", "anio", "base", "e_Gg", "t_per_capita", "int_pib", "huella_por_f", "f_sobre_pib"]].round(3).to_string())


if __name__ == "__main__":
    main()
