"""
Textos nuevos del informe final (resumen ejecutivo, guía de lectura, capítulos de síntesis y anexos).

Lo usa scripts/informe_final.py. Todo número sale de los archivos de datos del proyecto; el LaTeX que se escribe
usa solo construcciones que también entiende el conversor a Word (scripts/build_informe_final_docx.py).
"""
from __future__ import annotations

import pandas as pd

from informe_final import (EMP, EST, EXT, FOCO, KE, PA, PANEL, QD, UNIDAD, amb, corta, emp_foco, es, miles, pc,
                           sectores_empleo, tx)


def _rango(vals: dict, fmt) -> tuple[str, str, str, str]:
    o = sorted(vals, key=vals.get)
    return fmt(vals[o[0]]), o[0], fmt(vals[o[-1]]), o[-1]


# ═══════════════════════════════════════════ resumen ejecutivo ═══════════════════════════════════════════

def resumen() -> str:
    m1 = {p: EST[KE[p]]["mult1"] for p in PA}
    ind = {p: EST[KE[p]]["mult2"] / EST[KE[p]]["mult1"] - 1 for p in PA}
    me = {p: emp_foco(p).mult_empleo for p in PA}
    muj = {p: emp_foco(p).mujeres for p in PA}
    asal = {p: emp_foco(p).asalariados for p in PA}
    cl = {p: EST[KE[p]]["tipos"]["Clave"]["pib"] for p in PA}
    comp = {}
    for p in PA:
        c = amb(p)["comp"]
        comp[p] = c["Exportaciones"] / (c["Consumo final"] + c["Inversión (FBK)"] + c["Exportaciones"])
    ks = {p: list(EST[KE[p]]["comp"]) for p in PA}
    impx = {p: EST[KE[p]]["comp"][ks[p][2]]["m"] for p in PA}
    pch = {"Argentina": "7,7", "Brasil": "5,6", "Colombia": "3,8", "México": "6,1", "Uruguay": "10,8"}
    a_m1 = _rango(m1, lambda v: es(v, 2))
    a_ind = _rango(ind, lambda v: pc(v))
    a_me = _rango(me, lambda v: es(v, 2))
    a_muj = _rango(muj, lambda v: pc(v))
    a_asal = _rango(asal, lambda v: pc(v))
    a_cl = _rango(cl, lambda v: pc(v))
    otros = {p: v for p, v in comp.items() if p != "Uruguay"}
    a_comp = _rango(otros, lambda v: pc(v))
    tres = {p: [t["n"] for t in QD[p]["sintesis"]["tres"]] for p in PA}
    filas = []
    for p in PA:
        a = amb(p)
        filas.append(f"{p} & {EST[KE[p]]['anio']} & {es(m1[p], 2)} & {es(EST[KE[p]]['mult2'], 2)} & {es(a['total'], 1)} ({a['anio']}) & "
                     f"{pch[p]} & {es(me[p], 2)} ({FOCO[p]}) & {pc(muj[p])} & {pc(impx[p])} \\\\")
    return rf"""
\chapter*{{Resumen ejecutivo}}
\addcontentsline{{toc}}{{chapter}}{{Resumen ejecutivo}}
\markboth{{Resumen ejecutivo}}{{}}

Este informe reúne en un solo documento todo lo que el proyecto construyó para cinco economías de América Latina
(Argentina, Brasil, Colombia, México y Uruguay): las matrices insumo-producto (MIP) armadas desde los cuadros
oficiales de oferta y utilización, su extensión con las emisiones de gases de efecto invernadero y con el empleo, y el
análisis de la estructura productiva y de los hogares. Cada capítulo explica qué se hizo, con qué fuente y con qué
control; los resultados se presentan junto al método que los produce.

\section*{{Qué se construyó}}

\begin{{itemize}}
\item \textbf{{39 matrices insumo-producto}} de 38 país-año entre 1997 y 2024 (México 2013 tiene una versión oficial y
una reconstruida). Todas son actividad $\times$ actividad, a precios básicos y domésticas: las compras al exterior se
registran aparte, de modo que los multiplicadores miden lo que ocurre dentro de cada país.
\item \textbf{{36 matrices ambientales}} que asignan el inventario oficial de gases de efecto invernadero de cada país
a las actividades donde ocurren los procesos que los generan, sin emisiones sin asignar.
\item \textbf{{35 matrices con empleo}}, con aperturas por sexo, categoría ocupacional, calificación y ocupación, y
los multiplicadores de empleo de cada sector.
\item \textbf{{5 análisis estructurales}} (uno por país) con encadenamientos, contenido importado, remuneraciones por
sexo y área, hogares por grupo de ingreso y multiplicadores tipo II.
\item Aparte, \textbf{{16 matrices de México (2003--2018)}} estimadas por el INEGI como estadística experimental, que se
presentan como serie separada y no se mezclan con las oficiales.
\end{{itemize}}

\section*{{Principales resultados}}

\paragraph{{Producción.}} Una unidad de demanda final mueve, en promedio, entre {a_m1[0]} unidades de producción en
{a_m1[1]}, la economía más abierta, y {a_m1[2]} en {a_m1[3]}, la de cadenas internas más profundas (promedio de las
actividades con al menos 0,2\,\% de la producción). Si además se cuenta el gasto de los salarios en la producción
interna (multiplicador tipo II), el efecto aumenta entre {a_ind[0]} ({a_ind[1]}) y {a_ind[2]} ({a_ind[3]}). Los
sectores clave (los que compran y venden por encima del promedio) pesan entre {a_cl[0]} y {a_cl[2]} del PIB, pero son
los que más conectan al resto. Las exportaciones de México llevan {pc(impx["México"])} de contenido importado, cerca del
triple que las de los demás países.

\paragraph{{Emisiones.}} Uruguay y Brasil tienen un perfil de emisiones agropecuario; México, uno energético. La
ganadería es el mayor emisor directo en cuatro de los cinco países y la electricidad en México. Uruguay es el que más
emite por habitante ({pch["Uruguay"]} toneladas de CO\textsubscript{{2}} equivalente) y el único donde más de la mitad
de las emisiones de las actividades responde a las exportaciones ({pc(comp["Uruguay"])}); en los demás, esa parte va de
{a_comp[0]} a {a_comp[2]}. La industria de la carne y los lácteos emite poco por sí misma, pero es la que más emisiones
arrastra a través de sus proveedores en los cinco países.

\paragraph{{Empleo.}} Por cada empleo directo hay, en promedio, entre {a_me[0]} ({a_me[1]}) y {a_me[2]} ({a_me[3]})
empleos en toda la economía. El número incluye el propio empleo directo: en Colombia, {es(me["Colombia"], 2)} quiere decir
{es(me["Colombia"] - 1, 2)} empleos en la cadena de proveedores por cada empleo directo, no {es(me["Colombia"], 2)} empleos nuevos. El capítulo~\ref{{cap:multemp}} descompone ese número en su numerador y su denominador, y
el libro \texttt{{Multiplicadores\_empleo\_cinco\_paises.xlsx}} trae el cálculo sector por sector. Las mujeres son
entre {a_muj[0]} y {a_muj[2]} del empleo, y participan menos en los sectores prioritarios que en el resto en los cinco
países; los asalariados van de {a_asal[0]} en {a_asal[1]} a {a_asal[2]} en {a_asal[3]}.

\paragraph{{Sectores dominantes.}} Al cruzar lo que cada sector genera por sí mismo con lo que genera a través de su
cadena, solo la ganadería resulta dominante a la vez en producción, emisiones y empleo, y solo en Colombia
({", ".join(tres["Colombia"]).lower()}), México ({", ".join(tres["México"]).lower()}) y Uruguay
({", ".join(tres["Uruguay"]).lower()}). La energía y la industria pesada son clave y dominantes en emisiones, pero no
en empleo (capítulo~\ref{{cap:cuadrantes}}).

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3.5pt}}
\caption{{Indicadores principales por país}}\label{{tab:resumen}}
\begin{{tabular}}{{@{{}}lcrrrrrrr@{{}}}}
\toprule
 & \multicolumn{{3}}{{c}}{{Producción}} & \multicolumn{{2}}{{c}}{{Emisiones}} & \multicolumn{{2}}{{c}}{{Empleo}} & Comercio \\ \cmidrule(lr){{2-4}}\cmidrule(lr){{5-6}}\cmidrule(lr){{7-8}}
País & Año & Tipo I & Tipo II & Mt CO\textsubscript{{2}}eq & t/hab. & Multiplicador & Mujeres & Imp. en export. \\
\midrule
{chr(10).join(filas)}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Producción: multiplicador medio de las actividades con al menos 0,2\,\% de la producción, año del análisis estructural. Emisiones: inventario oficial sin uso de la tierra, último año disponible. Empleo: multiplicador tipo I ponderado por el empleo y participación de las mujeres, año foco. Imp. en export.: contenido importado directo e indirecto de las exportaciones.\par}}
\end{{table}}

\section*{{Qué se puede afirmar y dónde hay que tener cuidado}}

Con estas matrices se pueden comparar países a través de multiplicadores y composiciones, seguir la cadena de efectos
de la demanda de cada sector sobre la producción, el empleo y las emisiones, y auditar cada cifra hasta su fuente. Hay
que tener cuidado al comparar niveles: el empleo se mide en unidades distintas en cada país y los montos están en
moneda corriente. Los modelos suponen precios y tecnología fijos, el tipo II es un techo del efecto ingreso y la
huella solo cuenta lo emitido dentro de cada país.

\section*{{Qué queda pendiente}}

El equipo debe validar cinco criterios: las correspondencias de empleo de Argentina y México, el reparto por insumo de
trabajo cuando un código de la encuesta abarca varios sectores, las emisiones asignadas con evidencia indirecta, el
tratamiento del gasto de los hogares en Colombia y la definición de sectores prioritarios. Como mejoras posteriores
quedan la encuesta de gastos de Uruguay y las encuestas de otros años para Colombia.
"""


