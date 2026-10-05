# ¿Dónde interviene el balanceo RAS, y cuánto?

El RAS (Handbook, Cap. 11) es el **único paso de toda la cadena que cambia celdas sin que lo mande una identidad contable**. Ajusta la utilización hasta que la oferta y el uso cierren a la vez por producto y por industria: escala las filas para que den su total, después las columnas, y repite hasta converger. Es también el único paso que no se puede rehacer con aritmética directa entre las hojas del libro, por ser iterativo.

Por eso conviene tenerlo acotado y a la vista. Este cuadro dice, matriz por matriz, si corrió y cuánto movió.

**El RAS sólo corre si el SUT entra sin cerrar.** Cuando el cuadro que publica el instituto cumple las identidades por sí solo, el ajuste se omite y el libro lo declara. Así que la columna «desbalance al entrar» mide la **calidad del cuadro publicado**, no la del pipeline.

## Resumen

- **9 de 35 matrices no necesitan RAS**: entran cumpliendo las identidades y el ajuste no se ejecuta.
- **26 lo necesitan**, y el reporte dice cuánto mueve cada una.
- **3 más** (las MIP oficiales de INEGI) no pasan siquiera por el SUT: la matriz viene ya construida por el instituto.

## El cuadro

Ordenado de menor a mayor intervención: arriba las que se pueden cerrar sin discusión, abajo las que hay que mirar.

| # | País | Año | ¿RAS? | Desbalance al entrar | Mueve de U | Peor celda | Negativos fijos | fila = columna | Mult. |
|--:|:--|--:|:--:|--:|--:|--:|--:|--:|--:|
| 1 | Colombia | 2021 | **no** | 5.6e-16 | 0.0000 % | 0 | — | 6.5e-16 | 2.0726 |
| 2 | Brasil | 2019 | **no** | 1.6e-15 | 0.0000 % | 0 | — | 6.3e-16 | 2.1730 |
| 3 | Brasil | 2018 | **no** | 3.2e-15 | 0.0000 % | 0 | — | 7.3e-16 | 2.1594 |
| 4 | Colombia | 2020 | **no** | 6.0e-15 | 0.0000 % | 0 | — | 5.6e-16 | 2.0293 |
| 5 | Colombia | 2017 | **no** | 8.3e-15 | 0.0000 % | 0 | — | 6.3e-16 | 2.0011 |
| 6 | Colombia | 2016 | **no** | 1.9e-14 | 0.0000 % | 0 | — | 1.5e-15 | 2.0107 |
| 7 | Colombia | 2019 | **no** | 2.0e-14 | 0.0000 % | 0 | — | 9.4e-16 | 2.0121 |
| 8 | Colombia | 2022 | **no** | 2.2e-14 | 0.0000 % | 0 | — | 8.2e-16 | 2.1087 |
| 9 | Colombia | 2018 | **no** | 3.8e-14 | 0.0000 % | 0 | — | 1.1e-15 | 2.0029 |
| 10 | Argentina | 2004 | sí | 7.6e-05 | 0.0000 % | 0 | 14 | 8.7e-13 | 1.9764 |
| 11 | México | 2013 | sí | 2.6e-05 | 0.0002 % | 1 | 30 | 2.2e-12 | 2.0445 |
| 12 | Colombia | 2015 | sí | 2.4e-04 | 0.0011 % | 1 | 15 | 4.7e-13 | 2.0237 |
| 13 | Brasil | 2015 | sí | 2.9e-04 | 0.0044 % | 8 | 46 | 4.9e-13 | 2.1768 |
| 14 | Brasil | 2021 | sí | 2.2e-04 | 0.0065 % | 53 | 27 | 5.2e-13 | 2.2976 |
| 15 | Brasil | 2010 | sí | 9.6e-04 | 0.0136 % | 16 | 18 | 4.3e-13 | 2.0998 |
| 16 | Colombia | 2024 | sí | 8.6e-04 | 0.0144 % | 8 | 22 | 6.2e-13 | 2.0349 |
| 17 | Brasil | 2017 | sí | 6.3e-04 | 0.0265 % | 149 | 37 | 4.9e-13 | 2.0996 |
| 18 | Brasil | 2014 | sí | 8.3e-04 | 0.0365 % | 156 | 34 | 5.1e-13 | 2.1323 |
| 19 | Uruguay | 2016 | sí | 1.4e-02 | 0.0433 % | 43 | 20 | 7.0e-13 | 1.9837 |
| 20 | Brasil | 2012 | sí | 1.2e-03 | 0.0454 % | 150 | 26 | 4.8e-13 | 2.1091 |
| 21 | Brasil | 2011 | sí | 1.4e-03 | 0.0511 % | 171 | 14 | 4.6e-13 | 2.0757 |
| 22 | Brasil | 2020 | sí | 2.9e-03 | 0.0522 % | 89 | 38 | 4.9e-13 | 2.1992 |
| 23 | Brasil | 2013 | sí | 1.3e-03 | 0.0540 % | 212 | 20 | 4.9e-13 | 2.1216 |
| 24 | Colombia | 2014 | sí | 1.1e-02 | 0.0749 % | 32 | 10 | 7.9e-13 | 1.9920 |
| 25 | Colombia | 2023 | sí | 5.2e-03 | 0.0870 % | 43 | 33 | 5.9e-13 | 2.0619 |
| 26 | Argentina | 2019 | sí | 2.9e-01 | 0.0964 % | 834,141 | 84 | 7.0e-13 | 1.9882 |
| 27 | Brasil | 2016 | sí | 6.4e-03 | 0.1114 % | 156 | 48 | 4.9e-13 | 2.0997 |
| 28 | Argentina | 2023 | sí | 7.7e-02 | 0.1136 % | 11,840 | 70 | 7.1e-13 | 2.0077 |
| 29 | Argentina | 2018 | sí | 5.9e-01 | 0.1267 % | 743,229 | 100 | 6.3e-13 | 2.0110 |
| 30 | Argentina | 2022 | sí | 5.7e-02 | 0.1741 % | 10,411,629 | 68 | 7.5e-13 | 2.0398 |
| 31 | Argentina | 2021 | sí | 1.3e-01 | 0.1941 % | 7,468,485 | 54 | 6.6e-13 | 2.0291 |
| 32 | Argentina | 2020 | sí | 3.4e-02 | 0.1992 % | 4,982,694 | 97 | 5.9e-13 | 1.9961 |
| 33 | Argentina | 1997 | sí | 4.5e-02 | 0.2369 % | 11,809 | 45 | 6.7e-16 | 2.0397 |
| 34 | Uruguay | 2012 | sí | 5.5e-02 | 0.2884 % | 179 | 22 | 8.8e-13 | 2.0052 |
| 35 | Uruguay | 2017 | sí | 2.4e-01 | 0.8879 % | 463 | 14 | 7.2e-13 | 1.9717 |
| — | México | 2008 | no aplica | — | — | — | — | — | — |
| — | México | 2013 | no aplica | — | — | — | — | — | — |
| — | México | 2018 | no aplica | — | — | — | — | — | — |

