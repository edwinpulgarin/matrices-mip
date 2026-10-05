# STATUS — nuestras matrices contra las MIP oficiales

Qué matrices reproducen la MIP que publica el instituto y cuáles no.
Se genera cruzando el inventario de libros con el resultado del arnés en R;
no recalcula nada.

## Cómo se lee el veredicto

| Veredicto | Qué significa |
|:--|:--|
| **IGUAL** | Reproduce la matriz oficial: desvío absoluto por debajo del 0.1 % |
| **IGUAL EN COLUMNAS** | El consumo intermedio de cada sector coincide exacto —o sea que el dato, la valoración, el corte por origen y el balanceo son los del instituto— pero el reparto por filas difiere, porque el instituto arma su matriz `D` con más detalle de productos del que publica |
| **IGUAL EN AGREGADO** | Sólo para matrices de coeficientes (`A`, `L`), donde la prueba de columnas no aplica —la columna de `L` es un multiplicador, no una suma de pesos—: el agregado queda dentro del 1 % y la diferencia que resta está en el reparto por filas |
| **CERCA EN COLUMNAS** | El consumo intermedio por sector no da exacto pero difiere menos del 1 % de la suma de la matriz: es el orden del reparto proporcional de impuestos y márgenes, no un problema de datos |
| **DISTINTA** | Ni siquiera las columnas se acercan: hay diferencia de datos |
| **SIN CONTRASTE** | El país publica MIP para ese año pero falta algo para compararla; el motivo va en la fila |

## Resultado

| País | Año | Objeto | Veredicto | Detalle |
|:--|:--|:--|:--|:--|
| Argentina | 1997 | Z | IGUAL EN COLUMNAS | suma +0.0000 % · máx. dif. columna 7.8e-06 · correlación 0.9798 · desvío 21.99 % |
| Argentina | 2004 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — la única MIP publicada es la de 1997 |
| Argentina | 2018 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — la única MIP publicada es la de 1997 |
| Argentina | 2019 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — la única MIP publicada es la de 1997 |
| Argentina | 2020 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — la única MIP publicada es la de 1997 |
| Argentina | 2021 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — la única MIP publicada es la de 1997 |
| Argentina | 2022 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — la única MIP publicada es la de 1997 |
| Argentina | 2023 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — la única MIP publicada es la de 1997 |
| Brasil | 2010 | A | IGUAL | suma -0.0070 % · máx. dif. columna 1.7e-03 · correlación 1.0000 · desvío 0.03 % |
| Brasil | 2010 | D | IGUAL | suma -0.0000 % · máx. dif. columna 3.0e-06 · correlación 1.0000 · desvío 0.00 % |
| Brasil | 2010 | L | IGUAL | suma -0.0032 % · máx. dif. columna 3.6e-03 · correlación 1.0000 · desvío 0.01 % |
| Brasil | 2011 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2012 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2013 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2014 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2015 | A | IGUAL | suma -0.0034 % · máx. dif. columna 8.9e-04 · correlación 1.0000 · desvío 0.01 % |
| Brasil | 2015 | D | IGUAL | suma +0.0000 % · máx. dif. columna 3.0e-06 · correlación 1.0000 · desvío 0.00 % |
| Brasil | 2015 | L | IGUAL | suma -0.0018 % · máx. dif. columna 1.5e-03 · correlación 1.0000 · desvío 0.00 % |
| Brasil | 2016 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2017 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2018 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2019 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2020 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Brasil | 2021 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el IBGE publica MIP sólo para 2010 y 2015 |
| Colombia | 2014 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el DANE publica MIP para 2015, 2017, 2019 y 2021 |
| Colombia | 2015 | reconstruida | SIN CONTRASTE | el DANE publica MIP 2015, pero el anexo no está en el patrón de URL de 2019 y 2021 |
| Colombia | 2016 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el DANE publica MIP para 2015, 2017, 2019 y 2021 |
| Colombia | 2017 | reconstruida | SIN CONTRASTE | el DANE publica MIP 2017, pero el anexo no está en el patrón de URL de 2019 y 2021 |
| Colombia | 2018 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el DANE publica MIP para 2015, 2017, 2019 y 2021 |
| Colombia | 2019 | L dom. | IGUAL EN AGREGADO | suma +0.1976 % · máx. dif. columna 5.0e-02 · correlación 0.9997 · desvío 3.86 % |
| Colombia | 2019 | L total | IGUAL EN AGREGADO | suma +0.2821 % · máx. dif. columna 4.3e-02 · correlación 0.9995 · desvío 4.80 % |
| Colombia | 2019 | Z | CERCA EN COLUMNAS | suma -0.0469 % · máx. dif. columna 6.0e+02 · correlación 0.9972 · desvío 9.18 % |
| Colombia | 2020 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el DANE publica MIP para 2015, 2017, 2019 y 2021 |
| Colombia | 2021 | L dom. | IGUAL EN AGREGADO | suma +0.2416 % · máx. dif. columna 4.5e-02 · correlación 0.9997 · desvío 4.24 % |
| Colombia | 2021 | L total | IGUAL EN AGREGADO | suma +0.2529 % · máx. dif. columna 7.3e-02 · correlación 0.9994 · desvío 5.33 % |
| Colombia | 2021 | Z | IGUAL EN COLUMNAS | suma +0.0000 % · máx. dif. columna 6.0e-06 · correlación 0.9961 · desvío 10.54 % |
| Colombia | 2022 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el DANE publica MIP para 2015, 2017, 2019 y 2021 |
| Colombia | 2023 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el DANE publica MIP para 2015, 2017, 2019 y 2021 |
| Colombia | 2024 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el DANE publica MIP para 2015, 2017, 2019 y 2021 |
| Mexico | 2008 | OFICIAL | — | es la matriz oficial: no se contrasta contra sí misma |
| Mexico | 2013 | OFICIAL | — | es la matriz oficial: no se contrasta contra sí misma |
| Mexico | 2013 | Z | IGUAL EN COLUMNAS | suma +0.0000 % · máx. dif. columna 1.3e-05 · correlación 0.9998 · desvío 3.21 % |
| Mexico | 2018 | OFICIAL | — | es la matriz oficial: no se contrasta contra sí misma |
| Uruguay | 2012 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el BCU publica MIP sólo para 2016 |
| Uruguay | 2016 | reconstruida | SIN CONTRASTE | el BCU publica producto×producto (128×128, Modelo B) y sólo 11 sectores en industria×industria; no publica la correspondencia con el COU y su metodología es un PDF escaneado |
| Uruguay | 2017 | reconstruida | sin MIP oficial | no hay MIP oficial para ese año — el BCU publica MIP sólo para 2016 |

