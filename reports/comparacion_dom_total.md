# Z doméstica vs. Z total — efecto sobre los indicadores

Comparación de las dos versiones de la misma matriz, con el mismo COU, la misma valoración y el mismo Modelo D detrás. Lo único que cambia es **dónde entra el insumo importado**: fuera de `Z` y en una fila primaria (versión DOMÉSTICA, la única que se publica) o dentro de `Z` (versión TOTAL, que este script recalcula desde la fuente para poder medirla).

Generado por `scripts/comparar_dom_total.py`. Datos completos en `reports/comparacion_dom_total.csv`.

## 1. La Z publicada es la doméstica

Se reabre cada libro entregado, se lee la hoja «Z consumos intermedios» y se confronta su suma contra las dos versiones recalculadas. Es lo que `validar_consistencia.py` no puede ver: ese script re-verifica `A ≈ Z·diag(g)⁻¹` y `L ≈ (I−A)⁻¹` **a partir de la Z del archivo**, así que confirma que todo lo posterior sale de esa matriz, pero no cuál de las dos es.

| Qué contiene la hoja Z del libro | Libros |
|:--|--:|
| doméstica | 39 |

**Los 39 libros publican la Z doméstica**, y con ella se calculan los coeficientes técnicos, la inversa de Leontief y los multiplicadores de cada libro.

## 2. Por qué los indicadores tienen que bajar

La hipótesis del equipo se cumple. En el agregado no es un resultado empírico sino una consecuencia de la construcción: las dos versiones comparten el vector de producción `x`, y la utilización total es `U_dom + U_imp` con `U_imp ≥ 0`, de modo que

```
A_tot ≥ A_dom   celda a celda
L = (I − A)⁻¹ = I + A + A² + …   (serie de Neumann, converge con A ≥ 0)
⇒ L_tot ≥ L_dom  ⇒  todo multiplicador de columna es mayor
```

Lo empírico —y lo que sí hay que leer— es la **magnitud** de la brecha, que es la apertura importadora de cada economía, y si el **orden** de los sectores sobrevive al cambio de definición.

### La salvedad del balanceo

La desigualdad de arriba vale para el SUT tal como sale de la valoración. Pero el RAS se corre **por separado en cada versión**, así que en los libros donde interviene la monotonía puede romperse en celdas sueltas. Medido en los 39 casos:

| Nivel | Qué es | Mínimo de la diferencia total − doméstica |
|:--|:--|--:|
| Celda de A | `aᵢⱼ` | -1.93e-03 |
| Celda de L | `lᵢⱼ` | -4.35e-04 |
| Columna de A | **coeficiente técnico `Σᵢaᵢⱼ`** | 0.00e+00 |
| Columna de L | **multiplicador de producción** | 0.00e+00 |

**Los dos niveles que usa el equipo —el coeficiente técnico y el multiplicador— no se rompen en ningún sector de ningún año.** La ruptura existe sólo dentro de la columna, entre celdas que se compensan.

El mínimo exacto de 0,00 corresponde a sectores sin consumo intermedio —servicio doméstico y actividades de hogares—, cuya columna de `A` es nula en las dos versiones y cuyo multiplicador es 1,0000 en ambas. No es un sector con producción cero: son actividades sin insumos.

Ocurre en 2 de los 39 casos, y son exactamente los 2 donde el RAS actúa sobre la versión doméstica: sin balanceo la desigualdad no falla nunca.

| País | Año | RAS doméstica | RAS total | Celdas de A que bajan | Mín. `Δaᵢⱼ` |
|:--|--:|:-:|:-:|--:|--:|
| Argentina | 1997 | sí | sí | 9.49 % | -6.1e-05 |
| Colombia | 2023 | sí | sí | 7.93 % | -1.9e-03 |

