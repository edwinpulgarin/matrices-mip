# Colombia — MIP reconstruidas desde el COU del DANE (UN Handbook F74 Rev.1)

Industria × industria, Modelo D, **matriz doméstica** (importaciones en fila primaria), precios básicos, miles de millones de pesos corrientes, base 2015. La versión total (nacional + importada) no se publica: todo lo que trae el libro se deriva de esta matriz.

**2014-2023p salen de la MUPNI** (vintage `DANE_MUPNI_2022-2023p.xlsx`), que publica la utilización ya a precios básicos y con el corte nacional/importado medido celda a celda: no interviene ningún supuesto de reparto. **2024p sale del COU**, con la estructura de origen que la MUPNI midió en 2023 escalada contra la oferta doméstica del año: la MUPNI no llega a ese año, pero su estructura es estable (correlación 0,94 entre 2018 y 2019, desvío absoluto medio 0,038).

La diferencia contra el §8.33 es medible y grande. En 2019 la proporcionalidad deja 28.000 de insumo importado dentro de la matriz doméstica y el multiplicador medio sale **+3,3 %** por encima del Cuadro 5 del DANE; con el dato medido, la `Z` doméstica y la importada cierran contra el DANE **al peso** (729.403 y 125.530). Ver `reports/validacion_oficiales.md`.

| Año | Origen | Dim | VBP | VAB | Interm. total | Insumo importado | fila=columna | L·f=x | min Z | mult. medio |
|----:|:-------|----:|----:|----:|----:|----:|:---:|:---:|:---:|:---:|
| 2014 | COU 392 + MUPNI · **medido** | 61×61 | 1,341,584 | 694,752 | 532,977 | 83,766 | 9.2e-12 | 2.0e-14 | 0.00 | 1.7031 ✅ |
| 2015 | COU 392 + MUPNI · **medido** | 61×61 | 1,440,942 | 730,543 | 580,586 | 96,533 | 1.7e-15 | 4.5e-17 | 0.00 | 1.7089 ✅ |
| 2016 | COU 392 + MUPNI · **medido** | 61×61 | 1,543,703 | 787,719 | 619,159 | 102,198 | 9.0e-12 | 3.2e-14 | 0.00 | 1.7054 ✅ |
| 2017 | COU 392 + MUPNI · **medido** | 61×61 | 1,618,324 | 835,906 | 639,443 | 105,540 | 2.2e-15 | 3.6e-17 | 0.00 | 1.7008 ✅ |
| 2018 | COU 392 + MUPNI · **medido** | 61×61 | 1,732,895 | 896,656 | 681,368 | 115,135 | 2.1e-15 | 3.4e-17 | 0.00 | 1.6993 ✅ |
| 2019 | COU 392 + MUPNI · **medido** | 61×61 | 1,857,445 | 959,792 | 729,061 | 125,868 | 9.4e-12 | 1.9e-14 | 0.00 | 1.7037 ✅ |
| 2020 | COU 392 + MUPNI · **medido** | 61×61 | 1,751,673 | 909,303 | 686,810 | 117,335 | 6.7e-12 | 2.1e-14 | 0.00 | 1.7201 ✅ |
| 2021 | COU 392 + MUPNI · **medido** | 61×61 | 2,140,060 | 1,079,574 | 848,168 | 164,204 | 2.9e-15 | 2.0e-17 | 0.00 | 1.7159 ✅ |
| 2022 | COU 392 + MUPNI · **medido** | 61×61 | 2,674,765 | 1,321,960 | 1,048,783 | 240,675 | 6.3e-12 | 2.5e-14 | 0.00 | 1.6901 ✅ |
| 2023 | COU 392 + MUPNI · **medido** | 61×61 | 2,839,920 | 1,432,558 | 1,132,719 | 210,370 | 6.9e-12 | 4.8e-14 | 0.00 | 1.7191 ✅ |
| 2024 | COU · estructura medida 2023 | 61×61 | 3,013,362 | 1,550,974 | 1,196,755 | 199,646 | 5.3e-16 | 1.9e-17 | 0.00 | 1.7305 ✅ |
