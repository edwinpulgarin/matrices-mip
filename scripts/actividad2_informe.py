"""
Informe de la Actividad 2: análisis económico y social de la estructura productiva (Argentina, Brasil, Colombia,
México y Uruguay). Mismo diseño que el informe final; PDF con LaTeX y Word con el mismo conversor.

    py -3 scripts/actividad2_informe.py            → reports/actividad2/actividad2.pdf y actividad2.docx
    py -3 scripts/actividad2_informe.py --sin-word → solo el PDF

Todas las cifras se calculan aquí desde actividad2_datos; los enunciados que comparan países se comprueban con
`assert`, de modo que si un dato cambia el armado se detiene en vez de dejar un texto falso.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import actividad2_datos as D  # noqa: E402
from informe_final import es, miles, tx  # noqa: E402

OUT = ROOT / "reports" / "actividad2"
FECHA = "29 de diciembre de 2026"
PA, GRUPOS, RES = D.PA, D.GRUPOS, D.RES
GPL = {"Clave": "clave", "Impulsor": "impulsores", "Base": "base", "Independiente": "independientes"}
BR_CLASE = {"Hasta 1 908": "Hasta 1,9", "1 908 a 2 862": "1,9 a 2,9", "2 862 a 5 724": "2,9 a 5,7", "5 724 a 9 540": "5,7 a 9,5",
            "9 540 a 14 310": "9,5 a 14,3", "14 310 a 23 850": "14,3 a 23,9", "Más de 23 850": "Más de 23,9"}


# ═══════════════════════════════════════════ formato ═══════════════════════════════════════════

def pc(v: float, d: int = 0) -> str:
    return es(100 * v, d) + "\\,\\%"


def sci(v: float) -> str:
    """Residuo pequeño en notación científica con coma decimal; desde 0,1 % se escribe como porcentaje."""
    v = abs(float(v))
    if v >= 1e-3:
        return pc(v, 2)
    if v < 1e-15:
        return "$<10^{-15}$"
    e = int(np.floor(np.log10(v)))
    m = v / 10 ** e
    if round(m, 1) >= 10:
        m, e = m / 10, e + 1
    return f"${es(m, 1)}\\cdot10^{{{e}}}$".replace(",", "{,}")


def pcs(v: float) -> str:
    """Porcentaje con un decimal; con dos si es menor que 0,1 % (para no mostrar «0,0 %»)."""
    return pc(v, 2 if abs(v) < 0.001 else 1)


def n2(v: float) -> str:
    return es(v, 2)


def mill(v: float, d: int = 2) -> str:
    return es(v / 1e6, d)


def nom(s: str) -> str:
    return tx(s)


def orden(f, paises=PA) -> list[tuple[str, float]]:
    return sorted(((p, f(p)) for p in paises), key=lambda t: t[1])


def extremos(f, fmt=n2, paises=PA) -> str:
    """«entre v1 (país) y v2 (país)»; si dos países empatan al redondear, se nombran los dos."""
    o = orden(f, paises)
    lo = [p for p, v in o if fmt(v) == fmt(o[0][1])]
    hi = [p for p, v in o if fmt(v) == fmt(o[-1][1])]
    return f"entre {fmt(o[0][1])} ({lista(lo)}) y {fmt(o[-1][1])} ({lista(hi)})"


CUANTOS = {1: "uno", 2: "dos", 3: "tres", 4: "cuatro", 5: "los cinco"}
DECIL = ("Argentina", "Colombia", "México")
CON_AREA = [p for p in PA if p != "Argentina"]


def lista(xs: list[str]) -> str:
    xs = list(xs)
    if len(xs) == 1:
        return xs[0]
    return ", ".join(xs[:-1]) + (" e " if xs[-1][:1].lower() in "ií" else " y ") + xs[-1]


def tabla(cap: str, label: str, spec: str, head: str, filas: list[str], nota: str = "", size: str = "small",
          sep: float | None = None) -> str:
    s = f"\\setlength{{\\tabcolsep}}{{{sep}pt}}" if sep else ""
    n = f"\\par\\smallskip{{\\footnotesize\\raggedright {nota}\\par}}\n" if nota else ""
    return (f"\\begin{{table}}[H]\n\\centering\n\\{size}{s}\n\\caption{{{cap}}}\\label{{{label}}}\n"
            f"\\begin{{tabular}}{{{spec}}}\n\\toprule\n{head} \\\\\n\\midrule\n" + "\n".join(filas)
            + f"\n\\bottomrule\n\\end{{tabular}}\n{n}\\end{{table}}\n")


def ltabla(cap: str, label: str, spec: str, head: str, filas: list[str], nota: str = "", size: str = "small",
           sep: float = 4) -> str:
    n = f"\n\\noindent{{\\footnotesize {nota}}}\n" if nota else ""
    return (f"{{\\{size}\\setlength{{\\tabcolsep}}{{{sep}pt}}\n\\begin{{longtable}}{{{spec}}}\n\\caption{{{cap}}}\\label{{{label}}}\\\\\n"
            f"\\toprule\n{head} \\\\\n\\midrule\n\\endfirsthead\n\\toprule {head} \\\\\\midrule\n\\endhead\n"
            + "\n".join(filas) + "\n\\bottomrule\n\\end{longtable}\n}" + n + "\n")


def figura(archivo: str, cap: str, label: str, ancho: float = 0.95) -> str:
    return (f"\\begin{{figure}}[H]\n\\centering\n\\includegraphics[width={ancho}\\linewidth]{{{archivo}}}\n"
            f"\\caption{{{cap}}}\\label{{{label}}}\n\\end{{figure}}\n")


def bloque(p: str, cols: int, extra: str = "") -> str:
    """Fila de título de país dentro de una tabla larga."""
    return f"\\multicolumn{{{cols}}}{{@{{}}l}}{{\\textbf{{\\textcolor{{mar}}{{{p} {extra}}}}}}} \\\\"


def capitulo(t: str, label: str) -> str:
    return f"\\chapter{{{t}}}\\label{{{label}}}\n"


# ═══════════════════════════════════════════ cifras que se usan en varios capítulos ═══════════════════════════════

def foco(p: str) -> pd.Series:
    return D.PMULT[(D.PMULT.pais == p) & (D.PMULT.anio == D.FOCO[p])].iloc[0]


def grupo_rel(p: str, q: str) -> pd.DataFrame:
    R = D.rel(p)
    return R[R.grupo == q]


def pond(df: pd.DataFrame, col: str, w: str) -> float:
    return float((df[col] * df[w]).sum() / df[w].sum())


def fem_grupo(p: str, q: str) -> float:
    g = grupo_rel(p, q)
    w = g[[c for c in g.columns if c.startswith("W_")]].to_numpy().sum()
    wf = g[[c for c in g.columns if c.startswith("W_Mujer")]].to_numpy().sum()
    return wf / w


def n_clave_fem() -> int:
    """Países donde los sectores clave son el grupo con menor parte de las mujeres en la remuneración."""
    return sum(fem_grupo(p, "Clave") < min(fem_grupo(p, q) for q in GRUPOS if q != "Clave") for p in PA)


def ing_sexo(T: pd.DataFrame, sexo: str, tipo: str = "I") -> pd.Series:
    cols = [c for c in T.columns if c.startswith(f"ing{tipo}_{sexo}")]
    return T[cols].sum(axis=1)


def perfil_emp(p: str, prio: bool) -> dict:
    e = D.EMP[p]
    g = e[e.prioritario == prio]
    w = g.empleo
    return {k: float((g[k] * w).sum() / w.sum()) for k in ("mujeres", "asalariados", "nivel_alta", "nivel_media", "nivel_baja")} | {
        "E": float(w.sum())}


# ═══════════════════════════════════════════ resumen ejecutivo ═══════════════════════════════════════════

def resumen() -> str:
    mx_imp = max(PA, key=lambda p: RES[p]["cont_imp"])
    assert mx_imp == "México"
    mII = orden(lambda p: RES[p]["mII"] / RES[p]["mI"] - 1)
    filas = []
    for p in PA:
        r, f = RES[p], foco(p)
        filas.append(f"{p} & {r['anio']} & {r['n_rel']} & {r['n_tipo']['Clave']} & {pc(r['top10_pib'])} & {pc(r['cont_imp'], 1)} & "
                     f"{n2(r['mI'])} & {n2(r['gh'])} & {n2(r['mII'])} & {pc(r['fem_rem'])} & "
                     f"{es(r['d10_d1'], 1) if r['d10_d1'] else '--'} & {n2(f.M)} \\\\")
    t = tabla("Indicadores principales de la Actividad 2, por país", "tab:resumen", "@{}lrrrrrrrrrrr@{}",
              "País & Año & Act. & Clave & Top 10 & Imp. & Tipo I & Ghosh & Tipo II & Mujeres & D10/D1 & Empleo",
              filas, size="footnotesize", sep=2.9,
              nota="Act.: actividades con al menos 0,2\\,\\% de la producción, sobre las que se calculan los conteos y los "
                   "promedios. Clave: número de sectores clave. Top 10: parte del PIB de las diez actividades que más aportan. "
                   "Imp.: contenido importado, insumos importados directos e indirectos por unidad de demanda final, promedio ponderado por la "
                   "demanda final. Tipo I, Ghosh y tipo II: multiplicadores medios de producción. Mujeres: parte de las mujeres "
                   "en la remuneración de los asalariados. D10/D1: consumo del decil más rico sobre el del más pobre (Brasil: "
                   "clase de ingreso más alta sobre la más baja; Uruguay sin encuesta de gasto). Empleo: multiplicador de "
                   "empleo del país en su año foco (Argentina y Colombia 2023, Brasil 2015, México 2018, Uruguay 2017).")
    co = RES["Colombia"]
    return rf"""
\chapter*{{Resumen ejecutivo}}
\addcontentsline{{toc}}{{chapter}}{{Resumen ejecutivo}}
\markboth{{Resumen ejecutivo}}{{}}

En este informe usamos las matrices insumo-producto que construimos en el proyecto para leer la estructura productiva
de Argentina, Brasil, Colombia, México y Uruguay. Nos interesaba entender qué actividades sostienen el PIB y las
exportaciones, cuáles están más conectadas con el resto de la economía, cuánto dependen de insumos traídos de afuera,
cómo se reparten los salarios entre hombres y mujeres, cómo gastan los hogares según su ingreso y, al final, cuánta
producción y cuánto empleo se mueven cuando alguien compra un bien o un servicio. Cada capítulo explica el cálculo y
lo que encontramos.

\section*{{El trabajo en pocas palabras}}

Partimos del análisis estructural de todas las actividades de cada matriz: su aporte al PIB y a las exportaciones, sus
encadenamientos hacia atrás y hacia adelante, la tipología de Rasmussen y el peso de los insumos importados, directos e
indirectos. Con eso identificamos los sectores más encadenados de cada país.

Después abrimos una fila y una columna que la matriz trae agregadas. La remuneración de los asalariados la separamos por
sexo, y por área urbana o rural donde la encuesta lo permite, con las encuestas de hogares de cada país. El consumo de
los hogares lo abrimos por decil de ingreso con las encuestas de presupuestos familiares y lo balanceamos con RAS, para
que respete al mismo tiempo las cuentas nacionales y la encuesta.

Con las matrices así ampliadas calculamos los multiplicadores de Leontief (tipo I, y tipo II con los hogares dentro del
modelo) y los de Ghosh. Por último, para el empleo seguimos los tres pasos que pide la actividad: las ocupaciones de los
sectores prioritarios, el vector de requerimientos directos de empleo y el multiplicador, que presentamos con su
numerador y su denominador para que se pueda seguir el cálculo.

\section*{{Lo que encontramos}}

\paragraph{{Estructura.}} Las diez actividades que más aportan al PIB reúnen {extremos(lambda p: RES[p]['top10_pib'], pc)}
del total. Las exportaciones están mucho más concentradas: sus diez primeras actividades suman {extremos(lambda p: RES[p]['top10_exp'], pc)}.
Los sectores clave, los que compran y venden por encima del promedio, pesan poco en el PIB (entre
{pc(min(RES[p]['pib_tipo']['Clave'] for p in PA))} y {pc(max(RES[p]['pib_tipo']['Clave'] for p in PA))}), aunque en Colombia
explican el {pc(co['exp_tipo']['Clave'])} de las exportaciones por el petróleo. México va por otro camino: el
{pc(RES['México']['cont_imp'])} de cada unidad de demanda final se va en insumos importados, cuando en los demás países
esa cifra está entre {pc(min(RES[p]['cont_imp'] for p in PA if p != 'México'))} y
{pc(max(RES[p]['cont_imp'] for p in PA if p != 'México'))}.

\paragraph{{Remuneraciones por sexo.}} Las mujeres reciben {extremos(lambda p: RES[p]['fem_rem'], pc)} de la
remuneración de los asalariados. Su parte es mayor en el servicio doméstico, la enseñanza, la salud y los servicios
sociales, y muy baja en la minería, el transporte, la construcción y parte del agro y de la industria. Esto tiene una
consecuencia que conviene tener presente: en {CUANTOS[n_clave_fem()]} países los sectores clave son el grupo que menos
remuneración paga a mujeres.

\paragraph{{Hogares por decil.}} El decil más rico consume
{extremos(lambda p: RES[p]['d10_d1'], lambda v: es(v, 1) + ' veces', DECIL)} lo que consume el más pobre. El RAS
cerró sin dificultad: necesitó entre {min(RES[p]['ras_it'] for p in PA if p not in D.SIN_GASTO)} y {max(RES[p]['ras_it'] for p in PA)}
iteraciones para llegar a un error menor que $10^{{-12}}$, y movió entre {pc(min(RES[p]['ras_mueve'] for p in PA if p not in D.SIN_GASTO), 1)}
y {pc(max(RES[p]['ras_mueve'] for p in PA), 1)} del consumo respecto de la estructura inicial.

\paragraph{{Multiplicadores.}} Una unidad de demanda final mueve {extremos(lambda p: RES[p]['mI'])} unidades de
producción (tipo I). Cuando sumamos el gasto de los salarios que esa producción genera, el efecto crece entre
{pc(mII[0][1])} ({mII[0][0]}) y {pc(mII[-1][1])} ({mII[-1][0]}). El multiplicador de Ghosh, que mira la cadena desde la
oferta, ordena las actividades de otra forma: en los cinco países se parece poco al ranking de Leontief.

\paragraph{{Empleo.}} Por cada empleo directo hay {extremos(lambda p: foco(p).M)} empleos en toda la economía, en el año
más reciente con encuesta de empleo. Dicho de otro modo, por cada persona que trabaja en el sector que vende a la
demanda final hay entre {n2(min(foco(p).M for p in PA) - 1)} y {n2(max(foco(p).M for p in PA) - 1)} empleos más en sus
proveedores. Los sectores prioritarios emplean sobre todo trabajadores agropecuarios, de los servicios personales,
conductores y vendedores (en Argentina también de la construcción y la enseñanza), y tienen menos mujeres y menos
asalariados que el resto de la economía.

{t}
"""


# ═══════════════════════════════════════════ 1. alcance ═══════════════════════════════════════════

def cap_alcance() -> str:
    filas = []
    for p in PA:
        r = RES[p]
        gr = "1" if p in D.SIN_GASTO else str(len(r["grupos"]))
        gasto = "no disponible" if p in D.SIN_GASTO else D.ENC_GASTO[p].split(" (")[0]
        corto = lambda s: s.replace("PNAD Contínua", "PNAD-C")
        filas.append(f"{p} & {r['anio']} & {r['n']} & {corto(D.ENC_EMPLEO[p])} & {tx(gasto)} & {gr} & {D.FOCO[p]} & "
                     f"{corto(D.ENC_EMPLEO_FOCO[p])} \\\\")
    t2 = tabla("Matrices, encuestas y años por país", "tab:paises", "@{}lrrllrrl@{}",
               "País & Año & Activ. & Encuesta de empleo & Encuesta de gasto & Grupos & Año foco & Encuesta",
               filas, size="footnotesize", sep=4.0,
               nota="PNAD-C: PNAD Contínua. Año: año de la matriz del análisis estructural, el de la encuesta de gasto de los hogares. Activ.: "
                    "actividades de la matriz (México: 263 ramas de la MIP oficial del INEGI). Grupos: grupos de ingreso de la "
                    "apertura del consumo. Año foco: año de la matriz del multiplicador de empleo y de las ocupaciones, el más "
                    "reciente con matriz y encuesta de empleo.")
    mapa = [
        ("Aporte al PIB y a las exportaciones", "cap:pib"),
        ("Eslabonamientos productivos e identificación de los sectores más encadenados", "cap:enc"),
        ("Insumos importados", "cap:imp"),
        ("Apertura de la fila de pago a los trabajadores por sexo", "cap:sexo"),
        ("Apertura de la demanda de los hogares por decil de ingreso", "cap:deciles"),
        ("Balanceo con RAS", "sec:ras"),
        ("Multiplicadores de Leontief y de Ghosh", "cap:mult"),
        ("Ocupaciones asociadas con los sectores prioritarios", "sec:ocup"),
        ("Vector de requerimientos directos de empleo", "sec:ldir"),
        ("Cálculo del multiplicador del empleo", "sec:multemp"),
    ]
    t1 = tabla("Dónde está cada punto de la Actividad 2 en este informe", "tab:mapa", "@{}P{11.2cm}r@{}", "Punto de la actividad & Capítulo o sección",
               [f"{a} & \\ref{{{b}}} \\\\" for a, b in mapa], size="small")
    return capitulo("Alcance de la actividad", "cap:alcance") + rf"""
La Actividad 2 de los términos de referencia está dedicada al análisis económico y social de la estructura productiva.
Está planteada para Argentina, Brasil, México y Uruguay; aquí la aplicamos también a Colombia, para que las cinco
economías del proyecto queden tratadas de la misma manera. La actividad tiene cuatro partes:

\begin{{enumerate}}
\item \textbf{{Análisis estructural con énfasis en los sectores estudiados}}: aporte al PIB, aporte a las exportaciones,
eslabonamientos productivos, insumos importados e identificación de los sectores más encadenados.
\item \textbf{{Apertura de la fila de pago a los trabajadores por sexo}}, con encuestas de hogares.
\item \textbf{{Apertura de la demanda de los hogares por decil o quintil de ingreso}}, con las encuestas de presupuesto
familiar, y su \textbf{{balanceo con RAS}} u otro método iterativo.
\item \textbf{{Cálculo de los efectos multiplicadores}}: multiplicadores de Leontief y de Ghosh, y el multiplicador del
empleo, que a su vez tiene tres pasos: las ocupaciones asociadas con los sectores prioritarios según las encuestas de
empleo, el vector de requerimientos directos de empleo y el multiplicador.
\end{{enumerate}}

Organizamos el informe siguiendo ese orden. La tabla~\ref{{tab:mapa}} sirve de guía para ir directo a cada punto. Antes
de los resultados, los capítulos~\ref{{cap:datos}} y~\ref{{cap:metodo}} cuentan de dónde salen los datos y cuáles son las
fórmulas comunes, y al final el capítulo~\ref{{cap:conclusiones}} recoge lo que aprendimos de las cinco economías.

{t1}

\section{{Los años de referencia}}

Cada cálculo necesita una matriz y una encuesta del mismo año, o al menos de años cercanos. Como las encuestas de gasto
y las de empleo no coinciden en el tiempo, trabajamos con dos años por país (tabla~\ref{{tab:paises}}):

\begin{{itemize}}
\item Para el \textbf{{análisis estructural, las aperturas por sexo y por decil y los multiplicadores de producción}}
usamos la matriz del año de la encuesta de presupuestos de los hogares: Argentina, Brasil y México 2018; Colombia y
Uruguay 2017.
\item Para el \textbf{{multiplicador del empleo y las ocupaciones}} usamos el año foco del empleo, el más reciente con
matriz y encuesta de empleo: Argentina 2023, Brasil 2015, Colombia 2023, México 2018 y Uruguay 2017. En el
capítulo~\ref{{cap:empleo}} mostramos además el multiplicador de los 35 país-año disponibles.
\end{{itemize}}

{t2}

\section{{Criterios comunes}}

Hay cuatro decisiones que se aplican en todo el informe y que ayudan a leer las tablas:

\begin{{itemize}}
\item \textbf{{Actividades relevantes.}} Los conteos, los rankings y los promedios los calculamos sobre las actividades
con al menos 0,2\,\% de la producción del país. Las demás también se calculan, pero una actividad muy pequeña puede
tener indicadores extremos que no dicen nada de la economía. En los cinco países son
{sum(RES[p]['n_rel'] for p in PA)} actividades relevantes, que concentran entre {pc(min(RES[p]['pib_rel'] for p in PA))}
y {pc(max(RES[p]['pib_rel'] for p in PA))} del PIB.
\item \textbf{{Promedios.}} Salvo que digamos otra cosa, los multiplicadores medios son promedios simples de las
actividades relevantes, y los indicadores de comercio exterior se ponderan por la demanda final.
\item \textbf{{Matriz doméstica.}} Todas las matrices son actividad $\times$ actividad, a precios básicos y de origen
doméstico. Los insumos importados van aparte, así que los multiplicadores miden lo que pasa dentro de cada país.
\item \textbf{{Nombres.}} En las tablas usamos nombres cortos en español; con el código de la actividad se puede volver
al nombre oficial de cada país.
\end{{itemize}}
"""


# ═══════════════════════════════════════════ 2. datos ═══════════════════════════════════════════

def cap_datos() -> str:
    filas = []
    for p in PA:
        c = D.S[D.KE[p]]["ctrl"]
        filas.append(f"{p} {RES[p]['anio']} & {sci(c['fila'])} & {sci(c['columna'])} & {sci(c['Lf=x'])} & {sci(c['Ghosh'])} & "
                     f"{pc(RES[p]['d1_vab'], 1)} \\\\")
    t = tabla("Controles de las matrices del análisis estructural", "tab:ctrl", "@{}lrrrrr@{}",
              "Matriz & Filas & Columnas & $\\mat{L}\\vect{f}=\\vect{x}$ & Ghosh & D.1/VAB", filas, size="small",
              nota="Residuo máximo, relativo a la producción de la actividad. Filas: $\\mat{Z}\\vect{\\imath}+\\vect{f}=\\vect{x}$. "
                   "Columnas: $\\vect{\\imath}\\T\\mat{Z}+\\vect{z}^{M\\mathsf{T}}+\\vect{\\tau}\\T+\\vect{v}\\T=\\vect{x}\\T$. Ghosh: "
                   "$\\vect{x}\\T=\\vect{v}^{*\\mathsf{T}}\\mat{G}$, con $\\vect{v}^*$ los insumos primarios. D.1/VAB: remuneración de "
                   "los asalariados sobre el valor agregado bruto.")
    return capitulo("Datos", "cap:datos") + rf"""
\section{{Las matrices}}

Para cada país trabajamos con la matriz insumo-producto del proyecto, actividad $\times$ actividad, a precios básicos y
de origen doméstico. De ella tomamos el consumo intermedio doméstico $\mat{{Z}}$, la producción $\vect{{x}}$, la demanda
final doméstica por componente (consumo final, formación bruta de capital y exportaciones), el valor agregado bruto
$\vect{{v}}$, los impuestos netos sobre los productos $\vect{{\tau}}$ y el consumo intermedio importado $\vect{{z}}^{{M}}$ de
cada actividad. En México usamos la MIP oficial del INEGI 2018, con 263 ramas.

Antes de calcular cualquier cosa verificamos que las cinco matrices cumplan sus identidades de fila y de columna
(tabla~\ref{{tab:ctrl}}). Dos tienen pequeños residuos de columna que vienen de la propia fuente. En Colombia 2017 el
residuo es de $3{{,}}4\cdot10^{{-5}}$. En Uruguay 2017 el BCU publica en la oferta una producción negativa de $-$378,77
millones (producto 11 en la actividad A.11); en la matriz la neteamos contra A.6, que es el mayor productor de ese
producto, y dejamos el valor agregado tal como lo publica el BCU. Por eso esas dos actividades no cierran por columna en
ese monto, que equivale al 1,5\,\% de su producción. Lo importante para los multiplicadores de Leontief es la identidad
$\mat{{L}}\vect{{f}}=\vect{{x}}$, y esa cierra en los cinco países con un error menor que $10^{{-10}}$.

{t}

\section{{Remuneraciones y consumo de los hogares}}

Las matrices publicadas traen el valor agregado y el consumo final, pero no siempre separan la remuneración de los
asalariados (D.1) ni el consumo de los hogares. Cuando faltaban, los tomamos de las cuentas nacionales de cada país:

\begin{{itemize}}
\item \textbf{{Argentina}}: remuneración del trabajo asalariado de la cuenta de generación del ingreso del INDEC, por
sección de actividad, repartida dentro de cada sección en proporción al valor agregado de cada actividad de la matriz.
\item \textbf{{Brasil}}: fila de remuneraciones de las tablas de recursos y usos 2018 del IBGE, con las 68 actividades de
la matriz.
\item \textbf{{Colombia}}: fila de remuneración de los asalariados del cuadro de oferta y utilización 2017 del DANE, con
las 61 actividades de la matriz; el consumo de los hogares sale del cuadro detallado por producto.
\item \textbf{{México}}: fila de remuneración de asalariados y columna de consumo privado de la propia MIP del INEGI.
\item \textbf{{Uruguay}}: fila de remuneración de asalariados del cuadro de oferta y utilización agregado del BCU (11
agrupaciones), repartida por valor agregado dentro de cada agrupación.
\end{{itemize}}

Cuando el consumo de los hogares viene por producto y a precios de comprador, calculamos la parte de los hogares en el
consumo final de cada actividad $j$ con la matriz de participaciones de mercado $\mat{{D}}$:
\begin{{equation}}
\eta_j = \frac{{\sum_p D_{{jp}}\, h_p}}{{\sum_p D_{{jp}}\, \phi_p}}, \qquad h_j = \eta_j \cdot \phi^{{\mathrm{{MIP}}}}_j ,
\label{{eq:hogares}}
\end{{equation}}
donde $h_p$ es el consumo de los hogares y $\phi_p$ el consumo final total del producto $p$, y $\phi^{{\mathrm{{MIP}}}}_j$ el
consumo final doméstico a precios básicos de la actividad en la matriz. Un dato que vale la pena retener desde ya: la
remuneración pesa {extremos(lambda p: RES[p]['d1_vab'], lambda v: pc(v))} del valor agregado. Donde pesa poco, como en
México y Colombia, es porque hay mucho ingreso mixto de trabajadores por cuenta propia y mucho excedente, y eso se va a
notar más adelante en los multiplicadores tipo II.

\section{{Empleo}}

Para el empleo por actividad usamos el de las cuentas nacionales: puestos de trabajo del INEGI, ocupaciones del IBGE y
puestos del INDEC (por sección, distribuidos con la EPH). En Colombia son los trabajos equivalentes a tiempo completo de
la Matriz de Trabajo del DANE, que repartimos dentro de cada agrupación con la GEIH. Uruguay no publica empleo por
actividad en sus cuentas nacionales, así que allí usamos las personas ocupadas de la Encuesta Continua de Hogares. Como
cada país mide el empleo a su manera, los niveles no se comparan entre países; los multiplicadores sí, porque no tienen
unidades.

\section{{Encuestas de hogares}}\label{{sec:encuestas}}

\begin{{itemize}}
\item \textbf{{Argentina}}: EPH 2018 (cuatro trimestres, aglomerados urbanos) para el ingreso de los asalariados por rama,
sexo y decil; ENGHo 2017-18 para el gasto por división de consumo y el ingreso por decil. La EPH no cubre la población
rural: la apertura es solo por sexo.
\item \textbf{{Brasil}}: PNAD Contínua 2018 para el rendimiento de los empleados por actividad, sexo y área; POF 2017-18
para el gasto por clase de rendimiento familiar. La POF no publica deciles en sus cuadros: se usan sus siete clases de
ingreso como grupos.
\item \textbf{{Colombia}}: GEIH 2017 (doce meses) para el salario de los asalariados por actividad, sexo y área
(cabecera y resto) y el decil de ingreso del hogar; ENPH 2016-17 (87.201 hogares) para el ingreso y el gasto de consumo
por decil. Se apartan las cotizaciones a la seguridad social y los servicios de crédito, que no son consumo en las
cuentas nacionales.
\item \textbf{{México}}: ENIGH 2018, una sola encuesta para todo: ingreso del trabajo subordinado por actividad, sexo y
área (rural son las localidades de menos de 2.500 habitantes), deciles de hogares por ingreso corriente y gasto por
rubro, con la estimación del alquiler de la vivienda propia.
\item \textbf{{Uruguay}}: ECH 2017 para el ingreso de los asalariados por actividad, sexo y área. La encuesta de gastos e
ingresos de los hogares 2016-17 no está disponible, de modo que los hogares quedan como un solo grupo.
\end{{itemize}}

\section{{De la rama de la encuesta a la actividad de la matriz}}

Las encuestas clasifican a las personas por rama de actividad, y las matrices por sus propias actividades. Para pasar
de una a otra aplicamos la misma regla en los cinco países. Tomamos el código más detallado de la encuesta; si
corresponde a una sola actividad de la matriz, lo asignamos directo; si la matriz separa al productor público del
privado, decide la pregunta sobre el empleador; y si el código abarca varias actividades, repartimos a la persona en
proporción al insumo de trabajo de cada una según las cuentas nacionales (en Uruguay, que no publica empleo por
actividad, en proporción al valor agregado). En la apertura de las remuneraciones agregamos una salvaguarda: si una
actividad tiene menos de 30 asalariados en la encuesta, su reparto por sexo y área lo tomamos del grupo de actividades
al que pertenece y, si tampoco alcanza, del total nacional.
"""


# ═══════════════════════════════════════════ 3. método ═══════════════════════════════════════════

def cap_metodo() -> str:
    return capitulo("Método del análisis estructural", "cap:metodo") + r"""
Casi todo lo que sigue se apoya en dos inversas, una que mira la economía desde la demanda y otra desde la oferta. Con
$\diag{x}$ la matriz diagonal de la producción, los coeficientes técnicos y los de distribución son
\begin{equation}
\mat{A} = \mat{Z}\,\diag{x}^{-1}, \qquad \mat{L} = (\mat{I}-\mat{A})^{-1} \qquad \text{(Leontief),} \label{eq:leontief}
\end{equation}
\begin{equation}
\mat{B} = \diag{x}^{-1}\mat{Z}, \qquad \mat{G} = (\mat{I}-\mat{B})^{-1} \qquad \text{(Ghosh).} \label{eq:ghosh}
\end{equation}
$A_{ij}$ es lo que la actividad $j$ compra a la $i$ por unidad que produce; $L_{ij}$, la producción de $i$ que hace
falta, directa e indirectamente, para entregar una unidad de $j$ a la demanda final. $B_{ij}$ es la parte de la
producción de $i$ que se vende a $j$; $G_{ij}$, la producción de $j$ que habilita una unidad de insumo primario en $i$.

\section{Aporte al PIB y a las exportaciones}

\begin{equation}
\text{aporte al PIB}_j = \frac{v_j}{\sum_i v_i}, \qquad \text{aporte a las exportaciones}_j = \frac{\mathit{ex}_j}{\sum_i \mathit{ex}_i},
\label{eq:aportes}
\end{equation}
con $v_j$ el valor agregado bruto y $\mathit{ex}_j$ las exportaciones de la actividad. La orientación exportadora es la parte de la
producción que se exporta, $\mathit{ex}_j/x_j$. El PIB es la suma de los valores agregados a precios básicos más los
impuestos netos sobre los productos; nosotros medimos el aporte sobre el valor agregado, que es lo que cada actividad
genera.

\section{Encadenamientos de Rasmussen}

Los encadenamientos comparan cuánto arrastra cada actividad con lo que arrastra en promedio la economía. Con $n$
actividades,
\begin{equation}
BL_j = \frac{\tfrac{1}{n}\sum_i L_{ij}}{\tfrac{1}{n^2}\sum_{i,k} L_{ik}}, \qquad
FL_i = \frac{\tfrac{1}{n}\sum_j G_{ij}}{\tfrac{1}{n^2}\sum_{k,j} G_{kj}} .
\label{eq:rasmussen}
\end{equation}
$BL_j > 1$ dice que la actividad $j$ compra a sus proveedores más que el promedio (encadenamiento hacia atrás). $FL_i > 1$
dice que la actividad $i$ vende sus productos como insumo más que el promedio (encadenamiento hacia adelante). Para el
encadenamiento hacia adelante usamos la inversa de Ghosh, como recomiendan Miller y Blair (2009, sección 12.2): la fila
de la inversa de Leontief mezcla el tamaño de la demanda de los compradores con la dependencia del proveedor, y eso
distorsiona la comparación.

\recuadro{\textbf{Tipología de Rasmussen.}\\[2pt]
• \textbf{Clave}: $BL \ge 1$ y $FL \ge 1$. Compra y vende por encima del promedio: es nudo de la cadena.\\[2pt]
• \textbf{Impulsor}: solo $BL \ge 1$. Arrastra a sus proveedores, pero vende sobre todo a la demanda final.\\[2pt]
• \textbf{Base}: solo $FL \ge 1$. Provee insumos a muchos, pero compra poco.\\[2pt]
• \textbf{Independiente}: $BL < 1$ y $FL < 1$. Vende a la demanda final y compra poco a las demás.}

Llamamos \textbf{sectores más encadenados} a los clave, y entre ellos los ordenamos por el promedio de sus dos índices,
$(BL_j + FL_j)/2$. Para completar la lectura sumamos dos indicadores:

\begin{itemize}
\item \textbf{Chenery-Watanabe}: los encadenamientos directos, $\sum_i z_{ij}/x_j$ hacia atrás y $\sum_k z_{jk}/x_j$
hacia adelante, con umbral 0,5. Clasifican cada actividad en manufactura intermedia, manufactura final, primaria
intermedia o primaria final (en el sentido del destino de su producción, no de su sector).
\item \textbf{Dispersión}: el coeficiente de variación de la columna de $\mat{L}$. Una actividad con dispersión baja reparte
su arrastre entre muchos proveedores; con dispersión alta, lo concentra en pocos. Este indicador solo lo comparamos
dentro de un mismo país.
\end{itemize}

\section{Insumos importados}

Para los insumos importados usamos tres medidas, de la más directa a la más completa:
\begin{equation}
\frac{z^{M}_j}{x_j}, \qquad \frac{z^{M}_j}{\sum_i z_{ij} + z^{M}_j}, \qquad \mu_j = \bigl(\vect{z}^{M\mathsf{T}}\diag{x}^{-1}\mat{L}\bigr)_j .
\label{eq:importados}
\end{equation}
La primera es el insumo importado por unidad producida; la segunda, la parte importada del consumo intermedio; la
tercera, el \textbf{contenido importado total}: los insumos importados que se usan en toda la cadena doméstica por cada
unidad de demanda final de $j$. Para el promedio de la economía ponderamos $\mu_j$ por la demanda final.