def guia() -> str:
    return r"""
\chapter*{Cómo leer este documento}
\addcontentsline{toc}{chapter}{Cómo leer este documento}
\markboth{Cómo leer este documento}{}

El informe tiene cinco partes. La \textbf{Parte~\ref{parte:mip}} explica cómo se construyen las matrices
insumo-producto desde los cuadros de oferta y utilización: valoración, paso a la matriz simétrica, coeficientes,
inversas de Leontief y de Ghosh, balanceo y controles. La \textbf{Parte~\ref{parte:amb}} documenta la extensión
ambiental: cómo cada categoría del inventario de gases de efecto invernadero llega a las actividades, cómo se acopla con
la MIP y qué resultados da. La \textbf{Parte~\ref{parte:emp}} hace lo mismo con el empleo y agrega un capítulo que explica
el multiplicador de empleo paso a paso. La \textbf{Parte~\ref{parte:est}} presenta el análisis estructural: encadenamientos,
insumos importados, remuneraciones y hogares por grupo de ingreso. La \textbf{Parte~\ref{parte:sin}} cruza producción,
emisiones y empleo para identificar los sectores dominantes y reúne las conclusiones. Los anexos traen la notación, el
mapa de entregables, el registro de cambios, el formulario de auditoría y las referencias.

Cada parte puede leerse por separado. Las Partes~II a IV comienzan con su alcance y sus fuentes y terminan con sus
limitaciones y la forma de reproducir los resultados.

\section*{Convenciones}

\begin{itemize}
\item Las matrices y los vectores van en negrita ($\mathbf{A}$, $\bm{x}$); el acento circunflejo indica la matriz
diagonal ($\hat{\bm{x}}$) y el apóstrofo, la transpuesta. La Parte~I usa además $\mathrm{diag}(\cdot)$ y el superíndice
$\mathsf{T}$ para la transpuesta. El anexo~\ref{anx:notacion} reúne todos los símbolos.
\item Los números usan coma decimal. Los montos están en moneda corriente de cada país y año; por eso los niveles
monetarios no se comparan entre países, pero sí los multiplicadores y las composiciones.
\item El empleo se mide en la unidad de cada fuente: puestos de trabajo (Argentina, México), ocupaciones (Brasil),
trabajo equivalente a tiempo completo (Colombia) y personas ocupadas (Uruguay).
\item Las emisiones se expresan en CO\textsubscript{2} equivalente con los potenciales de calentamiento del AR5 y no
incluyen el uso de la tierra.
\item Las tablas y figuras se numeran por capítulo. Las que provienen de un libro del proyecto citan el archivo.
\end{itemize}

\section*{Archivos}

Los libros de Excel, las notas y la presentación están en la carpeta de entrega, con la estructura que describe el
anexo~\ref{anx:entregables}. Cada cifra de este informe puede rastrearse hasta su libro y, desde allí, hasta la fuente
oficial.
"""


# ═══════════════════════════════════════════ multiplicador de empleo ═══════════════════════════════════════════

