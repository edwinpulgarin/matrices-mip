# ¿Dónde interviene el balanceo RAS, y cuánto?

El RAS (Handbook, Cap. 11) es el **único paso de toda la cadena que cambia celdas sin que lo mande una identidad contable**. Ajusta la utilización hasta que la oferta y el uso cierren a la vez por producto y por industria: escala las filas para que den su total, después las columnas, y repite hasta converger. Es también el único paso que no se puede rehacer con aritmética directa entre las hojas del libro, por ser iterativo.

Por eso conviene tenerlo acotado y a la vista, y por eso el pipeline lo usa lo menos posible. Hay tres formas de cerrar el cuadro y cada libro declara cuál usó:

1. **Cerraba solo** — el cuadro publicado ya cumple las dos identidades y no se toca nada.
2. **Sin tocar nada** — queda un residuo chico y se anota en una columna propia de demanda final, «discrepancia estadística», como hacen las cuentas nacionales. **Ninguna celda leída se modifica**, así que `Z = D·U` se puede rehacer a mano desde las hojas del libro.
3. **RAS** — el residuo es demasiado grande para llamarlo discrepancia (más del 2 % de la oferta de algún producto) y ahí sí se ajusta.

La columna «desbalance al entrar» mide la **calidad del cuadro publicado**, no la del pipeline: si el instituto publica un cuadro que cierra solo, no hay nada que hacer.

## Resumen

- **33 de 35 matrices se arman sin modificar una sola celda leída** (15 cerraban solas y 18 anotan el residuo como discrepancia).
- **Sólo 2 necesitan el RAS.**
- **3 más** (las MIP oficiales de INEGI) no pasan siquiera por el SUT: la matriz viene ya construida por el instituto.

## El cuadro

Ordenado de menor a mayor intervención: arriba las que se pueden cerrar sin discusión, abajo las que hay que mirar.

| # | País | Año | Cómo se cerró | Desbalance al entrar | Discrepancia | Mueve de U | Negativos fijos | fila = columna | Mult. |
|--:|:--|--:|:--|--:|--:|--:|--:|--:|--:|
| 1 | Colombia | 2014 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 4.7e-16 | 1.7023 |
| 2 | Colombia | 2015 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 4.2e-16 | 1.7101 |
| 3 | Colombia | 2016 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 3.2e-16 | 1.7079 |
| 4 | Colombia | 2017 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 4.4e-16 | 1.7024 |
| 5 | Colombia | 2018 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 4.6e-16 | 1.7019 |
| 6 | Colombia | 2019 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 6.0e-16 | 1.7059 |
| 7 | Colombia | 2020 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 5.4e-16 | 1.7218 |
| 8 | Colombia | 2021 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 5.2e-16 | 1.7195 |
| 9 | Colombia | 2022 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 5.6e-16 | 1.6942 |
| 10 | Brasil | 2010 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 4.9e-16 | 1.8132 |
| 11 | Brasil | 2015 | **cerraba solo** | 0.0e+00 | 0.0000 % | 0.0000 % | — | 5.7e-16 | 1.8119 |
| 12 | Colombia | 2024 | **cerraba solo** | 2.5e-16 | 0.0000 % | 0.0000 % | — | 5.3e-16 | 1.7305 |
| 13 | Brasil | 2019 | **cerraba solo** | 4.3e-16 | 0.0000 % | 0.0000 % | — | 8.3e-16 | 1.8472 |
| 14 | Brasil | 2018 | **cerraba solo** | 7.0e-16 | 0.0000 % | 0.0000 % | — | 6.5e-16 | 1.8454 |
| 15 | México | 2013 | **cerraba solo** | 8.1e-16 | 0.0000 % | 0.0000 % | — | 1.6e-15 | 1.5174 |
| 16 | Brasil | 2021 | **sin tocar nada** | 4.0e-16 | 0.0000 % | 0.0000 % | — | 6.2e-16 | 1.8933 |
| 17 | Brasil | 2013 | **sin tocar nada** | 4.5e-16 | 0.0000 % | 0.0000 % | — | 9.1e-16 | 1.8308 |
| 18 | Brasil | 2014 | **sin tocar nada** | 5.2e-16 | 0.0000 % | 0.0000 % | — | 5.4e-16 | 1.8401 |
| 19 | Brasil | 2012 | **sin tocar nada** | 5.6e-16 | 0.0000 % | 0.0000 % | — | 6.4e-16 | 1.8336 |
| 20 | Brasil | 2017 | **sin tocar nada** | 5.8e-16 | 0.0000 % | 0.0000 % | — | 6.6e-16 | 1.8380 |
| 21 | Brasil | 2011 | **sin tocar nada** | 7.4e-16 | 0.0000 % | 0.0000 % | — | 5.8e-16 | 1.8269 |
| 22 | Argentina | 2021 | **sin tocar nada** | 1.1e-08 | 0.0000 % | 0.0000 % | — | 9.6e-16 | 1.7575 |
| 23 | Argentina | 2020 | **sin tocar nada** | 2.4e-07 | 0.0000 % | 0.0000 % | — | 9.9e-16 | 1.7487 |
| 24 | Argentina | 2018 | **sin tocar nada** | 7.4e-07 | 0.0000 % | 0.0000 % | — | 9.6e-16 | 1.7460 |
| 25 | Uruguay | 2017 | **sin tocar nada** | 4.1e-05 | 0.0001 % | 0.0000 % | — | 6.6e-16 | 1.6073 |
| 26 | Argentina | 2004 | **sin tocar nada** | 7.6e-05 | 0.0000 % | 0.0000 % | — | 9.3e-16 | 1.7547 |
| 27 | Argentina | 2022 | **sin tocar nada** | 1.1e-03 | 0.0155 % | 0.0000 % | — | 8.6e-16 | 1.7625 |
| 28 | Argentina | 2023 | **sin tocar nada** | 2.1e-03 | 0.0281 % | 0.0000 % | — | 1.2e-15 | 1.7729 |
| 29 | Uruguay | 2012 | **sin tocar nada** | 2.7e-03 | 0.0229 % | 0.0000 % | — | 7.9e-16 | 1.6508 |
| 30 | Brasil | 2020 | **sin tocar nada** | 3.1e-03 | 0.0314 % | 0.0000 % | — | 5.9e-16 | 1.8480 |
| 31 | Argentina | 2019 | **sin tocar nada** | 3.9e-03 | 0.0444 % | 0.0000 % | — | 1.0e-15 | 1.7449 |
| 32 | Brasil | 2016 | **sin tocar nada** | 6.4e-03 | 0.0657 % | 0.0000 % | — | 4.5e-16 | 1.8370 |
| 33 | Uruguay | 2016 | **sin tocar nada** | 1.4e-02 | 0.0418 % | 0.0000 % | — | 4.6e-16 | 1.6685 |
| 34 | Argentina | 1997 | RAS | 4.5e-02 | 0.0000 % | 0.2542 % | 45 | 5.9e-16 | 1.7525 |
| 35 | Colombia | 2023 | RAS | 1.8e-01 | 0.0000 % | 1.3444 % | 23 | 6.6e-13 | 1.7226 |
| — | México | 2008 | no aplica | — | — | — | — | — | — |
| — | México | 2013 | no aplica | — | — | — | — | — | — |
| — | México | 2018 | no aplica | — | — | — | — | — | — |

