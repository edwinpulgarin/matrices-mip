# Los agregados, contra el cuadro que publica el instituto

La pregunta más simple que se le hace a una MIP reconstruida: **¿los totales dan lo mismo que la fuente?** No los coeficientes ni los multiplicadores, que dependen del modelo — los totales, que no dependen de nada.

La columna **COU** sale del archivo del instituto antes de que el pipeline toque nada; la columna **MIP**, de la matriz publicada. Cada fila es una **identidad contable**, no un parecido: tiene que cerrar al último dígito.

| # | Agregado | Identidad |
|--:|:--|:--|
| 1 | Producción bruta | `Σ V` del COU `=` `Σ x` de la MIP |
| 2 | Valor agregado bruto | VAB del COU `=` fila primaria de la MIP |
| 3 | Consumo intermedio, precios de comprador | `Σ U` del COU `=` `ΣΣ Z + Σ zm + Σ impuestos` |
| 4 | Demanda final, precios de comprador | `Σ Y` del COU `=` `Σ f + Σ Y^imp +` impuestos sobre la demanda final |
| 5-6 | Consumo intermedio nacional e importado | sólo donde la fuente mide el corte por origen |

Las filas 1 y 2 no pasan por ningún supuesto: son la oferta y el VAB del COU, copiados. Las filas 3 y 4 son el **puente de valoración completo** — el COU publica el uso a precios de comprador y la MIP lo lleva a básicos sacando los impuestos a una fila primaria y reasignando los márgenes entre filas. Que la suma vuelva a dar el número del COU demuestra que en ese camino no se perdió ni se inventó nada, que es lo que hace auditable el Cap. 7.

## Resultado

**160 de 160 contrastes cierran exacto** (por debajo de 1e-6 %), sobre 35 matrices y 5 países.

| Agregado | Matrices | Peor diferencia |
|:--|--:|--:|
| Producción bruta (VBP) | 35 | 4.44e-14 % |
| Valor agregado bruto (VAB) | 35 | 2.22e-14 % |
| Consumo intermedio, precios de comprador | 35 | 2.22e-14 % |
| Demanda final, precios de comprador | 35 | 1.11e-14 % |
| Consumo intermedio nacional | 10 | 1.11e-14 % |
| Consumo intermedio importado | 10 | 1.11e-14 % |

Las filas 5 y 6 tienen contraste en 10 de las 35 matrices: son las fuentes que publican la utilización abierta en nacional e importada celda a celda. En las demás el COU no trae ese corte —es justamente el dato que el §8.33 tiene que suplir— así que no hay homólogo contra el cual medirlo, y se deja en blanco en vez de compararlo contra una cifra derivada.

## Detalle, matriz por matriz

Cifras en la unidad de cada fuente. `dif` es MIP − COU.

### Argentina 1997

COU a precios básicos, origen medido celda a celda · origen medido · miles de pesos corrientes de 1997

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 444 242 492 | 444 242 492 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 248 075 322 | 248 075 322 | -0 | -1.11e-14 % |
| Consumo intermedio, precios de comprador | 196 167 171 | 196 167 171 | -0 | -1.11e-14 % |
| Demanda final, precios de comprador | 290 994 694 | 290 994 694 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 167 856 141 | 167 856 141 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 18 382 947 | 18 382 947 | 0 | +0.00e+00 % |

### Argentina 2004

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 834 611 786 | 834 611 786 | 0 | +2.22e-14 % |
| Valor agregado bruto (VAB) | 412 427 459 | 412 427 459 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 422 184 327 | 422 184 327 | -0 | -1.11e-14 % |
| Demanda final, precios de comprador | 565 672 411 | 565 672 411 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 357 040 875 | — | — |
| Consumo intermedio importado | — | 40 603 679 | — | — |

### Argentina 2018

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 23 929 304 040 | 23 929 304 040 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 12 478 123 592 | 12 478 123 592 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 11 451 180 448 | 11 451 180 448 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 17 121 399 009 | 17 121 399 009 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 9 532 493 819 | — | — |
| Consumo intermedio importado | — | 1 228 042 698 | — | — |

