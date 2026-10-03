"""
Genera el LIBRO completo (industria×industria, Modelo D) para Colombia (DANE).

Dos caminos, y cada año declara cuál le tocó — el mismo criterio que Brasil:

  2014-2023p **COU a 392 productos + MUPNI · medido**. La MUPNI publica la
             utilización ya a precios básicos y con el corte
             doméstico/importado **celda a celda**, a 66 divisiones CPC; el COU
             a seis dígitos abre esas divisiones en **392 productos**. Cruzados,
             no hace falta ningún supuesto de reparto —ni el de márgenes e
             impuestos (§7.76) ni el de origen (§8.33)— y además la matriz de
             participaciones `D` se calcula con seis veces más detalle de
             producto, que es de donde salía casi toda la diferencia que
             quedaba contra el DANE. (Vintage `DANE_MUPNI_2022-2023p.xlsx`,
             bajado 2026-10-03: amplía la cobertura medida de 2019 a 2023 —el
             vintage viejo sólo llegaba a 2020p y encima no reconciliaba—;
             fila=columna da ~1e-12 sin RAS en 2014-2022, con un RAS mínimo en
             2023.)

  2024p      **COU · estructura medida de 2023**. La MUPNI no llega a ese año.
             En vez de repartir el origen con la tasa importada de la fila
             (§8.33, que le aplica la misma tasa a TODAS las industrias), se
             conserva la participación que la MUPNI midió celda a celda en el
             último año disponible y se la escala contra la oferta doméstica
             del año en curso. La estructura es estable —correlación 0,94
             entre 2018 y 2019, desvío absoluto medio 0,038—; lo que se mueve
             son los niveles, y de eso se encarga el control contra la oferta.

Por qué importa el orden, medido contra el Cuadro 5 (Nacional) del DANE en 2019:

  | Camino                | Z doméstica | Z importada | Multiplicador medio |
  |-----------------------|------------:|------------:|--------------------:|
  | COU · proporcionalidad|     757.403 |      98.304 |              1,7596 |
  | MUPNI · medido        |     729.403 |     125.530 |              1,7040 |
  | **DANE, Cuadro 5**    | **729.403** | **125.530** |          **1,7040** |

La proporcionalidad reparte la importación de cada producto entre todas las
industrias por igual, y eso deja en la matriz doméstica 28.000 de insumo que en
realidad se importó: +3,3 % en el multiplicador. Con el dato medido la matriz
cierra contra el DANE al peso.

La matriz publicada es DOMÉSTICA: Z lleva sólo el insumo de origen nacional y
el importado va en la fila primaria «consumo intermedio importado». La versión
total (nacional + importada) no se publica: todo lo que trae el libro se deriva
de la Z doméstica. `scripts/comparar_dom_total.py` mide cuánto cambiaría cada
indicador con la otra definición (Cuadro 7 del DANE).

Uso:  py -3 scripts/colombia_libros.py
Genera: matrices/Colombia/MIP_Colombia_AAAA_LIBRO.xlsx  y  reports/colombia_todos.md
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src.parsers.colombia import parse_detallado, parse_cou
from src.valoracion import (valorar_argentina, ensamblar_directo,
                            NOTA_DIRECTO, NOTA_PROPORCIONAL)
from src.balanceo import balancear
from src.transformacion import transformar
from src.analisis import calcular
from src.export_libro import build_libro, avisar_libros_abiertos

RAW = Path(r"c:/Users/edwin/Documents/MIP V2/data/raw/colombia")
# El COU publicado llega a 2024p. Donde la MUPNI existe manda la MUPNI, porque
# mide lo que la otra estima.
#
# El corte está en 2023 y no en 2020: con el vintage viejo de la MUPNI
# (`DANE_MUPNI_2020p.xlsx`) sólo 2014-2019 reconciliaban EXACTO contra el COU
# —2020 era provisional y dejaba un residuo del 1,06 %—. El vintage nuevo
# (`DANE_MUPNI_2022-2023p.xlsx`, bajado 2026-10-03) es ACUMULATIVO: revisa
# 2014-2022 y ahora SÍ reconcilian sin RAS (fila=columna ~1e-12), y 2023 cierra
# con un RAS mínimo. Sólo 2024p se queda sin MUPNI.
ANIOS = range(2014, 2025)
MUPNI_ANIOS = range(2014, 2024)


def main():
    avisar_libros_abiertos(ROOT / "matrices")
    filas = ["# Colombia — MIP reconstruidas desde el COU del DANE (UN Handbook F74 Rev.1)\n",
             "Industria × industria, Modelo D, **matriz doméstica** (importaciones en fila "
             "primaria), precios básicos, miles de millones de pesos corrientes, base 2015. "
             "La versión total (nacional + importada) no se publica: todo lo que trae "
             "el libro se deriva de esta matriz.\n",
             "**2014-2023p salen de la MUPNI** (vintage `DANE_MUPNI_2022-2023p.xlsx`), que "
             "publica la utilización ya a precios básicos y con el corte nacional/importado "
             "medido celda a celda: no interviene ningún supuesto de reparto. **2024p sale del "
             "COU**, con la estructura de origen que la MUPNI midió en 2023 escalada contra la "
             "oferta doméstica del año: la MUPNI no llega a ese año, pero su estructura es "
             "estable (correlación 0,94 entre 2018 y 2019, desvío absoluto medio 0,038).\n",
             "La diferencia contra el §8.33 es medible y grande. En 2019 la proporcionalidad "
             "deja 28.000 de insumo importado dentro de la matriz doméstica y el multiplicador "
             "medio sale **+3,3 %** por encima del Cuadro 5 del DANE; con el dato medido, la "
             "`Z` doméstica y la importada cierran contra el DANE **al peso** (729.403 y "
             "125.530). Ver `reports/validacion_oficiales.md`.\n",
             "| Año | Origen | Dim | VBP | VAB | Interm. total | Insumo importado | fila=columna | L·f=x | min Z | mult. medio |",
             "|----:|:-------|----:|----:|----:|----:|----:|:---:|:---:|:---:|:---:|"]
    for anio in ANIOS:
        try:
            medido = anio in MUPNI_ANIOS
            if medido:
                d = parse_detallado(RAW, anio)
                sut, rep = ensamblar_directo(d)
                vab = rep["va_total"]
                fuente = (f"DANE — COU {anio} a seis dígitos (392 productos) cruzado "
                          f"con la MUPNI: utilización a precios básicos y origen "
                          f"nacional/importado medido celda a celda, sin supuestos "
                          f"de reparto")
                origen = "COU 392 + MUPNI · **medido**"
                nota = NOTA_DIRECTO
                # el insumo importado es dato, no residuo del reparto
                importado = float(d["U_imp"].to_numpy().sum())
            else:
                d = parse_cou(RAW, anio)
                sut, _ = valorar_argentina(d)
                vab = float(d["VA"].to_numpy().sum())
                fuente = (f"DANE — Cuentas nacionales anuales base 2015, "
                          f"cuadro de oferta y utilización {anio}; corte por origen "
                          f"con la estructura celda a celda que la MUPNI mide en "
                          f"{MUPNI_ANIOS[-1]}, escalada contra la oferta doméstica del año")
                origen = f"COU · estructura medida {MUPNI_ANIOS[-1]}"
                nota = NOTA_PROPORCIONAL
                importado = None
            sutb, rb = balancear(sut)
            iot = transformar(sutb, "D")
            an = calcular(iot)
            if importado is None:
                importado = float(sutb.VA.loc["consumo_intermedio_importado"].sum())
            rel = float((iot.balance_fila_columna().abs() / iot.x.replace(0, 1)).max())
            lfx = an.check_Lf_x / max(sut.g.sum(), 1)
            build_libro(iot, an, ROOT / "matrices" / "Colombia" / f"MIP_Colombia_{anio}_LIBRO.xlsx",
                        pais="Colombia", anio=anio, codes=d["ind_code"], names=d["ind_name"],
                        fuente=fuente,
                        cou_intermedio=d["U_pc"].sum(axis=0), nota_metodo=nota,
                        sut=sutb, sut_prev=sut,
                        cou_orig=d, prod_codes=d["prod_code"], prod_names=d["prod_name"],
                        escala=1.0, unidad="miles de millones de pesos corrientes",
                        clasif_prod="productos, divisiones CPC",
                        clasif_ind="industrias, divisiones CIIU")
            ok = "✅" if (rel < 1e-6 and lfx < 1e-6 and iot.min_valor() >= -1e-9) else "⚠️"
            filas.append(f"| {anio} | {origen} | {iot.Z.shape[0]}×{iot.Z.shape[0]} | "
                         f"{sut.g.sum():,.0f} | {vab:,.0f} | {sutb.U.to_numpy().sum():,.0f} | "
                         f"{importado:,.0f} | {rel:.1e} | {lfx:.1e} | "
                         f"{iot.min_valor():.2f} | {an.mult_produccion.mean():.4f} {ok} |")
            print(f"[OK] Colombia {anio} ({'MUPNI medido' if medido else f'estructura {MUPNI_ANIOS[-1]}'}): "
                  f"{iot.Z.shape[0]}×{iot.Z.shape[0]} "
                  f"fila=col {rel:.1e} mult {an.mult_produccion.mean():.4f} "
                  f"RAS={'sí' if rb['aplicado'] else 'no'}")
        except Exception as e:
            print(f"[ERROR] Colombia {anio}: {type(e).__name__}: {e}")
            filas.append(f"| {anio} | — | — | — | — | — | — | — | — | — | ❌ {type(e).__name__} |")

    rep_f = ROOT / "reports" / "colombia_todos.md"
    rep_f.write_text("\n".join(filas) + "\n", encoding="utf-8")
    print(f"[OK] Reporte en {rep_f.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
