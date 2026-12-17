"""
Auditoría independiente de la correspondencia inventario oficial ↔ MIP, país por país y año por año.

    py -3 scripts/auditoria_correspondencia.py

No recalcula nada: lee los vectores y trazas vigentes (data/ambiental/completo_*, trazas/*) y las MIP publicadas
(matrices/*/MIP_*_LIBRO*.xlsx) y los somete a seis bloques de pruebas. Cada hallazgo queda en una fila con su peso (Mt).

    A. Integridad     A1 cada categoría = su celda en la fuente oficial (se reevalúa la referencia)
                      A2 ninguna categoría registrada junto con su padre o su hijo (doble conteo)
                      A3 cobertura: lo registrado por sector del inventario = total del sector en la fuente
    B. Sentido        B1 cada pareja categoría → actividad cae en las actividades que la definición IPCC admite
                      B2 sólo van a hogares las categorías que pueden ser de hogares
    C. Estabilidad    C1 una misma categoría no cambia de destino entre años consecutivos (misma clasificación MIP)
    D. Intensidades   D1 e/x relativa a la media del país: servicios por encima de la media, saltos entre años
                      D2 la misma actividad (sector ISIC) frente a los otros cuatro países
    E. Entre países   E1 la misma categoría IPCC con distinto tratamiento (hogares / no asignada / sectores)
    F. Perfil         F1 Mt por grado de confianza y por tipo de clave

Salidas: reports/auditoria_correspondencia/*.csv y resumen.md
"""

from __future__ import annotations

import ast
import pickle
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

from src import ambiental_puentes as pu  # noqa: E402

D = ROOT / "data" / "ambiental"
T = D / "trazas"
OUT = ROOT / "reports" / "auditoria_correspondencia"
PARTES = ["comb_CO2_Mt", "comb_CH4N2O_Mt", "no_comb_Mt"]
LIBRO = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "Mexico", "uruguay": "Uruguay"}

# ───────────────────────────────────────── lectura ─────────────────────────────────────────


def casos() -> list[tuple[str, int]]:
    c = [re.match(r"completo_(\w+)_(\d{4})", x.stem).groups() for x in D.glob("completo_*_*.csv")]
    return sorted((p, int(a)) for p, a in c)


def leer(pais: str, anio: int) -> dict:
    v = pd.read_csv(D / f"completo_{pais}_{anio}.csv", dtype={"codigo": str}, keep_default_na=False).set_index("codigo")
    p = pd.read_csv(T / f"puente_{pais}_{anio}.csv", dtype={"code": str}, keep_default_na=False)
    r = pd.read_csv(T / f"reparto_{pais}_{anio}.csv", dtype={"code": str, "codigo_mip": str}, keep_default_na=False)
    f = pd.read_csv(T / f"ficha_{pais}_{anio}.csv", dtype=str, keep_default_na=False).set_index("code")
    fu = pd.read_csv(T / f"fuente_{pais}_{anio}.csv", dtype=str, keep_default_na=False)
    r["mt"] = r[PARTES].sum(axis=1)
    return dict(v=v, p=p, r=r, f=f, fu=fu)


def x_mip(pais: str, anio: int) -> pd.Series:
    """Producción bruta por actividad de la MIP publicada (caché en el scratch del repo)."""
    cache = OUT / "_cache_x.pkl"
    memo = pickle.loads(cache.read_bytes()) if cache.exists() else {}
    if (pais, anio) not in memo:
        from ambiental_libros import libro
        from ambiental_oecd import leer_libro
        m = leer_libro(libro(LIBRO[pais], anio))
        memo[(pais, anio)] = (m["x"] * m["x_en_millones"], m["names"])
        cache.write_bytes(pickle.dumps(memo))
    return memo[(pais, anio)]


def num(s) -> float:
    try:
        return float(str(s).replace(",", "")) if str(s).strip() not in ("", "-", "NO", "NE", "NA", "IE") else 0.0
    except ValueError:
        return float("nan")