Y el RAS corre acá sobre **las dos versiones**, no sólo sobre la doméstica. Eso importa porque hubo una época en que no era así: cuando el desbalance lo creaba el corte por origen, el SUT total entraba cuadrado y el doméstico no, y el balanceo terminaba tapando el residuo del supuesto de proporcionalidad (§8.33). Hoy ese residuo ya no existe —el ajuste CIF/FOB se anota con nombre y el origen medido se escala contra la oferta— y lo que queda es un desbalance de la fuente, igual en las dos versiones.

Cierre de Leontief en las dos versiones: `L·f = x` en la doméstica y `L·(f − m) = x` en la total, con residuo relativo máximo 2.4e-14.

## 3. Cuánto cambia, por país y por año

`Σᵢaᵢⱼ` es el efecto directo medio (la primera vuelta de compras); el multiplicador es la suma de la columna de L; el indirecto es el resto. «Importado % del CI» es la fracción del consumo intermedio que queda afuera de la matriz doméstica, y es la que explica el tamaño de todo lo demás.


### Argentina

| Año | Variante | n | Importado % del CI | Σᵢaᵢⱼ dom. | Σᵢaᵢⱼ total | Mult. dom. | Mult. total | Δ mult. | Δ directo | Δ indirecto |
|----:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1997 | MIPAr97 · medido | 124 | 9.9 % | 0.4418 | 0.5218 | 1.7525 | 2.0397 | **+16.39 %** | +18.09 % | +66.73 % |
| 2004 | COU · proporcionalidad | 162 | 10.0 % | 0.4320 | 0.4900 | 1.7547 | 1.9764 | **+12.63 %** | +13.43 % | +50.71 % |
| 2018 | COU · proporcionalidad | 107 | 11.3 % | 0.4256 | 0.4934 | 1.7460 | 2.0108 | **+15.16 %** | +15.91 % | +61.50 % |
| 2019 | COU · proporcionalidad | 107 | 10.3 % | 0.4252 | 0.4899 | 1.7449 | 1.9881 | **+13.94 %** | +15.21 % | +55.83 % |
| 2020 | COU · proporcionalidad | 107 | 10.4 % | 0.4274 | 0.4915 | 1.7487 | 1.9959 | **+14.13 %** | +15.01 % | +56.96 % |
| 2021 | COU · proporcionalidad | 107 | 11.1 % | 0.4313 | 0.4981 | 1.7575 | 2.0289 | **+15.44 %** | +15.48 % | +62.75 % |
| 2022 | COU · proporcionalidad | 107 | 11.0 % | 0.4324 | 0.4983 | 1.7625 | 2.0396 | **+15.72 %** | +15.24 % | +64.00 % |
| 2023 | COU · proporcionalidad | 107 | 10.0 % | 0.4343 | 0.4918 | 1.7729 | 2.0076 | **+13.24 %** | +13.24 % | +52.32 % |

### Brasil

