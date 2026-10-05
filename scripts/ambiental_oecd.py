"""
Extensión ambiental — Argentina, Brasil y México (GEI, OCDE).

Para cada país-año con MIP publicada y emisiones OCDE (2010-2022):
  1. lee Z, x, f y los componentes de demanda final del libro de la MIP;
  2. asigna cada industria al conjunto de actividades ISIC en que la OCDE publica
     las emisiones (`src/ambiental_puentes.py`) y FUSIONA las actividades que una
     misma industria cruza;
  3. agrega la MIP a esos sectores (suma exacta de flujos, Handbook Cap. 12/20);
  4. calcula ε, m, h con `src/ambiental.py` y escribe el libro con fórmulas vivas.

No se reparte ninguna emisión dentro de una actividad: si una industria no cabe
en una actividad, se agranda el sector hasta que quepa.

Uso:  py -3 scripts/ambiental_oecd.py [Argentina|Brasil|México] [año ...]
"""

from __future__ import annotations

import re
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
from src.ambiental_oecd import emisiones
from src.ambiental_puentes import PUENTES, NOMBRES
from src.export_ambiental import construir

ISO = {"Argentina": "ARG", "Brasil": "BRA", "Colombia": "COL", "México": "MEX"}
CARPETA = {"Argentina": "Argentina", "Brasil": "Brasil", "Colombia": "Colombia", "México": "Mexico"}
LIBROS = {
    "Argentina": {a: f"MIP_Argentina_{a}_LIBRO.xlsx" for a in range(2018, 2023)},
    "Brasil": {a: f"MIP_Brasil_{a}_LIBRO.xlsx" for a in range(2010, 2022)},
    "Colombia": {a: f"MIP_Colombia_{a}_LIBRO.xlsx" for a in range(2014, 2023)},
    "México": {2013: "MIP_Mexico_2013_LIBRO_OFICIAL.xlsx", 2018: "MIP_Mexico_2018_LIBRO_OFICIAL.xlsx"},
}
FUENTE_MIP = {
    "Argentina": "INDEC — COU {a} (MIP 107×107 reconstruida con el motor del repositorio)",
    "Brasil": "IBGE — Tabelas de Recursos e Usos {a} (MIP reconstruida con el motor del repositorio)",
    "Colombia": "DANE — COU a seis dígitos + MUPNI, MIP {a} (reconstruida con el motor del repositorio)",
    "México": "INEGI — MIP oficial {a} (matriz doméstica publicada)",
}
SALIDA = ROOT / "matrices_ambientales"


def _hoja(wb, patron, excluir=()):
    for w in wb.worksheets:
        if re.search(patron, w.title) and not any(e in w.title for e in excluir):
            return w
    raise KeyError(patron)