Hay una identidad que ayuda mucho a leer $\mu_j$. Por columna, los coeficientes de insumos domésticos, importados, valor
agregado e impuestos suman uno. Si multiplicamos por $\mat{L}$:
\begin{equation}
\underbrace{\vect{v}\T\diag{x}^{-1}\mat{L}}_{\text{valor agregado doméstico}} +
\underbrace{\vect{z}^{M\mathsf{T}}\diag{x}^{-1}\mat{L}}_{\text{contenido importado}} +
\underbrace{\vect{\tau}\T\diag{x}^{-1}\mat{L}}_{\text{impuestos}} = \vect{\imath}\T .
\label{eq:identidad}
\end{equation}
En palabras simples: de cada unidad de demanda final, lo que no se va en importaciones ni en impuestos se queda en el
país como valor agregado.
"""


# ═══════════════════════════════════════════ 4. PIB y exportaciones ═══════════════════════════════════════════

def cap_pib() -> str:
    filas = []
    for p in PA:
        r, R = RES[p], D.rel(p)
        a = R.nlargest(1, "peso_pib").iloc[0]
        b = R.nlargest(1, "peso_export").iloc[0]
        filas.append(f"{p} & {pc(r['top10_pib'])} & {pc(r['top10_exp'])} & {pc(r['x_vbp'], 1)} & {nom(a.nombre)} ({pc(a.peso_pib, 1)}) & "
                     f"{nom(b.nombre)} ({pc(b.peso_export)}) \\\\")
    t1 = tabla("Concentración del PIB y de las exportaciones", "tab:conc", "@{}lrrrP{3.6cm}P{3.6cm}@{}",
               "País & Top 10 PIB & Top 10 export. & Export./prod. & Mayor aporte al PIB & Mayor exportador", filas,
               size="footnotesize", sep=3.4,
               nota="Top 10: parte de las diez actividades que más aportan. Export./prod.: exportaciones sobre la producción "
                    "de toda la economía.")
    filas2 = []
    for p in PA:
        filas2.append(bloque(p, 6, str(RES[p]["anio"])))
        for _, r in D.rel(p).nlargest(8, "peso_pib").iterrows():
            filas2.append(f" & {nom(r.nombre)} & {pc(r.peso_pib, 1)} & {pc(r.peso_export, 1)} & {pc(r.orient_export, 1)} & {r.grupo} \\\\")
        filas2.append("\\addlinespace[3pt]")
    t2 = ltabla("Las ocho actividades que más aportan al PIB de cada país", "tab:pib", "@{}l P{6.4cm} r r r l@{}",
                " & Actividad & PIB & Export. & Export./prod. & Tipología", filas2[:-1],
                nota="PIB: parte en el valor agregado bruto. Export.: parte en las exportaciones del país. Export./prod.: parte de "
                     "la producción de la actividad que se exporta. Tipología de Rasmussen (sección~\\ref{sec:tipologia}).")
    filas3 = []
    for p in PA:
        filas3.append(bloque(p, 6, str(RES[p]["anio"])))
        for _, r in D.rel(p).nlargest(8, "peso_export").iterrows():
            filas3.append(f" & {nom(r.nombre)} & {pc(r.peso_export, 1)} & {pc(r.orient_export)} & {pc(r.peso_pib, 1)} & {pc(r.m_tot)} \\\\")
        filas3.append("\\addlinespace[3pt]")
    t3 = ltabla("Las ocho actividades que más exportan en cada país", "tab:exp", "@{}l P{6.4cm} r r r r@{}",
                " & Actividad & Export. & Export./prod. & PIB & Cont. imp.", filas3[:-1],
                nota="Cont. imp.: contenido importado total por unidad de demanda final, $\\mu_j$ (ecuación~\\ref{eq:importados}).")
    co = D.rel("Colombia").nlargest(2, "peso_export")
    assert list(co.codigo) == ["018", "017"]
    mx = D.rel("México").nlargest(3, "peso_export")
    assert list(mx.codigo) == ["3361", "3363", "3341"] and (mx.orient_export > 0.5).all()
    ar = D.rel("Argentina").nlargest(2, "peso_export")
    assert list(ar.codigo) == ["15140", "011/014"]
    uy = D.rel("Uruguay").nlargest(6, "peso_export")
    assert list(uy.codigo) == ["C.1", "G.5", "C.20", "G.4", "A.3", "I.1"]
    br = D.rel("Brasil").nlargest(4, "peso_export")
    assert list(br.codigo) == ["0191", "4680", "0680", "0791"]
    pib1 = {p: D.rel(p).nlargest(2, "peso_pib") for p in PA}
    assert list(pib1["Argentina"].nombre) == ["Comercio minorista", "Administración pública"]
    assert list(pib1["Brasil"].nombre) == ["Comercio", "Administración pública"]
    assert list(pib1["Colombia"].nombre) == ["Inmobiliarias", "Comercio"]
    assert list(pib1["México"].nombre) == ["Comercio al por mayor", "Comercio al por menor"]
    assert list(pib1["Uruguay"].nombre) == ["Inmobiliarias", "Comercio"]
    n_ind = {p: int((D.rel(p).nlargest(8, "peso_pib").grupo == "Independiente").sum()) for p in PA}
    assert min(n_ind.values()) >= 4
    orden_x = [p for p, _ in orden(lambda p: RES[p]["x_vbp"])]
    assert orden_x[-2:] == ["Uruguay", "México"] and set(orden_x[:2]) == {"Argentina", "Brasil"}
    return capitulo("Aporte al PIB y a las exportaciones", "cap:pib") + rf"""
Lo primero que salta a la vista es que el PIB de las cinco economías es, sobre todo, servicios: comercio,
administración pública, actividades inmobiliarias (que incluyen el alquiler imputado de la vivienda propia) y servicios
a empresas. Las exportaciones, en cambio, cuentan otra historia. Las diez actividades que más aportan al PIB reúnen
{extremos(lambda p: RES[p]['top10_pib'], pc)} del total, mientras que las diez que más exportan reúnen
{extremos(lambda p: RES[p]['top10_exp'], pc)} de las ventas al exterior (tabla~\ref{{tab:conc}}). Es decir, las
exportaciones dependen de muy pocas actividades y, salvo el comercio, suelen ser distintas de las que pesan en el PIB.
El comercio aparece en las dos listas porque los márgenes de las ventas externas se registran como producción
comercial.

{t1}

\section{{Los servicios sostienen el PIB}}

En los cinco países los dos primeros lugares del PIB son servicios. En Argentina, el comercio minorista
({pc(pib1['Argentina'].iloc[0].peso_pib, 1)}) y la administración pública ({pc(pib1['Argentina'].iloc[1].peso_pib, 1)}); en
Brasil, el comercio ({pc(pib1['Brasil'].iloc[0].peso_pib, 1)}) y la administración pública
({pc(pib1['Brasil'].iloc[1].peso_pib, 1)}); en Colombia y Uruguay, las actividades inmobiliarias
({pc(pib1['Colombia'].iloc[0].peso_pib, 1)} y {pc(pib1['Uruguay'].iloc[0].peso_pib, 1)}), seguidas del comercio; en México,
el comercio al por mayor y el comercio al por menor, que juntos suman {pc(pib1['México'].peso_pib.sum(), 1)}. La
tabla~\ref{{tab:pib}} muestra las ocho primeras de cada país. Hay un detalle que se repite: entre {min(n_ind.values())} y
{max(n_ind.values())} de esas ocho son independientes en la tipología de Rasmussen. Venden a la demanda final y compran
relativamente poco a las demás actividades, así que su peso en el PIB no se traduce en arrastre sobre la cadena.

{t2}

\section{{Unas pocas actividades llevan las exportaciones}}

En la figura~\ref{{fig:pibexp}} comparamos, para las seis actividades que más exportan, su parte en las exportaciones con
su parte en el PIB. Lo que se ve es el patrón de economías especializadas en recursos naturales, con México como la gran
excepción:

\begin{{itemize}}
\item \textbf{{Argentina}} exporta agro y agroindustria: aceites vegetales ({pc(ar.iloc[0].peso_export)} de las
exportaciones) y cultivos agrícolas ({pc(ar.iloc[1].peso_export)}). Las dos juntas aportan
{pc(ar.peso_pib.sum(), 1)} del PIB.
\item \textbf{{Brasil}} reparte más sus exportaciones: la agricultura lleva el {pc(br.iloc[0].peso_export)}, seguida del
comercio, el petróleo y gas y el mineral de hierro, que exporta el {pc(br.iloc[3].orient_export)} de lo que produce.
\item \textbf{{Colombia}} depende de dos actividades extractivas: el petróleo y gas ({pc(co.iloc[0].peso_export)}) y el carbón
({pc(co.iloc[1].peso_export)}). El carbón exporta casi toda su producción
({pc(D.rel('Colombia').set_index('codigo').loc['017'].orient_export)}).
\item \textbf{{México}} exporta manufactura integrada a cadenas globales: automóviles y camiones ({pc(mx.iloc[0].peso_export)}),
autopartes ({pc(mx.iloc[1].peso_export)}) y computadoras ({pc(mx.iloc[2].peso_export)}). Estas actividades exportan más de la
mitad de lo que producen, y entre {pc(mx.m_tot.min())} y {pc(mx.m_tot.max())} de cada unidad de su demanda final se va en
insumos importados.
\item \textbf{{Uruguay}} exporta carne vacuna ({pc(uy.iloc[0].peso_export)}), papel, soja y servicios de compraventa y
reexportación, además del comercio y el alojamiento, que recoge el gasto de los turistas.
\end{{itemize}}

En la tabla~\ref{{tab:exp}} ampliamos la lista a las ocho primeras, con su orientación exportadora y su contenido
importado.

{t3}

{figura('fig_pib_export', 'Las seis actividades que más exportan: parte en las exportaciones y en el PIB de cada país', 'fig:pibexp')}

Si miramos qué parte de la producción se vende afuera, tenemos una idea de cuán abierta está cada economía:
{extremos(lambda p: RES[p]['x_vbp'], lambda v: pc(v, 1))} de la producción se exporta. Uruguay y México son las más
abiertas; Argentina y Brasil, las más volcadas a su mercado interno.
"""


# ═══════════════════════════════════════════ 5. encadenamientos ═══════════════════════════════════════════

def cap_enc() -> str:
    filas = []
    for p in PA:
        r = RES[p]
        cel = " & ".join(f"{r['n_tipo'][q]} & {pc(r['pib_tipo'][q])} & {pc(r['exp_tipo'][q])}" for q in GRUPOS)
        filas.append(f"{p} & {cel} \\\\")
    head = ("País & \\multicolumn{3}{c}{Clave} & \\multicolumn{3}{c}{Impulsor} & \\multicolumn{3}{c}{Base} & "
            "\\multicolumn{3}{c}{Independiente} \\\\ \\cmidrule(lr){2-4}\\cmidrule(lr){5-7}\\cmidrule(lr){8-10}\\cmidrule(lr){11-13} "
            " & N.º & PIB & Exp. & N.º & PIB & Exp. & N.º & PIB & Exp. & N.º & PIB & Exp.")
    t1 = tabla("Tipología de Rasmussen: actividades, PIB y exportaciones de cada grupo", "tab:tipologia", "@{}l" + "r" * 12 + "@{}", head,
               filas, size="footnotesize", sep=2.6,
               nota="Actividades relevantes (al menos 0,2\\,\\% de la producción). PIB y Exp.: parte del grupo en el valor agregado y en "
                    "las exportaciones de esas actividades. Encadenamiento hacia adelante medido con Ghosh.")
    filas2 = []
    for p in PA:
        R = D.rel(p)
        k = R[R.grupo == "Clave"].assign(ind=lambda d: (d.BL + d.FL_ghosh) / 2).nlargest(8, "ind")
        filas2.append(bloque(p, 7, str(RES[p]["anio"])))
        for _, r in k.iterrows():
            filas2.append(f" & {nom(r.nombre)} & {n2(r.BL)} & {n2(r.FL_ghosh)} & {n2(r.ind)} & {pc(r.peso_pib, 1)} & {pc(r.peso_export, 1)} \\\\")
        filas2.append("\\addlinespace[3pt]")
    t2 = ltabla("Los sectores más encadenados de cada país (sectores clave con mayor índice promedio)", "tab:masenc",
                "@{}l P{6.0cm} r r r r r@{}", " & Actividad & BL & FL & Promedio & PIB & Export.", filas2[:-1],
                nota="Promedio: $(BL+FL)/2$. Uruguay tiene 14 sectores clave, Colombia 12; se muestran los ocho de mayor índice.")
    filas3 = []
    for p in PA:
        R = D.rel(p)
        a = R.nlargest(3, "BL")
        b = R.nlargest(3, "FL_ghosh")
        filas3.append(f"{p} & {'; '.join(nom(x) + ' (' + n2(v) + ')' for x, v in zip(a.nombre, a.BL))} & "
                      f"{'; '.join(nom(x) + ' (' + n2(v) + ')' for x, v in zip(b.nombre, b.FL_ghosh))} \\\\")
    t3 = tabla("Las tres actividades con mayor encadenamiento hacia atrás y hacia adelante", "tab:blfl", "@{}l P{6.6cm} P{6.6cm}@{}",
               "País & Hacia atrás (BL) & Hacia adelante (FL)", filas3, size="footnotesize")
    cw_ord = ["Manufactura intermedia", "Manufactura final", "Primario intermedio", "Primario final"]
    filas4 = []
    for p in PA:
        v = D.rel(p).tipo_CW.value_counts()
        filas4.append(f"{p} & " + " & ".join(str(int(v.get(c, 0))) for c in cw_ord) + " \\\\")
    t4 = tabla("Clasificación de Chenery-Watanabe (número de actividades)", "tab:cw", "@{}lrrrr@{}",
               "País & Manuf. intermedia & Manuf. final & Primaria intermedia & Primaria final", filas4, size="small",
               nota="Manufactura: encadenamiento directo hacia atrás $\\ge 0{,}5$; intermedia: hacia adelante $\\ge 0{,}5$. "
                    "«Primaria» y «manufactura» describen el patrón de compras, no el sector económico.")
    bl1 = {p: list(D.rel(p).nlargest(2, "BL").nombre) for p in PA}
    assert bl1 == {"Argentina": ["Carne", "Molinería y almidones"], "Brasil": ["Carne, lácteos y pesca", "Azúcar"],
                   "Colombia": ["Café elaborado", "Carne"], "México": ["Carne", "Lácteos"],
                   "Uruguay": ["Madera y corcho", "Lácteos"]}, bl1
    fl1 = {p: D.rel(p).nlargest(1, "FL_ghosh").iloc[0] for p in PA}
    mx = RES["México"]
    assert all(max(RES[p]["pib_tipo"], key=RES[p]["pib_tipo"].get) == "Independiente" for p in PA)
    clave = {p: set(grupo_rel(p, "Clave").nombre) for p in PA}
    energia = {"Electricidad", "Refinación del petróleo", "Electricidad y gas", "Producción de gas", "Derivados del petróleo"}
    assert [p for p in PA if clave[p] & energia] == ["Argentina", "Brasil", "Colombia", "México"]
    assert {"Petróleo y gas", "Refinación del petróleo", "Metalurgia y productos de metal"} <= clave["Colombia"]
    assert {"Cultivos agrícolas", "Cría de animales"} <= clave["Argentina"] and "Ganadería" in clave["Colombia"]
    assert {"Bovinos", "Avicultura", "Corporativos"} <= clave["México"]
    assert grupo_rel("Argentina", "Impulsor").set_index("nombre").loc["Aceites vegetales"].peso_export > 0.1
    assert {"Carne vacuna", "Papel"} <= set(grupo_rel("Uruguay", "Impulsor").nombre)
    cw = {p: D.rel(p).tipo_CW.value_counts() for p in PA}
    assert [p for p in PA if cw[p].idxmax() != "Primario final"] == ["Argentina"]
    cv = {p: grupo_rel(p, "Clave").sort_values("CV_atras") for p in PA}
    assert all("Electricidad" in set(cv[p].nombre.iloc[-3:]) for p in ("Argentina", "Colombia"))
    assert "Electricidad y gas" in set(cv["Brasil"].nombre.iloc[-3:])
    return capitulo("Eslabonamientos productivos y sectores más encadenados", "cap:enc") + rf"""
Decimos que un sector está encadenado cuando lo que hace mueve a otros. Puede ser hacia atrás, porque compra insumos a
proveedores domésticos, o hacia adelante, porque lo que produce lo usan otras actividades como insumo. La tipología de
Rasmussen cruza las dos direcciones y separa cuatro grupos (sección~\ref{{sec:tipologia}}).

\section{{La tipología de cada país}}\label{{sec:tipologia}}

En la tabla~\ref{{tab:tipologia}} contamos cuántas actividades caen en cada grupo y cuánto pesan. Entre
{min(r['n_tipo']['Clave'] for r in RES.values())} y {max(r['n_tipo']['Clave'] for r in RES.values())} actividades por país son
clave, y pesan entre {pc(min(r['pib_tipo']['Clave'] for r in RES.values()))} y {pc(max(r['pib_tipo']['Clave'] for r in RES.values()))}
del PIB. Los independientes son el grupo más grande en PIB en los cinco países
({extremos(lambda p: RES[p]['pib_tipo']['Independiente'], pc)}): comercio, Estado, vivienda, enseñanza y salud. No es
una rareza de estos países; es algo que suele verse en las matrices insumo-producto: lo que más pesa en el PIB vende
directamente a la demanda final.

{t1}

{figura('fig_tipologia', 'Peso de cada grupo de la tipología en el PIB y en las exportaciones (actividades relevantes)', 'fig:tipologia', 0.92)}

Donde los países sí se diferencian es en qué grupo lleva sus exportaciones. En Colombia, los sectores clave
(petróleo y gas, refinación, metalurgia) explican el {pc(RES['Colombia']['exp_tipo']['Clave'])} de las exportaciones. En
Argentina y Uruguay el grupo exportador son los impulsores, que allí son sobre todo agroindustria: aceites vegetales en
Argentina, carne vacuna y papel en Uruguay ({pc(RES['Argentina']['exp_tipo']['Impulsor'])} y
{pc(RES['Uruguay']['exp_tipo']['Impulsor'])} de las exportaciones). En México, el {pc(mx['exp_tipo']['Independiente'])} de las
exportaciones sale de actividades independientes: la manufactura exportadora compra buena parte de sus insumos afuera
y por eso, medida con la matriz doméstica, arrastra poco a la economía nacional.

\section{{El mapa de los encadenamientos}}