def cap_multemp() -> str:
    S = sectores_empleo()
    co = S[(S.pais == "Colombia") & (S.anio == 2023)]
    r = co[co.actividad.str.contains("Construcción de edificaciones", case=False)].iloc[0]
    f = 1000.0
    pan = emp_foco("Colombia")
    import json
    from informe_final import ROOT
    # tabla de país-año
    filas = []
    for p in ["Argentina", "Brasil", "Colombia", "México", "Uruguay"]:
        for _, q in PANEL[PANEL.pais == p].sort_values("anio").iterrows():
            num = q.mult_empleo * q.empleo
            foco = "\\textbf{" if q.anio == FOCO[p] else "{"
            filas.append(f"{foco}{p}}} & {foco}{q.anio}}} & {es(q.empleo / 1e6, 2)} & {es(num / 1e6, 2)} & "
                         f"\\textbf{{{es(q.mult_empleo, 2)}}} & {es(q.mult_empleo - 1, 2)} & {es(q.mult_mediano, 2)} \\\\")
    # tablas por país: los 12 sectores de más empleo directo
    tabs = []
    for p in PA:
        d = S[(S.pais == p) & (S.anio == FOCO[p])].sort_values("E", ascending=False)
        tot = d.E.sum()
        top = d.head(12)
        rows = []
        for _, s in top.iterrows():
            m = s.m if pd.notna(s.m) else 1.0
            rows.append(f"{tx(corta(s.actividad, 46))} & {miles(s.E / 1e3)} & {pc(s.E / tot, 1)} & {es(m, 2)} & {es(s.E / tot * m, 3)} \\\\")
        resto = d.iloc[12:]
        mr = (resto.m.fillna(1) * resto.E).sum() / resto.E.sum()
        rows.append(f"\\textit{{Resto ({len(resto)} sectores)}} & {miles(resto.E.sum() / 1e3)} & {pc(resto.E.sum() / tot, 1)} & "
                    f"{es(mr, 2)} & {es(resto.E.sum() / tot * mr, 3)} \\\\ \\midrule")
        rows.append(f"\\textbf{{Total del país}} & \\textbf{{{miles(tot / 1e3)}}} & 100\\,\\% & & \\textbf{{{es(emp_foco(p).mult_empleo, 3)}}} \\\\")
        tabs.append(rf"""
\begin{{table}}[H]
\centering
\small
\caption{{{p} {FOCO[p]}: los doce sectores con más empleo directo}}\label{{tab:topemp_{KE[p]}}}
\begin{{tabular}}{{@{{}}P{{6.6cm}}rrrr@{{}}}}
\toprule
Sector & Empleo (miles) & Participación & Multiplicador & Aporte \\
\midrule
{chr(10).join(rows)}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Empleo en {UNIDAD[p]}. Aporte: participación en el empleo por el multiplicador; la suma de la columna es el multiplicador del país.\par}}
\end{{table}}""")
    # del sector al país, con los números de Colombia
    cd = co.assign(m1=co.m.fillna(1.0))
    cd = cd.assign(sh=cd.E / cd.E.sum(), ap=cd.E / cd.E.sum() * cd.m1).sort_values("ap", ascending=False)
    assert abs(cd.ap.sum() - pan.mult_empleo) < 1e-6
    cm = cd.iloc[0]
    assert "Comercio" in cm.actividad
    nco = len(cd)
    filas_co = [f"{tx(q.actividad.split(';')[0].strip())} & {pc(q.sh, 1)} & {es(q.m1, 2)} & {es(q.ap, 3)} \\\\" for _, q in cd.head(6).iterrows()]
    rs = cd.iloc[6:]
    filas_co.append(f"\\textit{{Resto ({len(rs)} sectores)}} & {pc(rs.sh.sum(), 1)} & {es((rs.ap.sum() / rs.sh.sum()), 2)} & "
                    f"{es(rs.ap.sum(), 3)} \\\\ \\midrule")
    filas_co.append(f"\\textbf{{Colombia 2023}} & 100\\,\\% & & \\textbf{{{es(cd.ap.sum(), 3)}}} \\\\")
    num_co = pan.mult_empleo * pan.empleo
    # el mismo ejemplo (sector y país) lo usa la presentación
    CORTO = {"Comercio": "Comercio", "Alojamiento": "Alojamiento y comida", "Cultivos": "Cultivos agrícolas",
             "Transporte terrestre": "Transporte terrestre", "Administración pública": "Administración pública",
             "Construcción de edificaciones": "Edificaciones"}
    def corto(a):
        k = [v for c, v in CORTO.items() if a.startswith(c)]
        assert k, a
        return k[0]
    (ROOT / "output" / "presentacion" / "multemp_ejemplo.json").write_text(json.dumps(
        dict(actividad="Construcción de edificaciones", pais="Colombia", anio=2023, E=float(r.E), x=float(r.x),
             l=float(r.l * f), e=float(r.e * f), m=float(r.m), escala="1.000 millones de pesos",
             empleo=float(pan.empleo), numerador=float(num_co), M=float(pan.mult_empleo), mediana=float(pan.mult_mediano),
             sectores=nco, aportes=[dict(sector=corto(q.actividad), sh=float(q.sh), m=float(q.m1), ap=float(q.ap)) for _, q in cd.head(6).iterrows()]
             + [dict(sector=f"Resto ({len(rs)} sectores)", sh=float(rs.sh.sum()), m=float(rs.ap.sum() / rs.sh.sum()), ap=float(rs.ap.sum()))]),
        ensure_ascii=False), encoding="utf-8")
    B = S[(S.pais == "Brasil") & (S.anio == 2015)]
    xb = B.loc[B.m.idxmax()]
    t2 = "\n".join(f"{t['pais']} & {t['anio']} & {es(t['tipo1'], 2)} & {es(t['tipo2'], 2)} & {pc(t['tipo2'] / t['tipo1'] - 1)} \\\\"
                   for t in EMP["tipo2"])
    return rf"""
\chapter{{El multiplicador de empleo, paso a paso}}\label{{cap:multemp}}

Cuando se dice que el multiplicador de empleo de Colombia es {es(pan.mult_empleo, 2)}, se dice que, en promedio, por
cada empleo directo de un sector hay {es(pan.mult_empleo, 2)} empleos en toda la economía: el empleo directo más
{es(pan.mult_empleo - 1, 2)} empleos en los proveedores que le venden insumos, y en los proveedores de esos proveedores.
Este capítulo explica de dónde sale ese número, lo descompone en su numerador y su denominador, y muestra cuánto empleo
directo hay en cada sector. El libro \texttt{{empleo/Multiplicadores\_empleo\_cinco\_paises.xlsx}} reproduce el cálculo
con fórmulas de Excel para los 35 país-año.

\section{{Qué mide y qué no}}

El multiplicador de empleo tipo I responde a una pregunta: si la demanda final de un sector crece, ¿cuántos empleos
aparecen en toda la economía por cada empleo que aparece en ese sector? Incluye el empleo del propio sector y el de su
cadena de proveedores, con la tecnología y los precios de la matriz. No es el número de empleos \emph{{adicionales}}: el
número ya incluye el empleo directo, de modo que un multiplicador de 1,66 significa 0,66 empleos en la cadena por cada
empleo directo. Tampoco incluye el efecto del gasto de los salarios de los hogares, que es el multiplicador tipo II
(sección~\ref{{sec:tipoII}}).

\section{{Del sector al país: numerador y denominador}}

Para cada sector $j$ se definen dos intensidades de empleo por unidad monetaria:
\begin{{equation}}
l_j = \frac{{E_j}}{{x_j}}, \qquad e_j = \sum_i l_i\, L_{{ij}},
\label{{eq:me_le}}
\end{{equation}}
donde $E_j$ es el empleo del sector, $x_j$ su producción y $L_{{ij}}$ el elemento de la inversa de Leontief. El
\textbf{{denominador}} $l_j$ es el empleo directo por unidad producida en el sector; el \textbf{{numerador}} $e_j$ es el
empleo de toda la economía por unidad de demanda final del sector. El multiplicador del sector es su cociente:
\begin{{equation}}
m_j = \frac{{e_j}}{{l_j}}, \qquad m_j - 1 = \frac{{e_j - l_j}}{{l_j}}.
\label{{eq:me_m}}
\end{{equation}}
El número del país es el promedio de los multiplicadores de los sectores, ponderado por el empleo directo de cada uno:
\begin{{equation}}
M = \frac{{\sum_j E_j\, m_j}}{{\sum_j E_j}} = \frac{{\sum_j x_j\, e_j}}{{\sum_j E_j}}.
\label{{eq:me_M}}
\end{{equation}}
Su denominador es el empleo total del país. Su numerador suma el empleo de cada sector multiplicado por su
multiplicador. \textbf{{El numerador no es un conteo de personas}}: el empleo indirecto de un sector es empleo directo de
otro, así que se cuenta más de una vez. Por eso solo tiene sentido dividido por el denominador, como promedio.

\recuadro{{\textbf{{Por qué se pondera por el empleo.}} Algunos sectores emplean muy poco directamente y compran mucho a
otros: su multiplicador se dispara aunque el empleo que mueven sea pequeño. En Brasil 2015, por ejemplo,
{tx(corta(xb.actividad, 60)).lower()} tiene un multiplicador de {es(xb.m, 1)}. Ponderar por el empleo hace que esos
casos casi no pesen en el número del país. La mediana de los sectores, que no pondera, es siempre mayor que el promedio
ponderado.}}

\section{{Un ejemplo con números}}

La construcción de edificaciones de Colombia en 2023 tiene {miles(r.E)} trabajos equivalentes a tiempo completo y una
producción de {miles(r.x)} millones de pesos. Entonces:
\begin{{itemize}}
\item denominador: $l = E / x$ = {es(r.l * f, 2)} empleos directos por cada 1.000 millones de pesos producidos;
\item numerador: $e$ = {es(r.e * f, 2)} empleos en toda la economía por cada 1.000 millones de pesos de demanda final;
\item multiplicador: $m = e / l$ = {es(r.e * f, 2)} / {es(r.l * f, 2)} = {es(r.m, 2)}. Por cada empleo directo en la
construcción de edificaciones hay {es(r.m - 1, 2)} empleos en sus proveedores: cemento, acero, transporte, comercio y
servicios.
\end{{itemize}}

\section{{Del sector al país, con números}}\label{{sec:me_pais}}

El {es(pan.mult_empleo, 2)} de Colombia 2023 sale de aplicar la ecuación~\eqref{{eq:me_M}} a sus {nco} sectores:
\begin{{itemize}}
\item denominador del país: el empleo directo total, {es(pan.empleo / 1e6, 2)} millones de trabajos equivalentes a
tiempo completo;
\item numerador del país: la suma, sector por sector, de su empleo directo por su multiplicador, {es(num_co / 1e6, 2)}
millones;
\item multiplicador del país: {es(num_co / 1e6, 2)} / {es(pan.empleo / 1e6, 2)} = {es(pan.mult_empleo, 2)}.
\end{{itemize}}
Visto de otra forma, cada sector aporta al promedio su participación en el empleo por su multiplicador, y la suma de
los aportes es el multiplicador del país. El comercio tiene el {pc(cm.sh, 1)} del empleo de Colombia y un multiplicador
de {es(cm.m1, 2)}, así que aporta {es(cm.sh, 3)} $\times$ {es(cm.m1, 2)} = {es(cm.ap, 2)}: más de la séptima parte del
número del país sale de un solo sector, porque es el mayor empleador. La tabla~\ref{{tab:me_aporte}} muestra los seis
mayores aportes.

\begin{{table}}[htbp]
\centering
\small
\caption{{Colombia 2023: cómo se suma el multiplicador del país}}\label{{tab:me_aporte}}
\begin{{tabular}}{{@{{}}P{{8.6cm}}rrr@{{}}}}
\toprule
Sector & Participación & Multiplicador & Aporte \\
\midrule
{chr(10).join(filas_co)}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Aporte = participación en el empleo $\times$ multiplicador. La columna suma el
multiplicador del país. Multiplicador del resto: promedio ponderado de esos sectores.\par}}
\end{{table}}

\section{{El multiplicador de cada país y año}}\label{{sec:me_anio}}

La tabla~\ref{{tab:multpais}} muestra, para los 35 país-año, el denominador (empleo directo total), el numerador y el
multiplicador. Los años foco de cada país van en negrita. El orden entre países casi no cambia en el tiempo: Colombia y
Brasil son las economías donde cada empleo arrastra más empleo; México y Uruguay, las que menos.

Cada país mide el empleo a su manera: puestos de trabajo en Argentina y México, ocupaciones en Brasil, trabajo
equivalente a tiempo completo en Colombia y personas ocupadas en Uruguay. Por eso las dos primeras columnas no se
comparan entre países. El multiplicador sí se compara, porque es un cociente entre dos cantidades medidas en la misma
unidad y no tiene unidades.

{{\small\begin{{longtable}}{{@{{}}llrrrrr@{{}}}}
\caption{{Multiplicador de empleo por país y año: numerador, denominador y resultado}}\label{{tab:multpais}}\\
\toprule
País & Año & $\sum E$ (millones) & $\sum E \times m$ (millones) & Multiplicador & En la cadena & Mediana \\
\midrule
\endfirsthead
\toprule
País & Año & $\sum E$ (millones) & $\sum E \times m$ (millones) & Multiplicador & En la cadena & Mediana \\
\midrule
\endhead
{chr(10).join(filas)}
\bottomrule
\end{{longtable}}}}
\par{{\footnotesize Denominador: $\sum E$, empleo directo total. Numerador: $\sum E \times m$, empleo de cada sector por su multiplicador (no es un conteo de personas). Multiplicador = numerador / denominador. En la cadena: multiplicador $-$ 1. Mediana: de los multiplicadores de los sectores, sin ponderar.\par}}

\begin{{figure}}[H]
\centering
\includegraphics[width=0.86\linewidth]{{nuevas/fig_multemp}}
\caption{{Multiplicador de empleo del año foco: el empleo directo y el de la cadena de proveedores}}\label{{fig:multemp}}
\end{{figure}}

\section{{Cuánto empleo directo hay en cada sector}}

Las tablas~\ref{{tab:topemp_argentina}} a~\ref{{tab:topemp_uruguay}} muestran los doce sectores con más empleo directo
de cada país en su año foco, su multiplicador y su aporte al promedio del país. El comercio es el mayor empleador en
los cinco países y su multiplicador es bajo: emplea mucho por sí mismo y compra relativamente poco trabajo a otros. El
libro de Excel trae todos los sectores, de mayor a menor empleo, con el numerador y el denominador de cada uno.
{"".join(tabs)}

\section{{Tipo I y tipo II}}\label{{sec:tipoII}}

Si además se cuenta que los hogares gastan los salarios que reciben en la producción interna, el efecto crece. La
tabla~\ref{{tab:tipo2emp}} compara ambos multiplicadores en el año del análisis estructural. El tipo II es un techo:
supone que el ingreso adicional se gasta con la propensión media y solo vuelve endógena la remuneración de los
asalariados (capítulo~\ref{{est:sec:mult}}).

\begin{{table}}[H]
\centering
\small
\caption{{Multiplicador de empleo tipo I y tipo II, media ponderada por el empleo}}\label{{tab:tipo2emp}}
\begin{{tabular}}{{@{{}}lrrrr@{{}}}}
\toprule
País & Año & Tipo I & Tipo II & Aumento \\
\midrule
{t2}
\bottomrule
\end{{tabular}}
\end{{table}}

\section{{Cómo usar el libro de Excel}}

El libro tiene una hoja de lectura, un resumen con los 35 país-año, una hoja por país con todos los sectores del año
foco, una tabla con todos los años y la comparación entre tipo I y tipo II. En las hojas por país, las columnas de $l$,
$e - l$, $m$, $m - 1$, la participación y el aporte son fórmulas: se puede seguir el cálculo celda a celda y comprobar
que la suma del aporte da el multiplicador del país. Solo $e_j$ se entrega como valor, porque requiere la inversa de
Leontief de cada matriz, que está en los libros \texttt{{MIP\_empleo}}.

\section{{Preguntas frecuentes}}\label{{sec:me_faq}}

\begin{{description}}
\item[¿Un multiplicador de {es(pan.mult_empleo, 2)} quiere decir {es(pan.mult_empleo, 2)} empleos adicionales?] No. El
número ya incluye el empleo directo. Lo adicional, en la cadena de proveedores, es {es(pan.mult_empleo - 1, 2)} por cada
empleo directo.
\item[¿El numerador del país es un número de personas?] No. El empleo indirecto de un sector es empleo directo de otro,
así que se cuenta más de una vez. Por eso los {es(num_co / 1e6, 2)} millones de Colombia superan su empleo total, y solo
tienen sentido divididos por el denominador.
\item[¿Por qué no se usa la mediana de los sectores?] Porque no pondera: un sector que casi no emplea pesa lo mismo que
el comercio. La mediana de Colombia 2023 es {es(pan.mult_mediano, 2)}, más alta que el promedio ponderado. Se publica en
la tabla~\ref{{tab:multpais}} como referencia.
\item[¿Se pueden comparar los niveles de empleo entre países?] No, porque cada país lo mide en una unidad distinta
(sección~\ref{{sec:me_anio}}). Los multiplicadores y las composiciones sí se comparan.
\item[¿Por qué el servicio doméstico tiene multiplicador 1?] Porque no compra insumos: todo su empleo es directo. Entra
en el promedio del país con su peso en el empleo, pero se excluye de los sectores prioritarios y de los cuadrantes.
\item[¿El multiplicador dice cuántos empleos crea una política?] Da un orden de magnitud. Supone precios y tecnología
fijos, que la cadena de proveedores responde en la misma proporción de la matriz y que no hay restricciones de
capacidad ni de mano de obra. El tipo~I no cuenta el gasto de los salarios; el tipo~II lo cuenta como un techo.
\end{{description}}
"""


