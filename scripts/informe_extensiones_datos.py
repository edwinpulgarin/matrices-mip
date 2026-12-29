"""
Cifras de la página «Extensiones ambiental y de empleo» (todas las series), en un JSON.

    py -3 scripts/informe_extensiones_datos.py [salida.json]

Ambiental (35 país-año): totales, composición por sector del inventario, hogares, no asignada, huella por componente de la
demanda final (ε′L·Y), actividades principales y su cambio entre el primer y el último año, multiplicador de emisiones.
Empleo (años con fuente): totales, multiplicadores, empleo sostenido por componente de la demanda final, evolución del
multiplicador de los sectores prioritarios del año foco.
"""

from __future__ import annotations

import glob
import json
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

from ambiental_libros import libro  # noqa: E402
from ambiental_oecd import leer_libro  # noqa: E402
from src.ambiental_relevancia import tokens  # noqa: E402
import empleo_multiplicadores as em  # noqa: E402
from empleo_mip import ANIOS  # noqa: E402

T = ROOT / "data" / "ambiental" / "trazas"
NOM = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "México", "uruguay": "Uruguay"}
LIB = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "Mexico", "uruguay": "Uruguay"}
REF = {"argentina": 2022, "brasil": 2020, "colombia": 2024, "mexico": 2018, "uruguay": 2017}
B_GRUPO = {"mexico", "uruguay"}


def bloque(pais: str, code: str) -> str:
    tk = tokens(code)
    t0 = re.sub(r"\D", "", tk[0])
    if pais in B_GRUPO and t0 == "3" and len(tk) > 1 and tk[1] in ("B", "D"):
        return "UTCUTS"
    return {"1": "Energía", "2": "IPPU", "3": "Agropecuario"}.get(t0, "Residuos" if (t0 == "4" and pais in B_GRUPO) or t0 == "5"
                                                                   else "UTCUTS")


def componente(etq: str) -> str:
    e = etq.upper()
    if "P.3" in e or "CONSUMO" in e:
        return "Consumo final"
    if "P.5" in e or "FORMACI" in e or "FBK" in e:
        return "Inversión (FBK)"
    if "P.6" in e or "EXPORT" in e:
        return "Exportaciones"
    return "Otros"


def ambiental() -> dict:
    out = {}
    for f in sorted(glob.glob(str(T / "puente_*_*.csv"))):
        pais, anio = re.search(r"puente_(\w+)_(\d{4})", f).groups()
        anio = int(anio)
        p = pd.read_csv(f, dtype={"code": str})
        p["bloque"] = [bloque(pais, c) for c in p.code]
        q = p[p.bloque != "UTCUTS"].copy()
        q["total_Mt"] -= q.excluida_Mt.fillna(0.0)          # quema de biomasa en tierras (3C1a, 3C1c de México): fuera del alcance
        tot = float(q.total_Mt.sum())
        na2f = float(q[q.code.str.match(r"^2\.?F")].no_asignada_Mt.sum())
        v = pd.read_csv(ROOT / "data" / "ambiental" / f"completo_{pais}_{anio}.csv", dtype={"codigo": str}).set_index("codigo")
        act = v.drop(index=["HOGARES", "NO_ASIGNADA"], errors="ignore")
        # huella por componente de la demanda final
        m = leer_libro(libro(LIB[pais], anio))
        codes = m["codes"]
        x = m["x"].reindex(codes).astype(float).to_numpy()
        Z = m["Z"].loc[codes, codes].to_numpy(float)
        A = np.nan_to_num(Z / np.where(x > 0, x, np.nan)[None, :])
        L = np.linalg.inv(np.eye(len(codes)) - A)
        g = act.total_Mt.reindex(codes).fillna(0.0).to_numpy()
        eps = np.where(x > 0, g / np.where(x > 0, x, 1), 0.0)
        mu = eps @ L
        Y = m["Y"].reindex(codes).fillna(0.0).astype(float)
        comp = {}
        for c in Y.columns:
            comp[componente(str(c))] = comp.get(componente(str(c)), 0.0) + float(mu @ Y[c].to_numpy())
        rel = mu / (g.sum() / x.sum())                                              # multiplicador relativo a la media
        orden = np.argsort(-mu * (x / x.sum() >= 0.002))
        fi = pd.read_csv(T / f"ficha_{pais}_{anio}.csv", dtype=str).set_index("code")
        conf = q.assign(c=fi.reindex(q.code).confianza.values).groupby("c").total_Mt.sum()
        conf = conf[[k for k in conf.index if k in "ABCN"]]
        reg = dict(
            anio=anio, total=tot, sectores=float(q.sectores_Mt.sum()), hogares=float(q.hogares_Mt.sum()),
            na=float(q.no_asignada_Mt.sum()), na_sin2f=float(q.no_asignada_Mt.sum()) - na2f,
            bloques={k: float(s) for k, s in q.groupby("bloque").total_Mt.sum().items()},
            comp=comp, conf={k: float(s / conf.sum()) for k, s in conf.items()},
            acts={c: [str(n)[:70], float(t)] for c, n, t in zip(act.index, act.actividad, act.total_Mt)},
            mult=[dict(cod=codes[i], act=str(m["names"][codes[i]])[:70], rel=float(rel[i]), direct=float(eps[i] / (g.sum() / x.sum())))
                  for i in orden[:10]],
            n_act=len(codes))
        out.setdefault(NOM[pais], []).append(reg)
        print(f"ambiental {pais} {anio} listo", flush=True)
    return out