En la figura~\ref{{fig:enc}} ubicamos cada actividad según sus dos índices. El cuadrante de arriba a la derecha es el de los
sectores clave. En Argentina, Brasil, Colombia y México hay energía en ese cuadrante (electricidad, gas o refinación);
en Uruguay lo ocupan el agro y la agroindustria (cultivos, ganado, leche, silvicultura, madera). El agro también es
clave en Argentina (cultivos y cría de animales), Colombia (ganadería) y México (bovinos y avicultura), y en México lo son
además los corporativos y otros servicios a empresas. Las actividades grandes (círculos mayores) se concentran abajo a
la izquierda: son las independientes.

{figura('fig_encadenamientos', 'Encadenamientos hacia atrás (BL) y hacia adelante (FL, Ghosh) de cada actividad. El tamaño del círculo es su peso en el PIB', 'fig:enc')}

\section{{Los sectores más encadenados}}\label{{sec:masenc}}

En la tabla~\ref{{tab:masenc}} ordenamos los sectores clave por el promedio de sus dos índices. Son las actividades que
más transmiten al resto de la economía cualquier cambio en su demanda o en su oferta. Al compararlas entre países
encontramos tres rasgos que se repiten:

\begin{{itemize}}
\item \textbf{{La energía y los combustibles}} aparecen en cuatro de los cinco países (todos menos Uruguay), porque venden
a casi todas las actividades y compran mucho a otras (petróleo, gas, transporte, equipos).
\item \textbf{{Los insumos industriales}} (químicos, plásticos, metalurgia, papel, minerales no metálicos) son clave en
Argentina, Brasil, Colombia y México: compran a la cadena y le venden a la construcción y a la industria.
\item \textbf{{El agro}} es el núcleo de los sectores clave en Uruguay (cultivos, ganado, leche, silvicultura) y aparece
también en Argentina, Colombia y México: compra insumos y vende a la agroindustria.
\end{{itemize}}

{t2}

Los encadenamientos hacia atrás más altos son de la agroindustria (tabla~\ref{{tab:blfl}}): la carne en Argentina,
Brasil y México, el café elaborado y la carne en Colombia, la madera y los lácteos en Uruguay. Compran materia prima
agropecuaria, alimento para animales, envases, transporte y energía, y venden sobre todo a la demanda final; por eso
casi todas son impulsoras y no clave. Los encadenamientos hacia adelante más altos son de actividades que venden casi
todo como insumo, en general pequeñas: {lista(sorted({nom(fl1[p].nombre).lower() for p in PA}))}.

{t3}

\section{{Encadenamientos directos y dispersión}}

La clasificación de Chenery-Watanabe (tabla~\ref{{tab:cw}}) es más sencilla: mira solo las compras y ventas directas. En cuatro países
predominan las actividades «primarias finales», que compran poco y venden a la demanda final: son sobre todo los
servicios. En Argentina son algo más las «primarias intermedias» ({int(cw['Argentina']['Primario intermedio'])}, contra
{int(cw['Argentina']['Primario final'])}). México es el extremo ({int(cw['México']['Primario final'])} de {RES['México']['n_rel']}),
porque buena parte de su manufactura compra sus insumos afuera y, medida con la matriz doméstica, parece comprar poco.

{t4}

La dispersión del arrastre agrega un matiz útil. Un sector clave con dispersión alta concentra sus compras en pocos
proveedores: es el caso de la electricidad en Argentina, Brasil y Colombia, que compra sobre todo combustibles, de modo
que su arrastre es grande pero estrecho. Uno con dispersión baja lo reparte entre muchos, como los alimentos para
animales en Argentina o la molinería en Uruguay: un aumento de su demanda llega a más actividades.
"""


# ═══════════════════════════════════════════ 6. importados ═══════════════════════════════════════════

def cap_imp() -> str:
    filas = []
    for p in PA:
        r, R = RES[p], D.rel(p)
        filas.append(f"{p} & {pc(r['imp_ci'], 1)} & {pc(r['cont_imp'], 1)} & {pc(R.m_tot.median(), 1)} & "
                     + " & ".join(pc(pond(grupo_rel(p, q), 'm_tot', 'f'), 1) for q in GRUPOS) + " \\\\")
    t1 = tabla("Insumos importados por país y por grupo de la tipología", "tab:imp", "@{}lrrrrrrr@{}",
               "País & Imp./CI & Cont. imp. & Mediana & Clave & Impulsor & Base & Indep.", filas, size="footnotesize", sep=3.6,
               nota="Imp./CI: insumos importados sobre el consumo intermedio total. Cont. imp.: contenido importado total por "
                    "unidad de demanda final, ponderado por la demanda final (ecuación~\\ref{eq:importados}). Mediana: de las "
                    "actividades relevantes, sin ponderar. Columnas por grupo: contenido importado ponderado por la demanda final.")
    filas2 = []
    for p in PA:
        filas2.append(bloque(p, 6, str(RES[p]["anio"])))
        for _, r in D.rel(p).nlargest(6, "m_tot").iterrows():
            filas2.append(f" & {nom(r.nombre)} & {pc(r.m_dir)} & {pc(r.m_ci)} & {pc(r.m_tot)} & {r.grupo} \\\\")
        filas2.append("\\addlinespace[3pt]")
    t2 = ltabla("Las seis actividades con mayor contenido importado de cada país", "tab:imp_top", "@{}l P{6.6cm} r r r l@{}",
                " & Actividad & $z^{M}_j/x_j$ & Sobre CI & Total $\\mu_j$ & Tipología", filas2[:-1],
                nota="$z^{M}_j/x_j$: insumo importado por unidad producida. Sobre CI: parte importada del consumo intermedio de la "
                     "actividad. Total: contenido importado directo e indirecto por unidad de demanda final.")
    ig = {p: {q: pond(grupo_rel(p, q), "m_tot", "f") for q in GRUPOS} for p in PA}
    assert all(max(ig[p], key=ig[p].get) == "Clave" for p in PA)
    assert all(ig[p]["Independiente"] < ig[p]["Clave"] / 1.5 for p in PA)
    mx = RES["México"]
    assert mx["imp_ci"] > 2 * max(RES[p]["imp_ci"] for p in PA if p != "México")
    mxe = D.rel("México").nlargest(3, "peso_export")
    mxi = D.rel("México").nlargest(6, "m_tot")
    assert D.rel("Uruguay").nlargest(1, "m_tot").iloc[0].nombre == "Refinación del petróleo"
    return capitulo("Insumos importados", "cap:imp") + rf"""
Cuando una actividad compra insumos importados, parte del efecto de su demanda se va afuera. Por eso en las matrices
del proyecto registramos las importaciones intermedias aparte, y los multiplicadores miden solo lo que se produce dentro
del país. En este capítulo medimos cuánto pesa eso que se va.

\section{{El peso de los insumos importados}}

Los insumos importados son {extremos(lambda p: RES[p]['imp_ci'], lambda v: pc(v, 1))} del consumo intermedio
(tabla~\ref{{tab:imp}}). Medido por unidad de demanda final, con los insumos importados de toda la cadena, el contenido
importado va de {pc(min(RES[p]['cont_imp'] for p in PA), 1)} a {pc(max(RES[p]['cont_imp'] for p in PA), 1)}. México es el
caso extremo: el {pc(mx['imp_ci'])} de sus insumos intermedios es importado, más del doble que en cualquier otro país,
y sus tres principales exportaciones manufactureras llevan entre {pc(mxe.m_tot.min())} y {pc(mxe.m_tot.max())} de contenido
importado.

{t1}

Un resultado se repite en los cinco países: los sectores clave son el grupo que más importa. Compran mucho a la
cadena, y una parte de esa cadena está afuera (combustibles, químicos, equipos). Los independientes, que son sobre todo
servicios, importan bastante menos. Hay aquí una tensión interesante: el grupo que más arrastra a la economía doméstica
es también el que más se filtra hacia el exterior, y sus multiplicadores serían todavía mayores si importara menos.

{figura('fig_importados', 'Contenido importado total de cada actividad relevante. La línea es el promedio ponderado por la demanda final; el tamaño del círculo, el peso en el PIB', 'fig:imp', 0.95)}

\section{{Las actividades que más importan}}

En la tabla~\ref{{tab:imp_top}} están las seis actividades con mayor contenido importado de cada país. Son, sobre todo,
manufacturas de equipos (electrónica, vehículos, maquinaria), químicos y plásticos. En Uruguay encabeza la refinación,
que procesa crudo importado. En México la lista es de electrónica, equipo aeroespacial y equipo médico, con contenidos
importados de {pc(mxi.m_tot.min())} a {pc(mxi.m_tot.max())}: en buena parte son plantas que ensamblan componentes
importados para exportar.

{t2}
"""


# ═══════════════════════════════════════════ 7. sexo ═══════════════════════════════════════════

def cap_sexo() -> str:
    filas = []
    for p in PA:
        r = RES[p]
        rur = pc(r["rur_rem"], 1) if r["rur_rem"] is not None else "--"
        filas.append(f"{p} {r['anio']} & {pc(r['d1_vab'], 1)} & {pc(r['fem_rem'], 1)} & {rur} & {pc(r['fem_emp'], 1)} & "
                     f"{es(r['fem_rem'] / r['fem_emp'], 2)} \\\\")
    t1 = tabla("Remuneración de los asalariados por sexo y área", "tab:sexo", "@{}lrrrrr@{}",
               "País & D.1/VAB & Mujeres & Rural & Mujeres en el empleo & Cociente", filas, size="small",
               nota="Mujeres y Rural: parte en la remuneración de los asalariados de cuentas nacionales. Mujeres en el empleo: "
                    "parte en el empleo total de la matriz del mismo año (asalariados y no asalariados). Cociente: parte en la "
                    "remuneración sobre parte en el empleo. Argentina: la EPH cubre solo aglomerados urbanos.")
    filas2 = []
    for p in PA:
        R = D.rel(p)
        R = R[R.d1 > 0].copy()
        hi = R.nlargest(4, "fem_rem")
        lo = R.nsmallest(3, "fem_rem")
        filas2.append(bloque(p, 4, str(RES[p]["anio"])))
        for _, r in hi.iterrows():
            filas2.append(f" & {nom(r.nombre)} & {pc(r.fem_rem)} & {pc(r.d1 / R.d1.sum(), 1)} \\\\")
        filas2.append("\\cmidrule(l){2-4}")
        for _, r in lo.iterrows():
            filas2.append(f" & {nom(r.nombre)} & {pc(r.fem_rem)} & {pc(r.d1 / R.d1.sum(), 1)} \\\\")
        filas2.append("\\addlinespace[3pt]")
    t2 = ltabla("Actividades con mayor y menor parte de las mujeres en la remuneración", "tab:sexo_act", "@{}l P{8.4cm} r r@{}",
                " & Actividad & Mujeres & Parte en D.1", filas2[:-1],
                nota="Arriba, las cuatro actividades relevantes con mayor parte de las mujeres; abajo, las tres con menor parte. "
                     "Parte en D.1: peso de la actividad en la remuneración de los asalariados del país.")
    filas3 = []
    for p in PA:
        filas3.append(f"{p} & " + " & ".join(pc(fem_grupo(p, q)) for q in GRUPOS) + f" & {pc(RES[p]['fem_rem'])} \\\\")
    t3 = tabla("Parte de las mujeres en la remuneración, por grupo de la tipología", "tab:sexo_tipo", "@{}lrrrrr@{}",
               "País & Clave & Impulsor & Base & Independiente & Total", filas3, size="small")
    filas4 = []
    for p in PA:
        T = D.rel(p)
        h, m = ing_sexo(T, "Hombre"), ing_sexo(T, "Mujer")
        sh = m / (h + m)
        top = T.assign(sh=sh, m=m).nlargest(3, "m")
        filas4.append(f"{p} & {es(h.mean(), 3)} & {es(m.mean(), 3)} & {pc(m.mean() / (h.mean() + m.mean()))} & "
                      f"{'; '.join(nom(x) for x in top.nombre)} \\\\")
    t4 = tabla("Ingreso laboral generado por unidad de demanda final, por sexo (tipo I)", "tab:ing_sexo", "@{}lrrrP{6.6cm}@{}",
               "País & Hombres & Mujeres & Parte mujeres & Mayor ingreso de las mujeres por unidad de demanda", filas4,
               size="footnotesize", sep=3.6,
               nota="Remuneración de los asalariados de cada sexo generada en toda la economía por una unidad de demanda final, "
                    "promedio simple de las actividades relevantes: $(\\vect{W}_k\\diag{x}^{-1}\\mat{L})_j$.")
    menos = n_clave_fem()
    assert menos >= 4, menos
    mas = [p for p in PA if max(GRUPOS, key=lambda q: fem_grupo(p, q)) == "Independiente"]
    otro = [p for p in PA if p not in mas]
    assert otro == ["Colombia"] and max(GRUPOS, key=lambda q: fem_grupo("Colombia", q)) == "Impulsor"
    co = RES["Colombia"]
    assert co["fem_rem"] > co["fem_emp"]
    assert all(RES[p]["fem_rem"] < RES[p]["fem_emp"] for p in PA if p != "Colombia")
    sh = {p: ing_sexo(D.rel(p), "Mujer").mean() / (ing_sexo(D.rel(p), "Hombre").mean() + ing_sexo(D.rel(p), "Mujer").mean())
          for p in PA}
    top_m = {p: list(D.rel(p).assign(m=ing_sexo(D.rel(p), "Mujer")).nlargest(3, "m").nombre) for p in PA}
    assert all(t[0] == "Servicio doméstico" for t in top_m.values())
    return capitulo("Remuneraciones por sexo", "cap:sexo") + rf"""
La matriz insumo-producto trae una sola fila de remuneración de los asalariados por actividad. Abrirla por sexo nos
permite saber cuánto de lo que paga cada actividad llega a hombres y cuánto a mujeres. Para hacerlo combinamos dos
fuentes: la encuesta de hogares nos dice cómo se reparte el ingreso laboral dentro de cada actividad, y las cuentas
nacionales, cuánto paga la actividad en total.

\section{{Cómo abrimos la fila de remuneraciones}}

Sea $\pi_{{jk}}$ la parte del grupo de trabajadores $k$ (hombre o mujer, urbano o rural) en el ingreso laboral de los
asalariados de la actividad $j$, según la encuesta de empleo. Con ella abrimos la fila de remuneraciones $\vect{{d}}$ en
una matriz $\mat{{W}}$:
\begin{{equation}}
W_{{kj}} = d_j \, \pi_{{jk}}, \qquad \sum_k W_{{kj}} = d_j .
\label{{eq:sexo}}
\end{{equation}}
La encuesta solo reparte; el total de cada actividad es siempre el de las cuentas nacionales. Del lado de la encuesta
usamos el ingreso laboral del trabajo principal de los asalariados, con su factor de expansión, y llevamos la rama a la
actividad de la matriz con la regla de la sección~\ref{{sec:encuestas}}. Con $\mat{{W}}$ podemos ir un paso más allá y
calcular cuánto ingreso de cada sexo genera una unidad de demanda final de cada actividad, en toda la cadena:
\begin{{equation}}
\vect{{\omega}}_k\T = \vect{{W}}_k\,\diag{{x}}^{{-1}}\mat{{L}} ,
\label{{eq:ingsexo}}
\end{{equation}}
donde $\vect{{W}}_k$ es la fila del grupo $k$.

\section{{La parte de las mujeres en la remuneración}}

Las mujeres reciben {extremos(lambda p: RES[p]['fem_rem'], lambda v: pc(v, 1))} de la remuneración de los asalariados
(tabla~\ref{{tab:sexo}} y figura~\ref{{fig:sexo}}). En Argentina, Brasil, México y Uruguay su parte en la remuneración es
menor que su parte en el empleo: el cociente queda por debajo de uno. Colombia parece la excepción
({pc(co['fem_rem'], 1)} de la remuneración y {pc(co['fem_emp'], 1)} del empleo), pero hay que leerlo con cuidado, porque no
quiere decir que allí las mujeres ganen más que los hombres. El empleo de la matriz incluye a los trabajadores por
cuenta propia, que en Colombia son muchos y en su mayoría hombres, mientras que la remuneración solo cuenta
asalariados. Además, las asalariadas se concentran en actividades con salarios altos en las cuentas nacionales
(administración pública, enseñanza, salud, finanzas). Lo que vemos es, sobre todo, un efecto de composición.

El área rural recibe poco: {extremos(lambda p: RES[p]['rur_rem'], lambda v: pc(v, 1), CON_AREA)} de la remuneración en
los cuatro países con apertura por área. No sorprende, porque el trabajo rural es en buena parte por cuenta propia o
familiar y no entra en la remuneración de asalariados.

{t1}

{figura('fig_sexo', 'Reparto de la remuneración de los asalariados por sexo y área. Argentina: solo por sexo (la EPH cubre los aglomerados urbanos)', 'fig:sexo', 0.92)}

\section{{Las diferencias entre actividades}}

La parte de las mujeres cambia mucho de una actividad a otra (tabla~\ref{{tab:sexo_act}}). Es mayor en el servicio
doméstico, la enseñanza, la salud y los servicios sociales, y en la confección, y muy baja en la minería, el transporte,
la construcción, parte del agro y la industria pesada. Este patrón se refleja también en la tipología: en {CUANTOS[menos]} países
los sectores clave son el grupo que menos remuneración paga a mujeres ({extremos(lambda p: fem_grupo(p, 'Clave'), pc)}).
Los independientes, donde están la enseñanza, la salud y el comercio, son el grupo que más paga a mujeres en
{CUANTOS[len(mas)]} países; en Colombia lo son los impulsores (tabla~\ref{{tab:sexo_tipo}} y figura~\ref{{fig:brecha}}). Esto
tiene una lectura de política que vale la pena dejar explícita: impulsar a los sectores más encadenados genera, en su
efecto directo, empleo asalariado mayormente masculino.

{t2}

{t3}

{figura('fig_brecha', 'Parte de las mujeres en la remuneración de los asalariados, por grupo de la tipología', 'fig:brecha', 0.95)}

\section{{El ingreso de las mujeres por unidad de demanda}}