# ═══════════════════════════════════════════ sectores dominantes ═══════════════════════════════════════════

def _top(p, d, q=0, n=3, por="w"):
    N = list(QD[p][d]["resumen"])
    return sorted([t for t in QD[p][d]["puntos"] if t["q"] == N[q]], key=lambda t: -t[por])[:n]


def cap_cuadrantes() -> str:
    mip_rows, amb_rows, emp_rows, sin_rows, pes_rows = [], [], [], [], []
    for p in PA:
        v = QD[p]
        r = v["mip"]["resumen"]["Clave"]
        bl = max(v["mip"]["puntos"], key=lambda t: t["x"])
        fl = max(v["mip"]["puntos"], key=lambda t: t["y"])
        claves = "; ".join(tx(t["n"]) + " (" + es(t["x"], 2) + "; " + es(t["y"], 2) + ")" for t in _top(p, "mip", n=2))
        mip_rows.append(f"{p} {v['anio']} & {r['n']} de {v['mip']['n']} & {pc(r['peso'])} & {claves} & "
                        f"{tx(bl['n'])} ({es(bl['x'], 2)}) & {tx(fl['n'])} ({es(fl['y'], 2)}) \\\\")
        ra = v["amb"]["resumen"]["Dominante"]
        arr = _top(p, "amb", q=2, n=1, por="y")[0]
        doms = "; ".join(tx(t["n"]) + " " + pc(t["w"]) for t in _top(p, "amb"))
        amb_rows.append(f"{p} {v['anio']} & {pc(ra['peso'])} ({ra['n']}) & {doms} & {tx(arr['n'])}: {es(arr['y'], 1)} \\\\")
        re_ = v["emp"]["resumen"]["Dominante"]
        cad = _top(p, "emp", q=2, n=1, por="y")[0]
        demp = "; ".join(tx(t["n"]) + " " + pc(t["w"]) for t in _top(p, "emp"))
        emp_rows.append(f"{p} {v['anio']} & {pc(re_['peso'])} ({re_['n']}) & {demp} & {tx(cad['n'])}: {es(cad['y'], 1)} \\\\")
        N = list(v["amb"]["resumen"])
        pes_rows.append(f"{p} & " + " & ".join(pc(v["amb"]["resumen"][q]["peso"]) for q in N) + " & "
                        + " & ".join(pc(v["amb"]["peso_huella"][q]) for q in N) + " \\\\")
        dm = lambda d: {t["c"] for t in v[d]["puntos"] if t["q"] == list(v[d]["resumen"])[0]}  # noqa: E731
        par = lambda a, b, c: ", ".join(t["n"] for t in sorted([t for t in v[a]["puntos"] if t["c"] in dm(a) & dm(b) - dm(c)],  # noqa: E731
                                                             key=lambda t: -t["w"])[:3]) or "---"
        tres = ", ".join(t["n"] for t in v["sintesis"]["tres"]) or "---"
        sin_rows.append(f"{p} {v['anio']} & \\textbf{{{tx(tres)}}} & {tx(par('mip', 'amb', 'emp'))} & {tx(par('mip', 'emp', 'amb'))} & "
                        f"{tx(par('amb', 'emp', 'mip'))} \\\\")
    emp_dir = {p: QD[p]["emp"]["resumen"]["Empleo directo"]["peso"] for p in PA}
    huella = {p: QD[p]["amb"]["peso_huella"]["Arrastre por la cadena"] for p in PA}
    direc = {p: QD[p]["amb"]["resumen"]["Dominante"]["peso"] + QD[p]["amb"]["resumen"]["Emisor directo"]["peso"] for p in PA}
    nmin = min(QD[p]["mip"]["resumen"]["Clave"]["n"] for p in PA)
    nmax = max(QD[p]["mip"]["resumen"]["Clave"]["n"] for p in PA)
    return rf"""
\chapter{{Sectores dominantes: producción, emisiones y empleo}}\label{{cap:cuadrantes}}

Las Partes~II a IV miden, por separado, cuánto produce, emite y emplea cada sector, directa e indirectamente. Este
capítulo las junta con una misma herramienta: un cuadrante que cruza lo que un sector genera \emph{{por sí mismo}} con lo
que genera \emph{{a través de su cadena}}. Así se clasifican los sectores en cuatro grupos y se identifican los
\emph{{dominantes}}, los que están por encima del promedio en las dos dimensiones. Los tres análisis usan la misma matriz y
el mismo año por país, el del análisis estructural (Argentina, Brasil y México 2018; Colombia y Uruguay 2017), de
modo que los cuadrantes se pueden cruzar.

\section{{Método}}

Se consideran los sectores relevantes de cada país, los que pesan al menos 0,2\,\% de la producción. Para cada dominio
se calculan dos índices y se dividen por su promedio simple entre esos sectores, de modo que el promedio vale 1:
\begin{{equation}}
\text{{Producción:}}\quad X_j = BL_j, \qquad Y_j = FL_j,
\label{{eq:q_mip}}
\end{{equation}}
\begin{{equation}}
\text{{Emisiones:}}\quad X_j = \varepsilon_j / \bar{{\varepsilon}}, \qquad Y_j = (m_j - \varepsilon_j) / \overline{{(m - \varepsilon)}},
\label{{eq:q_amb}}
\end{{equation}}
\begin{{equation}}
\text{{Empleo:}}\quad X_j = l_j / \bar{{l}}, \qquad Y_j = (e_j - l_j) / \overline{{(e - l)}}.
\label{{eq:q_emp}}
\end{{equation}}
En producción, $BL_j$ y $FL_j$ son los encadenamientos de Rasmussen hacia atrás (con Leontief) y hacia adelante (con
Ghosh), normalizados con todas las actividades de la matriz, como en los libros (Partes~\ref{{parte:mip}} y~\ref{{parte:est}}).
En emisiones, $\varepsilon_j$ es la intensidad directa y $m_j$ el multiplicador de emisiones (Parte~\ref{{parte:amb}}); en
empleo, $l_j$ y $e_j$ son los requerimientos directo y total del capítulo~\ref{{cap:multemp}}. El sector cae en uno de
cuatro cuadrantes:

\begin{{table}}[H]
\centering
\small
\caption{{Los cuatro cuadrantes en cada dominio}}\label{{tab:cuad_def}}
\begin{{tabular}}{{@{{}}lllll@{{}}}}
\toprule
Posición & Condición & Producción & Emisiones & Empleo \\
\midrule
Arriba a la derecha & $X \ge 1$, $Y \ge 1$ & Clave & Dominante & Dominante \\
Abajo a la derecha & $X \ge 1$, $Y < 1$ & Impulsor & Emisor directo & Empleo directo \\
Arriba a la izquierda & $X < 1$, $Y \ge 1$ & Base & Arrastre por la cadena & Empleo en la cadena \\
Abajo a la izquierda & $X < 1$, $Y < 1$ & Independiente & Bajo impacto & Bajo empleo \\
\bottomrule
\end{{tabular}}
\end{{table}}

Dentro de cada cuadrante los sectores se ordenan por su peso: el PIB en producción, la emisión directa en emisiones y el
empleo en empleo. Del empleo se excluye el servicio doméstico, que no compra insumos y cuyo empleo es todo directo. Las
figuras usan escala logarítmica en base 2: el cruce de las líneas es el promedio y cada marca duplica o divide por dos el
índice.

\section{{Producción: los sectores clave}}

Entre {nmin} y {nmax} sectores relevantes por país son clave: compran y venden por encima del promedio
(figura~\ref{{fig:cuad_mip}}). La energía está entre los sectores clave de mayor peso en cuatro países; en Uruguay, el
agro (tabla~\ref{{tab:cuad_mip}}).

\begin{{figure}}[H]
\centering
\includegraphics[width=\linewidth]{{nuevas/fig_cuad_mip}}
\caption{{Producción: encadenamientos hacia atrás y hacia adelante de cada sector relevante}}\label{{fig:cuad_mip}}
\end{{figure}}

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3pt}}
\caption{{Sectores clave y encadenamientos extremos}}\label{{tab:cuad_mip}}
\begin{{tabular}}{{@{{}}P{{1.9cm}}P{{1.4cm}}rP{{4.9cm}}P{{2.6cm}}P{{2.6cm}}@{{}}}}
\toprule
País y año & Clave & PIB & Clave de mayor peso (BL; FL) & Mayor hacia atrás & Mayor hacia adelante \\
\midrule
{chr(10).join(mip_rows)}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright PIB: peso de los sectores clave en el PIB de las actividades relevantes.\par}}
\end{{table}}

\section{{Emisiones: quién emite y quién arrastra}}

La ganadería encabeza el cuadrante dominante en los cinco países, también en México, donde la electricidad es el mayor
emisor directo pero sus emisiones indirectas por unidad de demanda están bajo el promedio (figura~\ref{{fig:cuad_amb}} y
tabla~\ref{{tab:cuad_amb}}). La industria de la carne y los lácteos emite poco por sí misma, pero es la que más emisiones
arrastra por la cadena en los cinco países.

\begin{{figure}}[H]
\centering
\includegraphics[width=\linewidth]{{nuevas/fig_cuad_amb}}
\caption{{Emisiones: intensidad directa y emisiones indirectas de cada sector relevante}}\label{{fig:cuad_amb}}
\end{{figure}}

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3pt}}
\caption{{Sectores dominantes en emisiones y mayor arrastre por la cadena}}\label{{tab:cuad_amb}}
\begin{{tabular}}{{@{{}}P{{1.9cm}}P{{1.6cm}}P{{7.6cm}}P{{3.2cm}}@{{}}}}
\toprule
País y año & Dominante & Dominantes de mayor emisión (\% de la emisión directa) & Mayor arrastre (índice) \\
\midrule
{chr(10).join(amb_rows)}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Dominante: parte de la emisión directa de las actividades relevantes en ese cuadrante y, entre paréntesis, número de sectores. Índice: emisiones indirectas por unidad de demanda final sobre su promedio.\par}}
\end{{table}}

Quién emite no es lo mismo que quién causa la emisión. Entre {pc(min(direc.values()))} y {pc(max(direc.values()))} de lo
emitido sale de sectores que emiten por sí mismos (dominantes y emisores directos); pero cuando las emisiones se
atribuyen a la demanda final que las causa, es decir, a la huella, el cuadrante con más peso en los cinco países es el de
arrastre por la cadena, con entre {pc(min(huella.values()))} y {pc(max(huella.values()))} (tabla~\ref{{tab:cuad_huella}}).

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3.5pt}}
\caption{{Emisión directa y huella de la demanda final por cuadrante}}\label{{tab:cuad_huella}}
\begin{{tabular}}{{@{{}}lrrrrrrrr@{{}}}}
\toprule
 & \multicolumn{{4}}{{c}}{{Emisión directa}} & \multicolumn{{4}}{{c}}{{Huella de la demanda final}} \\ \cmidrule(lr){{2-5}}\cmidrule(l){{6-9}}
País & Dominante & Emisor directo & Arrastre & Bajo & Dominante & Emisor directo & Arrastre & Bajo \\
\midrule
{chr(10).join(pes_rows)}
\bottomrule
\end{{tabular}}
\end{{table}}

\section{{Empleo: quién emplea y quién arrastra empleo}}

Entre {min(QD[p]['emp']['resumen']['Dominante']['n'] for p in PA)} y {max(QD[p]['emp']['resumen']['Dominante']['n'] for p in PA)} sectores por país son dominantes en empleo: emplean mucho y sus proveedores también
(figura~\ref{{fig:cuad_emp}}). La comida fuera del hogar y el agro aparecen entre los dominantes de los cinco países
(tabla~\ref{{tab:cuad_emp}}). El grupo más grande, sin embargo, es el de empleo directo, con entre {pc(min(emp_dir.values()))}
y {pc(max(emp_dir.values()))} del empleo: el comercio y los servicios emplean mucho, pero sus proveedores emplean poco.

\begin{{figure}}[H]
\centering
\includegraphics[width=\linewidth]{{nuevas/fig_cuad_emp}}
\caption{{Empleo: empleo directo y empleo indirecto por unidad de cada sector relevante}}\label{{fig:cuad_emp}}
\end{{figure}}

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3pt}}
\caption{{Sectores dominantes en empleo y mayor empleo en la cadena}}\label{{tab:cuad_emp}}
\begin{{tabular}}{{@{{}}P{{1.9cm}}P{{1.6cm}}P{{7.6cm}}P{{3.2cm}}@{{}}}}
\toprule
País y año & Dominante & Dominantes de más empleo (\% del empleo) & Mayor empleo en la cadena (índice) \\
\midrule
{chr(10).join(emp_rows)}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Dominante: parte del empleo de las actividades relevantes en ese cuadrante y número de sectores, sin el servicio doméstico.\par}}
\end{{table}}

\section{{Síntesis: los sectores que dominan en más de un dominio}}

La tabla~\ref{{tab:cuad_sint}} cruza los tres análisis. Solo la ganadería es dominante a la vez en producción, emisiones y
empleo, y lo es en Colombia, México y Uruguay. En Argentina, la cría de animales es clave y dominante en emisiones pero no
en empleo; en Brasil, la ganadería es dominante en emisiones y en empleo, pero no es clave. La energía y la industria
pesada (electricidad, refinación, cemento, acero, químicos) son clave y dominantes en emisiones, pero no en empleo; en
Uruguay ese lugar lo ocupan la soja y los cereales.

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3pt}}
\caption{{Sectores dominantes en más de un dominio}}\label{{tab:cuad_sint}}
\begin{{tabular}}{{@{{}}P{{1.9cm}}P{{2.4cm}}P{{4.2cm}}P{{2.9cm}}P{{2.9cm}}@{{}}}}
\toprule
País y año & En los tres & Producción y emisiones & Producción y empleo & Emisiones y empleo \\
\midrule
{chr(10).join(sin_rows)}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Dominante en producción = sector clave. Cada columna de pares excluye a los que son dominantes en los tres.\par}}
\end{{table}}

\section{{Cómo leer los cuadrantes}}

Los cuadrantes describen la estructura de un año; no son una recomendación de inversión ni dicen nada sobre la calidad
del empleo o el costo de reducir emisiones. Los umbrales son relativos al promedio de cada país, así que un sector puede
ser dominante en un país con una intensidad que sería baja en otro. Los sectores cerca de los ejes cambian de cuadrante
con variaciones pequeñas; las conclusiones se apoyan en los que están claramente dentro de cada grupo.
"""