from src.ambiental_relevancia import (CMAN, ESPERADO, EXCEPCION, GRUPO_B, HOG_OK, MET, MIN, SERV, TODO, USUARIOS_GAS,  # noqa: E402
                                     clave, esperado, sector, tokens)


# ───────────────────────────────────────── bloque A ─────────────────────────────────────────


def eval_ref(fu: pd.DataFrame, refs) -> float:
    tot = 0.0
    for r in refs:
        if isinstance(r, dict):
            crit = r.get("criterios") or [(r["por"], r["igual"])]
            m = pd.Series(True, index=fu.index)
            for c, v in crit:
                m &= fu[c].astype(str) == str(v)
            tot += fu.loc[m, r["sumifs"]].map(num).sum() * r["factor"]
        else:
            fila, col, fac = r
            tot += num(fu.iloc[int(fila)][str(col)]) * fac
    return tot / 1000.0                                            # Gg → Mt


def sector_fuente(pais: str, anio: int, fu: pd.DataFrame) -> pd.Series:
    """Total de cada sector del inventario (1, 2, 3, 4, 5) tal como lo publica la fuente, en Mt."""
    if pais == "colombia":
        m = fu["CLASIFICACION"].str.match(r"^\d\. ")
        return pd.Series(fu.loc[m, "Emisiones brutas"].map(num).values / 1e3, index=fu.loc[m, "CLASIFICACION"].str[0].values)
    if pais == "brasil":
        g = fu[fu["code"].isin(list("12345"))].copy()
        pcg = g["gas"].map({"CO2": 1, "CH4": 28, "N2O": 265}).fillna(1.0)
        g["v"] = g[str(anio)].map(num) * pcg / 1e3
        return g.groupby("code").v.sum()
    if pais in ("argentina",):
        g = fu.copy()
        g["s"] = g["ID Consolidado IBT"].map(lambda c: re.sub(r"\D", "", tokens(c)[0]) if c else "")
        g["v"] = g["Valor"].map(num)
        return g.groupby("s").v.sum()
    if pais == "uruguay":
        g = fu[fu["Tipo de GEI"] == "Directo"].copy()
        col = [c for c in fu.columns if c.startswith("Gg CO2-eq (GWP)")][0]
        g["s"] = g["Sector"].str[0]
        g["v"] = g[col].map(num) / 1e3
        return g.groupby("s").v.sum()
    if pais == "mexico":
        m = fu["A"].str.match(r"^\[\d\]")
        return pd.Series(fu.loc[m, "AC"].map(num).values / 1e3, index=fu.loc[m, "A"].str[1].values)
    return pd.Series(dtype=float)


def bloque_a(pais, anio, L) -> list[dict]:
    p, fu = L["p"], L["fu"]
    out = []
    for c, tot, ref in zip(p.code, p.total_Mt, p.ref):
        try:
            val = eval_ref(fu, ast.literal_eval(ref))
        except Exception as e:                                       # noqa: BLE001
            out.append(dict(prueba="A1", code=c, Mt=tot, detalle=f"no se pudo reevaluar la referencia: {e}"))
            continue
        if abs(val - tot) > max(1e-6, 1e-6 * abs(tot)):
            out.append(dict(prueba="A1", code=c, Mt=tot, detalle=f"puente {tot:.6f} ≠ fuente {val:.6f} Mt"))
    # A2 padre-hijo
    reg = [(c, tokens(c), t) for c, t in zip(p.code, p.total_Mt) if abs(t) > 1e-9]
    for c1, t1, v1 in reg:
        for c2, t2, v2 in reg:
            if c1 != c2 and len(t2) > len(t1) and t2[:len(t1)] == t1:
                out.append(dict(prueba="A2", code=c1, Mt=v1, detalle=f"registrada junto con su subcategoría {c2} ({v2:.3f} Mt)"))
    # A3 cobertura por sector
    try:
        sf = sector_fuente(pais, anio, fu)
    except Exception as e:                                           # noqa: BLE001
        out.append(dict(prueba="A3", code="—", Mt=0.0, detalle=f"no se pudo leer el total por sector: {e}"))
        sf = pd.Series(dtype=float)
    p = p.assign(s=p.code.map(lambda c: re.sub(r"\D", "", tokens(c)[0])))
    if pais == "brasil":
        p = p[~p.code.str.startswith(("2.F", "2.G"))]
    reg_s = p.groupby("s").total_Mt.sum()
    for s in sorted(set(sf.index) | set(reg_s.index)):
        a, b = float(reg_s.get(s, 0.0)), float(sf.get(s, 0.0))
        if abs(a - b) > max(0.01, 0.001 * abs(b)):
            out.append(dict(prueba="A3", code=f"sector {s}", Mt=b - a,
                            detalle=f"fuente {b:,.3f} Mt · registrado {a:,.3f} Mt · sin registrar {b - a:,.3f} Mt"))
    return out