## Resumen

- **6** comparaciones dan **igual** a la oficial
- **3** coinciden en columnas y difieren en filas
- **1** difieren en columnas por debajo del 1 %
- **4** son matrices de coeficientes que coinciden en el agregado
- **0** difieren también en columnas
- **3** tienen MIP oficial pero no se pudo contrastar

El resto de los libros corresponde a años en los que el país no publica MIP: son justamente los que este trabajo produce por primera vez.

## Colombia: el corte por origen deja de ser un supuesto desde 2026-10-03

Hasta la sesión de 2026-10-03, Colombia 2019-2024 reparía el corte doméstico/importado por proporcionalidad o por la estructura medida de 2019 extrapolada (§8.33), y contra el Cuadro 5 del DANE en 2021 eso dejaba un +4,52 % de insumo importado de más dentro de la matriz doméstica. El DANE publicó un vintage nuevo de la MUPNI (`DANE_MUPNI_2022-2023p.xlsx`, acumulativo, 2014-2023p) que **mide el origen celda a celda hasta 2023**, no sólo 2019: `Z` 2021 ahora reproduce el Cuadro 5 **exacto** (+0,0000 %, antes +4,52 %), y 2019 queda a −0,05 % (el vintage revisó ligeramente ese año). Sólo 2024p sigue sin MUPNI y usa la estructura medida de 2023 extrapolada.

Lo que todavía no cierra del todo es `L` (3,9-5,3 % de desvío, correlación ~0,997): eso es el puente de clasificación 61 (COU) vs 68 (MIP del DANE) actividades, no el dato ni el método — la matriz `D` del instituto tiene más detalle de producto del que el COU publica. Ver `sesgo_proporcionalidad.md` y `colombia_todos.md`.