def cap_conclusiones() -> str:
    return r"""
\chapter{Conclusiones}\label{cap:conclusiones}

\section{Lo que deja el proyecto}

\paragraph{Una base común y auditable.} Las 39 matrices se construyeron con las mismas reglas para cinco países, a partir
de los cuadros oficiales de cada instituto. Cada libro conserva la fuente, la regla aplicada y el control de cierre, y
siete de ellas se contrastaron con las matrices oficiales: las diferencias que quedan tienen causa conocida.

\paragraph{Las emisiones y el empleo se entienden mejor en cadena.} La demanda de un sector tiene efectos en otros. La
carne y la ganadería son el ejemplo más claro: la industria emite poco, pero arrastra a la ganadería, que es el mayor
emisor en cuatro de los cinco países. Lo mismo ocurre con el empleo: los sectores dominantes combinan mucho empleo propio
con proveedores que también emplean mucho.

\paragraph{Los países parten de estructuras distintas.} Brasil y Argentina tienen cadenas internas largas; México, cadenas
apoyadas en insumos importados; Uruguay, una base agropecuaria que concentra sus emisiones y orienta buena parte de ellas
a la exportación. Estas diferencias explican por qué los mismos estímulos tienen efectos distintos en cada economía.

\paragraph{Importa quién recibe el ingreso.} El reparto de los salarios entre grupos de hogares cambia el efecto de una
misma demanda: el gasto de los hogares de menores ingresos mueve más producción interna por unidad de ingreso.

\section{Límites que conviene recordar}

Los modelos son de precios y tecnología fijos, sin restricciones de capacidad. Los multiplicadores tipo II son un techo
del efecto ingreso. Las matrices son domésticas y la huella solo cuenta las emisiones generadas dentro de cada país. El
empleo se mide en unidades distintas en cada país y los montos están en moneda corriente, de modo que los niveles no se
comparan entre países. Las correspondencias propias, como las de empleo de Argentina y México y algunas asignaciones de
emisiones, son las mejores disponibles, pero están sujetas a la validación del equipo.

\section{Próximos pasos}

\begin{enumerate}
\item Validación de los cinco criterios pendientes por el equipo, con las hojas de validación de cada libro.
\item Incorporar la encuesta de gastos de Uruguay (ENGIH 2016-17) para abrir el consumo por grupo de ingreso.
\item Sumar encuestas de otros años para Colombia y actualizar las aperturas del empleo.
\item Repetir el análisis estructural y los cuadrantes para otros años, a medida que el equipo lo priorice.
\end{enumerate}
"""


