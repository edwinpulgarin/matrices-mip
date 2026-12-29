"""
Cuadrantes de sectores para la presentación: producción, emisiones y empleo, en el año del análisis estructural.

    py -3 scripts/presentacion_cuadrantes.py   → output/presentacion/cuadrantes.json

Cada sector relevante (al menos 0,2 % de la producción) se ubica con dos índices relativos al promedio simple de los
sectores relevantes del país (promedio = 1), y el par de índices lo asigna a uno de cuatro cuadrantes:

  Producción   X = BL_j  (Rasmussen, hacia atrás, con Leontief)      Y = FL_j  (hacia adelante, con Ghosh)
               Clave (≥1, ≥1) · Impulsor (≥1, <1) · Base (<1, ≥1) · Independiente (<1, <1)      peso: PIB
  Emisiones    X = ε_j / ε̄   (intensidad directa, e_j / x_j)         Y = (m_j − ε_j) / promedio  (parte indirecta)
               Dominante · Emisor directo · Arrastre por la cadena · Bajo impacto               peso: emisión directa
  Empleo       X = l_j / l̄   (empleo directo por unidad producida)   Y = (e_j − l_j) / promedio  (empleo indirecto)
               Dominante · Empleo directo · Empleo en la cadena · Bajo empleo                    peso: empleo

m_j = (ε' L)_j y e_j = (l' L)_j: lo que la demanda final de una unidad de j genera en toda la economía. «Dominante» es
el cuadrante alto-alto: el sector genera mucho por sí mismo y además a través de sus proveedores. Dentro de cada
cuadrante los sectores se ordenan por su peso en el total del país.

Fuentes: reports/estructural/_cache.pkl (estructural.py) y reports/metodologia_ambiental/resultados/_cache.pkl
(metodologia_resultados.py), sobre la misma MIP. El servicio doméstico se excluye del empleo: no tiene compras
intermedias y su empleo es todo directo.
"""
from __future__ import annotations

import json
import pickle
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import metodologia_resultados as mr  # noqa: E402

OUT = ROOT / "output" / "presentacion" / "cuadrantes.json"
PAISES = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "México", "uruguay": "Uruguay"}
AMB = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "Mexico", "uruguay": "Uruguay"}
NO_HOG = r"hogares (?:como |con )?emplead|servi[cç]i?os? dom[eé]stico|personal dom[eé]stico|empleados dom[eé]sticos|domestic (?:personnel|services)"
Q = {
    "mip": ["Clave", "Impulsor", "Base", "Independiente"],
    "amb": ["Dominante", "Emisor directo", "Arrastre por la cadena", "Bajo impacto"],
    "emp": ["Dominante", "Empleo directo", "Empleo en la cadena", "Bajo empleo"],
}