# ───────────────────────────────────────── bloque B ─────────────────────────────────────────


def bloque_b(pais, anio, L, nombres) -> list[dict]:
    r, out = L["r"], []
    for (c, act), g in r.groupby(["code", "codigo_mip"]):
        k = clave(pais, c)
        mt = g.mt.sum()
        if abs(mt) < 1e-6:
            continue
        sec = sector(pais, anio, act, nombres.get(act, ""))
        if act == "HOGARES":
            if not k.startswith(HOG_OK):
                out.append(dict(prueba="B2", code=c, clave=k, act=act, nombre="Hogares", sector="HOG", Mt=mt,
                                detalle="categoría que no debería ir a hogares"))
            continue
        ok = USUARIOS_GAS if pais == "argentina" and c.startswith("1B2bvi") else esperado(k)   # fugas tras el medidor
        if ok is not TODO and not (sec & ok):
            exc = next((m for (pp, pre, sc), m in EXCEPCION.items() if pp == pais and c.startswith(pre) and sc in sec), None)
            out.append(dict(prueba="B1x" if exc else "B1", code=c, clave=k, act=act, nombre=nombres.get(act, "")[:60],
                            sector="+".join(sorted(sec)), Mt=mt, detalle=exc or f"esperado {'/'.join(sorted(ok))}"))
    return out


# ───────────────────────────────────────── bloques C, D, E, F ─────────────────────────────────────────