Con la ecuación~\eqref{{eq:ingsexo}} llevamos la apertura a toda la cadena: cuánta remuneración de cada sexo se genera
por una unidad de demanda final de cada actividad, contando también la que pagan sus proveedores
(tabla~\ref{{tab:ing_sexo}}). En promedio,
las mujeres reciben {extremos(lambda p: sh[p], pc)} del ingreso laboral que genera la demanda. En los cinco países, la
actividad que más ingreso de mujeres genera por unidad de demanda es el servicio doméstico, seguida de la enseñanza, la
salud y los servicios sociales.

{t4}
"""


# ═══════════════════════════════════════════ 8. deciles y RAS ═══════════════════════════════════════════

def etiqueta_grupo(g: str) -> str:
    return BR_CLASE.get(g, g)


def cap_deciles() -> str:
    filas = []
    for p in PA:
        r = RES[p]
        if p in D.SIN_GASTO:
            filas.append(f"{p} & 1 & 0 & -- & -- & -- \\\\")
            continue
        filas.append(f"{p} & {len(r['grupos'])} & {r['ras_it']} & ${r['ras_err']:.0e}$ & {pc(r['ras_pre'], 1)} & {pc(r['ras_mueve'], 1)} \\\\")
    filas = [re.sub(r"\$(\d)e-(\d+)\$", lambda m: f"${m.group(1)}\\cdot10^{{-{int(m.group(2))}}}$", f) for f in filas]
    t1 = tabla("Convergencia del RAS", "tab:ras", "@{}lrrrrr@{}",
               "País & Grupos & Iteraciones & Error final & Desvío inicial & Consumo reasignado", filas, size="small",
               nota="Error final: máxima diferencia relativa entre las sumas de la matriz balanceada y sus totales. Desvío inicial: "
                    "máxima diferencia relativa entre el gasto de un grupo en la estructura inicial $\\mat{C}^0$ y su total. Consumo "
                    "reasignado: parte del consumo de los hogares que el RAS mueve entre celdas, $\\tfrac12\\sum|C-C^0|/\\sum C$.")
    filas2 = []
    for p in ("Argentina", "Colombia", "México"):
        r = RES[p]
        g = D.A[D.KE[p]]["grupos"].set_index("grupo")
        lab = g.ingreso_laboral_cn / g.ingreso_laboral_cn.sum()
        filas2.append(f"{p} & {pc(r['c_grupo']['D1'], 1)} & {pc(r['c_grupo']['D5'], 1)} & {pc(r['c_grupo']['D10'], 1)} & "
                      f"{es(r['d10_d1'], 1)} & {pcs(lab['D1'])} & {pc(lab['D10'], 1)} & {es(r['apc']['D1'], 2)} & {es(r['apc']['D10'], 2)} \\\\")
    head = ("País & \\multicolumn{4}{c}{Consumo de los hogares} & \\multicolumn{2}{c}{Ingreso laboral} & \\multicolumn{2}{c}{Gasto/ingreso} \\\\ "
            "\\cmidrule(lr){2-5}\\cmidrule(lr){6-7}\\cmidrule(lr){8-9} & D1 & D5 & D10 & D10/D1 & D1 & D10 & D1 & D10")
    t2 = tabla("Consumo, ingreso laboral y propensión a consumir por decil", "tab:deciles", "@{}lrrrrrrrr@{}", head, filas2,
               size="footnotesize", sep=3.6,
               nota="Consumo: parte de cada decil en el consumo de los hogares de producción doméstica, después del RAS. Ingreso "
                    "laboral: parte de cada decil en la remuneración de los asalariados de cuentas nacionales, abierta con la "
                    "encuesta de empleo. Gasto/ingreso: propensión media a consumir de la encuesta de gasto.")
    br = RES["Brasil"]
    gbr = D.A["brasil"]["grupos"].set_index("grupo")
    filas3 = [f"{etiqueta_grupo(g)} & {miles(gbr.loc[g, 'hogares'] / 1e3)} & {pc(br['c_grupo'][g], 1)} & {es(gbr.loc[g, 'apc'], 2)} \\\\"
              for g in br["grupos"]]
    t3 = tabla("Brasil 2018: consumo y propensión a consumir por clase de ingreso familiar", "tab:brasil", "@{}lrrr@{}",
               "Ingreso familiar mensual (miles de R\\$) & Familias (miles) & Consumo & Gasto/ingreso", filas3, size="small",
               nota="Clases de rendimiento de la POF 2017-18. Consumo: parte de cada clase en el consumo de los hogares, después "
                    "del RAS.")
    ar, co, mx = RES["Argentina"], RES["Colombia"], RES["México"]
    assert co["apc"]["D1"] > 2
    assert all(np.all(np.diff([RES[p]["apc"][f"D{i}"] for i in range(1, 11)]) < 0) for p in DECIL)
    import actividad2_figuras as F
    comp = {p: F.composicion(p) for p in ("Argentina", "Brasil", "Colombia", "México")}
    alim_1 = {p: c.loc["alimentos"].iloc[0] for p, c in comp.items()}
    alim_10 = {p: c.loc["alimentos"].iloc[-1] for p, c in comp.items()}
    for cpt in ("salud", "educacion", "vehiculos", "combustible"):
        assert all(c.loc[cpt].iloc[-1] > c.loc[cpt].iloc[0] for c in comp.values()), cpt
    assert all(comp[p].loc["financiero"].iloc[-1] > 2 * comp[p].loc["financiero"].iloc[0] for p in ("Brasil", "Colombia"))
    lab_g = {p: (lambda g: g.ingreso_laboral_cn / g.ingreso_laboral_cn.sum())(D.A[D.KE[p]]["grupos"].set_index("grupo"))
             for p in DECIL}
    lab_co, lab_mx, lab_ar = lab_g["Colombia"], lab_g["México"], lab_g["Argentina"]
    for p in ("Colombia", "México"):
        assert lab_g[p]["D10"] > RES[p]["c_grupo"]["D10"] + 0.04 and lab_g[p]["D1"] < RES[p]["c_grupo"]["D1"]
    assert abs(lab_ar["D10"] - RES["Argentina"]["c_grupo"]["D10"]) < 0.02
    assert lab_co["D4"] > 3 * lab_co["D3"]
    return capitulo("Hogares por decil de ingreso", "cap:deciles") + rf"""
La matriz trae el consumo de los hogares en una sola columna. Al abrirla por decil de ingreso podemos ver qué compra
cada grupo de hogares y, más adelante, cuánta producción mueve el gasto de cada uno. El reto es que hay que combinar
dos fuentes que no coinciden: las cuentas nacionales dicen cuánto consumen los hogares de cada actividad, y las
encuestas de presupuesto familiar, cuánto gasta cada grupo y en qué. Para reconciliarlas usamos el RAS.

\section{{La estructura inicial}}

Sea $h_j$ el consumo de los hogares de producción doméstica de la actividad $j$ (ecuación~\eqref{{eq:hogares}}) y $g$ los
grupos de ingreso. A cada actividad le asignamos una categoría de gasto de la encuesta, $\kappa(j)$: alimentos,
vivienda, transporte, restaurantes, salud, educación\ldots{{}} En Colombia pudimos ir más al detalle: cada actividad toma
la distribución entre deciles de las clases de gasto de cuatro dígitos que corresponden a su producto. El comercio y las
actividades sin una categoría propia usan la estructura del gasto total. Con eso armamos una estructura inicial que
reparte el consumo de cada actividad como la encuesta reparte su categoría:
\begin{{equation}}
C^0_{{jg}} = h_j \, \frac{{Q_{{\kappa(j),g}}}}{{\sum_{{g'}} Q_{{\kappa(j),g'}}}} ,
\label{{eq:c0}}
\end{{equation}}
donde $Q_{{\kappa g}}$ es el gasto del grupo $g$ en la categoría $\kappa$ según la encuesta. Las filas de $\mat{{C}}^0$ ya suman
$h_j$, pero sus columnas no tienen por qué coincidir con lo que gasta cada grupo, porque la composición del gasto de la
encuesta y la de las cuentas nacionales son distintas. Ese desajuste es justamente lo que resuelve el balanceo.

\section{{El balanceo con RAS}}\label{{sec:ras}}

El total de cada grupo lo fijamos con la encuesta: repartimos el consumo de los hogares de cuentas nacionales entre los
grupos en proporción a su gasto total en la encuesta,
\begin{{equation}}
\theta_g = \sum_j h_j \cdot \frac{{\sum_\kappa Q_{{\kappa g}}}}{{\sum_{{\kappa,g'}} Q_{{\kappa g'}}}} .
\label{{eq:totales}}
\end{{equation}}
El RAS (Stone, 1961; Bacharach, 1970; Naciones Unidas, 2018, cap.~11) busca la matriz más parecida a $\mat{{C}}^0$, en
el sentido de la mínima información, que cumpla a la vez los totales de las filas y los de las columnas:
\begin{{equation}}
\mat{{C}} = \hat{{\vect{{r}}}}\,\mat{{C}}^0\,\hat{{\vect{{s}}}}, \qquad \mat{{C}}\vect{{\imath}} = \vect{{h}}, \qquad
\vect{{\imath}}\T\mat{{C}} = \vect{{\theta}}\T .
\label{{eq:ras}}
\end{{equation}}
El algoritmo alterna dos pasos hasta converger: ajusta las filas, $r_j \leftarrow h_j / \sum_g C_{{jg}}$, y luego las
columnas, $s_g \leftarrow \theta_g / \sum_j C_{{jg}}$. El resultado reparte bien los papeles: las cuentas nacionales fijan
cuánto se consume de cada actividad, la encuesta fija cuánto gasta cada grupo, y la estructura interna se conserva tanto
como permiten las dos restricciones.

{t1}

En la práctica el RAS convergió sin problemas, en {min(RES[p]['ras_it'] for p in PA if p not in D.SIN_GASTO)} a
{max(RES[p]['ras_it'] for p in PA)} iteraciones y con un error final menor que $10^{{-12}}$ (tabla~\ref{{tab:ras}}). El
ajuste que hizo es pequeño: antes del balanceo el gasto de un grupo se apartaba de su total a lo sumo un
{pc(max(RES[p]['ras_pre'] for p in PA), 1)}, y el RAS reasigna entre
{pc(min(RES[p]['ras_mueve'] for p in PA if p not in D.SIN_GASTO), 1)} y {pc(max(RES[p]['ras_mueve'] for p in PA), 1)} del
consumo. Colombia es donde más ajusta, porque su estructura inicial es la más fina y la composición del gasto de la ENPH
se aparta más de la de las cuentas nacionales. En Uruguay no hay encuesta de gasto disponible, así que sus hogares
quedan como un solo grupo y no hay nada que balancear.

\section{{Del consumo al ingreso}}

Para cerrar el modelo con los hogares (capítulo~\ref{{cap:mult}}) necesitamos saber también cuánto ingreso recibe cada
grupo y de qué actividades. Para eso usamos la propensión media a consumir de la encuesta, $apc_g$ = gasto / ingreso, y
la parte doméstica a precios básicos del consumo de los hogares, $\delta$:
\begin{{equation}}
Y_g = \frac{{\theta_g / \delta}}{{apc_g}}, \qquad c_{{jg}} = \frac{{C_{{jg}}}}{{Y_g}} .
\label{{eq:ingreso}}
\end{{equation}}
El ingreso laboral de cada grupo lo sacamos de la misma encuesta de empleo de la apertura por sexo: $P_{{gk}}$ es la parte del
ingreso laboral de los asalariados del grupo de trabajadores $k$ que va a hogares del decil $g$, y
\begin{{equation}}
V_{{gj}} = \frac{{1}}{{x_j}}\sum_k P_{{gk}}\, W_{{kj}}
\label{{eq:vgj}}
\end{{equation}}
es el ingreso laboral del decil $g$ por unidad producida por la actividad $j$. De esta forma la fila de pagos a los
trabajadores queda abierta a la vez por sexo y área (ecuación~\eqref{{eq:sexo}}) y por el decil del hogar que la recibe.

\section{{El consumo y el ingreso a lo largo de los deciles}}

Como era de esperar, el consumo crece con el ingreso (tabla~\ref{{tab:deciles}} y figura~\ref{{fig:deciles}}). El decil más rico consume
{es(ar['d10_d1'], 1)} veces lo que el más pobre en Argentina, {es(co['d10_d1'], 1)} en Colombia y {es(mx['d10_d1'], 1)} en
México. Lo que llama más la atención es que en Colombia y México la remuneración de los asalariados está más
concentrada que el consumo: el decil más rico
recibe el {pc(lab_co['D10'])} y el {pc(lab_mx['D10'])} de ella, y el más pobre apenas el {pcs(lab_co['D1'])} en Colombia y el
{pcs(lab_mx['D1'])} en México. En Colombia los deciles se ordenan por el ingreso total del hogar, y un solo salario suele
bastar para ubicar al hogar por encima de los tres primeros deciles, que viven sobre todo del trabajo por cuenta propia,
las transferencias y las ayudas: la parte de los asalariados salta de {pcs(lab_co['D3'])} en el tercer decil a
{pcs(lab_co['D4'])} en el cuarto. En Argentina, en cambio, la remuneración se reparte entre deciles de forma parecida al
consumo (el decil más rico recibe el {pc(lab_ar['D10'])}). La propensión media a consumir cae con el
ingreso en los tres países, decil a decil, y en el decil más pobre
el gasto supera al ingreso declarado ({es(ar['apc']['D1'], 2)} veces en Argentina, {es(co['apc']['D1'], 2)} en Colombia y
{es(mx['apc']['D1'], 2)} en México). Es un rasgo conocido de las encuestas de hogares, en el que se mezclan la
subdeclaración del ingreso, el gasto financiado con ahorro o deuda y las transferencias en especie.

{t2}

{figura('fig_deciles', 'Parte de cada decil en el consumo de los hogares (izquierda) y propensión media a consumir (derecha)', 'fig:deciles', 0.95)}

La composición del gasto también cambia con el ingreso (figura~\ref{{fig:composicion}}). Los alimentos son entre
{pc(min(alim_1.values()))} y {pc(max(alim_1.values()))} del consumo del grupo más pobre, y entre {pc(min(alim_10.values()))} y
{pc(max(alim_10.values()))} del consumo del más rico. A medida que sube el ingreso ganan peso la salud, la educación y el
transporte privado (vehículos y combustible) y, en Brasil y Colombia, los servicios financieros. Esta diferencia la
vamos a retomar en los multiplicadores, porque el gasto de los hogares pobres va a actividades con más contenido
doméstico.

{figura('fig_composicion', 'Composición del consumo de cada decil por categoría de gasto (Brasil: clases de ingreso familiar). El comercio son los márgenes comerciales del consumo, que en la matriz son producción de la actividad comercial', 'fig:composicion', 0.95)}

Brasil necesita una lectura aparte. Allí abrimos el consumo en las siete clases de rendimiento familiar que publica la
POF (tabla~\ref{{tab:brasil}}). Las clases no tienen el mismo número de familias, así que su parte en el consumo no se
compara con la de un decil. Su propensión a
consumir no cae con el ingreso: es menor en la clase más baja ({es(gbr.apc.iloc[0], 2)}) y en la más alta
({es(gbr.apc.iloc[-1], 2)}) que en las intermedias (hasta {es(gbr.apc.max(), 2)}). El gasto de cada clase viene de la POF y
el ingreso, de la PNAD Contínua; al ser dos encuestas distintas, su cociente no es una propensión en sentido estricto.
Por eso preferimos comparar a Brasil con los otros países por la composición del gasto y no por la propensión.