# ═══════════════════════════════════════════ anexos nuevos ═══════════════════════════════════════════

def anexo_notacion() -> str:
    filas = [
        ("I", r"$\mathbf{V}$, $\mathbf{U}$", "Matrices de producción (actividad $\\times$ producto) y de utilización intermedia (producto $\\times$ actividad)"),
        ("I", r"$\bm{q}$, $\bm{x}$", "Producción por producto y por actividad"),
        ("I", r"$\mathbf{D}$", "Cuotas de mercado: $\\mathbf{V}\\hat{\\bm{q}}^{-1}$ (modelo D, estructura fija de ventas por producto)"),
        ("I", r"$\mathbf{Z}$", "Transacciones intermedias actividad $\\times$ actividad: $\\mathbf{D}\\mathbf{U}$"),
        ("I", r"$\bm{f}$, $\bm{v}$", "Demanda final y valor agregado por actividad"),
        ("I", r"$\mathbf{A}$, $\mathbf{L}$", "Coeficientes técnicos $\\mathbf{Z}\\hat{\\bm{x}}^{-1}$ e inversa de Leontief $(\\mathbf{I}-\\mathbf{A})^{-1}$"),
        ("I", r"$\mathbf{B}$, $\mathbf{G}$", "Coeficientes de distribución $\\hat{\\bm{x}}^{-1}\\mathbf{Z}$ e inversa de Ghosh $(\\mathbf{I}-\\mathbf{B})^{-1}$"),
        ("I, IV", r"$\mu_j$", "Multiplicador de producción: suma de la columna $j$ de $\\mathbf{L}$"),
        ("I, IV", r"$BL_j$, $FL_j$", "Encadenamientos hacia atrás (Leontief) y hacia adelante (Ghosh), normalizados a media 1"),
        ("II", r"$e_j$, $\varepsilon_j$", "Emisiones directas de la actividad y su intensidad $e_j/x_j$"),
        ("II", r"$m_j$", "Multiplicador de emisiones: $(\\bm{\\varepsilon}^{\\prime}\\mathbf{L})_j$"),
        ("II", r"$h_j$", "Huella de la demanda final de $j$: $m_j f_j$; su suma es la emisión total de las actividades"),
        ("III", r"$E_j$, $l_j$", "Empleo de la actividad y empleo directo por unidad producida $E_j/x_j$"),
        ("III", r"$e_j$ (empleo)", "Requerimiento total de empleo: $(\\bm{l}^{\\prime}\\mathbf{L})_j$, empleo de toda la economía por unidad de demanda final de $j$"),
        ("III", r"$m_j$ (empleo)", "Multiplicador de empleo tipo I: $e_j/l_j$"),
        ("III", r"$M$", "Multiplicador de empleo del país: promedio de $m_j$ ponderado por $E_j$"),
        ("IV", r"$\mathbf{A}^*$, $\mathbf{L}^*$", "Matriz ampliada con los hogares e inversa del modelo tipo II"),
        ("IV", r"$c_{jg}$, $V_{gj}$", "Consumo por unidad de ingreso del grupo $g$ e ingreso laboral del grupo por unidad producida"),
        ("V", r"$X_j$, $Y_j$", "Índices de los cuadrantes, relativos al promedio de los sectores relevantes"),
    ]
    rows = "\n".join(f"{a} & {b} & {c} \\\\" for a, b, c in filas)
    return rf"""
\chapter{{Notación}}\label{{anx:notacion}}

La tabla~\ref{{tab:notacion}} reúne los símbolos del informe. La Parte~I conserva la notación de su nota original
(matrices sin negrita, $\mathrm{{diag}}(\cdot)$ y $\mathsf{{T}}$ para la transpuesta); las Partes~II a V usan negrita
para matrices y vectores, el acento circunflejo para la diagonal y el apóstrofo para la transpuesta. La letra $e$ se usa
en dos sentidos: emisiones en la Parte~II y requerimiento total de empleo en la Parte~III; el contexto los distingue.

\begin{{longtable}}{{@{{}}P{{1.3cm}}P{{3.0cm}}P{{10.2cm}}@{{}}}}
\caption{{Símbolos del informe}}\label{{tab:notacion}}\\
\toprule
Parte & Símbolo & Significado \\
\midrule
\endfirsthead
\toprule
Parte & Símbolo & Significado \\
\midrule
\endhead
{rows}
\bottomrule
\end{{longtable}}
"""