def leer_libro(ruta: Path):
    wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    # ── Z ──
    wz = _hoja(wb, r"Z consumos")
    filas = list(wz.iter_rows(values_only=True))
    unidad = next((str(r[0]) for r in filas[:12] if r[0] and re.search(r"(?i)millones|miles", str(r[0]))), "")
    h = next(i for i, r in enumerate(filas) if r[0] == "Código")
    cods = [str(c) for c in filas[h][2:] if c is not None]
    n = len(cods)
    nombres_ind, Zm, codes_f = [], [], []
    for r in filas[h + 2:h + 2 + n]:
        codes_f.append(str(r[0]))
        nombres_ind.append(str(r[1]))
        Zm.append([float(v or 0) for v in r[2:2 + n]])
    assert codes_f == cods, "filas y columnas de Z en distinto orden"
    Z = pd.DataFrame(Zm, index=cods, columns=cods)
    # ── vectores ──
    wv = _hoja(wb, r"Vectores")
    fv = list(wv.iter_rows(values_only=True))
    hv = next(i for i, r in enumerate(fv) if r[0] == "Código")
    ci_g = next(j for j, v in enumerate(fv[hv]) if v and str(v).startswith("Producción bruta"))
    ci_f = next(j for j, v in enumerate(fv[hv]) if v and str(v).startswith("Demanda final"))
    vec = {str(r[0]): (float(r[ci_g] or 0), float(r[ci_f] or 0)) for r in fv[hv + 1:hv + 1 + n]}
    x = pd.Series({c: vec[c][0] for c in cods})
    f = pd.Series({c: vec[c][1] for c in cods})
    # ── demanda final por componente ──
    wy = _hoja(wb, r"^\d+\. Demanda final", excluir=("COU", "SUT"))
    fy = list(wy.iter_rows(values_only=True))
    hy = next(i for i, r in enumerate(fy) if r[0] == "Código")
    jt = next(j for j, v in enumerate(fy[hy]) if v and str(v).startswith("Total (f)"))
    etq = []
    for j in range(2, jt):
        sup = fy[hy - 1][j] if hy >= 1 else None
        etq.append(f"{sup} · {fy[hy][j]}" if sup and str(sup) not in ("—", "None") else str(fy[hy][j]))
    Y = pd.DataFrame([[float(v or 0) for v in r[2:jt]] for r in fy[hy + 1:hy + 1 + n]], index=cods, columns=etq)
    wb.close()
    u = unidad.lower()
    x_en_millones = 1000.0 if "miles de millones" in u else (1.0 if "millones" in u else 0.001)
    return dict(codes=cods, names=dict(zip(cods, nombres_ind)), Z=Z, x=x, f=f, Y=Y,
                unidad=unidad, x_en_millones=x_en_millones)


def agregar_mip(m, pais, em: pd.Series):
    """Asigna industrias → sectores. Devuelve el IOT agregado y los metadatos."""
    reglas = PUENTES[pais]
    cand = {c: reglas(c, m["names"][c]) for c in m["codes"]}
    # union-find sobre actividades OCDE
    padre = {}

    def raiz(a):
        padre.setdefault(a, a)
        while padre[a] != a:
            padre[a] = padre[padre[a]]
            a = padre[a]
        return a
    for s in cand.values():
        s = sorted(s)
        for a in s:
            raiz(a)
        for a in s[1:]:
            padre[raiz(a)] = raiz(s[0])
    sector_de = {c: raiz(sorted(s)[0]) for c, s in cand.items()}
    grupos: dict[str, set] = {}
    for a in list(padre):
        grupos.setdefault(raiz(a), set()).add(a)
    # sólo sectores con industrias de la MIP
    usados = sorted(set(sector_de.values()), key=lambda r: min(grupos[r]))
    etiqueta = {r: "+".join(sorted(grupos[r])) for r in usados}
    keys = [etiqueta[r] for r in usados]
    P = pd.DataFrame(0.0, index=m["codes"], columns=keys)
    for c, r in sector_de.items():
        P.loc[c, etiqueta[r]] = 1.0
    Pn = P.to_numpy()
    Za = pd.DataFrame(Pn.T @ m["Z"].to_numpy() @ Pn, index=keys, columns=keys)
    xa = pd.Series(Pn.T @ m["x"].to_numpy(), index=keys)
    fa = pd.Series(Pn.T @ m["f"].to_numpy(), index=keys)
    Ya = pd.DataFrame(Pn.T @ m["Y"].to_numpy(), index=keys, columns=m["Y"].columns)
    # emisiones por sector: suma de sus actividades OCDE
    ea = pd.Series({etiqueta[r]: float(sum(em.get(a, 0.0) for a in grupos[r])) for r in usados})
    cubiertas = set().union(*[grupos[r] for r in usados])
    sin_contraparte = em[[a for a in em.index if a not in cubiertas]]
    puente = [(c, m["names"][c], etiqueta[sector_de[c]], m["x"][c]) for c in m["codes"]]
    return dict(keys=keys, Za=Za, xa=xa, fa=fa, Ya=Ya, ea=ea, puente=puente,
                sin_contraparte=sin_contraparte, grupos={etiqueta[r]: sorted(grupos[r]) for r in usados})