### Argentina 2019

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 35 154 464 150 | 35 154 464 150 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 18 090 816 019 | 18 090 816 019 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 17 063 648 132 | 17 063 648 132 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 24 665 239 309 | 24 665 239 309 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 14 213 506 758 | — | — |
| Consumo intermedio importado | — | 1 636 924 513 | — | — |

### Argentina 2020

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 44 342 242 553 | 44 342 242 553 | -0 | -2.22e-14 % |
| Valor agregado bruto (VAB) | 22 753 874 438 | 22 753 874 438 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 21 588 368 115 | 21 588 368 115 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 30 877 716 593 | 30 877 716 593 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 18 023 888 412 | — | — |
| Consumo intermedio importado | — | 2 093 006 880 | — | — |

### Argentina 2021

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 77 317 786 971 | 77 317 786 971 | -0 | -2.22e-14 % |
| Valor agregado bruto (VAB) | 38 650 606 381 | 38 650 606 381 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 38 667 180 590 | 38 667 180 590 | -0 | -2.22e-14 % |
| Demanda final, precios de comprador | 53 132 422 462 | 53 132 422 462 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 32 028 362 619 | — | — |
| Consumo intermedio importado | — | 4 010 668 514 | — | — |

### Argentina 2022

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 138 714 963 551 | 138 714 963 551 | 0 | +2.22e-14 % |
| Valor agregado bruto (VAB) | 69 715 763 921 | 69 715 763 921 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 68 999 199 630 | 68 999 199 630 | -0 | -2.22e-14 % |
| Demanda final, precios de comprador | 95 366 195 935 | 95 366 195 935 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 57 623 105 632 | — | — |
| Consumo intermedio importado | — | 7 131 583 193 | — | — |

### Argentina 2023

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 323 825 614 | 323 825 614 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 164 087 348 | 164 087 348 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 159 738 266 | 159 738 266 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 220 132 642 | 220 132 642 | -0 | -1.11e-14 % |
| Consumo intermedio nacional | — | 134 053 918 | — | — |
| Consumo intermedio importado | — | 14 844 135 | — | — |

### Brasil 2010

COU a precios básicos, origen medido celda a celda · origen medido · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 6 599 149 | 6 599 149 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 3 065 047 | 3 065 047 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 3 534 102 | 3 534 102 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 4 015 434 | 4 015 434 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 2 713 231 | 2 713 231 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 333 156 | 333 156 | 0 | +0.00e+00 % |

### Brasil 2011

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 7 438 007 | 7 438 007 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 3 720 461 | 3 720 461 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 3 717 546 | 3 717 546 | 0 | +2.22e-14 % |
| Demanda final, precios de comprador | 4 916 948 | 4 916 948 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 3 099 010 | — | — |
| Consumo intermedio importado | — | 320 704 | — | — |

### Brasil 2012

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 8 223 178 | 8 223 178 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 4 094 259 | 4 094 259 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 4 128 919 | 4 128 919 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 5 452 077 | 5 452 077 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 3 418 914 | — | — |
| Consumo intermedio importado | — | 381 730 | — | — |

### Brasil 2013

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 9 105 053 | 9 105 053 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 4 553 760 | 4 553 760 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 4 551 293 | 4 551 293 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 6 080 377 | 6 080 377 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 3 751 129 | — | — |
| Consumo intermedio importado | — | 450 835 | — | — |

### Brasil 2014

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 9 887 604 | 9 887 604 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 4 972 734 | 4 972 734 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 4 914 870 | 4 914 870 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 6 569 136 | 6 569 136 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 4 075 194 | — | — |
| Consumo intermedio importado | — | 480 814 | — | — |

### Brasil 2015