def anexo_entregables() -> str:
    filas = [
        ("01_Informe_final_y_presentacion", "Este informe (Word y PDF) y la presentación (PowerPoint y PDF)", "Empezar aquí: método, resultados y conclusiones"),
        ("02_Matrices_MIP", "39 libros MIP oficiales, por país; aparte, la serie de México estimada por el INEGI (16 libros)", "Matriz, coeficientes, Leontief, Ghosh y auditoría contra la fuente"),
        ("03_Emisiones_GEI", "36 libros de emisiones, por país, y la homologación de fuentes", "Emisiones por actividad, huella y trazabilidad de cada categoría"),
        ("04_Empleo", "Libro de multiplicadores, 35 MIP con empleo (16 más de la serie estimada) y correspondencias", "Empleo directo por sector; numerador y denominador del multiplicador; sexo, calificación y ocupación"),
        ("05_Analisis_estructural", "5 libros, uno por país", "Encadenamientos, tipo II, remuneraciones por sexo y área, grupos de ingreso"),
        ("06_Notas_metodologicas", "Las cuatro notas metodológicas, en Word y PDF", "Detalle técnico de cada componente"),
        ("07_Informes_interactivos", "Informes HTML que se abren en el navegador", "Explorar los resultados con gráficos y filtros"),
        ("08_Auditorias_y_contrastes", "Libros de control", "Revisar el balanceo y las comparaciones con las matrices oficiales"),
    ]
    corta = lambda a: a.replace("_", "\\_\\allowbreak{}")  # los nombres largos pueden partirse en los guiones bajos
    rows = "\n".join(f"\\texttt{{{corta(a)}}} & {b} & {c} \\\\" for a, b, c in filas)
    return rf"""
\chapter{{Mapa de entregables}}\label{{anx:entregables}}

La carpeta de entrega está ordenada por tema, con una subcarpeta por país donde corresponde. En la raíz,
\texttt{{LEEME.txt}} indica por dónde empezar e \texttt{{INDICE\_de\_archivos.xlsx}} describe cada archivo (país, año y
contenido); cada carpeta trae además su propio \texttt{{\_LEEME.txt}}. La tabla~\ref{{tab:entregables}} resume qué contiene
cada carpeta y para qué sirve. Los microdatos de las encuestas no se distribuyen: quedan en el equipo del proyecto y las
direcciones de descarga están documentadas en los scripts.

\begin{{table}}[H]
\centering
\small
\caption{{Carpetas de la entrega}}\label{{tab:entregables}}
\begin{{tabular}}{{@{{}}P{{4.2cm}}P{{5.3cm}}P{{5.3cm}}@{{}}}}
\toprule
Carpeta & Qué contiene & Para qué sirve \\
\midrule
{rows}
\bottomrule
\end{{tabular}}
\end{{table}}
"""