def procesar(pais: str, anio: int):
    iso = ISO[pais]
    ruta = ROOT / "matrices" / CARPETA[pais] / LIBROS[pais][anio]
    m = leer_libro(ruta)
    em = emisiones(iso, anio)
    g = agregar_mip(m, pais, em)
    keys = g["keys"]
    A = g["Za"].to_numpy() / g["xa"].replace(0, np.nan).to_numpy()[None, :]
    A = np.nan_to_num(A)
    La = pd.DataFrame(np.linalg.inv(np.eye(len(keys)) - A), index=keys, columns=keys)
    cierre_L = float(np.abs(La.to_numpy() @ g["fa"].to_numpy() - g["xa"].to_numpy()).max() / g["xa"].sum())
    ext = extender(g["xa"], g["fa"], g["Ya"], La, g["ea"])
    assert abs(ext.cierre) < 1e-6 * max(1.0, g["ea"].sum()), ext.cierre
    sin = g["sin_contraparte"]
    total_ocde = float(em.sum())
    pct_sin = float(sin.sum() / total_ocde) if total_ocde else 0.0
    nombres = {k: " + ".join(NOMBRES[a] for a in g["grupos"][k]) for k in keys}
    codes = {k: k for k in keys}
    n_ind = len(m["codes"])

    metodo = [
        ("Cadena", "e (OCDE, Gg) → ε = e / x → m = ε′·L → h = m·f.  Σ h = Σ e es la identidad de cierre (hoja 4)."),
        ("Fuente de las emisiones",
         "OCDE — Greenhouse Gas Footprints, edición 2025 (emisiones directas, alcance 1) por actividad ISIC Rev.4. "
         "Incluye CO2, CH4, N2O y gases fluorados, con el sector agropecuario. La OCDE la construye desde el inventario "
         "nacional presentado a la CMNUCC y los balances de energía, repartido por actividad con una tabla de "
         "correspondencia: NO es una cuenta publicada por el instituto de estadística del país."),
        ("Acople", f"La MIP ({n_ind} industrias) se AGREGA a los {len(keys)} sectores en que la OCDE publica las emisiones. "
                   "La suma de flujos es exacta; las industrias que cruzan dos actividades fusionan esas actividades en un sector. "
                   "No se reparte ninguna emisión dentro de una actividad. La hoja «Puente» lista qué industria cae en qué sector."),
        ("Lectura de los multiplicadores", "Se calculan sobre la MIP agregada, así que difieren de los que saldrían a nivel de industria: "
                                          "al agregar se pierde la heterogeneidad dentro de cada sector."),
        ("Huella territorial", "La MIP publicada es doméstica: L sólo mueve producción nacional. h es lo que se emite dentro del país por "
                               "atender la demanda final; no incluye lo emitido en el exterior para producir las importaciones."),
        ("Exportaciones", "La demanda final incluye exportaciones: parte de la huella se emite para consumo en el exterior."),
        ("Hogares", "La base de la OCDE no trae la combustión directa de los hogares (transporte propio, cocción). "
                    "Quedan fuera: el cierre es sólo entre actividades productivas."),
        ("Sin contraparte en la MIP",
         (f"Emisiones OCDE sin industria de la MIP en que caer: {sin.sum():,.0f} Gg ({pct_sin:.1%} del total) — "
          + (", ".join(f"{a} {v:,.0f}" for a, v in sin[sin > 0].sort_values(ascending=False).items()) or "ninguna") + ".")),
        ("Moneda corriente", "x y f están en moneda corriente del año. Las intensidades (t por millón de moneda) NO son comparables entre años "
                             "—la inflación las deflacta sola— ni entre países. Dentro de un mismo año y país sí ordenan bien los sectores; "
                             "para comparar en el tiempo hay que llevar x a precios constantes."),
        ("Hojas amarillas", "Datos pegados: emisiones de la OCDE y x, f, Y, L de la MIP agregada. Todo lo demás es fórmula."),
    ]
    sal = SALIDA / f"AMB_{pais.replace('é', 'e')}_{anio}_GEI_OCDE.xlsx"
    ruta_x, r_top, rt = construir(
        sal, titulo=f"{pais} {anio} · extensión ambiental",
        subtitulo=f"GEI (OCDE) acoplados a la MIP agregada a {len(keys)} sectores · Todo en fórmulas vivas",
        keys=keys, codes=codes, names=nombres, x=g["xa"], f=g["fa"], Y=g["Ya"], L=La, ext=ext,
        emis_cols=[("e — OCDE (Gg CO2eq)", g["ea"].reindex(keys).to_numpy(), None, False)],
        e_formula=lambda r, c: f"={c['e — OCDE (Gg CO2eq)']}{r}",
        hog=None, unidad_x=m["unidad"], x_en_millones=m["x_en_millones"],
        fuente=f"OCDE, Greenhouse Gas Footprints 2025 (DSD_ICIO_GHG_SCOPE_2025, S1), {pais} {anio}; "
               f"{FUENTE_MIP[pais].format(a=anio)}.",
        metodo=metodo, puente=g["puente"],
        nota_e="Emisiones directas por actividad ISIC Rev.4 (OCDE). Un sector con «+» fusiona actividades que una misma industria de la MIP cruza.",
        etiqueta_e="e — GEI (Gg CO2eq)")
    return dict(pais=pais, anio=anio, ruta=ruta_x, n_ind=n_ind, n_sec=len(keys), e=float(g["ea"].sum()),
                m_medio=float(ext.m.mean() * 1000.0 / m["x_en_millones"]), cierre=ext.cierre, cierre_L=cierre_L,
                pct_sin=pct_sin)