## El patrón: son comercio y transporte

Los productos que obligan al ajuste son casi siempre los mismos: **servicios de comercio y de transporte**. No es casualidad ni ruido — son las filas que PRESTAN los márgenes. El paso de precios de comprador a básicos les saca el margen a los bienes y se lo devuelve a esas filas (§7.77), y como el reparto entre celdas es proporcional, el residuo de esa operación aterriza ahí.

Es una buena noticia para la auditoría: el RAS no está tapando un error disperso, está cerrando el residuo de un paso identificado. Si el desbalance apareciera en un producto agrícola aislado, como pasó con el tabaco, ahí sí habría que ir a mirar la lectura de la fuente.

«Negativos fijos» son las celdas que la fuente publica en negativo —variación de existencias— y que quedan **fuera** del ajuste: el RAS es multiplicativo y sólo está definido sobre celdas no negativas (Box 11.3). Se conservan con su valor exacto y su aporte se descuenta del margen de su fila y de su columna.

## Cómo leer cada bloque

### México

- 0 de 1 años **no necesitan** el ajuste.
- El año que más lo necesita es **2013**: mueve el 0.0002 % de la utilización, y la celda que más cambia lo hace en 1 (millones de pesos corrientes).
- El que entra **peor** es **2013**: hay un producto desbalanceado en 0.0 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2013:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 4611 · Comercio al por menor de abarrotes y aliment | 48 | 0.0 % |

### Colombia

- 7 de 11 años **no necesitan** el ajuste.
- El año que más lo necesita es **2023**: mueve el 0.0870 % de la utilización, y la celda que más cambia lo hace en 43 (miles de millones de pesos corrientes).
- El que entra **peor** es **2014**: hay un producto desbalanceado en 1.1 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2014:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 01 · Productos de la agricultura y la horticultur | 399 | 1.0 % |
  | 84 · Servicios de telecomunicaciones, transmisión | 154 | 0.5 % |
  | 61 + 62 · Servicios de comercio (venta al por mayor y  | 83 | 0.1 % |

### Brasil

- 2 de 12 años **no necesitan** el ajuste.
- El año que más lo necesita es **2016**: mueve el 0.1114 % de la utilización, y la celda que más cambia lo hace en 156 (millones de reales corrientes).
- El que entra **peor** es **2016**: hay un producto desbalanceado en 0.6 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2016:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 46801 · Comércio por atacado e a varejo, exceto veíc | -5,847 | 0.6 % |
  | 45001 · Comércio e reparação de veículos | -570 | 0.4 % |
  | 49001 · Transporte terrestre de carga | -481 | 0.2 % |

### Argentina

- 0 de 8 años **no necesitan** el ajuste.
- El año que más lo necesita es **1997**: mueve el 0.2369 % de la utilización, y la celda que más cambia lo hace en 11,809 (miles de pesos corrientes de 1997).
- El que entra **peor** es **2018**: hay un producto desbalanceado en 59.0 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2018:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | SERVICIOS DE TRANSPORTE DE CARGA POR VIA · Servicios de transporte de carga por vía aér | 4,536,757 | 59.0 % |
  | SG SEGUROS GENERALES · 713 SG - Seguros Generales | 3,399,182 | 3.7 % |
  | C SERVICIOS DE TRANSPORTE POR CARRETERA  · 643 C - Servicios de transporte por carreter | 2,318,274 | 0.7 % |

### Uruguay

- 0 de 3 años **no necesitan** el ajuste.
- El año que más lo necesita es **2017**: mueve el 0.8879 % de la utilización, y la celda que más cambia lo hace en 463 (millones de pesos uruguayos corrientes).
- El que entra **peor** es **2017**: hay un producto desbalanceado en 23.8 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2017:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 49 · Combustibles para calderas (fuel oil y diese | 2,448 | 10.1 % |
  | 79 · Servicio de transporte de carga | 2,784 | 4.1 % |
  | 22 · Piedra, arena y arcilla; otros minerales | 281 | 3.7 % |


  