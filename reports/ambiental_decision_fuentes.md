# Fuentes de emisiones de GEI — evaluación para la decisión

Alcance: Argentina, Brasil, Colombia, México y Uruguay. Unidades Mt CO2eq. Scripts y datos en `scripts/ambiental_contraste_*.py`, `src/ambiental_{wri,edgar,climatetrace}.py`, `data/ambiental/`.

## Matriz

| Criterio | OCDE S1 (actual) | WRI Climate Watch | EDGAR (JRC) | Climate TRACE | Inventarios nacionales |
|---|---|---|---|---|---|
| Países | AR, BR, CO, MX (no UY) | los 5 | los 5 | los 5 | los 5 (vía distintos portales) |
| Años | 2010-2022 | 1990-2023 | 1970-2024 | 2015-2024 | AR 1990-2022; MX 1990-2019; CO 1990-2018 |
| Categorías | 45 actividades ISIC | ~14 IPCC | ~35 IPCC | ~70 subsectores | IPCC completo (AR separa la manufactura por rama) |
| Manufactura por rama | sí (ISIC) | no (1 bloque) | no (1.A.2 un bloque; procesos 2.A/2.B/2.C aparte) | sí (cemento, acero, químicos, alimentos…) pero MX: 53% en «otros» | AR sí; MX y CO no verificado |
| Hogares | no incluidos | sí (Building) | sí (1.A.4) | sí | sí |
| Naturaleza | reparto propio sobre inventarios | compilación inventarios + AIE | estimación independiente | satélite + modelos por instalación | oficial |
| Descarga automatizable | sí (SDMX) | sí (API) | sí (xlsx) | sí (zip por país) | UNFCCC bloquea scripts; MX/BR dan 403 |

## Hallazgos

1. Totales sin uso del suelo coinciden entre WRI, EDGAR y OCDE entre 3% y 25% (la OCDE siempre abajo; no incluye hogares).
2. Por bloque, Colombia 2018: las fuentes divergen mucho entre sí y contra el DANE (electricidad DANE 24 / EDGAR 13 / WRI 18 / CT 13; petróleo y gas DANE 55 / EDGAR 15 / CT 51; agropecuario DANE 1 porque no cubre agro biológico). El DANE no es un árbitro limpio a nivel de bloque: atribuye distinto (residencia, combustibles).
3. Climate TRACE sólo desde 2015: deja fuera Argentina 1997/2004, Brasil 2010-2014, Colombia 2014, México 2013, Uruguay 2012.
4. Climate TRACE en México deja 53 de 104 Mt de manufactura en «otras manufacturas»: el reparto por rama no sirve allí.

## Pendiente (descarga manual)

SEEG (Brasil), INEGYCEI (México), BUR3/IDEAM (Colombia): los portales bloquean descargas automáticas.