def main():
    args = sys.argv[1:]
    paises = [a for a in args if a in ISO] or list(ISO)
    anios = [int(a) for a in args if a.isdigit()]
    from _recalc_win import recalc
    filas = []
    for pais in paises:
        for anio in LIBROS[pais]:
            if anios and anio not in anios:
                continue
            try:
                r = procesar(pais, anio)
                recalc(r["ruta"], pasadas=2)
                v = openpyxl.load_workbook(r["ruta"], data_only=True)["0. Verificación"]
                ok = all(v.cell(k, 3).value == "OK" for k in (5, 6, 7))
                r["ok_excel"] = ok
                filas.append(r)
                print(f"[{'OK' if ok else 'REVISAR'}] {pais} {anio}: {r['n_ind']} industrias → {r['n_sec']} sectores · "
                      f"e={r['e']:,.0f} Gg · m medio={r['m_medio']:.4f} · cierre {r['cierre']:.1e} · "
                      f"sin contraparte {r['pct_sin']:.1%}")
            except Exception as ex:
                print(f"[ERROR] {pais} {anio}: {type(ex).__name__}: {ex}")
    if filas:
        out = ["# Extensión ambiental (GEI, OCDE) — Argentina, Brasil, México\n",
               "| País | Año | Industrias MIP | Sectores | Emisiones (Gg CO2eq) | m medio (t/millón) | Σh−Σe | Excel=Python | Emisión OCDE sin industria |",
               "|:--|--:|--:|--:|--:|--:|--:|:-:|--:|"]
        for r in filas:
            out.append(f"| {r['pais']} | {r['anio']} | {r['n_ind']} | {r['n_sec']} | {r['e']:,.0f} | {r['m_medio']:.4f} | "
                       f"{r['cierre']:.1e} | {'✅' if r['ok_excel'] else '⚠️'} | {r['pct_sin']:.1%} |")
        (ROOT / "reports" / "ambiental_oecd.md").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