def empleo() -> dict:
    out = {}
    for pais, F in em.FUENTES.items():
        if F.get("estimada"):                     # serie de MIP estimadas por el INEGI: no entra en el informe conjunto
            continue
        filas, tablas = [], {}
        for anio in ANIOS[pais]:                                  # los mismos años de los libros MIP con empleo
            try:
                R = em.calcular(pais, anio)
            except Exception as ex:                                        # noqa: BLE001
                print(f"empleo {pais} {anio}: sin cálculo ({ex})", flush=True)
                continue
            Tt = R["T"]
            comp = {}
            for k, v in R["por_comp"].items():
                comp[componente(k)] = comp.get(componente(k), 0.0) + v
            filas.append(dict(anio=anio, empleo=float(Tt.empleo.sum()), mult_mediano=float(Tt.multiplicador.median()),
                              mult_pond=float((Tt.multiplicador.fillna(0) * Tt.empleo).sum() / Tt.empleo.sum()),
                              prioritarios=int(Tt.prioritario.sum()), comp=comp, fuente=R["fuente"], cierre=R["cierre"]))
            tablas[anio] = Tt.set_index("codigo")
            print(f"empleo {pais} {anio} listo", flush=True)
        if not tablas:
            continue
        ref = F["anio"] if F["anio"] in tablas else max(tablas)
        Tr = tablas[ref]
        P = Tr[Tr.prioritario].sort_values("e_total", ascending=False)
        evol = []
        for c, r in P.iterrows():
            evol.append(dict(cod=c, act=str(r.actividad)[:60], motivo=r.motivo, e=float(r.e_total), l=float(r.l_directo),
                             peso=float(r.peso_x), BL=float(r.BL), FL=float(r.FL),
                             mult={str(a): (float(t.loc[c, "multiplicador"]) if c in t.index and pd.notna(t.loc[c, "multiplicador"]) else None)
                                   for a, t in tablas.items()},
                             part={str(a): (float(t.loc[c, "empleo"] / t.empleo.sum()) if c in t.index else None) for a, t in tablas.items()}))
        top_gen = Tr[Tr.peso_x >= 0.002].nlargest(12, "e_total")
        out[NOM[pais]] = dict(ref=ref, serie=filas, prioritarios=evol,
                              top=[dict(act=str(r.actividad)[:60], e=float(r.e_total), l=float(r.l_directo), m=float(r.multiplicador),
                                        prior=bool(r.prioritario)) for _, r in top_gen.iterrows()])
    return out


def main() -> None:
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output" / "informes_html" / "extensiones_datos.json"
    datos = {"ambiental": ambiental(), "empleo": empleo(), "ref": {NOM[k]: v for k, v in REF.items()}}
    destino.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    print(destino)


if __name__ == "__main__":
    main()
