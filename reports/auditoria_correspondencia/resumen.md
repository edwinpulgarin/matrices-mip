# Auditoría de la correspondencia inventario oficial ↔ MIP (16 de noviembre de 2026)

**Alcance:** los 35 país-año vigentes, con cada categoría del inventario y cada pareja categoría → actividad.
**Script:** `scripts/auditoria_correspondencia.py`. No recalcula nada: lee los vectores, las trazas y las MIP publicadas y los somete a seis bloques de pruebas.
**Tablas de detalle:** en esta carpeta.

## Resultado en una línea

Las cifras salen todas de la fuente, sin duplicados ni omisiones. Se encontraron **4 errores objetivos**, todos corregidos (unos 9 Mt en total, casi todos en Brasil 2010 y 2015). Quedan **6 decisiones de criterio** que debe tomar el equipo: la auditoría las documenta, pero no son errores que se puedan corregir con un dato.

## 1. Lo que se verificó y pasó

| Prueba | Qué comprueba | Resultado |
|---|---|---|
| A1 | Cada categoría del puente es igual a su celda en la fuente oficial (se reevalúa la referencia hoja 7 → hoja 5) | 35/35 sin diferencias |
| A2 | Ninguna categoría está registrada junto con su padre o su hijo (doble conteo) | 0 casos |
| A3 | Lo registrado por sector del inventario (1, 2, 3, 4, 5) es igual al total del sector en la fuente | 0 diferencias. En Brasil, los HFC se verifican en A1 porque el anexo los publica en Gg de gas |
| B1 | Cada pareja categoría → actividad cae en las actividades que admite la definición IPCC (o la descripción de la propia fuente) | 0 casos fuera, salvo las excepciones documentadas (tabla abajo) |
| B2 | Sólo van a hogares las categorías que pueden ser de hogares (autotransporte, residencial, fugas tras el medidor, lubricantes, quema en traspatio, aguas domésticas) | 0 casos |
| Cierres | Vector = Σ reparto; categoría = sectores + hogares + no asignada + excluida; sin filas en cero ni pesos negativos | 35/35 (`tests/test_correspondencia.py`) |

Para comparar entre países, las cinco numeraciones se llevan a una clave IPCC 2006 común. Colombia, Brasil y Argentina usan 3 = agro, 4 = UTCUTS y 5 = residuos. México y Uruguay usan 3 = AFOLU y 4 = residuos. Colombia y Argentina numeran 1A2g al estilo CRF: «otras industrias», con subcategorías i a viii.

### Excepciones a la definición IPCC, con justificación en la ficha

| País | Categoría → actividad | Mt | Justificación |
|---|---|---|---|
| México | 1A2i (minería) → cemento 3273 | 11,4 (2018) | Informe INEGYCEI 1990-2022 p. 52: la categoría incluye los combustibles alternos de la CANACEM, y 1A2f vale 0. Con el BNE, cemento + minería cuadra a 1,03 (2018), 1,05 (2013) y 1,10 (2008) |
| México | 1A2c (química) → plásticos 3261 | 0,17 | BNE 2011 p. 149: «Industria química» incluye plásticos |
| Argentina | 1B1b → silvicultura | 0,4 | INGEI, Descripción: producción de carbón vegetal |
| Argentina | 1A2d → edición | 0,05 | El INGEI remite a las divisiones 21 y 22 de la CIIU Rev. 3, y la 22 incluye la edición |
| Brasil | 1A2d (celulosa y papel) → madera 1600 | 0,5 | La ficha cita el NIR 2024, Quadro 4.2. **Ese documento no está archivado en el repositorio: falta verificarlo** |

## 2. Errores encontrados y corregidos

| # | País-año | Error | Efecto | Corrección |
|---|---|---|---|---|
| 1 | Brasil 2010 y 2015 | Autotransporte (1.A.3.b): en los años con MIP (sin tabla a precios de comprador), las compras de gasolina y diésel de las **industrias** estaban a precios de comprador y las de los **hogares** a precios básicos. La gasolina vale 1,61 veces su precio básico | La parte de hogares quedaba en 32,2 % y 36,2 % (resto de años: 38-42 %) | Ambos a precios básicos. Hogares 2010: 76,4 → 80,8 Mt (35,1 %). Hogares 2015: 93,2 → 98,2 Mt (38,8 %). Sale de transporte terrestre y flotas |
| 2 | Argentina (todos los años) | 1A2giv (madera) incluía muebles. El INGEI dice «División 20»; los muebles son la división 36, que el INGEI pone en 1A2gviii | < 0,02 Mt | `ambiental_arg.py` y `ambiental_arg97.py` |
| 3 | Argentina 2004 | 1A2gii (equipo de transporte) incluía «Alquiler de equipo de transporte» (711). El INGEI dice divisiones 34 y 35 | 0,02 Mt | Filtro por nombre |
| 4 | Colombia (todos los años) | 5.D.2.v (aguas residuales de textiles) no estaba en la tabla y caía en el reparto genérico de alimentos, papel y química | ≈ 10⁻⁶ Mt | Va a 037 (textiles) |