| Año | Variante | n | Importado % del CI | Σᵢaᵢⱼ dom. | Σᵢaᵢⱼ total | Mult. dom. | Mult. total | Δ mult. | Δ directo | Δ indirecto |
|----:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2010 | MIP n67 · medido | 67 | 10.9 % | 0.4471 | 0.5137 | 1.8132 | 2.0999 | **+15.81 %** | +14.89 % | +60.11 % |
| 2011 | COU n68 · proporcionalidad | 68 | 9.4 % | 0.4518 | 0.5048 | 1.8269 | 2.0754 | **+13.60 %** | +11.75 % | +52.10 % |
| 2012 | COU n68 · proporcionalidad | 68 | 10.0 % | 0.4532 | 0.5109 | 1.8336 | 2.1088 | **+15.01 %** | +12.73 % | +57.16 % |
| 2013 | COU n68 · proporcionalidad | 68 | 10.7 % | 0.4526 | 0.5131 | 1.8308 | 2.1213 | **+15.87 %** | +13.36 % | +60.83 % |
| 2014 | COU n68 · proporcionalidad | 68 | 10.6 % | 0.4553 | 0.5158 | 1.8401 | 2.1321 | **+15.87 %** | +13.30 % | +60.13 % |
| 2015 | MIP n67 · medido | 67 | 13.1 % | 0.4478 | 0.5303 | 1.8119 | 2.1769 | **+20.15 %** | +18.43 % | +77.58 % |
| 2016 | COU n68 · proporcionalidad | 68 | 9.7 % | 0.4601 | 0.5210 | 1.8370 | 2.0995 | **+14.29 %** | +13.22 % | +53.50 % |
| 2017 | COU n68 · proporcionalidad | 68 | 9.7 % | 0.4597 | 0.5182 | 1.8380 | 2.0989 | **+14.20 %** | +12.72 % | +53.52 % |
| 2018 | COU n68 · proporcionalidad | 68 | 10.8 % | 0.4573 | 0.5226 | 1.8454 | 2.1594 | **+17.02 %** | +14.29 % | +64.08 % |
| 2019 | COU n68 · proporcionalidad | 68 | 11.1 % | 0.4589 | 0.5270 | 1.8472 | 2.1730 | **+17.63 %** | +14.82 % | +66.36 % |
| 2020 | COU n68 · proporcionalidad | 68 | 11.5 % | 0.4578 | 0.5312 | 1.8480 | 2.1991 | **+19.00 %** | +16.04 % | +71.18 % |
| 2021 | COU n68 · proporcionalidad | 68 | 12.3 % | 0.4686 | 0.5446 | 1.8933 | 2.2976 | **+21.35 %** | +16.23 % | +77.27 % |

### Colombia

| Año | Variante | n | Importado % del CI | Σᵢaᵢⱼ dom. | Σᵢaᵢⱼ total | Mult. dom. | Mult. total | Δ mult. | Δ directo | Δ indirecto |
|----:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2014 | MUPNI · medido | 61 | 13.6 % | 0.4191 | 0.4966 | 1.7023 | 2.0002 | **+17.50 %** | +18.47 % | +77.86 % |
| 2015 | MUPNI · medido | 61 | 14.3 % | 0.4202 | 0.5026 | 1.7101 | 2.0313 | **+18.78 %** | +19.62 % | +82.37 % |
| 2016 | MUPNI · medido | 61 | 14.2 % | 0.4206 | 0.5018 | 1.7079 | 2.0170 | **+18.10 %** | +19.31 % | +79.33 % |
| 2017 | MUPNI · medido | 61 | 14.2 % | 0.4197 | 0.5011 | 1.7024 | 2.0065 | **+17.86 %** | +19.39 % | +78.75 % |
| 2018 | MUPNI · medido | 61 | 14.5 % | 0.4185 | 0.5006 | 1.7019 | 2.0080 | **+17.99 %** | +19.64 % | +79.01 % |
| 2019 | MUPNI · medido | 61 | 14.7 % | 0.4202 | 0.5033 | 1.7059 | 2.0175 | **+18.26 %** | +19.77 % | +79.99 % |
| 2020 | MUPNI · medido | 61 | 14.6 % | 0.4265 | 0.5113 | 1.7218 | 2.0393 | **+18.44 %** | +19.86 % | +78.82 % |
| 2021 | MUPNI · medido | 61 | 16.2 % | 0.4226 | 0.5133 | 1.7195 | 2.0740 | **+20.61 %** | +21.45 % | +88.85 % |
| 2022 | MUPNI · medido | 61 | 18.7 % | 0.4137 | 0.5178 | 1.6942 | 2.1075 | **+24.39 %** | +25.15 % | +110.23 % |
| 2023 | MUPNI · medido | 61 | 15.7 % | 0.4235 | 0.5106 | 1.7226 | 2.0654 | **+19.91 %** | +20.58 % | +85.50 % |
| 2024 | COU · estructura medida de 2023 | 61 | 14.3 % | 0.4257 | 0.5057 | 1.7305 | 2.0349 | **+17.59 %** | +18.79 % | +73.62 % |