{t3}
"""


# ═══════════════════════════════════════════ 9. multiplicadores ═══════════════════════════════════════════

def cap_mult() -> str:
    filas = []
    for p in PA:
        r, R = RES[p], D.rel(p)
        filas.append(f"{p} & {n2(r['mI'])} & {n2(r['mI_med'])} & {n2(r['mI_min'])} & {n2(r['mI_max'])} & {n2(r['mdir'])} & "
                     f"{n2(r['mind'])} & {n2(r['gh'])} & {n2(R.mult_ghosh.max())} \\\\")
    head = ("País & \\multicolumn{6}{c}{Leontief (tipo I)} & \\multicolumn{2}{c}{Ghosh} \\\\ \\cmidrule(lr){2-7}\\cmidrule(lr){8-9} "
            "& Medio & Mediana & Mín. & Máx. & Directo & Indirecto & Medio & Máx.")
    t1 = tabla("Multiplicadores de producción de Leontief y de Ghosh", "tab:mult", "@{}lrrrrrrrr@{}", head, filas, size="small", sep=4.2,
               nota="Actividades relevantes. Directo: $\\sum_i A_{ij}$; indirecto: multiplicador $-$ 1 $-$ directo. Ghosh: "
                    "$\\sum_k G_{jk}$.")
    filas2 = []
    for p in PA:
        filas2.append(bloque(p, 7, str(RES[p]["anio"])))
        for _, r in D.rel(p).nlargest(6, "mult_I").iterrows():
            filas2.append(f" & {nom(r.nombre)} & {n2(r.mult_I)} & {n2(r.mult_directo)} & {n2(r.mult_indirecto)} & {n2(r.mult_II)} & {r.grupo} \\\\")
        filas2.append("\\addlinespace[3pt]")
    t2 = ltabla("Las seis actividades con mayor multiplicador de producción de cada país", "tab:mult_top",
                "@{}l P{6.0cm} r r r r l@{}", " & Actividad & Tipo I & Directo & Indirecto & Tipo II & Tipología", filas2[:-1])
    filas3 = []
    for p in PA:
        filas3.append(bloque(p, 5, str(RES[p]["anio"])))
        for _, r in D.rel(p).nlargest(5, "mult_ghosh").iterrows():
            filas3.append(f" & {nom(r.nombre)} & {n2(r.mult_ghosh)} & {n2(r.mult_I)} & {r.grupo} \\\\")
        filas3.append("\\addlinespace[3pt]")
    t3 = ltabla("Las cinco actividades con mayor multiplicador de Ghosh de cada país", "tab:ghosh_top", "@{}l P{7.4cm} r r l@{}",
                " & Actividad & Ghosh & Leontief & Tipología", filas3[:-1])
    filas4 = []
    for p in PA:
        r = RES[p]
        filas4.append(f"{p} & {n2(r['mI'])} & {n2(r['mII'])} & {n2(r['ind'])} & {pc(r['mII'] / r['mI'] - 1)} & {pc(r['d1_vab'])} & "
                      f"{es(r['ingI'], 3)} & {es(r['ingII'], 3)} & {es(r['radio'], 2)} \\\\")
    t4 = tabla("Multiplicadores tipo II: el efecto del gasto de los hogares", "tab:tipo2", "@{}lrrrrrrrr@{}",
               "País & Tipo I & Tipo II & Inducido & Aumento & D.1/VAB & Ingreso I & Ingreso II & Radio", filas4, size="footnotesize",
               sep=3.6,
               nota="Promedios de las actividades relevantes. Inducido: tipo II $-$ tipo I. Aumento: tipo II sobre tipo I. Ingreso: "
                    "remuneración de los asalariados generada en toda la economía por unidad de demanda final. Radio: radio "
                    "espectral de $\\mat{A}^*$. Uruguay: un solo grupo de hogares con propensión a consumir igual a uno, por lo que su "
                    "tipo II es un techo.")
    filas5 = []
    for p in ("Argentina", "Colombia", "México"):
        g = D.A[D.KE[p]]["grupos"].set_index("grupo")
        K = D.A[D.KE[p]]["Kmiy"]
        filas5.append(f"{p} & " + " & ".join(es(g.mult_prod_ingreso[d], 2) for d in ("D1", "D3", "D5", "D7", "D10")) +
                      f" & {es(K['D1'].sum(), 2)} & {es(K['D10'].sum(), 2)} \\\\")
    head5 = ("País & \\multicolumn{5}{c}{Producción por unidad de ingreso del decil} & \\multicolumn{2}{c}{Ingreso total (Miyazawa)} "
             "\\\\ \\cmidrule(lr){2-6}\\cmidrule(lr){7-8} & D1 & D3 & D5 & D7 & D10 & D1 & D10")
    t5 = tabla("Lo que genera una unidad de ingreso de cada decil al gastarse", "tab:miyazawa", "@{}lrrrrrrr@{}", head5, filas5,
               size="small",
               nota="Producción: $\\sum_i (\\mat{L}^*_{12})_{ig}$. Ingreso total: suma de la columna $g$ de la matriz multiplicadora "
                    "de Miyazawa $\\mat{L}^*_{22}$, el ingreso laboral de todos los deciles (incluida la unidad inicial) que genera una "
                    "unidad de ingreso del decil $g$.")
    mII = orden(lambda p: RES[p]["mII"] / RES[p]["mI"] - 1)
    assert mII[-1][0] == "Brasil" and mII[0][0] == "México"
    rhos = {p: D.rel(p)[["mult_I", "mult_ghosh"]].corr(method="spearman").iloc[0, 1] for p in PA}
    assert max(rhos.values()) < 0.3
    assert [p for p, _ in orden(lambda p: RES[p]["mI"])] == ["México", "Uruguay", "Colombia", "Argentina", "Brasil"]
    assert all(RES[p]["mdir"] > RES[p]["mind"] for p in PA)
    assert [p for p in PA if D.rel(p).mult_ghosh.max() > 3] == ["Argentina", "Brasil", "Uruguay"]
    ind = [p for p, _ in orden(lambda p: RES[p]["ind"])]
    d1o = [p for p, _ in orden(lambda p: RES[p]["d1_vab"])]
    assert ind[:2] == d1o[:2] == ["México", "Colombia"] and set(ind[2:]) == set(d1o[2:])
    gr = {p: D.A[D.KE[p]]["grupos"].set_index("grupo") for p in DECIL}
    gbr = D.A["brasil"]["grupos"].set_index("grupo")
    assert gbr.mult_prod_ingreso.idxmax() == gbr.apc.idxmax()
    assert all(np.all(np.diff(gr[p].mult_prod_ingreso.to_numpy()) < 0) for p in DECIL)
    kmi = {p: D.A[D.KE[p]]["Kmiy"].sum() for p in DECIL}
    assert all(kmi[p]["D1"] > kmi[p]["D10"] for p in DECIL)
    return capitulo("Efectos multiplicadores de Leontief y de Ghosh", "cap:mult") + rf"""
Los multiplicadores son el centro del análisis insumo-producto: dicen cuánto cambia la producción de
toda la economía cuando cambia la demanda o la oferta de una actividad. El de Leontief lo mira desde la demanda, como
lo que hay que producir en toda la cadena para entregar una unidad a la demanda final. El de Ghosh lo mira desde la
oferta, como la producción aguas abajo que habilita una unidad de insumo primario.

\section{{Leontief: el multiplicador de la demanda}}

El multiplicador de producción tipo I de la actividad $j$ es la suma de la columna de $\mat{{L}}$. Nos resulta útil
descomponerlo en tres partes:
\begin{{equation}}
\sum_i L_{{ij}} = \underbrace{{1}}_{{\text{{inicial}}}} + \underbrace{{\sum_i A_{{ij}}}}_{{\text{{directo}}}} +
\underbrace{{\Bigl(\sum_i L_{{ij}} - 1 - \sum_i A_{{ij}}\Bigr)}}_{{\text{{indirecto}}}} .
\label{{eq:multI}}
\end{{equation}}
La unidad inicial es la propia entrega a la demanda final; el efecto directo, lo que la actividad compra a sus
proveedores domésticos; el indirecto, lo que esos proveedores compran a los suyos, y así sucesivamente.

Una unidad de demanda final mueve en promedio {extremos(lambda p: RES[p]['mI'])} unidades de producción
(tabla~\ref{{tab:mult}}). El orden refleja qué tan profundas son las cadenas domésticas. Brasil y Argentina, economías
grandes y diversificadas, compran más dentro del país. México, que importa buena parte de sus insumos, tiene el
multiplicador más bajo y el efecto indirecto más corto ({n2(RES['México']['mind'])}, frente a
{n2(min(RES[p]['mind'] for p in PA if p != 'México'))} a {n2(max(RES[p]['mind'] for p in PA))} en los demás). En los cinco
países el efecto directo es mayor que el indirecto, lo que significa que la mayor parte del arrastre ocurre en el
primer anillo de proveedores.

{t1}

En la tabla~\ref{{tab:mult_top}} están las actividades con mayor multiplicador. Son, otra vez, la agroindustria (carne,
lácteos, café elaborado, azúcar, molinería, madera), la refinación y algunas manufacturas que compran mucho a la cadena
doméstica. Su multiplicador ronda o supera 2: por cada unidad que venden a la demanda final, la economía produce cerca
de dos o más.

{t2}

\section{{Ghosh: el multiplicador de la oferta}}

El multiplicador de Ghosh de la actividad $j$ es la suma de la fila de $\mat{{G}}$, $\sum_k G_{{jk}}$: la producción de toda la
economía que habilita una unidad de insumo primario (trabajo, capital, importaciones) en $j$, si su producción se
distribuye entre los compradores con los coeficientes de la matriz. Como modelo causal de cantidades es poco plausible
(Oosterhaven, 1988), y Dietzenbacher (1997) lo reinterpreta como un modelo de precios. Nosotros lo leemos como una
medida de qué tan aguas arriba está la actividad, es decir, de cuánto de la economía depende de lo que ella provee.

Los multiplicadores de Ghosh van, en promedio, {extremos(lambda p: RES[p]['gh'])}, con máximos por encima de 3 en
Argentina, Brasil y Uruguay (tabla~\ref{{tab:ghosh_top}}). Encabezan las actividades que venden casi todo como insumo: los
servicios petroleros y los químicos y plásticos básicos en Argentina; la televisión y el cine y los químicos en Brasil; el
almacenamiento y los minerales metalíferos en Colombia; los corporativos y los minerales no metálicos en México; los
cultivos, los alimentos para animales y la silvicultura en Uruguay. Al cruzar los dos multiplicadores en la
figura~\ref{{fig:lg}} encontramos una correlación de rangos baja en los cinco países ({extremos(lambda p: rhos[p])}). Las
actividades que más arrastran desde la demanda no son las que más sostienen desde la oferta, y por eso, si se quiere
identificar sectores estratégicos, hacen falta las dos miradas. Es justamente lo que hace la tipología.

{figura('fig_leontief_ghosh', 'Multiplicador de Leontief frente al de Ghosh por actividad. $\\rho$: correlación de rangos de Spearman', 'fig:lg', 0.98)}

{t3}

\section{{Tipo II: los hogares dentro del modelo}}

El multiplicador tipo I deja por fuera un efecto importante: los salarios que paga la cadena se gastan, y ese gasto
vuelve a pedir producción. El modelo tipo II lo incorpora cerrando la matriz con las filas de ingreso laboral de los grupos de hogares
(ecuación~\eqref{{eq:vgj}}) y sus columnas de consumo por unidad de ingreso (ecuación~\eqref{{eq:ingreso}}), como propone
Miyazawa (1976):
\begin{{equation}}
\mat{{A}}^* = \begin{{bmatrix}} \mat{{A}} & \mat{{c}} \\ \mat{{V}} & \mat{{0}} \end{{bmatrix}}, \qquad
\mat{{L}}^* = (\mat{{I}} - \mat{{A}}^*)^{{-1}} = \begin{{bmatrix}} \mat{{L}}^*_{{11}} & \mat{{L}}^*_{{12}} \\ \mat{{L}}^*_{{21}} & \mat{{L}}^*_{{22}} \end{{bmatrix}} .
\label{{eq:miyazawa}}
\end{{equation}}
\begin{{itemize}}
\item \textbf{{Multiplicador de producción tipo II}}: la suma de la columna $j$ de $\mat{{L}}^*_{{11}}$. El \textbf{{efecto
inducido}} es tipo II $-$ tipo I.
\item \textbf{{Ingreso laboral tipo II}}: la suma de la columna $j$ de $\mat{{L}}^*_{{21}}$; cada fila, el ingreso de un decil.
\item \textbf{{Producción por unidad de ingreso del decil $g$}}: la suma de la columna $g$ de $\mat{{L}}^*_{{12}}$.
\item \textbf{{Multiplicador del ingreso entre grupos}}: $\mat{{L}}^*_{{22}}$, la matriz de Miyazawa, que dice cuánto ingreso
recibe cada decil cuando otro recibe una unidad y la gasta.
\end{{itemize}}

Dentro del modelo solo metimos la remuneración de los asalariados; el ingreso mixto y el excedente quedan fuera. El
radio espectral de $\mat{{A}}^*$ va de {es(min(RES[p]['radio'] for p in PA), 2)} a {es(max(RES[p]['radio'] for p in PA), 2)},
lo que confirma que el modelo ampliado está bien definido en los cinco países. Hay que leer el tipo II como un techo,
porque supone que el ingreso adicional se gasta con la propensión media y sin restricciones de capacidad.

Con los hogares dentro, el multiplicador medio sube entre {pc(mII[0][1])} ({mII[0][0]}) y {pc(mII[-1][1])} ({mII[-1][0]})
(tabla~\ref{{tab:tipo2}} y figura~\ref{{fig:mult}}). Aquí aparece lo que anticipamos en el capítulo de datos: el efecto
inducido es mayor donde la remuneración pesa más en el valor agregado (Brasil, Uruguay, Argentina) y menor donde pesa
poco (México, Colombia). En estos dos países una parte grande del ingreso que genera la producción es ingreso mixto y
excedente, que el modelo no hace volver al consumo.

{t4}

{figura('fig_multiplicadores', 'Descomposición del multiplicador medio de producción: efecto inicial, directo, indirecto e inducido por el consumo de los hogares', 'fig:mult', 0.95)}

\section{{El ingreso de cada decil}}

La tabla~\ref{{tab:miyazawa}} y la figura~\ref{{fig:ingreso}} muestran cuánta producción genera una unidad de ingreso de
cada decil cuando se gasta. En Argentina, Colombia y México la producción por unidad de ingreso cae decil a decil. La
razón es intuitiva: los hogares pobres gastan una parte mayor de su ingreso y lo gastan en bienes con más contenido
doméstico, mientras que los ricos ahorran más y compran más bienes importados. Un valor merece una advertencia: en
Colombia el decil más pobre genera {es(gr['Colombia'].mult_prod_ingreso.iloc[0], 2)} unidades de producción por unidad de
ingreso porque su gasto declarado supera su ingreso. Eso refleja la propensión de la encuesta, no una propiedad de la
economía, y hay que leerlo con cuidado. En Brasil el resultado sigue a su
propensión a consumir por clase (capítulo~\ref{{cap:deciles}}): una unidad de ingreso genera {es(gbr.mult_prod_ingreso.max(), 2)}
unidades de producción en la clase intermedia que más gasta, frente a {es(gbr.mult_prod_ingreso.iloc[0], 2)} en la clase más
baja y {es(gbr.mult_prod_ingreso.iloc[-1], 2)} en la más alta.

{t5}

{figura('fig_ingreso_grupo', 'Producción que genera una unidad de ingreso de cada decil al gastarse', 'fig:ingreso', 0.85)}