México y Uruguay no cambian. Las pruebas de regresión de los cuatro errores están en `tests/test_correspondencia.py`.

## 3. Decisiones de criterio para el equipo

No son errores. Son lugares donde la fuente no basta y se eligió una opción por defecto.

1. **México 5622 (rellenos sanitarios): 27,9 Mt en una rama de producción muy pequeña.** La MIP de 2018 separa la recolección (5621) de la disposición final (5622) y sólo incluye clases privadas. Por eso la intensidad de 5622 es 340 veces la media del país (en 2008 y 2013, con la rama agregada, era unas 90 veces). La asignación es correcta según la definición, pero distorsiona los multiplicadores. Opciones: dejarlo así, agregar 5621+5622 en el análisis, o consultar a INEGI dónde está el servicio municipal.
2. **Argentina 1A2gviii, «industria no especificada»: 9,7 a 13,4 Mt.** Hoy se reparte por compras de combustible entre toda la industria, incluidas acero, aluminio y química, que tienen categoría propia. El INGEI lo permite («…o para la que no hay datos disponibles por separado»), y la química tiene sólo 0,9 Mt en 1A2c, lo que sugiere que su gas está en viii. México hace lo contrario en su 1A2m: excluye las ramas nombradas. Hay que elegir un criterio y aplicarlo igual.
3. **México 2A4, otros usos de carbonatos: 6,6 Mt sin asignar.** El informe lo describe como el residuo de un balance de caliza. Brasil sí asigna su 2A4 porque el MCTI nombra a los emisores (cerámica, barrilla, magnesita). La regla es la misma en los dos casos; lo que cambia es la fuente.
4. **Parte de hogares en el autotransporte:** México 55-57 %, Argentina 41-47 % (2004: 24 %), Brasil 35-42 % y Colombia 33-39 %. En Argentina la MIP tiene una sola fila de combustibles líquidos, así que a los hogares no se les asigna diésel. En 2004, con la gasolina en el 27 % del combustible carretero y muchos autos particulares diésel, eso subestima la parte de hogares. No hay un dato para corregirlo.
5. **Brasil 1A2g («Equipamentos de transporte», 5,6 Mt) y 1A2d (con madera).** Se reparten como «otras industrias» del BEN siguiendo el NIR 2024, Quadro 4.2, que no está archivado. Hay que descargarlo y guardarlo junto a las fuentes.
6. **Decisiones heredadas que siguen sin confirmar:** flotas propias en autotransporte, aguas domésticas en saneamiento y 78,5 % pastoreo en Uruguay.

## 4. Señales revisadas que no resultaron errores

- **Cambios de destino entre años (C1, 91 casos):** casi todos son cambios de clasificación de la MIP (Argentina 2004 → 2018, SCIAN 2013 → 2018, Brasil con 67 actividades en 2010 y 2015 frente a 68 en los demás años, nombres de Uruguay en 2012). El resto son movimientos de las compras de combustible de la MIP, por ejemplo el diésel de volquetas en Colombia 2021-2022.
- **Uruguay 1.A.1:** la mitad pasa de electricidad a refinería entre 2012 y 2016. Corresponde a la realidad: 2012 fue un año seco con generación térmica.
- **Intensidades entre países (D2):**
  - La electricidad de México es 12 veces más intensiva que la mediana de los demás. Es estructural: generación fósil con tarifas bajas.
  - Los alimentos de Colombia son 4 veces más intensivos. Se debe a las aguas industriales del IDEAM por tipo de industria, cada letra en su rama.
  - Colombia, construcción: maquinaria fuera de ruta y volquetas, según la clase de vehículo del IDEAM.
- **Comercio en México (4311 + 4611, unos 19 Mt de flotas propias):** viene de las compras de la clase 324110. Las dos ramas son todo el comercio, no sólo abarrotes.

## 5. Actualización 2026-11-27: cierre de lo no asignado

Se volvió a correr la auditoría después de asignar los gases fluorados (`src/ambiental_hfc.py`, Eurostat EEEA/2017/01) y las demás categorías sin emisor evidente (`src/ambiental_cierre.py`: parafina, ceniza de sosa, otros carbonatos, 1.A.5, 2.G.3 y fugas de gas no residenciales). Lo no asignado es cero en los 35 país-año. El punto 3 de la sección anterior (México 2A4) quedó resuelto: va a los compradores de caliza y dolomita según el IPCC 2006, Vol. 3, §2.5.1.

- **A y B1:** los mismos 33 hallazgos B1x que antes (excepciones documentadas: cemento en 1A2i y plásticos en 1A2c en México, papel en 1A2d en Argentina y Brasil, minas de carbón en Argentina). Ninguno viene de 2.F ni del cierre.
- **E1, 2F a hogares:** Argentina 35 %, Colombia 30 %, México 32 %, Uruguay 35 %, **Brasil 1 %**. Lo de Brasil es esperado: su inventario es 97 % HFC-143a (marcador de R-404A/507A, que son refrigerantes comerciales e industriales). La diferencia viene del inventario, no del método.