COU a precios básicos, origen medido celda a celda · origen medido · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 10 226 869 | 10 226 869 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 4 755 632 | 4 755 632 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 5 471 237 | 5 471 237 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 6 362 478 | 6 362 478 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 4 092 532 | 4 092 532 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 614 473 | 614 473 | 0 | +0.00e+00 % |

### Brasil 2016

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 10 542 067 | 10 542 067 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 5 419 822 | 5 419 822 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 5 122 245 | 5 122 245 | -0 | -2.22e-14 % |
| Demanda final, precios de comprador | 7 025 848 | 7 025 848 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 4 271 881 | — | — |
| Consumo intermedio importado | — | 458 446 | — | — |

### Brasil 2017

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 11 020 413 | 11 020 413 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 5 671 926 | 5 671 926 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 5 348 487 | 5 348 487 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 7 362 616 | 7 362 616 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 4 447 543 | — | — |
| Consumo intermedio importado | — | 476 848 | — | — |

### Brasil 2018

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 12 010 010 | 12 010 010 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 6 011 150 | 6 011 150 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 5 998 860 | 5 998 860 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 8 001 615 | 8 001 615 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 4 937 240 | — | — |
| Consumo intermedio importado | — | 597 563 | — | — |

### Brasil 2019

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 12 741 791 | 12 741 791 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 6 356 684 | 6 356 684 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 6 385 107 | 6 385 107 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 8 480 309 | 8 480 309 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 5 249 559 | — | — |
| Consumo intermedio importado | — | 655 289 | — | — |

### Brasil 2020

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 13 306 199 | 13 306 199 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 6 594 937 | 6 594 937 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 6 711 262 | 6 711 262 | -0 | -1.11e-14 % |
| Demanda final, precios de comprador | 8 815 606 | 8 815 606 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 5 524 052 | — | — |
| Consumo intermedio importado | — | 721 185 | — | — |

### Brasil 2021

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de reales corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 16 581 873 | 16 581 873 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 7 713 999 | 7 713 999 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 8 867 874 | 8 867 874 | 0 | +2.22e-14 % |
| Demanda final, precios de comprador | 10 683 615 | 10 683 615 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 7 234 972 | — | — |
| Consumo intermedio importado | — | 1 016 805 | — | — |

### Colombia 2014

COU a precios básicos, origen medido celda a celda · origen medido · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 341 584 | 1 341 584 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 694 752 | 694 752 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 646 832 | 646 832 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 875 714 | 875 714 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 532 977 | 532 977 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 83 766 | 83 766 | 0 | +0.00e+00 % |

### Colombia 2015

COU a precios básicos, origen medido celda a celda · origen medido · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 440 942 | 1 440 942 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 730 543 | 730 543 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 710 399 | 710 399 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 935 420 | 935 420 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 580 586 | 580 586 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 96 533 | 96 533 | 0 | +0.00e+00 % |

### Colombia 2016

COU a precios básicos, origen medido celda a celda · origen medido · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 543 703 | 1 543 703 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 787 719 | 787 719 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 755 984 | 755 984 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 995 079 | 995 079 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 619 159 | 619 159 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 102 198 | 102 198 | 0 | +0.00e+00 % |

### Colombia 2017

COU a precios básicos, origen medido celda a celda · origen medido · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 618 324 | 1 618 324 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 835 906 | 835 906 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 782 418 | 782 418 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 1 046 131 | 1 046 131 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 639 443 | 639 443 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 105 540 | 105 540 | 0 | +0.00e+00 % |

### Colombia 2018

COU a precios básicos, origen medido celda a celda · origen medido · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 732 895 | 1 732 895 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 896 656 | 896 656 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 836 239 | 836 239 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 1 125 831 | 1 125 831 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 681 368 | 681 368 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 115 135 | 115 135 | 0 | +0.00e+00 % |

### Colombia 2019

COU a precios básicos, origen medido celda a celda · origen medido · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 857 445 | 1 857 445 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 959 792 | 959 792 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 897 653 | 897 653 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 1 215 973 | 1 215 973 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 729 403 | 729 403 | 0 | +0.00e+00 % |
| Consumo intermedio importado | 125 530 | 125 530 | 0 | +0.00e+00 % |

