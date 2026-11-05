"""
Libros de la extensión ambiental con el vector COMPLETO de GEI (método híbrido), a la resolución de la MIP publicada.

Reemplaza a los libros OCDE (agregados a grupos de actividad) que el equipo descartó. Para cada país y año:

    data/ambiental/completo_{pais}_{anio}.csv     vector de emisiones por actividad de la MIP + HOGARES + NO_ASIGNADA
    matrices/{Pais}/MIP_{Pais}_{anio}_LIBRO.xlsx  la MIP publicada (Z, x, f, Y)
        → e, ε = e/x, m = ε′L, h = m·f, cierre Σh = Σe
    matrices_ambientales/AMB_{Pais}_{anio}_GEI_COMPLETO.xlsx

El acople es código a código: cada actividad de la MIP tiene que estar en el vector (si falta una, se detiene).
Los vectores y sus trazas (data/ambiental/trazas/) se generan con scripts/ambiental_{arg,bra_mcti,col,mex,ury}.py.

Uso:  py -3 scripts/ambiental_libros.py [pais ...]      (sin argumentos: todos)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src.ambiental import extender
from src.ambiental_reparto import leer_trazas
from src.export_ambiental import construir
from ambiental_oecd import leer_libro

DATOS = ROOT / "data" / "ambiental"
SALIDA = ROOT / "matrices_ambientales"
PAISES = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "uruguay": "Uruguay", "mexico": "Mexico"}
FUENTES = {
    "Argentina": ("Inventario Nacional de GEI de Argentina (Ministerio de Ambiente, serie 1990-2022: 1.A.2 por rama, procesos, "
                  "ganadería y aguas residuales industriales por rama); Balance Energético Nacional (Secretaría de Energía) sólo "
                  "para ponderar los repartos dentro de cada categoría; columna «Descripción» del INGEI para identificar cada rama."),
    "Brasil": ("Estimativas Anuais de Emissões de GEE no Brasil, 6ª edição (MCTI/SIRENE, 2022): anexo por subcategoría IPCC y "
               "gas, 1990-2020; Balanço Energético Nacional (EPE) sólo para ponderar los repartos dentro de cada categoría."),
    "Colombia": ("Inventario Nacional de GEI del IDEAM (SINGEI, series históricas 1990-2024, datos.gov.co): árbol IPCC completo "
                 "por gas; Balance Energético Colombiano (UPME) sólo para ponderar los repartos dentro de cada categoría; Inventario "
                 "1990-2021 del IDEAM para identificar cada clase de vehículo."),
    "Uruguay": ("Inventario Nacional de GEI de Uruguay (Ministerio de Ambiente, serie 1990-2022) y balance energético del MIEM "
                "(CO2 por sector y consumo por fuente, catalogodatos.gub.uy) para los repartos internos de 1.A; Encuesta Industrial 2013 "
                "del MIEM para 1.A.2; planilla de DINACEA (PNUD URU/18/G31) para aguas industriales; Folleto del INGEI para el N2O de suelos."),
    "Mexico": ("Inventario Nacional de Emisiones de Gases y Compuestos de Efecto Invernadero (INEGyCEI 1990-2019, INECC, IPCC "
               "2006: 1.A.2 por rama, fugitivas, procesos, ganado por especie, suelos y residuos); Balance Nacional de Energía de SENER "
               "y MIP de INEGI por clase (doméstica + importada) para ponderar los repartos dentro de cada categoría."),
}


def libro(P: str, anio) -> Path:
    """MIP publicada: en México es la simétrica oficial de INEGI (el libro reconstruido de 2013 queda como contraste)."""
    sufijo = "_LIBRO_OFICIAL" if P == "Mexico" else "_LIBRO"
    return ROOT / "matrices" / P / f"MIP_{P}_{anio}{sufijo}.xlsx"


def vector(pais: str, anio: int, codes: list[str]):
    """Gg CO2eq por actividad (en el orden de la MIP), hogares, no asignada y columnas de detalle."""
    v = pd.read_csv(DATOS / f"completo_{pais}_{anio}.csv", index_col=0, dtype={0: str}, keep_default_na=False)
    v.index = v.index.astype(str)
    faltan = [c for c in codes if c not in v.index]
    if faltan:
        raise SystemExit(f"{pais} {anio}: {len(faltan)} actividades de la MIP sin emisión en el vector: {faltan[:5]}")
    extra = [c for c in v.index if c not in codes and c not in ("HOGARES", "NO_ASIGNADA")]
    if extra:
        raise SystemExit(f"{pais} {anio}: filas del vector que no están en la MIP: {extra[:5]}")
    num = v.drop(columns="actividad").apply(pd.to_numeric) * 1e3                      # Mt → Gg
    det = [c for c in num.columns if c != "total_Mt"] or ["total_Mt"]
    fila = lambda k: num.loc[k] if k in num.index else pd.Series(0.0, index=num.columns)
    return num.reindex(codes), fila("HOGARES"), float(fila("NO_ASIGNADA")["total_Mt"]), det


ETQ = {"comb_CO2_Mt": "Combustión CO2", "comb_CH4N2O_Mt": "Combustión CH4+N2O", "no_comb_Mt": "Fuentes no combustión",
       "total_Mt": "GEI total (Gg CO2eq)"}


def procesar(pais: str, anio: int, recalcular: bool = True) -> dict:
    P = PAISES[pais]
    tz = leer_trazas(pais, anio)
    if tz is None:
        raise SystemExit(f"{pais} {anio}: no hay trazas (correr scripts/ambiental_{{arg,bra_mcti,col,mex,ury}}.py)")
    m = leer_libro(libro(P, anio))
    cod = m["codes"]
    E, hog, no_asig, det = vector(pais, anio, cod)
    e = E["total_Mt"].fillna(0.0)
    A = m["Z"].to_numpy() / m["x"].replace(0, np.nan).to_numpy()[None, :]
    L = pd.DataFrame(np.linalg.inv(np.eye(len(cod)) - np.nan_to_num(A)), index=cod, columns=cod)
    ext = extender(m["x"], m["f"], m["Y"], L, e, float(hog["total_Mt"]))
    assert abs(ext.cierre) < 1e-6 * max(1.0, e.sum()), ext.cierre

    cols = [(ETQ[c], E[c].fillna(0.0).to_numpy(), float(hog[c]), False) for c in det]
    if det == ["total_Mt"]:
        formula = lambda r, c: f"={c[ETQ['total_Mt']]}{r}"
    else:
        formula = lambda r, c: "=" + "+".join(f"{c[ETQ[k]]}{r}" for k in det)
    tot = e.sum() + float(hog["total_Mt"]) + no_asig
    metodo = [
        ("Cadena", "e (Gg CO2eq) → ε = e / x → m = ε′·L → h = m·f.  Σ h = Σ e es la identidad de cierre (hoja 4)."),
        ("Fuente de las emisiones", FUENTES[P] + " Gases: CO2 fósil, CH4, N2O y gases fluorados, PCG del AR5 (CH4 28, "
                                                "N2O 265), la métrica de los cinco inventarios. Sin uso de la tierra (LULUCF) y "
                                                "sin CO2 de biomasa (como en el inventario)."),
        ("Inventario oficial → MIP", "Cada categoría IPCC del inventario oficial conserva su valor. Si corresponde a una sola "
                                     "actividad de la MIP, va entera y directa. Si agrupa varias, se reparte dentro del grupo con "
                                     "el mejor dato disponible: el propio inventario (especie, clase de vehículo), el balance "
                                     "energético, las compras del producto en la MIP o, si no hay otro, la producción. Si la fuente "
                                     "no permite saber quién emite, queda como no asignada. Ninguna categoría sin emisión genera "
                                     "asociaciones."),
        ("Autotransporte", "Dos fondos por combustible (gasolina y diésel) del balance energético, dentro de los cuales se reparte "
                           "por compras de ese combustible entre hogares, transporte y flotas de comercio y servicios. Colombia usa "
                           "además la clase de vehículo del inventario."),
        ("Confianza", "Cada categoría lleva en la hoja de correspondencia su grado de confianza y su justificación: A dato o "
                      "definición directa · B fuente oficial con un supuesto menor · C grupo conocido, reparto por clave aproximada · "
                      "N no asignada · E fuera del alcance. Una asociación C es la mejor aproximación disponible, no un dato medido."),
        ("Correspondencia", "Hoja «Correspondencia fuente ↔ MIP»: cada categoría del inventario (con su nombre tal como "
                            "la publica la fuente) frente a la(s) actividad(es) de la MIP que la reciben, el tipo de "
                            "correspondencia (directa, reparto, hogares, no asignada, excluida), el criterio, la "
                            "participación, la confianza y la justificación con su fuente; a la derecha, la vista inversa: "
                            "qué categorías alimentan cada actividad."),
        ("Trazabilidad (hojas 5-7)", "Hoja 7: la fuente oficial tal como se publica. Hoja 5: una fila por categoría, con una "
                                     "fórmula que apunta a su celda en la hoja 7 y los destinos (sectores, hogares, no "
                                     "asignada, excluida). Hoja 6: cada categoría × actividad con su peso. La hoja 0 verifica "
                                     "con fórmulas que fuente = puente = reparto = e, celda a celda."),
        ("Resolución", f"{len(cod)} actividades: el mismo tamaño que la MIP publicada, acopladas código a código."),
        ("Hogares", f"Emisiones directas de los hogares (vivienda, vehículos propios y, según el país, quema de residuos en traspatio, "
                    f"lubricantes o fugas tras el medidor): {hog['total_Mt']:,.0f} Gg. No pertenecen a una industria de la MIP; se muestran aparte."),
        ("No asignada", f"{no_asig:,.0f} Gg que la fuente no permite atribuir a una actividad (p. ej. refrigerantes 2.F): quedan fuera del vector."),
        ("Huella territorial", "La MIP publicada es doméstica: L sólo mueve producción nacional. h es lo que se emite dentro del país por "
                               "atender la demanda final; no incluye lo emitido en el exterior para producir las importaciones."),
        ("Moneda corriente", "x y f están en moneda corriente del año: las intensidades no son comparables entre años ni entre países."),
        ("Hojas amarillas", "Datos pegados: emisiones del vector y x, f, Y, L de la MIP. Todo lo demás es fórmula."),
    ]
    ruta = SALIDA / f"AMB_{P}_{anio}_GEI_COMPLETO.xlsx"
    construir(
        ruta, titulo=f"{P.replace('Mexico', 'México')} {anio} · extensión ambiental",
        subtitulo=f"GEI del inventario nacional oficial acoplados a la MIP {len(cod)} × {len(cod)} · Todo en fórmulas vivas",
        keys=cod, codes={k: k for k in cod}, names=m["names"], x=m["x"], f=m["f"], Y=m["Y"], L=L, ext=ext,
        emis_cols=cols, e_formula=formula, hog={"x": 1},
        unidad_x=m["unidad"], x_en_millones=m["x_en_millones"],
        fuente=f"{FUENTES[P]} MIP {P} {anio} del repositorio.", metodo=metodo,
        nota_e=f"Total inventariado: {tot:,.0f} Gg = sectores {e.sum():,.0f} + hogares {hog['total_Mt']:,.0f} + no asignada {no_asig:,.0f}.",
        etiqueta_e="e — GEI (Gg CO2eq)", trazas=tz)
    ok = None
    if recalcular:
        from _recalc_win import recalc
        recalc(ruta, pasadas=2)
        v = openpyxl.load_workbook(ruta, data_only=True, read_only=True)["0. Verificación"]
        filas = [r for r in v.iter_rows(min_row=5, max_row=20, values_only=True) if r[2] in ("OK", "REVISAR")]
        ok = len(filas) >= 8 and all(r[2] == "OK" for r in filas)
    return dict(pais=P, anio=anio, n=len(cod), e_Gg=e.sum(), hog_Gg=float(hog["total_Mt"]), no_asig_Gg=no_asig,
                m_medio=float(ext.m.mean() * 1000 / m["x_en_millones"]), cierre=ext.cierre, excel_ok=ok, ruta=ruta.name)


def main() -> None:
    pedidos = [a.lower() for a in sys.argv[1:]] or list(PAISES)
    filas = []
    for f in sorted(DATOS.glob("completo_*_*.csv")):
        pais, anio = re.match(r"completo_(\w+)_(\d{4})", f.stem).groups()
        if pais not in pedidos:
            continue
        if not libro(PAISES[pais], anio).exists():
            print(f"[--] {pais} {anio}: no hay libro de la MIP")
            continue
        r = procesar(pais, int(anio))
        filas.append(r)
        print(f"[{'OK' if r['excel_ok'] else 'REVISAR'}] {r['pais']} {anio}: {r['n']} act. · sectores {r['e_Gg']:,.0f} Gg · "
              f"hogares {r['hog_Gg']:,.0f} · no asignada {r['no_asig_Gg']:,.0f} · m medio {r['m_medio']:.3f} t/millón · "
              f"cierre {r['cierre']:.1e}", flush=True)
    if filas:
        q = DATOS / "libros_completo_qa.csv"
        R = pd.DataFrame(filas)
        if q.exists():
            R = pd.concat([pd.read_csv(q), R]).drop_duplicates(["pais", "anio"], keep="last")
        R.sort_values(["pais", "anio"]).to_csv(q, index=False, encoding="utf-8")


if __name__ == "__main__":
    main()
