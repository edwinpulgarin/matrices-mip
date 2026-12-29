"""
Libros de México 2003–2018 a partir de las MIP ESTIMADAS por el INEGI.

Serie APARTE de las MIP oficiales (2008, 2012, 2013, 2018). Las matrices son de
la Dirección General Adjunta de Investigación del INEGI (Matrices de
Contabilidad Social de México): el INEGI las rotula «estadística experimental» y
las proyecta con SUT-RAS desde el COU 2013. Nosotros no estimamos nada: se leen
tal cual y se calculan A, L y B, igual que con las oficiales.

Uso:  py -3 scripts/mexico_estimada_libros.py [años…]
Genera: matrices/Mexico/Estimadas_INEGI/MIP_Mexico_AAAA_LIBRO_ESTIMADA_INEGI.xlsx
        reports/mexico_mip_estimada_inegi.md   (con el contraste contra las oficiales)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src.parsers import mexico_mcsm, mexico_mip
from src.transformacion import desde_mip_oficial
from src.analisis import calcular
from src.export_libro import build_libro, avisar_libros_abiertos

CARPETA = ROOT / "matrices" / "Mexico" / "Estimadas_INEGI"
OFICIALES = [2008, 2012, 2013, 2018]

NOTA_ESTIMADA = (
    "MIP ESTIMADA POR EL INEGI — NO ES UNA MIP OFICIAL DE REFERENCIA. La matriz la publica el INEGI "
    "(Dirección General Adjunta de Investigación, Matrices de Contabilidad Social de México) como "
    "«estadística experimental»: parte del COU 2013 y lo lleva a los totales anuales de las cuentas "
    "nacionales con el método SUT-RAS (documento «Fuente y metodología», cap. 3.7). Los totales por "
    "industria y por producto son los de las cuentas nacionales; la estructura de los insumos dentro de "
    "cada industria es una proyección de la de 2013. Nosotros no estimamos nada: se lee tal cual y sólo se "
    "calculan A, L y B. Úsese como serie aparte; para los años de referencia (2008, 2012, 2013, 2018) "
    "prevalece la MIP oficial."
)


def _libro(anio):
    d = mexico_mcsm.parse(anio)
    iot = desde_mip_oficial(d, total=False)
    an = calcular(iot)
    escala = max(float(iot.x.sum()), 1.0)
    rel = float(iot.balance_fila_columna().abs().max()) / escala
    lfx = an.check_Lf_x / escala
    if "--solo-reporte" in sys.argv:          # recalcula y reescribe el reporte sin regenerar los libros
        return iot, an, d, rel, lfx
    build_libro(
        iot, an, CARPETA / f"MIP_Mexico_{anio}_LIBRO_ESTIMADA_INEGI.xlsx",
        pais="México", anio=anio,
        codes={k: k for k in iot.Z.columns}, names=d["ind_name"],
        fuente=mexico_mcsm.FUENTE.format(anio=anio),
        nota_metodo=NOTA_ESTIMADA,
        u_imp=d["M"], crudo=d["crudo"], escala=1.0,
        unidad="millones de pesos corrientes",
        clasif_prod="productos, rama SCIAN 2013", clasif_ind="industrias, rama SCIAN 2013")
    return iot, an, d, rel, lfx


def _contraste(est, anio):
    """MIP estimada vs. oficial del mismo año, en las ramas comunes."""
    try:
        o = mexico_mip.parse(anio)
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"
    iot_o = desde_mip_oficial(o, total=False)
    an_o = calcular(iot_o)
    iot_e, an_e = est
    comun = [c for c in iot_e.Z.index if c in set(map(str, iot_o.Z.index))]
    Zo = iot_o.Z.copy(); Zo.index = Zo.index.map(str); Zo.columns = Zo.columns.map(str)
    xo = iot_o.x.copy(); xo.index = xo.index.map(str)
    Ae = (iot_e.Z.loc[comun, comun] / iot_e.x[comun].replace(0, np.nan)).fillna(0).to_numpy()
    Ao = (Zo.loc[comun, comun] / xo[comun].replace(0, np.nan)).fillna(0).to_numpy()
    me = pd.Series(an_e.mult_produccion, index=iot_e.Z.columns)
    mo = pd.Series(an_o.mult_produccion, index=Zo.columns)
    return dict(
        ramas=len(comun), n_o=len(Zo), n_e=len(iot_e.Z),
        x_e=float(iot_e.x.sum()), x_o=float(iot_o.x.sum()),
        mult_e=float(an_e.mult_produccion.mean()), mult_o=float(an_o.mult_produccion.mean()),
        corrA=float(np.corrcoef(Ae.ravel(), Ao.ravel())[0, 1]),
        corr_mult=float(np.corrcoef(me[comun], mo[comun])[0, 1]),
        dif_mult_med=float((me[comun] - mo[comun]).abs().median()),
    ), None


def main():
    pedidos = [int(a) for a in sys.argv[1:] if a.isdigit()] or mexico_mcsm.ANIOS
    avisar_libros_abiertos(ROOT / "matrices")
    CARPETA.mkdir(parents=True, exist_ok=True)
    filas = ["# México — MIP estimadas por el INEGI (2003–2018)\n",
             NOTA_ESTIMADA + "\n",
             "Fuente: INEGI, Matrices de Contabilidad Social de México, tabulados «Matriz Insumo-Producto "
             "Estimada», industria × industria, precios corrientes (`mip_pcr_ixi_{d,m}_AAAA.xlsx`), 258 ramas "
             "SCIAN 2013. Puestos de trabajo: Cuenta de Bienes y Servicios, año base 2013 (CBS_243 + CBS_249).\n",
             "| Año | Dim | VBP | VAB | Importado intermedio | fila=columna | L·f=x | mult. medio | Puestos |",
             "|----:|----:|----:|----:|----:|:---:|:---:|:---:|----:|"]
    res = {}
    for anio in pedidos:
        try:
            iot, an, d, rel, lfx = _libro(anio)
            res[anio] = (iot, an)
            ok = "✅" if (rel < 1e-8 and lfx < 1e-8 and iot.min_valor() >= -1e-9) else "⚠️"
            filas.append(f"| {anio} | {len(iot.Z)}×{len(iot.Z)} | {iot.x.sum():,.0f} | "
                         f"{iot.VA.loc['valor_agregado_bruto'].sum():,.0f} | "
                         f"{iot.VA.loc['consumo_intermedio_importado'].sum():,.0f} | {rel:.1e} | {lfx:.1e} | "
                         f"{an.mult_produccion.mean():.4f} {ok} | {d['extra']['puestos_trabajo'].sum():,.0f} |")
            print(f"[OK] México {anio} estimada INEGI: fila=col {rel:.1e} mult {an.mult_produccion.mean():.4f}")
        except Exception as e:
            print(f"[ERROR] México {anio}: {type(e).__name__}: {e}")
            filas.append(f"| {anio} | ❌ {type(e).__name__}: {e} |")

    filas += ["\n## Contraste con las MIP oficiales del mismo año\n",
              "En los años con MIP oficial, la estimada se compara con ella. 2013 es el año base de la "
              "estimación: debería coincidir casi exactamente. 2008 y 2012 están en otro año base (2008) y "
              "SCIAN 2007, y 2018 en año base 2018: ahí la diferencia mide revisión de cuentas nacionales y "
              "clasificación, además del método.\n",
              "| Año | Ramas comunes | VBP estimada | VBP oficial | Mult. medio estimada | Mult. medio oficial | "
              "Corr. de A | Corr. del multiplicador por rama | Dif. mediana del multiplicador |",
              "|----:|----:|----:|----:|----:|----:|----:|----:|----:|"]
    for anio in OFICIALES:
        if anio not in res:
            continue
        c, err = _contraste(res[anio], anio)
        if err:
            filas.append(f"| {anio} | {err} |")
            continue
        filas.append(f"| {anio} | {c['ramas']} de {c['n_e']} / {c['n_o']} | {c['x_e']:,.0f} | {c['x_o']:,.0f} | "
                     f"{c['mult_e']:.4f} | {c['mult_o']:.4f} | {c['corrA']:.4f} | {c['corr_mult']:.4f} | "
                     f"{c['dif_mult_med']:.4f} |")
        print(f"[contraste {anio}] ramas {c['ramas']} mult est {c['mult_e']:.4f} ofi {c['mult_o']:.4f} "
              f"corrA {c['corrA']:.4f} corr_mult {c['corr_mult']:.4f}")
    filas += ["\n**Cómo leerlo.** En 2013 la estimada reproduce la oficial (es su año base). En los otros años de "
              "referencia el multiplicador MEDIO queda cerca del oficial (2018: −0,2 %; 2012: +2,9 %; 2008: +3,9 %), pero "
              "rama por rama la estructura se aparta bastante: la correlación de los coeficientes técnicos ronda 0,74–0,76 "
              "y la del multiplicador por rama 0,74–0,80. Es lo esperable de una proyección SUT-RAS, que conserva la "
              "estructura de insumos de 2013 y solo ajusta totales. Conclusión: la serie sirve para la evolución de los "
              "agregados entre años de referencia; para ordenar ramas o elegir sectores prioritarios conviene usar las "
              "MIP oficiales.\n"]
    if len(pedidos) == len(mexico_mcsm.ANIOS):
        rep = ROOT / "reports" / "mexico_mip_estimada_inegi.md"
        rep.write_text("\n".join(filas) + "\n", encoding="utf-8")
        print(f"[OK] Reporte en {rep.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
