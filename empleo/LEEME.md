# Empleo — entregables

| Carpeta | Contenido |
|---|---|
| `MIP_con_empleo/<País>/MIP_empleo_<País>_<Año>.xlsx` | 35 MIP con cuenta satélite de empleo: México 2008, 2012, 2013 y 2018 · Brasil 2010–2021 · Argentina 2018–2023 · Colombia 2015–2024 · Uruguay 2012, 2016 y 2017. Debajo del valor agregado van las filas de empleo (total, sexo, asalariados y no asalariados, calificación) e indicadores; además, el empleo por demanda final, la matriz ocupación × actividad, los sectores prioritarios con sus ocupaciones, y las matrices A y L. |
| `MIP_con_empleo/resumen_panel.csv` | Una fila por país y año: empleo, % mujeres, % asalariados, calificación, multiplicador, empleo contenido en las exportaciones y controles. |
| `MIP_con_empleo/Mexico_estimada_INEGI/` y `resumen_panel_mexico_estimada_INEGI.csv` | **Serie aparte**: México 2003–2018 con las MIP que **estima el INEGI** (Matrices de Contabilidad Social, «estadística experimental», SUT-RAS desde el COU 2013; 258 ramas). Empleo = puestos remunerados + no dependientes de la Cuenta de Bienes y Servicios (base 2013). No se mezcla con las MIP oficiales: en 2008, 2012, 2013 y 2018 prevalece la oficial. Contraste (`reports/mexico_mip_estimada_inegi.md`): reproduce 2013 y el multiplicador medio de los otros años de referencia, pero rama por rama se aparta (correlación ~0,75), así que sirve para agregados, no para ordenar ramas. |
| `multiplicadores_anio_foco/` | Libros de multiplicadores de empleo y ocupaciones de los sectores prioritarios del año foco (MX 2018, BR 2015, AR 2023, CO 2023, UY 2017). |
| `metodologia/` | Documento de metodología y resultados (PDF y Word). |
| `informe/informe_empleo.html` | Informe interactivo (se abre con doble clic; no requiere conexión, salvo para las fuentes tipográficas). |
| `como_relacionamos_ocupaciones_y_sectores.html` | **Explicación del método ocupación ↔ sector** para presentar al equipo: los 4 pasos, ejemplo real (Colombia 2023, sector I), reglas especiales, cómo leer el Excel y el tema CIIU Rev. 3 / Rev. 4. |
| `Correspondencias_CIIU_sector_MIP.xlsx` | **Correspondencia rama de la encuesta (CIIU/CAES/CNAE/SCIAN) → sector de la MIP**, la misma tabla que usa el cálculo (`scripts/empleo_puente.py`). Una fila por código × condición × sector, con el % que va a cada sector y los ocupados asignados (sin doble conteo; suman el total de la encuesta). Incluye la regla común (nivel más fino, directa, condicional público/privado, reparto por insumo de trabajo, código incompleto, sin sector), la justificación del ponderador, la sensibilidad, el contraste con la correlativa del DANE y la explicación CIIU Rev. 3 / Rev. 4. |
| `Ocupaciones_por_sector_MIP.xlsx` | Empleo por ocupación × sector y empleo generado por ocupación, por país. |
| `correspondencias/` | Tablas auxiliares: CIIU Rev. 4 → actividades del BCU (Uruguay, leída del anexo escaneado del COU 2016 y cotejada renglón por renglón; `uruguay_bcu_ciiu4_cou2012.csv` la lleva a las 107 actividades del COU 2012) y etiquetas CNO-2001 (Argentina). |

**México 2012** es la «Actualización de la MIP 2012» del INEGI (año base 2008, 259 ramas SCIAN 2007). Sus puestos de trabajo son solo remunerados y no dependientes (42,2 millones), un concepto más estrecho que el de 2013 y 2018 (que suman el trabajo no remunerado): compare multiplicadores, no niveles.

**Uruguay** usa la ECH del INE de cada año con MIP: 2012, 2016 y 2017 (archivos de personas `P_<año>_Terceros.sav`, descargados con usuario registrado; los microdatos no se incluyen en la entrega). El BCU no publica empleo por actividad, así que el nivel de empleo es el de la encuesta (personas ocupadas).

Para regenerar todo, correr en orden:

```
py -3 scripts/mexico_mip_libros.py           # MIP oficiales de México (2008, 2012, 2013, 2018)
py -3 scripts/mexico_estimada_libros.py      # serie aparte de MIP estimadas por el INEGI (2003-2018)
py -3 scripts/empleo_mip.py
py -3 scripts/empleo_multiplicadores.py
py -3 scripts/empleo_ocupacion_sector.py
py -3 scripts/empleo_resultados.py
py -3 scripts/empleo_informe.py
py -3 scripts/empleo_entregables.py
```

La metodología se compila con `pdflatex metodologia_empleo.tex` dos veces (no XeLaTeX: el preámbulo usa T1/inputenc y las comillas «» salen mal) (en `reports/metodologia_empleo/`) y `py -3 scripts/build_metodologia_ambiental_docx.py --doc=empleo`, antes de `empleo_entregables.py`.

`Correspondencias_CIIU_sector_MIP.xlsx` es el libro que está en validación: `py -3 scripts/empleo_correspondencias.py` no lo sobrescribe, sino que escribe una copia `_nuevo` (usar `--forzar` para reemplazarlo).