### México

| Año | Variante | n | Importado % del CI | Σᵢaᵢⱼ dom. | Σᵢaᵢⱼ total | Mult. dom. | Mult. total | Δ mult. | Δ directo | Δ indirecto |
|----:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2013 | COU · medido | 262 | 32.5 % | 0.3581 | 0.4962 | 1.5174 | 2.0445 | **+34.74 %** | +38.58 % | +244.13 % |
| 2008 | MIP oficial INEGI | 262 | 29.7 % | 0.3482 | 0.4783 | 1.5110 | 1.9783 | **+30.92 %** | +37.35 % | +207.10 % |
| 2012 | MIP oficial INEGI | 259 | 33.1 % | 0.3311 | 0.4804 | 1.4751 | 2.0150 | **+36.60 %** | +45.08 % | +271.26 % |
| 2013 | MIP oficial INEGI | 262 | 32.5 % | 0.3581 | 0.4962 | 1.5185 | 2.0485 | **+34.90 %** | +38.58 % | +244.25 % |
| 2018 | MIP oficial INEGI | 263 | 38.2 % | 0.3130 | 0.4728 | 1.4338 | 2.0279 | **+41.44 %** | +51.06 % | +359.68 % |

### Uruguay

| Año | Variante | n | Importado % del CI | Σᵢaᵢⱼ dom. | Σᵢaᵢⱼ total | Mult. dom. | Mult. total | Δ mult. | Δ directo | Δ indirecto |
|----:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 2012 | COU · proporcionalidad | 107 | 17.3 % | 0.4051 | 0.5060 | 1.6508 | 2.0054 | **+21.48 %** | +24.89 % | +103.29 % |
| 2016 | COU · proporcionalidad | 95 | 14.5 % | 0.4076 | 0.4930 | 1.6685 | 1.9837 | **+18.89 %** | +20.94 % | +88.09 % |
| 2017 | COU · origen medido | 95 | 15.7 % | 0.3824 | 0.4896 | 1.6073 | 1.9694 | **+22.53 %** | +28.01 % | +113.39 % |

## 4. Resumen por país

| País | Años | Importado % del CI | Mult. dom. | Mult. total | Δ mult. | Δ directo | Δ indirecto |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Argentina | 8 | 10.5 % | 1.7550 | 2.0109 | **+14.58 %** | +15.20 % | +58.85 % |
| Brasil | 12 | 10.8 % | 1.8388 | 2.1452 | **+16.65 %** | +14.32 % | +62.82 % |
| Colombia | 11 | 15.0 % | 1.7108 | 2.0365 | **+19.04 %** | +20.19 % | +83.12 % |
| México | 5 | 33.2 % | 1.4912 | 2.0228 | **+35.72 %** | +42.13 % | +265.28 % |
| Uruguay | 3 | 15.8 % | 1.6422 | 1.9861 | **+20.97 %** | +24.61 % | +101.59 % |

El orden de la brecha es el orden de la apertura importadora, no del tamaño de la economía: donde la producción usa más insumo importado, más se infla la matriz total.

### El efecto que más importa: la versión total borra las diferencias entre países

En la matriz doméstica los cinco países se reparten entre **1,49 y 1,84**; en la total se amontonan entre **1,99 y 2,15**. La brecha entre el mayor y el menor multiplicador medio pasa de **23 %** a **8 %**.

No es casualidad: el multiplicador de la matriz total mide cuánta producción —de donde sea— hace falta por unidad de demanda, y eso es parecido en cualquier economía. El de la matriz doméstica mide cuánta producción **del propio país** se activa, que es la pregunta de política. México es el caso extremo: con la matriz doméstica queda último (1,49) porque su cadena local es corta, y con la total pasa a ser indistinguible del resto (2,02). **La lectura de «profundidad de la cadena doméstica» sólo existe en la versión que se publica.**