# Nombres cortos para las láminas. La clave es (país, código); lo que no está aquí se acorta con `corto`.
CORTOS = {
    ("argentina", "011/014"): "Cultivos agrícolas", ("argentina", "401"): "Electricidad", ("argentina", "012"): "Cría de animales",
    ("argentina", "269"): "Minerales no metálicos", ("argentina", "552"): "Restaurantes y bares", ("argentina", "643"): "Telecomunicaciones",
    ("argentina", "51"): "Comercio mayorista", ("argentina", "74"): "Servicios a empresas", ("argentina", "521/5"): "Comercio minorista",
    ("argentina", "75"): "Administración pública", ("argentina", "27100"): "Hierro y acero", ("argentina", "111"): "Petróleo y gas",
    ("argentina", "900"): "Residuos y aguas residuales", ("argentina", "62"): "Transporte aéreo", ("argentina", "15140"): "Aceites vegetales",
    ("argentina", "602"): "Transporte automotor", ("argentina", "92"): "Esparcimiento y cultura", ("argentina", "45"): "Construcción",
    ("argentina", "242"): "Otros productos químicos", ("argentina", "66"): "Seguros y pensiones", ("argentina", "651 2"): "Intermediación monetaria",
    ("argentina", "23"): "Refinación del petróleo", ("argentina", "2411"): "Químicos orgánicos básicos", ("argentina", "171/2"): "Textiles",
    ("brasil", "4900"): "Transporte terrestre", ("brasil", "3500"): "Electricidad y gas", ("brasil", "1991"): "Refinación del petróleo",
    ("brasil", "7380"): "Otros servicios profesionales", ("brasil", "4180"): "Construcción", ("brasil", "5600"): "Alimentación fuera del hogar",
    ("brasil", "6480"): "Finanzas y seguros", ("brasil", "7880"): "Servicios administrativos", ("brasil", "4680"): "Comercio",
    ("brasil", "8400"): "Administración pública", ("brasil", "0192"): "Ganadería", ("brasil", "2491"): "Siderurgia",
    ("brasil", "2300"): "Minerales no metálicos", ("brasil", "2091"): "Químicos orgánicos e inorgánicos", ("brasil", "0191"): "Agricultura",
    ("brasil", "1091"): "Carne, lácteos y pesca", ("brasil", "1700"): "Celulosa y papel", ("brasil", "9480"): "Asociaciones y servicios personales",
    ("brasil", "1093"): "Otros alimentos", ("brasil", "6980"): "Servicios jurídicos y contables", ("brasil", "2492"): "Metales no ferrosos",
    ("brasil", "1600"): "Productos de madera",
    ("colombia", "018"): "Petróleo y gas", ("colombia", "058"): "Electricidad", ("colombia", "069"): "Obras especializadas",
    ("colombia", "A0102"): "Ganadería", ("colombia", "I"): "Alojamiento y comida", ("colombia", "Q"): "Salud y servicios sociales",
    ("colombia", "K"): "Finanzas y seguros", ("colombia", "N"): "Servicios administrativos", ("colombia", "089"): "Inmobiliarias",
    ("colombia", "070"): "Comercio", ("colombia", "049"): "Minerales no metálicos", ("colombia", "072"): "Transporte terrestre",
    ("colombia", "063+064+066"): "Residuos y aguas residuales", ("colombia", "043"): "Refinación del petróleo", ("colombia", "028"): "Molinería y almidones",
    ("colombia", "045"): "Químicos básicos y abonos", ("colombia", "R"): "Arte y otros servicios", ("colombia", "037"): "Textiles",
    ("colombia", "A0101-01"): "Cultivos agrícolas", ("colombia", "050"): "Metalurgia y productos de metal", ("colombia", "067"): "Edificaciones",
    ("mexico", "3241"): "Derivados del petróleo", ("mexico", "5511"): "Corporativos", ("mexico", "1121"): "Bovinos",
    ("mexico", "3261"): "Productos de plástico", ("mexico", "2361"): "Edificación residencial", ("mexico", "3361"): "Automóviles y camiones",
    ("mexico", "2111"): "Petróleo y gas", ("mexico", "5613"): "Servicios de empleo", ("mexico", "4311"): "Comercio al por mayor",
    ("mexico", "4611"): "Comercio al por menor", ("mexico", "3273"): "Cemento y concreto", ("mexico", "3311"): "Hierro y acero",
    ("mexico", "3251"): "Químicos básicos", ("mexico", "2211"): "Electricidad", ("mexico", "3121"): "Bebidas",
    ("mexico", "4841"): "Autotransporte de carga", ("mexico", "1119"): "Otros cultivos", ("mexico", "7225"): "Restaurantes",
    ("mexico", "3118"): "Panadería y tortillas", ("mexico", "2362"): "Edificación no residencial", ("mexico", "7211"): "Hoteles",
    ("mexico", "2213"): "Agua", ("mexico", "3272"): "Vidrio", ("mexico", "3116"): "Carne", ("mexico", "3115"): "Lácteos",
    ("uruguay", "A.9"): "Ganado vacuno y ovino", ("uruguay", "A.8"): "Leche en predio", ("uruguay", "A.11"): "Silvicultura",
    ("uruguay", "A.3"): "Soja", ("uruguay", "Q.2"): "Médicos y odontólogos", ("uruguay", "I.2"): "Restaurantes",
    ("uruguay", "M.1"): "Servicios profesionales", ("uruguay", "K.1"): "Servicios financieros", ("uruguay", "L.1"): "Inmobiliarias",
    ("uruguay", "G.5"): "Comercio", ("uruguay", "E.2"): "Residuos y aguas residuales", ("uruguay", "A.6"): "Otros cereales y cultivos",
    ("uruguay", "C.29"): "Cemento y hormigón", ("uruguay", "H.1"): "Transporte de carga", ("uruguay", "C.1"): "Carne vacuna",
    ("uruguay", "C.20"): "Papel", ("uruguay", "Q.1"): "Servicios hospitalarios", ("uruguay", "O.1"): "Administración pública",
    ("uruguay", "I.1"): "Alojamiento", ("uruguay", "A.10"): "Otros animales",
    ("argentina", "1511"): "Carne", ("argentina", "15200"): "Lácteos", ("argentina", "18"): "Prendas de vestir",
    ("colombia", "023"): "Carne", ("colombia", "027"): "Lácteos", ("colombia", "029"): "Café elaborado",
    ("brasil", "1092"): "Azúcar", ("brasil", "1300"): "Textiles", ("brasil", "1400"): "Confección",
    ("brasil", "1500"): "Calzado y cuero", ("brasil", "1992"): "Biocombustibles",
    ("argentina", "112"): "Servicios petroleros", ("argentina", "1531/2"): "Molinería y almidones",
    ("brasil", "5980"): "Televisión, radio y cine", ("colombia", "076"): "Almacenamiento y apoyo al transporte",
    ("mexico", "3113"): "Azúcar, chocolates y dulces", ("uruguay", "C.19"): "Madera y corcho",
}


