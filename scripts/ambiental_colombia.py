"""
Extensión ambiental — Colombia 2021 (gases de efecto invernadero).

Acopla a la MIP 61×61 publicada (`matrices/Colombia/MIP_Colombia_2021_LIBRO.xlsx`,
camino de 392 productos con la MUPNI medida) la Cuenta Ambiental y Económica
de Flujos de Materiales de Emisiones al Aire del DANE (CAEFM-EA, base 2015,
vintage 2022-2023p): cuadro de oferta de emisiones por 61 actividades CIIU y
hogares, en Gg.

El DANE publica las emisiones en la MISMA clasificación de 61 actividades que
la MIP (verificado código a código), así que el acople es uno a uno: no hay
tabla de equivalencias, ni reparto dentro de un sector, ni supuesto.

Salida: `matrices_ambientales/AMB_Colombia_2021_GEI.xlsx`. Los cálculos
(ε, m, huella) son FÓRMULAS vivas de Excel sobre los insumos pegados (emisiones
del DANE, x, f, Y y L de la MIP); la hoja «0. Verificación» las contrasta con
el motor en Python.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as gcl
from openpyxl.worksheet.formula import ArrayFormula

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src.parsers import colombia as co
from src.valoracion import ensamblar_directo
from src.balanceo import balancear
from src.transformacion import transformar
from src.analisis import calcular
from src.ambiental import extender
from src import export_libro as ex

ANIO = 2021
RAW = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\colombia")
EMIS = RAW / "DANE_CAEFM-EA_2005-2023p.xlsx"
URL_EMIS = "https://www.dane.gov.co/files/operaciones/CAEFM-EA/anex-CAEFM-EA-2023p.xlsx"
SALIDA = ROOT / "matrices_ambientales" / f"AMB_Colombia_{ANIO}_GEI.xlsx"
COL0, COLN = 2, 62        # columnas (0-based) de las 61 actividades en el cuadro del DANE
COL_HOGARES = 75


def leer_emisiones(anio: int, n_ind: int):
    """Emisiones por actividad (Gg CO2eq) abiertas por gas, más hogares."""
    wb = openpyxl.load_workbook(EMIS, data_only=True)
    ws = wb[f"Cuadro {anio - 2004}"]
    assert f"Año {anio}" in str(ws.cell(8, 1).value), ws.cell(8, 1).value
    rows = list(ws.iter_rows(values_only=True))
    # el bloque GEI va primero; 'Metano (CH4)' se repite más abajo en gases precursores
    r0 = next(i for i, r in enumerate(rows) if str(r[0]).strip().startswith("Gases Efecto Invernadero"))
    r1 = next(i for i, r in enumerate(rows) if str(r[0]).strip().startswith("Gases Precursores"))
    bloque = {str(rows[i][0]).strip(): rows[i] for i in range(r0 + 1, r1) if rows[i][0]}
    pedir = ["Combustibles fósiles (CO2)", "Biomasa (CO2)", "Metano (CH4)",
             "Oxido nitroso (N2O)", "Total emisiones de GEI en CO2eq"]
    out, hog, cods, noms = {}, {}, [], []
    for k in pedir:
        r = bloque[k]
        out[k] = np.array([float(r[c] or 0) for c in range(COL0, COL0 + n_ind)])
        hog[k] = float(r[COL_HOGARES] or 0)
    cods = [str(rows[11][c]).strip() for c in range(COL0, COL0 + n_ind)]
    noms = [str(rows[12][c]).strip() for c in range(COL0, COL0 + n_ind)]
    # el total del DANE tiene que ser la suma de sus gases
    suma = out["Combustibles fósiles (CO2)"] + out["Biomasa (CO2)"] + out["Metano (CH4)"] + out["Oxido nitroso (N2O)"]
    assert np.abs(suma - out["Total emisiones de GEI en CO2eq"]).max() < 1e-6
    return out, hog, cods, noms


def main(anio: int = ANIO):
    global ANIO, SALIDA
    ANIO = anio
    SALIDA = ROOT / "matrices_ambientales" / f"AMB_Colombia_{ANIO}_GEI.xlsx"
    if not EMIS.exists():
        import urllib.request
        EMIS.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL_EMIS, EMIS)
        print(f"[descarga] {EMIS.name}")

    # ── la MIP: el mismo camino que el libro publicado ────────────────────
    d = co.parse_detallado(RAW, ANIO, verbose=False)
    sut, _ = ensamblar_directo(d)
    sutb, _ = balancear(sut)
    iot = transformar(sutb, "D")
    an = calcular(iot)
    keys = list(d["ind_code"].keys())
    n = len(keys)
    assert n == 61

    em, hog, cods, noms = leer_emisiones(ANIO, n)
    # clasificación común: códigos del DANE-emisiones == códigos de la MIP, en el mismo orden
    cod_mip = [d["ind_code"][k] for k in keys]
    prim = lambda c: c.replace("\n", "").replace(" ", "").split("+")[0]
    assert [prim(c) for c in cods] == [prim(c) for c in cod_mip], "las 61 actividades no coinciden código a código"
    print(f"[OK] las {n} actividades de emisiones coinciden con las de la MIP, código a código")

    # indicador principal: GEI sin el CO2 de biomasa (convención IPCC / OCDE; la biomasa
    # va como partida informativa). El total que titula el DANE sí la incluye.
    e_fos = em["Combustibles fósiles (CO2)"]
    e_bio = em["Biomasa (CO2)"]
    e_ch4 = em["Metano (CH4)"]
    e_n2o = em["Oxido nitroso (N2O)"]
    e_dane = em["Total emisiones de GEI en CO2eq"]
    e = pd.Series(e_fos + e_ch4 + e_n2o, index=keys)
    ext = extender(iot.x, iot.f, iot.Y, an.L, e, hog["Total emisiones de GEI en CO2eq"] - hog["Biomasa (CO2)"])
    assert abs(ext.cierre) < 1e-6 * e.sum(), ext.cierre
    print(f"[OK] cierre Σ(m·f) − Σe = {ext.cierre:.2e}   (Σe = {e.sum():,.1f} Gg CO2eq)")

    # ═════════════════════ Excel con fórmulas vivas ═════════════════════
    emis_cols = [
        ("CO2 fósil", e_fos, hog["Combustibles fósiles (CO2)"], False),
        ("CO2 biomasa", e_bio, hog["Biomasa (CO2)"], False),
        ("CH4", e_ch4, hog["Metano (CH4)"], False),
        ("N2O", e_n2o, hog["Oxido nitroso (N2O)"], False),
        ("Total DANE (con biomasa)", e_dane, hog["Total emisiones de GEI en CO2eq"], True),
    ]
    metodo = [
        ("Cadena", "e (DANE, Gg) → ε = e / x → m = ε′·L → h = m·f.  Σ h = Σ e es la identidad de cierre (hoja 4)."),
        ("Acople sin supuestos", "El DANE publica las emisiones en las mismas 61 actividades que la MIP; se verificó código a código. "
                                 "No hay tabla de equivalencias ni reparto dentro de un sector."),
        ("Indicador", "GEI = CO2 de combustibles fósiles + CH4 + N2O en CO2 equivalente. El CO2 de biomasa se excluye (convención IPCC/OCDE: "
                      "se informa aparte). El total que titula el DANE sí lo incluye: está en la columna «Total DANE»."),
        ("Qué mide la cuenta", "El anexo del DANE (Nota 1) dice que sólo registra emisiones por producción y consumo de combustibles fósiles y "
                               "biomasa. No es el inventario nacional: las emisiones agropecuarias (fermentación entérica, suelos) y de uso del "
                               "suelo no están. Por eso agricultura y ganadería salen con intensidad baja."),
        ("Huella territorial", "La MIP publicada es doméstica: L sólo mueve producción nacional. h es lo que se emite dentro del país por atender la "
                               "demanda final. No es la huella de consumo: lo importado trae emisiones que ocurren fuera y no están acá."),
        ("Exportaciones", "La demanda final incluye exportaciones: parte de la huella (columnas de exportaciones, hoja 4) se emite para consumo "
                          "en el exterior."),
        ("Hogares", "Emiten por combustión directa (transporte propio, cocción, calefacción). No pertenecen a una industria de la MIP; se muestran aparte."),
        ("Provisional", "El cuadro es provisional (vintage 2022-2023p del DANE)."),
        ("Moneda corriente", "x y f están en moneda corriente del año. Las intensidades (t por millón de moneda) NO son comparables entre años "
                             "—la inflación las deflacta sola— ni entre países. Dentro de un mismo año y país sí ordenan bien los sectores; "
                             "para comparar en el tiempo hay que llevar x a precios constantes."),
        ("Hojas amarillas", "Datos pegados: emisiones del DANE y x, f, Y, L de la MIP. Todo lo demás es fórmula."),
    ]
    from src.export_ambiental import construir
    ruta, r_top, rt = construir(
        SALIDA, titulo=f"Colombia {ANIO} · extensión ambiental",
        subtitulo="Gases de efecto invernadero acoplados a la MIP industria × industria 61 × 61 · Todo en fórmulas vivas",
        keys=keys, codes=d["ind_code"], names=d["ind_name"], x=iot.x, f=iot.f, Y=iot.Y, L=an.L, ext=ext,
        emis_cols=emis_cols,
        e_formula=lambda r, c: f"={c['CO2 fósil']}{r}+{c['CH4']}{r}+{c['N2O']}{r}",
        hog={"x": 1}, unidad_x="Miles de millones de pesos corrientes", x_en_millones=1000.0,
        fuente=f"DANE — CAEFM-EA base 2015 (anexo {URL_EMIS.split('/')[-1]}), cuadro de oferta de emisiones {ANIO}p; "
               f"MIP Colombia {ANIO} del repositorio (COU 392 productos + MUPNI medida).",
        metodo=metodo,
        nota_e="Cuenta de combustión: el DANE registra sólo emisiones «por procesos de producción y consumo de combustibles "
               "fósiles y biomasa» (Nota 1 del anexo). No es el inventario nacional completo.",
        etiqueta_e="e — GEI sin CO2 de biomasa")
    print(f"[OK] guardado {ruta.relative_to(ROOT)} (sin recalcular)")

    from _recalc_win import recalc
    recalc(SALIDA, pasadas=2)
    wbv = openpyxl.load_workbook(SALIDA, data_only=True)
    v = wbv["0. Verificación"]
    ok = True
    for r in (5, 6, 7):
        print(f"  {v.cell(r,1).value}: dif {v.cell(r,2).value:.2e} -> {v.cell(r,3).value}")
        ok &= v.cell(r, 3).value == "OK"
    res = wbv["Resumen"]
    for r in range(6, 15):
        print("  ", res.cell(r, 2).value, "|", res.cell(r, 3).value)
    assert ok, "alguna magnitud no cierra contra Python"
    print("[OK] Excel = Python")


if __name__ == "__main__":
    anios = [int(a) for a in sys.argv[1:]] or [ANIO]
    for a in anios:
        main(a)