La matriz de Miyazawa resume cómo dependen unos grupos de otros, y deja un resultado que nos parece de los más
relevantes del informe. Una unidad de ingreso que recibe el decil más pobre, al
gastarse, termina generando más ingreso laboral en el conjunto de los deciles que una unidad que recibe el más rico:
{es(kmi['Argentina']['D1'], 2)} frente a {es(kmi['Argentina']['D10'], 2)} en Argentina, {es(kmi['Colombia']['D1'], 2)} frente a
{es(kmi['Colombia']['D10'], 2)} en Colombia y {es(kmi['México']['D1'], 2)} frente a {es(kmi['México']['D10'], 2)} en México
(contando la unidad inicial). Por esta vía, lo que se redistribuye hacia los deciles bajos tiene un efecto
multiplicador mayor sobre la producción y el ingreso.
"""


# ═══════════════════════════════════════════ 10. empleo ═══════════════════════════════════════════

def motivo(r) -> str:
    return "Clave y empleo" if r.clave and r.top_empleo else "Clave" if r.clave else "Empleo"


def cap_empleo() -> str:
    filas = []
    for p in PA:
        e = D.EMP[p]
        pr = e[e.prioritario]
        filas.append(f"{p} {D.FOCO[p]} & {int(pr.clave.sum())} & {int(pr.top_empleo.sum())} & {int((pr.clave & pr.top_empleo).sum())} & "
                     f"{len(pr)} & {pc(pr.empleo.sum() / e.empleo.sum())} \\\\")
    t1 = tabla("Sectores prioritarios por país (año foco del empleo)", "tab:prio", "@{}lrrrrr@{}",
               "País & Clave & Más empleo & Ambos & Prioritarios & Parte del empleo", filas, size="small",
               nota="Clave: $BL>1$ y $FL>1$, con $FL$ medido por la fila de $\\mat{L}$ en la matriz del año foco. Más empleo: entre "
                    "las diez de mayor requerimiento total de empleo $e_j$. Se excluye el servicio doméstico, que no es un sector "
                    "de política.")
    filas2 = []
    for p in PA:
        f, t = D.escala_l(p)
        e = D.EMP[p]
        pr = e[e.prioritario].sort_values("e_total", ascending=False)
        filas2.append(bloque(p, 9, f"{D.FOCO[p]} ($l$ y $e$ por {t} de {D.MONEDA[p]})"))
        for _, r in pr.iterrows():
            filas2.append(f" & {nom(r.nombre)} & {motivo(r)} & {miles(r.empleo / 1e3)} & {es(r.l_directo * f, 1)} & {es(r.e_total * f, 1)} & "
                          f"{n2(r.multiplicador)} & {pc(r.mujeres)} & {pc(r.asalariados)} \\\\")
        filas2.append("\\addlinespace[3pt]")
    t2 = ltabla("Los sectores prioritarios de cada país, por requerimiento total de empleo", "tab:prio_lista",
                "@{}l P{4.9cm} l r r r r r r@{}", " & Actividad & Motivo & Empleo (miles) & $l_j$ & $e_j$ & Mult. & Mujeres & Asalar.",
                filas2[:-1], size="footnotesize", sep=3.2,
                nota="$l_j$: empleo directo por unidad producida; $e_j$: empleo de toda la economía por unidad de demanda final; Mult.: "
                     "$e_j/l_j$. Empleo en la unidad de cada país: puestos (Argentina, México), ocupaciones (Brasil), trabajos "
                     "equivalentes a tiempo completo (Colombia) y personas (Uruguay).")
    filas3 = []
    for p in PA:
        a, b = perfil_emp(p, True), perfil_emp(p, False)
        for et, v in (("Prioritarios", a), ("Resto", b)):
            filas3.append(f"{p if et == 'Prioritarios' else ''} & {et} & {mill(v['E'])} & {pc(v['mujeres'], 1)} & {pc(v['asalariados'], 1)} & "
                          f"{pc(v['nivel_alta'], 1)} & {pc(v['nivel_media'], 1)} & {pc(v['nivel_baja'], 1)} \\\\")
        filas3.append("\\addlinespace[2pt]")
    t3 = tabla("Perfil del empleo: sectores prioritarios frente al resto (año foco)", "tab:perfil", "@{}llrrrrrr@{}",
               "País & Grupo & Empleo (M) & Mujeres & Asalariados & Calif. alta & Media & Baja", filas3[:-1], size="footnotesize",
               nota="Calificación armonizada: alta = directivos, profesionales y técnicos; media = administrativos, servicios, "
                    "ventas, agro calificado, oficios y operadores; baja = ocupaciones elementales.")
    filas4 = []
    for p in PA:
        f, t = D.escala_l(p)
        s = D.foco_sec(p)
        s = s[(s.E > 0) & (s.x / s.x.sum() >= 0.002)]
        top = s.nlargest(6, "l")
        filas4.append(bloque(p, 6, f"{D.FOCO[p]} (por {t} de {D.MONEDA[p]})"))
        for _, r in top.iterrows():
            filas4.append(f" & {nom(r.nombre)} & {miles(r.E / 1e3)} & {es(r.l * f, 1)} & {es(r.e * f, 1)} & {n2(r.m)} \\\\")
        filas4.append(f" & \\textit{{Mediana de las actividades}} & & {es(s.l.median() * f, 1)} & {es(s.e.median() * f, 1)} & {n2(s.m.median())} \\\\")
        filas4.append("\\addlinespace[3pt]")
    t4 = ltabla("Vector de requerimientos directos de empleo: las seis actividades más intensivas en trabajo", "tab:ldir",
                "@{}l P{6.6cm} r r r r@{}", " & Actividad & Empleo (miles) & $l_j$ & $e_j$ & Mult.", filas4[:-1], size="footnotesize",
                nota="Actividades con al menos 0,2\\,\\% de la producción. $l_j = E_j/x_j$ es el vector de requerimientos directos; $e_j$, el "
                     "requerimiento total.")
    # ejemplo y aportes de Colombia 2023
    s = D.foco_sec("Colombia")
    ed = s.set_index("codigo").loc["067"]
    assert abs(ed.m - 1.54) < 0.006, ed.m
    s = s.assign(part=s.E / s.E.sum(), ap=s.E / s.E.sum() * s.m)
    top = s.nlargest(6, "ap")
    resto = s.drop(top.index)
    filas5 = [f"{nom(r.nombre)} & {pc(r.part, 1)} & {n2(r.m)} & {es(r.ap, 3)} \\\\" for _, r in top.iterrows()]
    filas5.append(f"\\textit{{Resto ({len(resto)} sectores)}} & {pc(resto.part.sum(), 1)} & {n2(resto.ap.sum() / resto.part.sum())} & "
                  f"{es(resto.ap.sum(), 3)} \\\\ \\midrule")
    filas5.append(f"\\textbf{{Colombia 2023}} & 100\\,\\% & & \\textbf{{{es(s.ap.sum(), 3)}}} \\\\")
    t5 = tabla("Colombia 2023: cómo se suma el multiplicador del país", "tab:aporte", "@{}P{8.4cm}rrr@{}",
               "Sector & Parte del empleo & Multiplicador & Aporte", filas5, size="small",
               nota="Aporte = parte en el empleo $\\times$ multiplicador. La columna suma el multiplicador del país.")
    filas6 = []
    for p in PA:
        f = foco(p)
        filas6.append(f"{p} & {D.FOCO[p]} & {tx(D.UNIDAD[p])} & {mill(f.den)} & {mill(f.num)} & \\textbf{{{n2(f.M)}}} & {n2(f.M - 1)} \\\\")
    t6 = tabla("Multiplicador de empleo de cada país: denominador, numerador y resultado (año foco)", "tab:multpais",
               "@{}llrrrrr@{}", "País & Año & Unidad & Denominador (M) & Numerador (M) & Multiplicador & En la cadena", filas6,
               size="footnotesize", sep=4.4,
               nota="Denominador: empleo directo total, $\\sum_j E_j$. Numerador: $\\sum_j E_j m_j$. En la cadena: empleos en los "
                    "proveedores por cada empleo directo.")
    filas7 = []
    for p in PA:
        d = D.PMULT[D.PMULT.pais == p]
        for k, (_, r) in enumerate(d.iterrows()):
            b = "\\textbf" if r.anio == D.FOCO[p] else ""
            fila = f"{p if k == 0 else ''} & {b}{{{int(r.anio)}}} & {mill(r.den)} & {mill(r.num)} & {b}{{{n2(r.M)}}} & {int(r.prio)} \\\\"
            filas7.append(fila)
        filas7.append("\\addlinespace[2pt]")
    t7 = ltabla("Multiplicador de empleo por país y año (35 país-año)", "tab:mult35", "@{}llrrrr@{}",
                "País & Año & Denominador (M) & Numerador (M) & Multiplicador & Prioritarios", filas7[:-1], size="small",
                nota="En negrita, el año foco de cada país. En millones, en la unidad de empleo de cada país.")
    filas8 = []
    for p in PA:
        R = D.rel(p)
        R = R[R.empleo_I > 0]
        filas8.append(f"{p} {RES[p]['anio']} & {n2(RES[p]['mult_emp_todas'])} & {pc((R.empleo_II / R.empleo_I).mean() - 1)} \\\\")
    t8 = tabla("Empleo tipo II: el efecto del gasto de los hogares (año del análisis estructural)", "tab:emp2", "@{}lrr@{}",
               "País & Multiplicador de empleo tipo I & Aumento con el tipo II", filas8, size="small",
               nota="Aumento: promedio de las actividades relevantes del cociente entre el requerimiento total de empleo tipo II, "
                    "$\\vect{l}\\T\\mat{L}^*_{11}$, y el tipo I, $\\vect{l}\\T\\mat{L}$.")
    co = foco("Colombia")
    f, t = D.escala_l("Colombia")
    assert top.iloc[0].nombre == "Comercio" and abs(s.ap.sum() - co.M) < 1e-9
    amb = {p: int((D.EMP[p].clave & D.EMP[p].top_empleo).sum()) for p in PA}
    assert [p for p in PA if amb[p]] == ["México"]
    ambos_mx = amb["México"]
    pf = {p: (perfil_emp(p, True), perfil_emp(p, False)) for p in PA}
    assert all(a["mujeres"] < b["mujeres"] and a["asalariados"] < b["asalariados"] for a, b in pf.values())
    assert [p for p in PA if pf[p][0]["nivel_alta"] >= pf[p][1]["nivel_alta"]] == ["Argentina"]
    oc = {p: [D.corta_ocup(n) for n in D.OCU[p].nlargest(3, "prio").nombre] for p in PA}
    assert oc["Colombia"][:3] == ["Vendedores", "Conductores y operadores de equipo móvil", "Limpiadores y asistentes"], oc
    assert oc["México"][0] == "Actividades elementales y de apoyo" and oc["Uruguay"][0] == "Agricultores calificados", oc
    ld = {p: D.foco_sec(p).pipe(lambda s: s[(s.E > 0) & (s.x / s.x.sum() >= 0.002)]).nlargest(1, "l").nombre.iloc[0] for p in PA}
    assert set(ld.values()) == {"Servicio doméstico"}, ld
    pm = {p: D.PMULT[D.PMULT.pais == p].M.to_numpy() for p in PA}
    ar = D.PMULT[(D.PMULT.pais == "Argentina") & (D.PMULT.anio >= 2018)].M.to_numpy()
    assert np.all(np.diff(ar) > 0)
    assert min(pm["Colombia"].min(), pm["Brasil"].min()) > max(pm["México"].max(), pm["Uruguay"].max(), pm["Argentina"].max())
    return capitulo("Multiplicador del empleo", "cap:empleo") + rf"""
El multiplicador del empleo responde a una pregunta muy concreta: por cada empleo directo de un sector que vende a la
demanda final, ¿cuántos empleos hay en toda la economía? Lo trabajamos en los tres pasos que pide la actividad: primero
miramos las ocupaciones de los sectores prioritarios con las encuestas de empleo, después calculamos el vector de
requerimientos directos de empleo y al final el multiplicador. En este capítulo usamos el año foco del empleo de cada
país (capítulo~\ref{{cap:alcance}}).

\section{{Los sectores prioritarios}}\label{{sec:prio}}

Para definir los sectores prioritarios combinamos dos criterios entre las actividades con al menos 0,2\,\% de la
producción. Por un lado, los sectores clave de Rasmussen ($BL>1$ y $FL>1$), que son los más encadenados; por otro, las
diez actividades con mayor requerimiento total de empleo $e_j$, que son las que más empleo mueven por unidad de demanda
final. Dejamos fuera el servicio doméstico, que no es un sector de política. En la tabla~\ref{{tab:prio}} contamos los
prioritarios de cada país, y en la tabla~\ref{{tab:prio_lista}} los listamos con su empleo y su perfil laboral.

Hay dos diferencias con la tipología del capítulo~\ref{{cap:enc}} que conviene aclarar. Aquí la matriz es la del año
foco del empleo, y el encadenamiento hacia adelante se mide con la fila de la inversa de Leontief, como en el cálculo
del multiplicador de empleo del proyecto. Por eso el número de sectores clave de la tabla~\ref{{tab:prio}} no coincide
con el de la tabla~\ref{{tab:tipologia}}.

{t1}

Lo interesante es que los dos criterios casi no se superponen. Los sectores clave son intensivos en capital y emplean
poco por unidad producida, mientras que los de mayor requerimiento de empleo son el agro, la confección y los muebles,
la reparación, los restaurantes, la enseñanza y los servicios personales. Solo en México hay actividades que cumplen
ambos criterios, y son {CUANTOS[ambos_mx]}. Juntos, los prioritarios reúnen
{extremos(lambda p: D.EMP[p][D.EMP[p].prioritario].empleo.sum() / D.EMP[p].empleo.sum(), pc)} del empleo.

{t2}

\section{{Las ocupaciones de los sectores prioritarios}}\label{{sec:ocup}}

Cada encuesta de empleo clasifica la ocupación de cada persona: la CIUO-08 en Brasil, Colombia y Uruguay (subgrupo
principal, dos dígitos), el SINCO 2011 en México (división, un dígito) y el CNO-2001 en Argentina (carácter ocupacional).
Abrimos el empleo de cada actividad por ocupación con la estructura de la encuesta, igual que hicimos con el sexo:
\begin{{equation}}
E_{{oj}} = E_j\, \pi_{{jo}}, \qquad \sum_o E_{{oj}} = E_j ,
\label{{eq:ocup}}
\end{{equation}}
con $\pi_{{jo}}$ la parte de la ocupación $o$ en los ocupados de la actividad $j$ según la encuesta. Al sumar sobre los
sectores prioritarios y sobre el resto obtenemos la estructura ocupacional de cada grupo (figura~\ref{{fig:ocup}}).

{figura('fig_ocupaciones', 'Las seis ocupaciones con más empleo en los sectores prioritarios: parte en el empleo de los prioritarios y del resto de la economía', 'fig:ocup')}

En los sectores prioritarios dominan las ocupaciones de los sectores que más empleo mueven, y pesan en ellos varias
veces más que en el resto de la economía:

\begin{{itemize}}
\item \textbf{{Argentina}}: ocupaciones de la construcción y la infraestructura y de la educación (cada una, cerca de la sexta
parte del empleo de los prioritarios), seguidas de la producción industrial y artesanal, el transporte y la gastronomía.
\item \textbf{{Brasil}}: trabajadores de los servicios personales, agricultores calificados, conductores y peones
agropecuarios.
\item \textbf{{Colombia}}: vendedores (más de la quinta parte), conductores y limpiadores.
\item \textbf{{México}}: actividades elementales y de apoyo (casi la tercera parte), trabajadores agropecuarios y de los
servicios personales.
\item \textbf{{Uruguay}}: agricultores calificados, trabajadores de los servicios personales y peones agropecuarios.
\end{{itemize}}

El perfil del empleo confirma este patrón (tabla~\ref{{tab:perfil}}): en los cinco países los prioritarios tienen menos
mujeres y menos asalariados que el resto. Es, en buena parte, el empleo del agro, el transporte, la construcción y los
servicios personales, con mucho trabajo por cuenta propia. Salvo en Argentina, donde la enseñanza está entre los
prioritarios, tienen además menos ocupaciones de calificación alta. Para nosotros esto deja un mensaje claro: una
política sobre los sectores prioritarios llega a trabajadores con menos protección laboral que el promedio, y vale la
pena acompañarla de medidas que lleguen también a las mujeres.

{t3}

\section{{El vector de requerimientos directos de empleo}}\label{{sec:ldir}}

El vector de requerimientos directos es el empleo de cada actividad por unidad producida:
\begin{{equation}}
l_j = \frac{{E_j}}{{x_j}} .
\label{{eq:ldir}}
\end{{equation}}
Está en empleos por unidad de moneda corriente del año, así que sirve para comparar actividades de un mismo país, no
países entre sí. En la tabla~\ref{{tab:ldir}} están las seis actividades más intensivas en trabajo de cada país. El
servicio doméstico encabeza la lista en los cinco. Le siguen el agro (ganadería y producción forestal en Brasil, café en Colombia,
cultivos en México, hortalizas y frutales en Uruguay), los servicios personales y de reparación, la confección y los
muebles y, en Argentina, la enseñanza, con requerimientos varias veces mayores que la mediana. En las actividades
intensivas en capital (petróleo, refinación, electricidad) el requerimiento directo es mínimo.

{t4}

\section{{El cálculo del multiplicador}}\label{{sec:multemp}}

Con el vector de requerimientos directos y la inversa de Leontief, el requerimiento total de empleo de la actividad $j$
es el empleo de toda la economía por unidad de su demanda final, y el multiplicador es el cociente entre los dos:
\begin{{equation}}
e_j = \sum_i l_i\, L_{{ij}}, \qquad m_j = \frac{{e_j}}{{l_j}}, \qquad m_j - 1 = \frac{{e_j - l_j}}{{l_j}} .
\label{{eq:multemp}}
\end{{equation}}
El \textbf{{denominador}} $l_j$ es el empleo directo por unidad producida en el sector; el \textbf{{numerador}} $e_j$, el
empleo de toda la economía por unidad de demanda final del sector. Para llegar a un número por país promediamos los
multiplicadores sectoriales, ponderando cada uno por el empleo directo del sector:
\begin{{equation}}
M = \frac{{\sum_j E_j\, m_j}}{{\sum_j E_j}} = \frac{{\sum_j x_j\, e_j}}{{\sum_j E_j}} .
\label{{eq:multpais}}
\end{{equation}}
Su denominador es el empleo total del país. Su numerador suma el empleo de cada sector multiplicado por su
multiplicador; no es un conteo de personas, porque el empleo indirecto de un sector es empleo directo de otro y se
cuenta más de una vez. Por eso solo tiene sentido dividido por el denominador. Elegimos ponderar por el empleo porque
algunos sectores emplean muy poco directamente y compran mucho a otros: su multiplicador se dispara aunque el empleo
que mueven sea pequeño, y sin ponderar inflarían el número del país.

\recuadro{{\textbf{{Un ejemplo para aterrizarlo.}} La construcción de edificaciones de Colombia en 2023 tiene {miles(ed.E)} trabajos
equivalentes a tiempo completo y una producción de {miles(ed.x)} millones de pesos. Su requerimiento directo es
$l$ = {es(ed.l * f, 2)} empleos por cada {t} de pesos producidos, y su requerimiento total, $e$ = {es(ed.e * f, 2)} empleos
en toda la economía por cada {t} de pesos de demanda final. El multiplicador es {es(ed.e * f, 2)} / {es(ed.l * f, 2)} =
{n2(ed.m)}: por cada empleo directo en la construcción de edificaciones hay {n2(ed.m - 1)} empleos en sus proveedores
(cemento, acero, transporte, comercio y servicios).}}

Si pasamos del sector al país, el multiplicador de Colombia 2023 es {n2(co.M)}: el numerador, {mill(co.num)} millones,
sobre el denominador, {mill(co.den)} millones de trabajos equivalentes a tiempo completo. Otra forma de verlo es que cada
sector aporta su parte en el empleo multiplicada por su multiplicador, y la suma de esos aportes da el número del país
(tabla~\ref{{tab:aporte}}). El comercio, que es el mayor empleador, aporta él solo {es(top.iloc[0].ap, 2)} de los {n2(co.M)}.

{t5}

En los cinco países, por cada empleo directo hay {extremos(lambda p: foco(p).M)} empleos en toda la economía
(tabla~\ref{{tab:multpais}}). Como cada país mide el empleo en su propia unidad, el numerador y el denominador no se
comparan entre países; el multiplicador sí, porque es un cociente entre dos cantidades en la misma unidad.

{t6}

Cuando miramos todos los años disponibles, el orden casi no cambia (figura~\ref{{fig:multemp}} y tabla~\ref{{tab:mult35}}):
Colombia y Brasil son las economías donde cada empleo arrastra más empleo, y México y Uruguay, las que menos. Argentina
sube de forma sostenida entre 2018 y 2023.

{figura('fig_mult_empleo', 'Multiplicador de empleo del país en cada año disponible', 'fig:multemp', 0.92)}

{t7}

Si además contamos el empleo que genera el gasto de los salarios (modelo tipo II del capítulo~\ref{{cap:mult}}), el
requerimiento de empleo por unidad de demanda final sube (tabla~\ref{{tab:emp2}}). Este cálculo lo hicimos con el año del
análisis estructural, que es el de la encuesta de gasto.

{t8}
"""


# ═══════════════════════════════════════════ 11. conclusiones ═══════════════════════════════════════════

def cap_conclusiones() -> str:
    mx, co, ar, br, uy = (RES[p] for p in PA[3:4] + PA[2:3] + PA[0:1] + PA[1:2] + PA[4:5])
    return capitulo("Conclusiones", "cap:conclusiones") + rf"""
\section{{Lo que aprendimos de las cinco economías}}

Si tuviéramos que resumir la estructura en una idea, sería esta: el PIB de las cinco economías descansa en servicios que
venden a la demanda final y arrastran poco, mientras que las exportaciones dependen de unas pocas actividades de
recursos naturales o, en el caso de México, de manufactura ensambladora. Los sectores que de verdad mueven la cadena son
otros: la energía, los insumos industriales y el agro, que en Uruguay es el núcleo de todo el sistema. Pesan poco en el
PIB, pero transmiten cualquier cambio al resto de la economía.

Esos mismos sectores clave son los que más insumos importan en los cinco países, de modo que parte de su arrastre se va
al exterior. El contenido importado de la demanda final va de {pc(min(r['cont_imp'] for r in RES.values()), 1)} a
{pc(max(r['cont_imp'] for r in RES.values()), 1)}, y la distancia entre México y los demás es grande.