def corto(nombre: str, n: int = 34) -> str:
    s = re.sub(r"\s*\(.*?\)", "", str(nombre)).strip()
    s = re.split(r"[.;:]|, excepto| excepto|, sin |, incluso", s)[0].strip()
    s = re.sub(r"^(Fabricación|Elaboración|Producción|Cultivo|Servicios?|Actividades?) de (las |los |la |el )?", lambda m: m.group(1) + " de ", s)
    if len(s) <= n:
        return s
    cut = s[:n].rsplit(" ", 1)[0].rstrip(",; y")
    return cut + "…"


def cuadrante(x: float, y: float, nombres: list[str]) -> str:
    return nombres[0] if x >= 1 and y >= 1 else nombres[1] if x >= 1 else nombres[2] if y >= 1 else nombres[3]


def dominio(df: pd.DataFrame, clave: str, X: str, Y: str, peso: str) -> dict:
    df = df.copy()
    df["q"] = [cuadrante(a, b, Q[clave]) for a, b in zip(df[X], df[Y])]
    df["w"] = df[peso] / df[peso].sum()
    res = {q: dict(n=int((df.q == q).sum()), peso=float(df.loc[df.q == q, "w"].sum())) for q in Q[clave]}
    top = {q: [dict(c=r.codigo, n=r.corto, x=round(float(r[X]), 3), y=round(float(r[Y]), 3), w=round(float(r.w), 5))
               for _, r in df[df.q == q].sort_values("w", ascending=False).head(6).iterrows()] for q in Q[clave]}
    puntos = [dict(c=r.codigo, n=r.corto, x=round(float(r[X]), 4), y=round(float(r[Y]), 4), w=round(float(r.w), 5), q=r.q)
              for _, r in df.iterrows()]
    return dict(resumen=res, top=top, puntos=puntos, n=len(df))