## El patrón: son comercio y transporte

Los productos que obligan al ajuste son casi siempre los mismos: **servicios de comercio y de transporte**. No es casualidad ni ruido — son las filas que PRESTAN los márgenes. El paso de precios de comprador a básicos les saca el margen a los bienes y se lo devuelve a esas filas (§7.77), y como el reparto entre celdas es proporcional, el residuo de esa operación aterriza ahí.

Es una buena noticia para la auditoría: el RAS no está tapando un error disperso, está cerrando el residuo de un paso identificado. Si el desbalance apareciera en un producto agrícola aislado, como pasó con el tabaco, ahí sí habría que ir a mirar la lectura de la fuente.

«Negativos fijos» son las celdas que la fuente publica en negativo —variación de existencias— y que quedan **fuera** del ajuste: el RAS es multiplicativo y sólo está definido sobre celdas no negativas (Box 11.3). Se conservan con su valor exacto y su aporte se descuenta del margen de su fila y de su columna.

## Cómo leer cada bloque

### Brasil

- 12 de 12 años **no necesitan** el ajuste.
- El año que más lo necesita es **2010**: mueve el 0.0000 % de la utilización, y la celda que más cambia lo hace en 0 (millones de reales corrientes).
- El que entra **peor** es **2016**: hay un producto desbalanceado en 0.6 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2016:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 46801 · Comércio por atacado e a varejo, exceto veíc | -5,869 | 0.6 % |
  | 45001 · Comércio e reparação de veículos | -570 | 0.4 % |
  | 49001 · Transporte terrestre de carga | -481 | 0.2 % |

### México

- 1 de 1 años **no necesitan** el ajuste.
- El año que más lo necesita es **2013**: mueve el 0.0000 % de la utilización, y la celda que más cambia lo hace en 0 (millones de pesos corrientes).
- El que entra **peor** es **2013**: hay un producto desbalanceado en 0.0 % de su propia oferta antes del ajuste.

### Uruguay

- 3 de 3 años **no necesitan** el ajuste.
- El año que más lo necesita es **2017**: mueve el 0.0000 % de la utilización, y la celda que más cambia lo hace en 0 (millones de pesos uruguayos corrientes).
- El que entra **peor** es **2016**: hay un producto desbalanceado en 1.4 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2016:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 87 · Servicios de seguros y pensiones | 358 | 1.4 % |
  | 77 · Servicios de suministro de comida y bebidas | -405 | 0.9 % |
  | 86 · Servicios de intermediación financiera, con  | 179 | 0.6 % |

### Argentina

- 7 de 8 años **no necesitan** el ajuste.
- El año que más lo necesita es **1997**: mueve el 0.2542 % de la utilización, y la celda que más cambia lo hace en 11,823 (miles de pesos corrientes de 1997).
- El que entra **peor** es **1997**: hay un producto desbalanceado en 4.5 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 1997:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 7.2 · Servicios de seguros y pensiones | 151,200 | 4.5 % |
  | 6.6 · Servicios de transporte de carga | 222,300 | 2.3 % |

### Colombia

- 10 de 11 años **no necesitan** el ajuste.
- El año que más lo necesita es **2023**: mueve el 1.3444 % de la utilización, y la celda que más cambia lo hace en 771 (miles de millones de pesos corrientes).
- El que entra **peor** es **2023**: hay un producto desbalanceado en 17.8 % de su propia oferta antes del ajuste.
- Los productos que obligan al ajuste en 2023:

  | Producto | Desbalance | Sobre su oferta |
  |:--|--:|--:|
  | 34 · Químicos básicos | -4,067 | 17.8 % |
  | 39 · Desperdicios; desechos y residuos | 886 | 17.4 % |
  | 45 · Maquinaria de oficina, contabilidad e inform | -13 | 17.1 % |