La apertura por sexo agrega una dimensión que la matriz sola no muestra. Las mujeres reciben entre
{pc(min(r['fem_rem'] for r in RES.values()))} y {pc(max(r['fem_rem'] for r in RES.values()))} de la remuneración de los
asalariados, concentrada en la enseñanza, la salud y los servicios, y en {CUANTOS[n_clave_fem()]} países los sectores
clave son el grupo que menos les paga. Impulsar a los sectores más encadenados, por sí solo, no cierra esa brecha.

La apertura por ingreso, por su parte, muestra que el gasto de los hogares de menores ingresos se concentra en alimentos
y que, en los tres países con deciles, genera más producción doméstica por unidad de ingreso que el de los hogares más
ricos. El RAS nos permitió llegar a ese resultado respetando al mismo tiempo las cuentas nacionales y las encuestas.

En los multiplicadores, Leontief ordena a las economías por la profundidad de sus cadenas, con Brasil y Argentina arriba
y México abajo, y Ghosh destaca otras actividades, las que sostienen la oferta. Cuando metemos a los hogares en el
modelo, el efecto sube entre un sexto y la mitad. En empleo, por cada empleo directo hay entre
{n2(min(foco(p).M for p in PA))} y {n2(max(foco(p).M for p in PA))} empleos en toda la economía, y los sectores
prioritarios emplean sobre todo trabajadores agropecuarios, de los servicios personales, conductores y vendedores, con
menos mujeres y menos asalariados que el resto.

\section{{El perfil de cada país}}

\begin{{itemize}}
\item \textbf{{Argentina}} tiene cadenas internas largas (multiplicador de {n2(ar['mI'])}) y una inserción externa
agroindustrial, llevada por sectores impulsores. El agro es clave.
\item \textbf{{Brasil}} es la economía más integrada hacia adentro ({n2(br['mI'])}) y la de mayor efecto inducido por el
consumo ({pc(br['mII'] / br['mI'] - 1)}), porque allí la remuneración pesa la mitad del valor agregado.
\item \textbf{{Colombia}} concentra sus exportaciones en petróleo y carbón, tiene el petróleo y la refinación entre sus
sectores clave y muestra el multiplicador de empleo más alto de los cinco países ({n2(foco('Colombia').M)}).
\item \textbf{{México}} es la economía más abierta ({pc(mx['cont_imp'])} de contenido importado), con una manufactura
exportadora poco conectada con la cadena nacional y el menor multiplicador de producción ({n2(mx['mI'])}).
\item \textbf{{Uruguay}} es una economía pequeña y abierta, con el agro y la agroindustria (ganado, leche, carne, madera)
como núcleo de sus encadenamientos.
\end{{itemize}}

\section{{Alcances y límites}}

Para leer bien estos resultados conviene tener presentes sus supuestos. Los multiplicadores suponen coeficientes fijos y
capacidad ociosa, así que miden efectos de corto plazo, sin cambios de precios ni de tecnología. El tipo II hay que
leerlo como un techo, porque supone que todo el ingreso adicional se gasta con la propensión media, y en él solo
incluimos la remuneración de los asalariados. Las aperturas por sexo, área, decil y ocupación toman la estructura de las
encuestas; en la de las remuneraciones, las actividades con pocos casos usan la estructura de su grupo.

Hay además dos particularidades por país. Uruguay no tiene encuesta de gasto disponible, por lo que sus hogares quedan
como un solo grupo, sin apertura por decil, y su tipo II supone una propensión a consumir igual a uno. Brasil se abre por
las siete clases de ingreso familiar de la POF y no por deciles, porque la POF no publica deciles en sus cuadros. Por
último, los requerimientos de empleo están en moneda corriente de cada año: sirven para comparar dentro de un país, y
entre países lo que se compara son los multiplicadores.
"""


# ═══════════════════════════════════════════ anexos ═══════════════════════════════════════════

def anexo_notacion() -> str:
    f = [("$\\mat{Z}$", "Consumo intermedio doméstico entre actividades"), ("$\\vect{x}$, $\\diag{x}$", "Producción y su matriz diagonal"),
         ("$\\vect{f}$", "Demanda final doméstica"), ("$\\vect{v}$, $\\vect{z}^{M}$, $\\vect{\\tau}$", "Valor agregado, consumo intermedio importado e impuestos netos sobre los productos"),
         ("$\\mat{A}$, $\\mat{L}$", "Coeficientes técnicos e inversa de Leontief"), ("$\\mat{B}$, $\\mat{G}$", "Coeficientes de distribución e inversa de Ghosh"),
         ("$BL_j$, $FL_j$", "Encadenamientos de Rasmussen hacia atrás y hacia adelante"),
         ("$\\mu_j$", "Contenido importado total por unidad de demanda final"),
         ("$\\vect{d}$, $\\mat{W}$", "Remuneración de los asalariados y su apertura por sexo y área"),
         ("$\\vect{h}$, $\\mat{C}^0$, $\\mat{C}$", "Consumo de los hogares, estructura inicial y balanceada por grupo de ingreso"),
         ("$\\vect{r}$, $\\vect{s}$", "Factores de ajuste de filas y columnas del RAS"), ("$\\theta_g$, $Y_g$", "Consumo e ingreso del grupo de hogares $g$"), ("$Q_{\\kappa g}$", "Gasto del grupo $g$ en la categoría $\\kappa$ según la encuesta"), ("$\\pi_{jk}$, $\\pi_{jo}$", "Parte del grupo de trabajadores $k$ o de la ocupación $o$ en la actividad $j$"),
         ("$apc_g$", "Propensión media a consumir del grupo $g$"), ("$\\mat{V}$, $\\mat{c}$", "Ingreso laboral por unidad producida y consumo por unidad de ingreso, por grupo"),
         ("$\\mat{A}^*$, $\\mat{L}^*$", "Matriz ampliada con los hogares y su inversa (Miyazawa)"),
         ("$E_j$, $l_j$, $e_j$", "Empleo, requerimiento directo y requerimiento total de empleo"),
         ("$m_j$, $M$", "Multiplicador de empleo del sector y del país"), ("$\\vect{\\imath}$", "Vector de unos"),
         ("$^{\\mathsf{T}}$", "Traspuesta (un vector sin traspuesta es columna)")]
    t = tabla("Notación", "tab:notacion", "@{}lP{11.6cm}@{}", "Símbolo & Significado", [f"{a} & {b} \\\\" for a, b in f], size="small")
    return "\\chapter{Notación}\\label{anx:notacion}\n\n" + t


def anexo_fichas() -> str:
    out = ["\\chapter{Fichas por país}\\label{anx:fichas}\n\nCada ficha reúne los indicadores principales del país en el año del "
           "análisis estructural y, para el empleo, en su año foco."]
    for p in PA:
        r, R, f = RES[p], D.rel(p), foco(p)
        k = R[R.grupo == "Clave"].assign(ind=lambda d: (d.BL + d.FL_ghosh) / 2).nlargest(3, "ind")
        e = D.EMP[p]
        pr = e[e.prioritario].nlargest(3, "e_total")
        filas = [
            f"Actividades (relevantes / total) & {r['n_rel']} / {r['n']} \\\\",
            f"Diez actividades que más aportan al PIB & {pc(r['top10_pib'])} del PIB \\\\",
            f"Diez actividades que más exportan & {pc(r['top10_exp'])} de las exportaciones \\\\",
            f"Exportaciones sobre producción & {pc(r['x_vbp'], 1)} \\\\",
            f"Sectores clave & {r['n_tipo']['Clave']} ({pc(r['pib_tipo']['Clave'])} del PIB) \\\\",
            f"Más encadenados & {'; '.join(nom(x) for x in k.nombre)} \\\\",
            f"Insumos importados / consumo intermedio & {pc(r['imp_ci'], 1)} \\\\",
            f"Contenido importado de la demanda final & {pc(r['cont_imp'], 1)} \\\\",
            f"Remuneración / valor agregado & {pc(r['d1_vab'], 1)} \\\\",
            f"Mujeres en la remuneración & {pc(r['fem_rem'], 1)} \\\\",
            (f"Consumo del decil más rico / más pobre & {es(r['d10_d1'], 1)} \\\\" if r["d10_d1"] and p != "Brasil" else
             "Consumo por grupo de ingreso & " + ("siete clases de la POF" if p == "Brasil" else "sin encuesta de gasto (un grupo)") + " \\\\"),
            f"Multiplicador de producción tipo I / tipo II & {n2(r['mI'])} / {n2(r['mII'])} \\\\",
            f"Multiplicador de Ghosh medio & {n2(r['gh'])} \\\\",
            f"Multiplicador de empleo ({D.FOCO[p]}) & {n2(f.M)} ({mill(f.num)} / {mill(f.den)} millones) \\\\",
            f"Sectores prioritarios ({D.FOCO[p]}) & {int(f.prio)}; mayor requerimiento: {'; '.join(nom(x) for x in pr.nombre)} \\\\",
        ]
        out.append(tabla(f"{p} {r['anio']}: ficha de la Actividad 2", f"tab:ficha_{D.KE[p]}", "@{}P{6.2cm}P{8.6cm}@{}",
                         "Indicador & Valor", filas, size="small"))
    return "\n\n".join(out)


REFERENCIAS = [
    "Bacharach, M. (1970). \\emph{Biproportional Matrices and Input-Output Change}. Cambridge University Press.",
    "Chenery, H. B. y Watanabe, T. (1958). International comparisons of the structure of production. \\emph{Econometrica}, 26(4), 487--521.",
    "Dietzenbacher, E. (1997). In vindication of the Ghosh model: a reinterpretation as a price model. \\emph{Journal of Regional Science}, 37(4), 629--651.",
    "Ghosh, A. (1958). Input-output approach in an allocation system. \\emph{Economica}, 25(97), 58--64.",
    "Miller, R. E. y Blair, P. D. (2009). \\emph{Input-Output Analysis: Foundations and Extensions} (2.ª ed.). Cambridge University Press.",
    "Miyazawa, K. (1976). \\emph{Input-Output Analysis and the Structure of Income Distribution}. Springer.",
    "Naciones Unidas (2018). \\emph{Handbook on Supply, Use and Input-Output Tables with Extensions and Applications}. Serie F, n.º 74, rev. 1. Nueva York.",
    "Oosterhaven, J. (1988). On the plausibility of the supply-driven input-output model. \\emph{Journal of Regional Science}, 28(2), 203--217.",
    "Rasmussen, P. N. (1956). \\emph{Studies in Inter-Sectoral Relations}. Copenhague: Einar Harks.",
    "Stone, R. (1961). \\emph{Input-Output and National Accounts}. París: OECE.",
]
FUENTES = [
    "BCU, Banco Central del Uruguay: cuadros de oferta y utilización 2016-2022; INE: Encuesta Continua de Hogares 2017.",
    "DANE, Departamento Administrativo Nacional de Estadística: cuadros de oferta y utilización y Matriz de Trabajo; Gran Encuesta Integrada de Hogares 2017 y 2023; Encuesta Nacional de Presupuestos de los Hogares 2016-2017.",
    "IBGE, Instituto Brasileiro de Geografia e Estatística: tabelas de recursos e usos 2015 y 2018; PNAD Contínua 2015 y 2018; Pesquisa de Orçamentos Familiares 2017-2018.",
    "INDEC, Instituto Nacional de Estadística y Censos: cuadros de oferta y utilización; cuenta de generación del ingreso e insumo de mano de obra; Encuesta Permanente de Hogares 2018 y 2023; Encuesta Nacional de Gastos de los Hogares 2017-2018.",
    "INEGI, Instituto Nacional de Estadística y Geografía: Matriz de Insumo-Producto 2018; Encuesta Nacional de Ingresos y Gastos de los Hogares 2018.",
]


def referencias() -> str:
    return ("\\chapter*{Referencias}\n\\addcontentsline{toc}{chapter}{Referencias}\n\\markboth{Referencias}{}\n\n"
            "\\section*{Bibliografía metodológica}\n" + "\n".join(f"\\refitem{{{r}}}" for r in REFERENCIAS)
            + "\n\n\\section*{Fuentes estadísticas}\n" + "\n".join(f"\\refitem{{{r}}}" for r in FUENTES))


# ═══════════════════════════════════════════ armado ═══════════════════════════════════════════

def cuerpo() -> str:
    partes = ["\\frontmatter", "\\tableofcontents\n\\listoftables\n\\listoffigures", resumen(), "\\mainmatter",
              cap_alcance(), cap_datos(), cap_metodo(), cap_pib(), cap_enc(), cap_imp(), cap_sexo(), cap_deciles(),
              cap_mult(), cap_empleo(), cap_conclusiones(), "\\appendix", anexo_notacion(), anexo_fichas(),
              "\\backmatter", referencias()]
    return "\n\n".join(partes) + "\n"


def preambulo() -> tuple[str, str]:
    import informe_final_armar as IA
    pre = IA.PREAMBULO
    for a, b in (("Informe final · MIP de cinco países", "Actividad 2 · Estructura productiva de cinco países"),
                 ("pdftitle={Matrices insumo-producto de cinco países de América Latina: informe final}",
                  "pdftitle={Análisis económico y social de la estructura productiva: Actividad 2}"),
                 ("pdfsubject={Construcción de las MIP, extensiones ambiental y de empleo, análisis estructural}",
                  "pdfsubject={Análisis estructural, aperturas por sexo y por decil, multiplicadores y empleo}")):
        assert a in pre, a
        pre = pre.replace(a, b)
    por = IA.PORTADA
    for a, b in (("Matrices insumo-producto de\\\\cinco países de América Latina", "Análisis económico y social de\\\\la estructura productiva"),
                 ("Construcción, extensiones ambiental y de empleo, y análisis estructural\\\\de Argentina, Brasil, Colombia, México y Uruguay",
                  "Estructura productiva, remuneraciones por sexo,\\\\hogares por decil, multiplicadores y empleo\\\\en Argentina, Brasil, Colombia, México y Uruguay"),
                 ("Informe final: metodología y resultados", "Actividad 2: metodología y resultados"),
                 ("FECHA", FECHA)):
        assert a in por, a
        por = por.replace(a, b)
    return pre, por


FICHA = [
    ("Título", "Análisis económico y social de la estructura productiva. Actividad 2: metodología y resultados"),
    ("Versión", f"Final, {FECHA}"),
    ("Cobertura", "Argentina, Brasil y México 2018; Colombia y Uruguay 2017 (análisis estructural, aperturas y multiplicadores). "
                  "Multiplicador del empleo en el año foco de cada país y en los 35 país-año disponibles"),
    ("Contenido", "Aporte al PIB y a las exportaciones, encadenamientos, insumos importados y sectores más encadenados; "
                  "remuneraciones por sexo; consumo de los hogares por decil balanceado con RAS; multiplicadores de Leontief, "
                  "Ghosh y tipo II; ocupaciones de los sectores prioritarios, requerimientos directos y multiplicador del empleo"),
    ("Fuentes", "Matrices insumo-producto del proyecto, cuentas nacionales de los institutos de estadística (INDEC, IBGE, DANE, "
                "INEGI, BCU) y encuestas de empleo y de presupuesto de los hogares de cada país"),
    ("Elaboración", "Equipo del proyecto MIP"),
]


def ficha_tex() -> str:
    filas = " \\\\[4pt]\n".join(f"\\textcolor{{mar}}{{{a}}} & {tx(b)}" for a, b in FICHA)
    return ("\n\\thispagestyle{empty}\n\\vspace*{\\fill}\n{\\sffamily\\small\n\\begin{tabular}{@{}>{\\bfseries}p{3.6cm}p{11.4cm}@{}}\n"
            + filas + " \\\\\n\\end{tabular}}\n\\clearpage\n")


def escribir() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    c = cuerpo()
    (OUT / "actividad2_cuerpo.tex").write_text(c, encoding="utf-8")
    pre, por = preambulo()
    f = OUT / "actividad2.tex"
    f.write_text(pre + "\n\\begin{document}\n" + por + ficha_tex() + "\\input{actividad2_cuerpo}\n\\end{document}\n", encoding="utf-8")
    return f


def compilar(f: Path) -> dict:
    for _ in range(3):
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f.name], cwd=f.parent, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            log = f.with_suffix(".log").read_text(encoding="utf-8", errors="replace")
            i = log.find("\n!")
            print(log[i:i + 2000] if i >= 0 else r.stdout[-2000:])
            raise SystemExit("pdflatex falló")
    log = f.with_suffix(".log").read_text(encoding="utf-8", errors="replace")
    und = sorted(set(re.findall(r"Reference `([^']+)' on page", log)))
    pags = re.search(r"Output written on .*?\((\d+) pages", log)
    over = [float(o) for o in re.findall(r"Overfull \\hbox \((\d+\.\d+)pt too wide\)", log)]
    res = dict(paginas=int(pags.group(1)) if pags else None, sin_ref=und, desbordes=[o for o in over if o > 2])
    print(f"PDF: {res['paginas']} páginas · referencias sin resolver: {und or 'ninguna'} · cajas desbordadas > 2 pt: {len(res['desbordes'])}")
    return res


def word():
    import build_informe_final_docx as W
    W.DIR = OUT
    W.SRC = OUT / "actividad2_cuerpo.tex"
    W.OUT = OUT / "actividad2.docx"
    W.FECHA = FECHA
    W.B.SOURCE = W.SRC
    W.B.CFG = dict(W.B.CFG, header=("Análisis económico y social de la estructura productiva", "Actividad 2"),
                   doc_title="Análisis económico y social de la estructura productiva: Actividad 2")
    W.TITULO = "Análisis económico y social de la estructura productiva"
    W.SUBTITULO = ("Estructura productiva, remuneraciones por sexo, hogares por decil, multiplicadores y empleo en Argentina, "
                   "Brasil, Colombia, México y Uruguay")
    W.LINEA = "Actividad 2: metodología y resultados"
    W.FICHA = FICHA
    W.build()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    D.validar()
    f = escribir()
    compilar(f)
    if "--sin-word" not in sys.argv:
        word()