def main() -> None:
    S = pickle.loads((ROOT / "reports/estructural/_cache.pkl").read_bytes())
    A = pickle.loads(mr.CACHE.read_bytes())
    out = {}
    for k, nombre in PAISES.items():
        T = S[k]["T"].copy()
        anio = int(S[k]["P"]["anio"])
        T["codigo"] = T.codigo.astype(str)
        T["corto"] = [CORTOS.get((k, c)) or corto(a) for c, a in zip(T.codigo, T.actividad)]
        rel = T[T.relevante].copy()

        # producción
        mip = dominio(rel, "mip", "BL", "FL_ghosh", "peso_pib")
        assert all(q == {"Clave": "Clave", "Impulsor": "Impulsor (atrás)", "Base": "Base (adelante)", "Independiente": "Independiente"}[q]
                   .split(" ")[0] for q in mip["resumen"])

        # emisiones: misma MIP, mismo año
        a = A[(AMB[k], anio)]["act"].copy()
        a["codigo"] = a.codigo.astype(str)
        a = a.set_index("codigo")
        falta = set(rel.codigo) - set(a.index)
        assert not falta, (k, sorted(falta)[:5])
        r = rel.set_index("codigo")
        eps, m = a.loc[r.index, "eps_ppp"], a.loc[r.index, "m_ppp"]
        ind = (m - eps).clip(lower=0)
        E = pd.DataFrame({"codigo": r.index, "corto": r.corto, "X": (eps / eps.mean()).to_numpy(), "Y": (ind / ind.mean()).to_numpy(),
                          "e": a.loc[r.index, "e"].to_numpy(), "h": a.loc[r.index, "h"].to_numpy()})
        amb = dominio(E, "amb", "X", "Y", "e")
        amb["peso_huella"] = {q: float(E.loc[[cuadrante(x, y, Q["amb"]) == q for x, y in zip(E.X, E.Y)], "h"].sum() / E.h.sum()) for q in Q["amb"]}

        # empleo, sin el servicio doméstico
        re_ = rel[~rel.actividad.str.contains(NO_HOG, case=False, regex=True) & (rel.l_dir > 0)]
        l, e = re_.l_dir, re_.e_tot
        ind_e = (e - l).clip(lower=0)
        P = pd.DataFrame({"codigo": re_.codigo, "corto": re_.corto, "X": (l / l.mean()).to_numpy(), "Y": (ind_e / ind_e.mean()).to_numpy(),
                          "empleo": re_.empleo.to_numpy()})
        emp = dominio(P, "emp", "X", "Y", "empleo")

        # síntesis: dominantes a la vez
        dom = {d: {p["c"] for p in v["puntos"] if p["q"] == Q[d][0]} for d, v in (("mip", mip), ("amb", amb), ("emp", emp))}
        tres = dom["mip"] & dom["amb"] & dom["emp"]
        dos = {c: [d for d in dom if c in dom[d]] for c in set().union(*dom.values())}
        nom = dict(zip(T.codigo, T.corto))
        pib = dict(zip(T.codigo, T.peso_pib))
        out[nombre] = dict(anio=anio, n_relevantes=len(rel), mip=mip, amb=amb, emp=emp,
                           sintesis=dict(tres=[dict(c=c, n=nom[c], pib=round(float(pib[c]), 5)) for c in sorted(tres, key=lambda c: -pib[c])],
                                         mip_amb=[dict(c=c, n=nom[c], pib=round(float(pib[c]), 5)) for c, ds in sorted(dos.items(), key=lambda t: -pib[t[0]]) if set(ds) == {"mip", "amb"}][:5],
                                         mip_emp=[dict(c=c, n=nom[c], pib=round(float(pib[c]), 5)) for c, ds in sorted(dos.items(), key=lambda t: -pib[t[0]]) if set(ds) == {"mip", "emp"}][:5],
                                         n=dict(mip=len(dom["mip"]), amb=len(dom["amb"]), emp=len(dom["emp"]), tres=len(tres))))
        print(f"{nombre} {anio}: {len(rel)} relevantes · empleo {len(P)}")
        for d, v in (("producción", mip), ("emisiones", amb), ("empleo", emp)):
            print(f"  {d:10s}", " · ".join(f"{q} {s['n']} ({s['peso']:.0%})" for q, s in v["resumen"].items()))
            q0 = list(v["top"])[0]
            print(f"     {q0}:", "; ".join(f"{t['n']} {t['w']:.1%}" for t in v["top"][q0][:4]))
        print("  en los tres:", [t["n"] for t in out[nombre]["sintesis"]["tres"]])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