def destinos(L, pais, nombres) -> dict:
    """{code: Series(share por destino)}; en Uruguay el destino se identifica por nombre (los códigos cambian)."""
    r = L["r"]
    if pais == "uruguay":
        r = r.assign(dest=r.codigo_mip.map(lambda a: "HOGARES" if a == "HOGARES" else re.sub(r"\W+", " ", nombres.get(a, a).lower())[:40]))
    else:
        r = r.assign(dest=r.codigo_mip)
    out = {}
    for c, g in r.groupby("code"):
        s = g.groupby("dest").mt.sum()
        if s.abs().sum() > 1e-9:
            out[c] = s / s.sum()
    p = L["p"].set_index("code")
    for c in p.index:
        na = p.loc[c, "no_asignada_Mt"] + p.loc[c, "excluida_Mt"]
        if abs(p.loc[c, "total_Mt"]) > 1e-9 and abs(na) > 1e-9:
            s = out.get(c, pd.Series(dtype=float)) * (1 - na / p.loc[c, "total_Mt"])
            s["NO_ASIGNADA"] = na / p.loc[c, "total_Mt"]
            out[c] = s
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cs = casos()
    hall, inten, trat, perfil, D_ = [], [], [], [], {}
    for pais, anio in cs:
        L = leer(pais, anio)
        x, nombres = x_mip(pais, anio)
        nombres = {str(k): str(v) for k, v in nombres.items()}
        for h in bloque_a(pais, anio, L) + bloque_b(pais, anio, L, nombres):
            hall.append(dict(pais=pais, anio=anio, **h))
        D_[(pais, anio)] = (destinos(L, pais, nombres), L, nombres)
        # D: intensidades
        v = L["v"].drop(index=["HOGARES", "NO_ASIGNADA"], errors="ignore")
        e = v.total_Mt.astype(float)
        x = x.reindex(e.index)
        media = e.sum() / x.sum()
        for a in e.index:
            inten.append(dict(pais=pais, anio=anio, act=a, nombre=nombres.get(a, "")[:60],
                              sector="+".join(sorted(sector(pais, anio, a, nombres.get(a, "")))),
                              e_Mt=e[a], x=x[a], rel=(e[a] / x[a]) / media if x[a] > 0 else np.nan, part=e[a] / e.sum()))
        # E: tratamiento por clave
        p = L["p"]
        p = p[p.total_Mt.abs() > 1e-9].assign(k=lambda d: d.code.map(lambda c: clave(pais, c)))
        for k, g in p.groupby("k"):
            t = g.total_Mt.sum()
            trat.append(dict(pais=pais, anio=anio, clave=k, Mt=t, hogares=g.hogares_Mt.sum() / t,
                             no_asignada=g.no_asignada_Mt.sum() / t, excluida=g.excluida_Mt.sum() / t,
                             sectores=g.sectores_Mt.sum() / t))
        # F: perfil de confianza y de claves
        f = L["f"].reindex(p.code)
        for conf, g in p.assign(conf=f.confianza.values).groupby("conf"):
            perfil.append(dict(pais=pais, anio=anio, tipo="confianza", valor=conf, Mt=g.total_Mt.sum()))
        r = L["r"]
        tipo = np.select([r.regla.str.contains("producción de la MIP"), r.regla.str.startswith("directo"),
                          r.regla.str.contains("compras|consumo")], ["producción", "directo", "compras/consumo"], "inventario/balance/otro")
        for tp, g in r.assign(tipo=tipo).groupby("tipo"):
            perfil.append(dict(pais=pais, anio=anio, tipo="clave", valor=tp, Mt=g.mt.sum()))
        print(f"{pais} {anio}: listo", flush=True)

    H = pd.DataFrame(hall)
    I = pd.DataFrame(inten)
    TR = pd.DataFrame(trat)
    PF = pd.DataFrame(perfil)

    # C: estabilidad entre años consecutivos (misma clasificación de la MIP)
    est = []
    por_pais = {}
    for (pais, anio) in cs:
        por_pais.setdefault(pais, []).append(anio)
    for pais, anios in por_pais.items():
        for a0, a1 in zip(anios, anios[1:]):
            if pais == "argentina" and a0 == 1997:
                continue
            d0, L0, _ = D_[(pais, a0)]
            d1, L1, _ = D_[(pais, a1)]
            tot1 = L1["p"].set_index("code").total_Mt
            for c in set(d0) | set(d1):
                s0, s1 = d0.get(c, pd.Series(dtype=float)), d1.get(c, pd.Series(dtype=float))
                if s0.empty or s1.empty:
                    continue
                u = s0.index.union(s1.index)
                mov = 0.5 * (s1.reindex(u).fillna(0) - s0.reindex(u).fillna(0)).abs().sum()
                mt = float(tot1.get(c, 0.0))
                if mov > 0.10 and abs(mt) * mov > 0.2:
                    dif = (s1.reindex(u).fillna(0) - s0.reindex(u).fillna(0)).sort_values()
                    est.append(dict(pais=pais, de=a0, a=a1, code=c, Mt=mt, movido=mov,
                                    pierde=", ".join(f"{k} {v:+.0%}" for k, v in dif.head(3).items() if v < -0.02),
                                    gana=", ".join(f"{k} {v:+.0%}" for k, v in dif.tail(3)[::-1].items() if v > 0.02)))
    C = pd.DataFrame(est)

    # D1: servicios por encima de la media del país; saltos de intensidad relativa entre años
    I["serv"] = I.sector.map(lambda s: all(t in SERV for t in s.split("+")))
    D1 = I[(I.serv) & (I.rel > 1.0) & (I.part > 0.002)].copy()
    D1["prueba"] = "D1 servicio con intensidad mayor que la media"
    I = I.sort_values(["pais", "act", "anio"])
    I["rel_ant"] = I.groupby(["pais", "act"]).rel.shift()
    I["anio_ant"] = I.groupby(["pais", "act"]).anio.shift()
    salto = I[(I.part > 0.005) & ((I.rel / I.rel_ant > 2.0) | (I.rel / I.rel_ant < 0.5)) & ~((I.pais == "argentina") & (I.anio_ant == 1997))].copy()
    salto["prueba"] = "D1 salto de intensidad relativa entre años"
    D1 = pd.concat([D1, salto])
    D1 = D1[~((D1.pais == "uruguay") & D1.prueba.str.contains("salto") & (D1.anio_ant == 2012))]   # códigos distintos
    # D2: mismo sector ISIC entre países (año más cercano a 2018)
    ref = {p: min(a, key=lambda y: abs(y - 2018)) for p, a in por_pais.items()}
    J = I[[ref[p] == a for p, a in zip(I.pais, I.anio)]].copy()
    J = J[~J.sector.str.contains(r"\+|HOG|\?")]
    G = J.groupby(["sector", "pais"]).agg(e=("e_Mt", "sum"), x=("x", "sum"))
    tot = J.groupby("pais").agg(e=("e_Mt", "sum"), x=("x", "sum"))
    G["rel"] = (G.e / G.x) / (tot.e / tot.x).reindex(G.index.get_level_values("pais")).values
    G["part"] = G.e / tot.e.reindex(G.index.get_level_values("pais")).values
    W = G.rel.unstack()
    D2 = []
    for s, fila in W.iterrows():
        for pais, v in fila.dropna().items():
            otros = fila.drop(pais).dropna()
            if len(otros) >= 2 and G.loc[(s, pais), "part"] > 0.005:
                med = otros.median()
                if med > 0 and (v / med > 4 or v / med < 0.25):
                    D2.append(dict(sector=s, nombre=pu.NOMBRES.get(s, s), pais=pais, anio=ref[pais], rel=v,
                                   mediana_otros=med, razon=v / med, part=G.loc[(s, pais), "part"],
                                   otros=", ".join(f"{k[:3]} {x:.2f}" for k, x in otros.items())))
    D2 = pd.DataFrame(D2)

    # E1: misma clave con tratamiento distinto entre países (año de referencia)
    TRr = TR[[ref[p] == a for p, a in zip(TR.pais, TR.anio)]]
    E1 = []
    for k, g in TRr.groupby("clave"):
        if len(g) < 2:
            continue
        for col in ("hogares", "no_asignada", "excluida"):
            if g[col].max() - g[col].min() > 0.25 and (g.Mt * g[col]).abs().max() > 0.3:
                E1.append(dict(clave=k, columna=col, detalle=", ".join(f"{p[:3]} {v:.0%} ({m:.1f} Mt)" for p, v, m in zip(g.pais, g[col], g.Mt))))
    E1 = pd.DataFrame(E1)

    H.to_csv(OUT / "A_B_hallazgos.csv", index=False, encoding="utf-8-sig")
    C.to_csv(OUT / "C_estabilidad.csv", index=False, encoding="utf-8-sig")
    D1.to_csv(OUT / "D1_intensidades.csv", index=False, encoding="utf-8-sig")
    D2.to_csv(OUT / "D2_entre_paises.csv", index=False, encoding="utf-8-sig")
    E1.to_csv(OUT / "E1_tratamiento.csv", index=False, encoding="utf-8-sig")
    TR.to_csv(OUT / "E_tratamiento_completo.csv", index=False, encoding="utf-8-sig")
    PF.to_csv(OUT / "F_perfil.csv", index=False, encoding="utf-8-sig")
    I.to_csv(OUT / "D_intensidades_completo.csv", index=False, encoding="utf-8-sig")

    print("\nResumen")
    if not H.empty:
        print(H.groupby(["prueba", "pais"]).agg(n=("Mt", "size"), Mt=("Mt", lambda s: s.abs().sum())).to_string())
    print(f"C estabilidad: {len(C)} · D1: {len(D1)} · D2: {len(D2)} · E1: {len(E1)}")


if __name__ == "__main__":
    main()
