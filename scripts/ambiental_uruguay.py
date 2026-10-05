"""
Extensión ambiental — Uruguay (GEI, inventario nacional), agregada a 6 sectores.

Uruguay no está en la base de la OCDE ni publica una cuenta de emisiones por rama
de actividad. Lo que SÍ reporta (obligación ante la CMNUCC) es el Inventario
Nacional de GEI (INGEI, Ministerio de Ambiente, datos abiertos: años 2012, 2016
y 2017 coinciden con las MIP). El INGEI está en categorías IPCC, no por industria.

Acople estricto: sólo se asigna a un sector de la MIP lo que la categoría IPCC
identifica sin ambigüedad. Lo que no se puede asignar sin un supuesto de reparto
NO se asigna: queda como «no asignable» y se informa en el libro.

    IPCC                                             →  sector de la MIP
    3.A Ganado + 3.C Fuentes agregadas/suelos/arroz  →  Agropecuario (A.1–A.10)
    1.A.1 Industrias de la energía                   →  Energía y refinación (D.*, C.22)
    1.A.2 Manufactura y construcción + 2 IPPU        →  Manufactura y construcción (C.*, F.*)
    4 Residuos                                       →  Agua, saneamiento y residuos (E.*)
    1.A.3 Transporte                                 →  NO ASIGNABLE (lo queman empresas Y hogares)
    1.A.4 Otros sectores (comercial, residencial,
          agro/silvicultura/pesca) y 1.A.5           →  NO ASIGNABLE (mezcla de usuarios)
    3.B Uso de la tierra (sumideros/LULUCF)          →  fuera del indicador (como en la base OCDE)

Los sectores sin categoría identificable (transporte, comercio, servicios,
silvicultura y pesca, minería) quedan con e = 0 «sin dato»: su multiplicador sólo
recoge el efecto indirecto. El total del libro SUBESTIMA las emisiones de la economía
en lo no asignable (se cuantifica).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src.ambiental import extender
from src.export_ambiental import construir
from ambiental_oecd import leer_libro

URL = ("https://catalogodatos.gub.uy/dataset/45cad49d-9dfa-4ce5-afe4-6ba2849a907c/resource/"
       "6a32347d-335e-4500-b56d-166b8a733502/download/ingei.xlsx")
RAW = ROOT / "data" / "ambiental" / "uruguay_ingei.xlsx"
ANIOS = (2012, 2016, 2017)
SECTORES = {
    "AGRO": "Agropecuario (cultivos y ganadería)",
    "ENER": "Energía y refinación",
    "MANU": "Manufactura y construcción",
    "RESI": "Agua, saneamiento y residuos",
    "TRAN": "Transporte (sin dato: no asignable)",
    "RESTO": "Resto: silvicultura, pesca, minería, comercio y servicios (sin dato)",
}


def inventario(anio: int) -> dict:
    if not RAW.exists():
        import urllib.request
        RAW.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, RAW)
    d = pd.read_excel(RAW)
    d.columns = ["Sector", "Cat", "Sub", "Anio", "Tipo", "GEI", "Gg", "CO2eq", "GTP", "NK"]
    d["CO2eq"] = pd.to_numeric(d.CO2eq.astype(str).str.replace(",", "."), errors="coerce")
    d = d[(d.Tipo == "Directo") & (d.Anio == anio)]
    assert d.CO2eq.notna().all()
    s = lambda m: float(d[m].CO2eq.sum())
    sec = d.Sector.str[0]
    sub = d.Sub.str.extract(r"^(\d+\.[A-Z]\.\d+)")[0]
    cat = d.Cat.str.extract(r"^(\d+\.[A-Z])")[0]
    return {
        "AGRO": s(cat.isin(["3.A", "3.C"])),
        "ENER": s(sub == "1.A.1"),
        "MANU": s(sub == "1.A.2") + s(sec == "2"),
        "RESI": s(sec == "4"),
        "no asignable · 1.A.3 Transporte": s(sub == "1.A.3"),
        "no asignable · 1.A.4/1.A.5 Otros sectores": s(sub.isin(["1.A.4", "1.A.5"])),
        "fuera del indicador · 3.B Uso de la tierra": s(cat == "3.B"),
    }


def sector_de(code: str) -> str:
    c = str(code).strip()
    letra, _, num = c.partition(".")
    num = int(num) if num.isdigit() else 0
    if letra == "A":
        return "AGRO" if num <= 10 else "RESTO"
    if letra == "C":
        return "ENER" if num == 22 else "MANU"
    if letra == "D":
        return "ENER"
    if letra == "E":
        return "RESI"
    if letra == "F":
        return "MANU"
    if letra == "H":
        return "TRAN"
    return "RESTO"


def procesar(anio: int):
    m = leer_libro(ROOT / "matrices" / "Uruguay" / f"MIP_Uruguay_{anio}_LIBRO.xlsx")
    inv = inventario(anio)
    asign = {k: inv[k] for k in SECTORES if k in inv}
    cod = m["codes"]
    sec = {c: sector_de(c) for c in cod}
    keys = [k for k in SECTORES if k in set(sec.values())]
    P = pd.DataFrame(0.0, index=cod, columns=keys)
    for c, k in sec.items():
        P.loc[c, k] = 1.0
    Pn = P.to_numpy()
    Za = Pn.T @ m["Z"].to_numpy() @ Pn
    xa = pd.Series(Pn.T @ m["x"].to_numpy(), index=keys)
    fa = pd.Series(Pn.T @ m["f"].to_numpy(), index=keys)
    Ya = pd.DataFrame(Pn.T @ m["Y"].to_numpy(), index=keys, columns=m["Y"].columns)
    A = np.nan_to_num(Za / xa.replace(0, np.nan).to_numpy()[None, :])
    La = pd.DataFrame(np.linalg.inv(np.eye(len(keys)) - A), index=keys, columns=keys)
    ea = pd.Series({k: asign.get(k, 0.0) for k in keys})
    ext = extender(xa, fa, Ya, La, ea)
    assert abs(ext.cierre) < 1e-6 * max(1.0, ea.sum())
    no_asig = {k: v for k, v in inv.items() if k.startswith("no asignable")}
    fuera = {k: v for k, v in inv.items() if k.startswith("fuera")}
    tot_no = sum(no_asig.values())
    tot_inv = ea.sum() + tot_no
    metodo = [
        ("Cadena", "e (INGEI, Gg) → ε = e / x → m = ε′·L → h = m·f.  Σ h = Σ e es la identidad de cierre (hoja 4)."),
        ("Fuente de las emisiones",
         f"Inventario Nacional de GEI de Uruguay (Ministerio de Ambiente, datos abiertos), año {anio}, emisiones directas en CO2 eq (GWP). "
         "Está en categorías IPCC, no por industria. Es el inventario que Uruguay presenta a la CMNUCC."),
        ("Acople estricto", "Sólo se asigna a un sector de la MIP lo que la categoría IPCC identifica sin ambigüedad: ganado y suelos → agropecuario; "
                            "industrias de la energía → energía y refinación; manufactura, construcción y procesos industriales → manufactura y construcción; "
                            "residuos → agua, saneamiento y residuos. La MIP se agrega a 6 sectores (hoja «Puente»)."),
        ("NO asignable (queda fuera)",
         f"Transporte (1.A.3): {no_asig['no asignable · 1.A.3 Transporte']:,.0f} Gg — lo queman empresas y hogares, y el inventario no los separa. "
         f"Otros sectores (1.A.4/1.A.5): {no_asig['no asignable · 1.A.4/1.A.5 Otros sectores']:,.0f} Gg — mezcla comercial, residencial y agro/pesca. "
         f"En total {tot_no:,.0f} Gg, el {tot_no / tot_inv:.1%} de lo inventariado (sin uso de la tierra). Repartirlo exigiría un supuesto que no se hizo."),
        ("Uso de la tierra", f"El balance de 3.B (sumideros forestales y cambios de uso, {fuera['fuera del indicador · 3.B Uso de la tierra']:,.0f} Gg neto) "
                             "queda fuera del indicador, igual que en la base de la OCDE."),
        ("Consecuencia para la lectura", "Los sectores «sin dato» (transporte, comercio, servicios, silvicultura y pesca, minería) tienen e = 0: su multiplicador "
                                          "recoge sólo el efecto indirecto. La huella total SUBESTIMA las emisiones de la economía en lo no asignable."),
        ("Resolución", "6 sectores: es la resolución a la que el inventario permite llegar sin repartir. Los multiplicadores son un orden de magnitud, "
                       "no el detalle por industria que sí se logra en Colombia."),
        ("Huella territorial", "La MIP publicada es doméstica: L sólo mueve producción nacional; no incluye lo emitido en el exterior para producir las importaciones."),
        ("Moneda corriente", "x y f están en moneda corriente del año; las intensidades no son comparables entre años ni entre países."),
        ("Hojas amarillas", "Datos pegados: emisiones del INGEI y x, f, Y, L de la MIP agregada. Todo lo demás es fórmula."),
    ]
    puente = [(c, m["names"][c], SECTORES[sec[c]], m["x"][c]) for c in cod]
    sal = ROOT / "matrices_ambientales" / f"AMB_Uruguay_{anio}_GEI_INGEI.xlsx"
    ruta, _, _ = construir(
        sal, titulo=f"Uruguay {anio} · extensión ambiental (parcial)",
        subtitulo="GEI del inventario nacional acoplados a la MIP agregada a 6 sectores · Todo en fórmulas vivas",
        keys=keys, codes={k: k for k in keys}, names=SECTORES, x=xa, f=fa, Y=Ya, L=La, ext=ext,
        emis_cols=[("e — INGEI (Gg CO2eq)", ea.to_numpy(), None, False)],
        e_formula=lambda r, c: f"={c['e — INGEI (Gg CO2eq)']}{r}",
        hog=None, unidad_x=m["unidad"], x_en_millones=m["x_en_millones"],
        fuente=f"Uruguay, Inventario Nacional de GEI {anio} (Ministerio de Ambiente, catalogodatos.gub.uy); "
               f"BCU — MIP Uruguay {anio} (reconstruida con el motor del repositorio).",
        metodo=metodo, puente=puente,
        nota_e=f"Sólo emisiones asignables sin supuesto. No asignable: {tot_no:,.0f} Gg (transporte y otros sectores).",
        etiqueta_e="e — GEI (Gg CO2eq)")
    return dict(anio=anio, ruta=ruta, e=float(ea.sum()), no_asig=tot_no, m_medio=float(ext.m.mean() * 1000 / m["x_en_millones"]),
                cierre=ext.cierre)


def main():
    from _recalc_win import recalc
    anios = [int(a) for a in sys.argv[1:]] or list(ANIOS)
    for a in anios:
        r = procesar(a)
        recalc(r["ruta"], pasadas=2)
        v = openpyxl.load_workbook(r["ruta"], data_only=True)["0. Verificación"]
        ok = all(v.cell(k, 3).value == "OK" for k in (5, 6, 7))
        print(f"[{'OK' if ok else 'REVISAR'}] Uruguay {a}: e asignada={r['e']:,.0f} Gg · no asignable={r['no_asig']:,.0f} Gg · "
              f"m medio={r['m_medio']:.4f} · cierre {r['cierre']:.1e}")


if __name__ == "__main__":
    main()