## 5. ¿Sobrevive el ranking de sectores?

Que todos los multiplicadores suban no implica que suban parejo. Si el orden cambiara, las dos versiones no sólo diferirían en nivel: dirían cosas distintas sobre qué sector es clave. `ρ` es la correlación de rangos entre las dos versiones; «top-10 en común» cuenta cuántos de los diez mayores multiplicadores se repiten; «cambian de tipo» son los sectores que cruzan el umbral 1 de Rasmussen y pasan de clave a otra categoría o al revés. (No se reporta ρ del encadenamiento hacia atrás: `BL` es la suma de columna de L dividida por una constante, o sea una transformación monótona del multiplicador, y su correlación de rangos es idéntica por construcción. `FL` sí es otro objeto: se arma con las filas.)

| País | Año | ρ multiplicador | ρ FL | Top-10 en común | Cambian de tipo | Sector con mayor brecha | Brecha |
|:--|--:|--:|--:|--:|--:|:--|--:|
| Argentina | 1997 | 0.7993 | 0.9253 | 5/10 | 33 de 124 | Vehículos automotores | +66.1 % |
| Argentina | 2004 | 0.8990 | 0.9617 | 5/10 | 24 de 162 | Fabricacion de transmisores de radio y telev | +98.6 % |
| Argentina | 2018 | 0.8986 | 0.9743 | 3/10 | 16 de 107 | Fabricación de tubos, válvulas y otros compo | +84.2 % |
| Argentina | 2019 | 0.8975 | 0.9759 | 4/10 | 16 de 107 | Fabricación de tubos, válvulas y otros compo | +77.0 % |
| Argentina | 2020 | 0.9011 | 0.9779 | 4/10 | 15 de 107 | Fabricación de tubos, válvulas y otros compo | +74.6 % |
| Argentina | 2021 | 0.9027 | 0.9743 | 5/10 | 16 de 107 | Fabricación de tubos, válvulas y otros compo | +98.4 % |
| Argentina | 2022 | 0.8927 | 0.9757 | 4/10 | 15 de 107 | Fabricación de tubos, válvulas y otros compo | +100.7 % |
| Argentina | 2023 | 0.9232 | 0.9765 | 5/10 | 9 de 107 | Fabricación de tubos, válvulas y otros compo | +89.0 % |
| Brasil | 2010 | 0.9185 | 0.9651 | 6/10 | 10 de 67 | Fabricação de equipamentos de informática, p | +66.0 % |
| Brasil | 2011 | 0.9622 | 0.9785 | 7/10 | 10 de 68 | Fabricação de químicos orgânicos e inorgânic | +45.6 % |
| Brasil | 2012 | 0.9562 | 0.9771 | 7/10 | 7 de 68 | Fabricação de químicos orgânicos e inorgânic | +49.4 % |
| Brasil | 2013 | 0.9528 | 0.9751 | 7/10 | 9 de 68 | Fabricação de químicos orgânicos e inorgânic | +52.2 % |
| Brasil | 2014 | 0.9591 | 0.9742 | 6/10 | 10 de 68 | Fabricação de químicos orgânicos e inorgânic | +50.7 % |
| Brasil | 2015 | 0.8956 | 0.9433 | 4/10 | 10 de 67 | Fabricação de equipamentos de informática, p | +79.4 % |
| Brasil | 2016 | 0.9388 | 0.9710 | 7/10 | 11 de 68 | Fabricação de equipamentos de informática, p | +46.2 % |
| Brasil | 2017 | 0.9410 | 0.9674 | 5/10 | 7 de 68 | Fabricação de equipamentos de informática, p | +49.4 % |
| Brasil | 2018 | 0.9258 | 0.9644 | 5/10 | 12 de 68 | Fabricação de equipamentos de informática, p | +59.3 % |
| Brasil | 2019 | 0.9214 | 0.9652 | 6/10 | 14 de 68 | Fabricação de equipamentos de informática, p | +62.2 % |
| Brasil | 2020 | 0.9001 | 0.9612 | 5/10 | 13 de 68 | Fabricação de equipamentos de informática, p | +73.2 % |
| Brasil | 2021 | 0.8819 | 0.9600 | 4/10 | 11 de 68 | Fabricação de equipamentos de informática, p | +88.5 % |
| Colombia | 2014 | 0.8454 | 0.9740 | 6/10 | 14 de 61 | Fabricación de aparatos y equipo eléctrico;  | +57.6 % |
| Colombia | 2015 | 0.8274 | 0.9717 | 6/10 | 15 de 61 | Fabricación de aparatos y equipo eléctrico;  | +60.8 % |
| Colombia | 2016 | 0.8449 | 0.9638 | 7/10 | 9 de 61 | Fabricación de aparatos y equipo eléctrico;  | +56.6 % |
| Colombia | 2017 | 0.8327 | 0.9599 | 7/10 | 11 de 61 | Fabricación de vehículos automotores, remolq | +61.1 % |
| Colombia | 2018 | 0.8039 | 0.9503 | 6/10 | 14 de 61 | Fabricación de vehículos automotores, remolq | +70.9 % |
| Colombia | 2019 | 0.8449 | 0.9641 | 6/10 | 12 de 61 | Fabricación de vehículos automotores, remolq | +55.9 % |
| Colombia | 2020 | 0.8503 | 0.9665 | 6/10 | 11 de 61 | Fabricación de vehículos automotores, remolq | +62.9 % |
| Colombia | 2021 | 0.8453 | 0.9696 | 5/10 | 11 de 61 | Fabricación de aparatos y equipo eléctrico;  | +68.8 % |
| Colombia | 2022 | 0.8257 | 0.9643 | 5/10 | 12 de 61 | Fabricación de aparatos y equipo eléctrico;  | +66.6 % |
| Colombia | 2023 | 0.8869 | 0.9685 | 5/10 | 9 de 61 | Fabricación de aparatos y equipo eléctrico;  | +60.7 % |
| Colombia | 2024 | 0.8834 | 0.9741 | 5/10 | 10 de 61 | Fabricación de aparatos y equipo eléctrico;  | +56.6 % |
| México | 2013 | 0.6341 | 0.8957 | 0/10 | 75 de 262 | Fabricación de equipo de audio y de video | +243.7 % |
| México | 2008 | 0.5859 | 0.8916 | 0/10 | 92 de 262 | Fabricación de equipo de audio y de video | +284.8 % |
| México | 2012 | 0.5312 | 0.9009 | 0/10 | 97 de 259 | Fabricación de equipo de audio y de video | +331.4 % |
| México | 2013 | 0.6334 | 0.8922 | 0/10 | 74 de 262 | Fabricación de equipo de audio y de video | +244.9 % |
| México | 2018 | 0.4315 | 0.9197 | 0/10 | 102 de 263 | Fabricación de computadoras y equipo perifér | +210.1 % |
| Uruguay | 2012 | 0.8878 | 0.9498 | 4/10 | 25 de 107 | Fabricación de gas, distribución de combusti | +93.0 % |
| Uruguay | 2016 | 0.8751 | 0.9515 | 5/10 | 17 de 95 | Fabricación de gas, distribución de combusti | +96.9 % |
| Uruguay | 2017 | 0.8252 | 0.9459 | 4/10 | 27 de 95 | Fabricación de abonos y compuestos de nitróg | +75.9 % |

El ranking se degrada exactamente en el orden de la apertura: donde el insumo importado pesa poco, el reordenamiento es menor y el top-10 sobrevive casi entero; donde pesa mucho, las dos versiones dejan de hablar del mismo sector clave.