### Colombia 2020

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 751 673 | 1 751 673 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 909 303 | 909 303 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 842 370 | 842 370 | -0 | -1.11e-14 % |
| Demanda final, precios de comprador | 1 199 209 | 1 199 209 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 693 027 | — | — |
| Consumo intermedio importado | — | 112 546 | — | — |

### Colombia 2021

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 2 140 060 | 2 140 060 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 1 079 574 | 1 079 574 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 1 060 486 | 1 060 486 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 1 461 731 | 1 461 731 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 858 781 | — | — |
| Consumo intermedio importado | — | 154 890 | — | — |

### Colombia 2022

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 2 674 765 | 2 674 765 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 1 321 960 | 1 321 960 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 1 352 805 | 1 352 805 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 1 856 991 | 1 856 991 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 1 076 568 | — | — |
| Consumo intermedio importado | — | 215 682 | — | — |

### Colombia 2023

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 2 839 920 | 2 839 920 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 1 432 558 | 1 432 558 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 1 407 362 | 1 407 362 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 1 916 704 | 1 916 704 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 1 146 649 | — | — |
| Consumo intermedio importado | — | 196 688 | — | — |

### Colombia 2024

COU a precios de comprador + puente de valoración por producto · origen estimado · miles de millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 3 013 362 | 3 013 362 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 1 550 974 | 1 550 974 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 1 462 388 | 1 462 388 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 2 034 879 | 2 034 879 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 1 206 052 | — | — |
| Consumo intermedio importado | — | 190 349 | — | — |

### México 2013

COU a precios básicos, origen medido celda a celda · origen medido · millones de pesos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 27 642 648 | 27 642 648 | 0 | +2.22e-14 % |
| Valor agregado bruto (VAB) | 15 642 620 | 15 642 620 | 0 | +2.22e-14 % |
| Consumo intermedio, precios de comprador | 12 000 028 | 12 000 028 | -0 | -1.11e-14 % |
| Demanda final, precios de comprador | 20 818 784 | 20 818 784 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | 8 091 685 | 8 091 685 | -0 | -1.11e-14 % |
| Consumo intermedio importado | 3 898 884 | 3 898 884 | -0 | -1.11e-14 % |

### Uruguay 2012

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de pesos uruguayos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 1 877 436 | 1 877 436 | 0 | +0.00e+00 % |
| Valor agregado bruto (VAB) | 995 057 | 995 057 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 882 379 | 882 379 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 1 444 998 | 1 444 998 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 668 315 | — | — |
| Consumo intermedio importado | — | 170 357 | — | — |

### Uruguay 2016

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de pesos uruguayos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 2 778 445 | 2 778 445 | 0 | +4.44e-14 % |
| Valor agregado bruto (VAB) | 1 544 203 | 1 544 203 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 1 234 242 | 1 234 242 | 0 | +0.00e+00 % |
| Demanda final, precios de comprador | 2 081 614 | 2 081 614 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 997 034 | — | — |
| Consumo intermedio importado | — | 169 112 | — | — |

### Uruguay 2017

COU a precios de comprador + puente de valoración por producto · origen estimado · millones de pesos uruguayos corrientes

| Agregado | COU | MIP | dif | dif % |
|:--|--:|--:|--:|--:|
| Producción bruta (VBP) | 2 930 871 | 2 930 871 | 0 | +2.22e-14 % |
| Valor agregado bruto (VAB) | 1 655 329 | 1 655 329 | 0 | +0.00e+00 % |
| Consumo intermedio, precios de comprador | 1 275 542 | 1 275 542 | -0 | -2.22e-14 % |
| Demanda final, precios de comprador | 2 217 187 | 2 217 187 | 0 | +0.00e+00 % |
| Consumo intermedio nacional | — | 1 013 512 | — | — |
| Consumo intermedio importado | — | 189 047 | — | — |

