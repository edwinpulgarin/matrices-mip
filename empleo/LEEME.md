# Empleo — entregables

| Carpeta | Contenido |
|---|---|
| `MIP_con_empleo/<País>/MIP_empleo_<País>_<Año>.xlsx` | 32 MIP con cuenta satélite de empleo: México 2008, 2013 y 2018 · Brasil 2010–2021 · Argentina 2018–2023 · Colombia 2015–2024 · Uruguay 2017. Debajo del valor agregado van las filas de empleo (total, sexo, asalariados y no asalariados, calificación) e indicadores; además, el empleo por demanda final, la matriz ocupación × actividad, los sectores prioritarios con sus ocupaciones, y las matrices A y L. |
| `MIP_con_empleo/resumen_panel.csv` | Una fila por país y año: empleo, % mujeres, % asalariados, calificación, multiplicador, empleo contenido en las exportaciones y controles. |
| `multiplicadores_anio_foco/` | Libros de multiplicadores de empleo y ocupaciones de los sectores prioritarios del año foco (MX 2018, BR 2015, AR 2023, CO 2023, UY 2017). |
| `metodologia/` | Documento de metodología y resultados (PDF y Word). |
| `informe/informe_empleo.html` | Informe interactivo (se abre con doble clic; no requiere conexión, salvo para las fuentes tipográficas). |
| `como_relacionamos_ocupaciones_y_sectores.html` | **Explicación del método ocupación ↔ sector** para presentar al equipo: los 4 pasos, ejemplo real (Colombia 2023, sector I), reglas especiales, cómo leer el Excel y el tema CIIU Rev. 3 / Rev. 4. |
| `Correspondencias_CIIU_sector_MIP.xlsx` | **Correspondencia rama de la encuesta (CIIU/CAES/CNAE/SCIAN) → sector de la MIP**, la misma tabla que usa el cálculo (`scripts/empleo_puente.py`). Una fila por código × condición × sector, con el % que va a cada sector y los ocupados asignados (sin doble conteo; suman el total de la encuesta). Incluye la regla común (nivel más fino, directa, condicional público/privado, reparto por insumo de trabajo, código incompleto, sin sector), la justificación del ponderador, la sensibilidad, el contraste con la correlativa del DANE y la explicación CIIU Rev. 3 / Rev. 4. |
| `Ocupaciones_por_sector_MIP.xlsx` | Empleo por ocupación × sector y empleo generado por ocupación, por país. |
| `correspondencias/` | Tablas auxiliares: CIIU Rev. 4 → actividades del BCU (Uruguay, leída del anexo escaneado y cotejada renglón por renglón) y etiquetas CNO-2001 (Argentina). |

**Uruguay** usa la ECH 2017 del INE (archivo de personas `P_2017_Terceros.sav`, descargado con usuario registrado; los .rar originales están en `Uruguay_Fuentes/`). El BCU no publica empleo por actividad, así que el nivel de empleo es el de la encuesta (personas ocupadas).

Para regenerar todo, correr en orden:

```
py -3 scripts/empleo_mip.py
py -3 scripts/empleo_multiplicadores.py
py -3 scripts/empleo_ocupacion_sector.py
py -3 scripts/empleo_resultados.py
py -3 scripts/empleo_informe.py
py -3 scripts/empleo_entregables.py
```

La metodología se compila con `latexmk -pdf metodologia_empleo.tex` (en `reports/metodologia_empleo/`) y `py -3 scripts/build_metodologia_ambiental_docx.py --doc=empleo`, antes de `empleo_entregables.py`.

`Correspondencias_CIIU_sector_MIP.xlsx` es el libro que está en validación: `py -3 scripts/empleo_correspondencias.py` no lo sobrescribe, sino que escribe una copia `_nuevo` (usar `--forzar` para reemplazarlo).
