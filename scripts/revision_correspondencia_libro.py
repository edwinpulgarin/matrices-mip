"""
Libro de fichas de la revisión de correspondencia, México 2018: una ficha por cada categoría del inventario.
Escribe `reports/revision_correspondencia/Fichas_correspondencia_Mexico_2018.xlsx`. «Antes» es la entrega del 23 de octubre de 2026; «ahora», lo aplicado en el libro oficial.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from ambiental_mex import INEGYCEI  # noqa: E402
from revision_correspondencia_mex import (ANIO, B, BNE, CONCILIA, PHI_N, ROAD, SALIDA, calcular,  # noqa: E402
                                          multiplicadores)
from src.ambiental_reparto import PARTES  # noqa: E402

INF = "Informe INEGYCEI 1990-2022"
BN = "BNE 2018"
# código (el prefijo más largo gana) → (confianza, evidencia)
EVID = [
    ("1A1a", "A", f"{INF} p. 48-49: quema para generar electricidad y calor de servicio público. Rama única en la MIP."),
    ("1A1b", "A", f"{INF} p. 48: combustibles de la refinación. SCIAN 324110."),
    ("1A1c", "B", f"{INF} p. 48: incluye «todas aquellas actividades dentro de las cadenas de producción de petróleo y gas». Se mantiene en 2111; la fracción de combustibles sólidos no se publica aparte."),
    ("1A2a", "B", f"{BN} Cuadro 42 (p. 90): la rama es «Industria básica del hierro y del acero». En 2018 concilia 1,08 sin el gas, que el inventario descuenta como gas a proceso ({INF} p. 52). 3312 no aparece en el balance."),
    ("1A2b", "C", f"El {BN} no publica esta rama. Se conserva el grupo con las compras de combustibles de la MIP como clave."),
    ("1A2c", "B", f"{BN}: química + Pemex Petroquímica + fertilizantes concilia 1,00 en 2018 y en 2013, 1,05 en 2008. Pemex y fertilizantes van directo; «química» por compras de combustibles."),
    ("1A2d", "B", f"{BN}: «Fabricación de pulpa, papel y cartón» concilia 1,00 en 2018 y 2013, 1,07 en 2008. Antes también recibían cartón e imprenta, que el balance no incluye aquí."),
    ("1A2e", "B", f"{BN}: azúcar + cerveza + refrescos + tabaco concilia 1,00 en 2018, 0,99 en 2013, 1,08 en 2008. Panaderías, lácteos y carnes no están en esta categoría: pasan a 1A2m."),
    ("1A2f", "0", f"El inventario no reporta valor. El cemento está en 1A2i ({INF} p. 52 y conciliación)."),
    ("1A2h", "0", "Sin valor en el inventario para 2018."),
    ("1A2j", "0", "Sin valor en el inventario para 2018."),
    ("1A2l", "0", "Sin valor en el inventario para 2018."),
    ("1A3e", "0", "Sin valor en el inventario para 2018."),
    ("1A2g", "B", f"{BN}: «Automóviles y camiones» concilia 1,00 en los tres años. Autopartes y demás equipo de transporte pasan a 1A2m."),
    ("1A2i", "B", f"Corrección importante. {INF} p. 52: esta categoría incluye combustibles alternos con datos de la Cámara Nacional del Cemento. {BN}: cemento + minería concilia 1,03 en 2018, 1,05 en 2013 y 1,10 en 2008; sólo minería daría 0,13. Carbón (combustible) y servicios a la minería (2131, incluye perforación petrolera, SCIAN 213111) salen."),
    ("1A2k", "B", f"{BN}: «Construcción» concilia 1,00 en los tres años. Dentro de la construcción, por compras de combustibles."),
    ("1A2m", "C", f"Corrección importante. Es el resto de 1A2: vidrio y hule van directo por el {BN}; lo demás entre las ramas sin rama propia en el balance. Salen química, acero, minería, cemento y las demás nombradas, para no contar dos veces. Clave sin la fila de petróleo y gas (materia prima). En 2013 cierra con el balance (vidrio + hule + otras ramas = 0,98 del inventario); en 2018 el carbón de «otras ramas» (180 PJ) excede lo que cabe y en 2008 el balance se queda corto."),
    ("1A3a", "A", f"{INF} p. 54-56: aviación civil. SCIAN 4811 y 4812, por compras de combustibles."),
    ("1A3b", "B", f"Corrección importante. {BN} Cuadro 41 (p. 89) da el combustible y cierra 1,000 con el CO2 del inventario en 2008, 2013 y 2018. En 2018: gasolina 118,5 Mt y diésel 38,8 Mt. Diésel a carga y pasajeros; gasolina a hogares y taxis; flotas de comercio y servicios en ambos (24 % diésel, supuesto). Ver hoja Autotransporte."),
    ("1A3c", "A", f"{INF} p. 54-56: ferrocarriles. Rama única."),
    ("1A3d", "A", f"{INF} p. 54-56: navegación. SCIAN 4831, 4832 y 4872."),
    ("1A4a", "C", f"{INF} p. 59: en este sector sólo se queman gas licuado y gas seco (edificios), no gasolina. La MIP no separa el gas licuado: se usa la clase 324110 + gas por ducto, excluyendo transporte y almacenamiento. 4311 y 4611 son TODO el comercio, no sólo abarrotes: la MIP 2008 llama «Comercio» a la 4311."),
    ("1A4b", "A", f"{INF} p. 57-59: residencial. Fuera de la MIP, en hogares."),
    ("1A4c", "B", f"{INF} p. 59: diésel y gas licuado de agro, silvicultura y pesca. Se mantiene el grupo; clave: compras de la clase 324110."),
    ("1B1", "A", f"Respuesta al equipo. Padre: «Minería carbonífera y manejo del carbón». {INF} p. 60-62: extracción y manejo de carbón. No aplica a otras minerías."),
    ("1B2biii", "C", f"{INF} p. 63: fugas en equipos, almacenamiento y tuberías. Se mantiene; la producción lleva casi todo a extracción y la fuente no separa etapas."),
    ("1B2", "A", f"{INF} p. 62-63: venteo y quema en extracción y procesamiento. SCIAN 2111."),
    ("2A1", "A", f"{INF} p. 75-76: producción de cemento por clínker. SCIAN 3273."),
    ("2A2", "A", f"{INF} p. 75: producción de cal. SCIAN 327410."),
    ("2A3", "A", f"{INF} p. 75: consumo de carbonatos en vidrio. SCIAN 3272."),
    ("2A4", "C", f"{INF} p. 75: caliza y dolomita que resta tras descontar cemento, cal, vidrio y cerámica. Cierre (2026-11-27). Otros usos de caliza y dolomita (IPCC 2006, Vol. 3, §2.5.1 y Cuadro 2.7: fundentes en metalurgia, desulfuración en centrales, química, dolomita calcinada fuera de la industria de la cal). Clave: compras a canteras en metalurgia, electricidad, química y minerales no metálicos, sin cemento, cal, vidrio ni cerámica (ya en 2A1-2A4a)."),
    ("2A5", "0", "Sin valor en el inventario."),
    ("2B1", "B", f"{INF} p. 80: factor proporcionado por un centro de trabajo de Pemex. El amoniaco es una base inorgánica (SCIAN 325180, rama 3251). Antes en 3253."),
    ("2B2", "B", "SCIAN 2018 clase 325180: «fabricación de ácidos, bases y sales inorgánicas». Ácido nítrico → 3251. La clase de fertilizantes (325310) no lo menciona. Antes en 3253. Falta confirmar plantas integradas con ANIQ."),
    ("2B3", "0", f"{INF} p. 77: no ocurre en el país (NO). Se eliminan sus 7 filas."),
    ("2B4", "B", "SCIAN 325190 (químicos básicos orgánicos), rama 3251. Antes llegaba a farmacéutica, jabones y otras."),
    ("2B5", "0", f"{INF} p. 77: no ocurre en el país (NO)."),
    ("2B6", "B", "SCIAN 325130 (pigmentos sintéticos), rama 3251. Antes llegaba a farmacéutica, jabones y otras."),
    ("2B7", "B", "SCIAN 325180 (sales inorgánicas), rama 3251. Antes llegaba a farmacéutica, jabones y otras."),
    ("2B8", "B", f"{INF} p. 80: negro de humo (SCIAN 325180), metanol, etileno y óxido de etileno: químicos básicos (325110, 325190). Rama 3251. Antes 26 % a resinas."),
    ("2B9", "A", f"{INF} p. 80: HCFC-22, un único fabricante. Rama 3251."),
    ("2B10", "0", f"{INF} p. 77: no ocurre en el país (NO)."),
    ("2C1", "A", f"{INF} p. 83: acero, hierro esponja, pellets y sínter. SCIAN 3311."),
    ("2C2", "A", "SCIAN 331112: «desbastes primarios y ferroaleaciones». Rama 3311."),
    ("2C3", "0", f"{INF} p. 83: sin aluminio primario desde 2003."),
    ("2C4", "0", f"{INF} p. 81: no ocurre (NO)."),
    ("2C5", "A", f"{INF} p. 83: plomo minero-metalúrgico. Rama 3314."),
    ("2C6", "0", f"{INF} p. 81: vía electrolítica, sin emisión de proceso (NA)."),
    ("2C7", "0", f"{INF} p. 81: no ocurre (NO)."),
    ("2D1", "C", f"Respuesta al equipo. Antes se repartía por toda la economía según combustibles: de ahí Banca central. Ahora: fila propia de lubricantes (clase 324191) en industria y transporte, los usos que da IPCC 2006 Vol. 3 Cap. 5.2, más hogares. {INF} p. 87: la actividad medida es la producción de lubricantes."),
    ("2D2", "C", "Cierre (2026-11-27). IPCC 2006, Vol. 3, §5.3.2.2: el Tier 1 supone que el 20 % de la cera se emite, «mainly through the burning of candles»; cartón, recubrimientos y alimentos no emiten. Velas → hogares."),
    ("2D3", "0", f"Respuesta al equipo. {INF} p. 85: «no se cuenta con información suficiente para estimar el uso de disolventes». No es cero físico: no está estimado (NE)."),
    ("2D4", "0", "Respuesta al equipo. Vacío en el inventario. Se eliminan sus 262 filas."),
    ("2E1", "A", f"{INF} p. 88-89: semiconductores. Rama 3344."),
    ("2E2", "B", f"{INF} p. 89: pantallas, con actividad de computadoras y televisores. Se mantiene en componentes (3344)."),
    ("2E3", "B", f"{INF} p. 89: células fotovoltaicas. Se mantiene en componentes (3344)."),
    ("2E4", "0", f"{INF} p. 87: no estimado (NE)."),
    ("2E5", "0", "Sin valor en el inventario."),
    ("2F", "C", f"{INF} p. 90-92: fugas de equipos y productos en uso. Eurostat EEEA/2017/01 (2017), pp. 20-24. Cada aplicación va a su lista de Eurostat («from stocks»): comercial → comercio y restaurantes; industrial → pesca, alimentos, refinación y química; transporte refrigerado → transporte terrestre, comercio y alimentos; A/C móvil → mismo reparto que 1A3b; A/C estacionario → servicios y hogares por electricidad; doméstica y aerosoles → hogares; espumas → caucho y plástico; extintores → administración pública y hogares; solventes → metalmecánica."),
    ("2F1", "C", "INEGyCEI publica 2F1 por refrigerante (R-404A, HFC-134a, R-410A, R-407C, HFC-245fa). La aplicación se obtiene por gas con la matriz gas → aplicación de IDEAM del mismo año (R-404A y R-507A → HFC-143a; R-410A y R-407C → HFC-32), como admite el manual de Eurostat 2015 (§289) cuando falta dato propio. HFC-245fa → A/C estacionario (enfriadores centrífugos, IPCC 2006 Vol. 3 §7.5). Eurostat EEEA/2017/01 (2017), pp. 20-24. Cada aplicación va a su lista de Eurostat («from stocks»): comercial → comercio y restaurantes; industrial → pesca, alimentos, refinación y química; transporte refrigerado → transporte terrestre, comercio y alimentos; A/C móvil → mismo reparto que 1A3b; A/C estacionario → servicios y hogares por electricidad; doméstica y aerosoles → hogares; espumas → caucho y plástico; extintores → administración pública y hogares; solventes → metalmecánica."),
    ("2F4", "B", "Aerosoles (inhaladores dosificadores y cuidado personal): hogares (Eurostat EEEA/2017/01 (2017), pp. 20-24)."),
    ("2F6", "C", "Cierre (2026-11-27). Otras aplicaciones de HFC/PFC (IPCC 2006, Vol. 3, §7.7: pruebas electrónicas, fluidos dieléctricos y de transferencia de calor, usos médicos; Eurostat EEEA/2017/01, p. 25) → electrónica, equipo eléctrico y salud."),
    ("2G3", "C", "Cierre (2026-11-27). N2O de usos de productos: anestesia y analgesia (IPCC 2006, Vol. 3, §8.4.1) → salud, por producción."),
    ("2G1", "A", f"{INF} p. 94: «únicamente» el SF6 de los equipos de la CFE. Rama 2211."),
    ("2G", "0", f"{INF} p. 94: no estimado (NE)."),
    ("2H1", "A", f"{INF} p. 95-97: carbonatos en pulpa y papel. Rama 3221."),
    ("2H", "0", "Sin valor en el inventario."),
    ("3A", "A", "Una especie, una rama SCIAN (1121, 1122, 1123, 1124, 1129). Valor por especie del propio inventario."),
    ("3B", "E", "Uso de la tierra: fuera del alcance, igual en los cinco países."),
    ("3C1b", "B", f"{INF} p. 118-120: maíz, sorgo, trigo, cebada, avena, arroz, leguminosas, oleaginosas y caña. Caña 53,3 % (SCIAN 111930, rama 1119), resto en 1111. Fig. 43, participaciones de 2022. Antes 13 % a invernaderos."),
    ("3C1", "E", "Quema de biomasa en tierras no agrícolas: fuera del alcance."),
    ("3C2", "C", f"{INF} p. 120: cal en suelos agrícolas. La fila de cal casi no llega a cultivos en la MIP; se usa la de fertilizantes (enmienda de suelo)."),
    ("3C3", "B", "Urea: fertilizante. Compras de la clase 325310 de la MIP, en lugar de la producción."),
    ("3C4", "C", f"{INF} p. 112-114: tres fuentes de N. Fertilizante sintético 53 % (clase 325310), residuos 29,5 % (producción de cultivos de campo), pastoreo 17,5 % (entérica por especie). Participaciones leídas de la Fig. 38, edición posterior: aproximadas."),
    ("3C5", "C", f"{INF} p. 115-118: mismas fuentes de N que 3C4. Mismas participaciones (supuesto)."),
    ("3C6", "B", "Se cambia la producción por la gestión de estiércol (3A2) por especie, del mismo inventario."),
    ("3C7", "A", f"{INF} p. 110-111: arroz. SCIAN 11116, rama 1111."),
    ("3D", "E", "Productos de madera: fuera del alcance."),
    ("4A", "C", f"Corrección. SCIAN 5622 incluye rellenos sanitarios. Antes 46 % a recolección y 33 % a remediación. ALERTA: {INF} p. 165-166 habla de sitios municipales y la MIP sólo trae clases privadas (562221): la rama queda con intensidad muy alta. Decisión pendiente."),
    ("4B", "C", f"{INF} p. 169: composteo de residuos. SCIAN 5622 (tratamiento biológico). Incluye una parte de bagazo de tequila, no separada."),
    ("4C1", "B", f"{INF} p. 171: incineración de residuos peligrosos e infecciosos. SCIAN 5622 (incineración)."),
    ("4C2", "A", f"Corrección. {INF} p. 171: «quema de residuos en traspatio en las viviendas». Va a hogares, no a una rama de residuos."),
    ("4D1", "A", f"{INF} p. 172-175: aguas residuales municipales. SCIAN 2213."),
    ("4D2", "C", f"{INF} p. 174 y Tabla 54 (p. 178-179) e IPCC Vol. 5 Cuadro 6.9: carga orgánica por giro. Clave: producción por clase × kg DQO/t. Antes por producción: refinación 20 %, panaderías 10 %. El inventario calcula por giro pero no publica el resultado."),
    ("4E", "0", "Sin valor en el inventario."),
]
CONF = {"A": "A · Definición oficial directa", "B": "B · Dato oficial o conciliado", "C": "C · Clave aproximada",
        "N": "N · No asignada: sin evidencia", "0": "Sin emisión en 2018", "E": "Fuera del alcance"}
COMENT = [
    ("E348", "1B1ai Minas subterráneas → 2121", "¿Tal vez también otros tipos de minería?",
     "No. Es correcto como estaba.", "Su categoría padre es «Minería carbonífera y manejo del carbón» (fila 41 de la hoja 2018 del INEGyCEI; informe p. 60-62). El libro mostraba sólo el último nivel: las fichas muestran la jerarquía completa.", "Confirmada"),
    ("E373", "2B2 Ácido nítrico → 3253 y 2B3 → 7 ramas", "¿Se produce en todas estas industrias? Revisar línea por línea en todas las MIP.",
     "No. Había un error real y se extendía a otras categorías.", "2B3 no ocurre en México (informe p. 77): se elimina. 2B2, 2B4, 2B6, 2B7 y 2B8 pasan a 3251 por definición SCIAN. Mismo error en 743 Gg de 2B4, 2B6 y 2B7, que llegaban a farmacéutica y jabones. Otros países: pendiente.", "Corregida"),
    ("E589", "2D1 Lubricantes → Banca central y demás finanzas", "¿Cuál sería el contexto?",
     "Ninguno: era un artefacto de la clave.", "Se repartía por toda la economía según combustibles. Ahora usa la fila propia de lubricantes de la MIP, sólo en industria y transporte, más hogares. Las finanzas salen.", "Corregida"),
    ("E701", "2D2 Parafina → Tala de árboles y Tabaco", "¿Estamos seguros?",
     "No. Mismo artefacto.", "Sin fila en la MIP y con usos muy dispersos (IPCC Cap. 5.3). Se declara no asignada: 15 Gg.", "Corregida"),
    ("E951", "2D3 Solventes → cultivos", "¿Se usan solventes en estos sectores?",
     "La fila no debía existir.", "El inventario no lo estima: «no se cuenta con información suficiente» (informe p. 85). Sin emisión no hay reparto.", "Corregida"),
    ("A1212", "2D4 Otros → 262 ramas", "¿Todos los sectores en la columna E son relevantes?",
     "No: 262 filas de ceros.", "Se eliminan. En total salen 644 filas en cero de categorías sin emisión.", "Corregida"),
]
AZUL, GRIS, BLANCO = "1F4E79", "F2F2F2", "FFFFFF"
COLOR = {"Corregida": "FCE4D6", "Confirmada": "E2EFDA", "No asignada": "FFF2CC", "Sin emisión": "EDEDED", "Fuera del alcance": "EDEDED"}
BORDE = Border(*(Side(style="thin", color="D9D9D9"),) * 4)


def _ev(code: str) -> tuple[str, str]:
    for p, c, t in sorted(EVID, key=lambda e: -len(e[0])):
        if code.startswith(p):
            return c, t
    raise KeyError(code)


def jerarquia() -> dict:
    ws = openpyxl.load_workbook(INEGYCEI, read_only=True, data_only=True)[str(ANIO)]
    nom = {}
    for r in ws.iter_rows(min_row=9, values_only=True):
        m = re.match(r"\s*\[?\s*(\d[0-9A-Za-z]*)\s*\]?\s*(.*)", str(r[0] or ""))
        if m and m.group(1) not in nom:
            nom[m.group(1)] = " ".join(m.group(2).split())
    return nom


def padre(code: str, nom: dict) -> str:
    base = code.split("·")[0]
    cad = [nom[base[:i]] for i in range(1, len(base)) if base[:i] in nom]
    return " › ".join(cad)


def resumen(g: pd.DataFrame, tot: float) -> str:
    if g.empty:
        return "—"
    s = g.groupby("codigo_mip").mt.sum().sort_values(ascending=False)
    top = ", ".join(f"{k} {v / tot:.0%}" for k, v in s.head(3).items())
    return f"{len(s)} destino{'s' if len(s) > 1 else ''}: {top}{'…' if len(s) > 3 else ''}"


def tabla(ws, f0: int, cab: list[str], filas: list[list], anchos: list[float], num: dict | None = None, estado: int | None = None) -> int:
    for j, c in enumerate(cab, 1):
        x = ws.cell(f0, j, c)
        x.fill, x.font = PatternFill("solid", fgColor=AZUL), Font(bold=True, color=BLANCO)
        x.alignment, x.border = Alignment(wrap_text=True, vertical="center", horizontal="center"), BORDE
    for i, fila in enumerate(filas, f0 + 1):
        for j, v in enumerate(fila, 1):
            x = ws.cell(i, j, v)
            x.alignment, x.border = Alignment(wrap_text=True, vertical="top"), BORDE
            if num and j in num and isinstance(v, (int, float)):
                x.number_format = num[j]
        if estado and fila[estado - 1] in COLOR:
            ws.cell(i, estado).fill = PatternFill("solid", fgColor=COLOR[fila[estado - 1]])
    for j, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(j)].width = a
    return f0 + len(filas)


def titulo(ws, t: str, sub: str | None = None) -> None:
    ws["A1"], ws["A1"].font = t, Font(bold=True, size=14, color=AZUL)
    if sub:
        ws["A2"], ws["A2"].font = sub, Font(italic=True, color="595959")
    ws.sheet_view.showGridLines = False


def sensibilidad(a: dict) -> list[list]:
    r, h, fl, pe, tx = a["refin"], a["h"], a["flota"], a["pesado"], "4853"
    g, de = a["gas_co2"], a["die_co2"]
    out = []
    for et, phi, usa in [("Aplicado: flotas 24 % diésel", PHI_N, True), ("Flotas 100 % gasolina", 0.0, True),
                         ("Flotas 100 % diésel", 1.0, True), ("Sin flotas propias", 0.0, False)]:
        vn = r[fl].sum() if usa else 0.0
        fg, fd = h + r[tx] + vn * (1 - phi), r[pe].sum() + vn * phi
        t = g + de
        sh = (g / t) * h / fg
        sc = (de / t) * r["4841"] / fd
        out.append([et, sh, sc, (g / t) * r[tx] / fg, 1 - sh - sc - (g / t) * r[tx] / fg])
    return out


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    r = calcular()
    R, keys, x, E, a = r["R"], r["keys"], r["x"], r["E"], r["aux"]
    nom = jerarquia()
    rn = R.reparto()
    rn["mt"] = rn[list(PARTES)].sum(axis=1)
    ro = pd.read_csv(ROOT / "data" / "ambiental" / "_anteriores" / "entrega_2026-10-23" / "trazas" / f"reparto_mexico_{ANIO}.csv", dtype={"code": str, "codigo_mip": str})
    ro["mt"] = ro[list(PARTES)].sum(axis=1)
    puente = R.puente().set_index("code")
    pv = pd.read_csv(ROOT / "data" / "ambiental" / "_anteriores" / "entrega_2026-10-23" / "trazas" / f"puente_mexico_{ANIO}.csv", dtype={"code": str}).set_index("code")
    total = float(rn.mt.sum() + puente.no_asignada_Mt.sum())

    fichas, conteo = [], {}
    for _, e in E.iterrows():
        c = e["code"]
        conf, txt = _ev(c)
        gn, go = rn[rn.code == c], ro[ro.code == c]
        t = float(e["total"])
        if conf == "E":
            est = "Fuera del alcance"
        elif abs(t) < 1e-12:
            est, conf = "Sin emisión", "0"
        elif puente.loc[c, "no_asignada_Mt"] > 0 and go.empty and gn.empty:
            est = "No asignada"
            conf = "N"
        elif gn.empty and not go.empty:
            est = "No asignada"
        else:
            sn = gn.groupby("codigo_mip").mt.sum()
            so = go.groupby("codigo_mip").mt.sum()
            igual = set(sn.index) == set(so.index) and (sn - so.reindex(sn.index)).abs().max() < 1e-6 * max(abs(t), 1e-9)
            est = "Confirmada" if igual else "Corregida"
        conteo[est] = conteo.get(est, 0) + 1
        crit = "; ".join(dict.fromkeys(gn.regla)) if not gn.empty else "—"
        ant = ("No asignada" if pv.loc[c, "no_asignada_Mt"] > 0 and go.empty else resumen(go, t) if t else f"{len(go)} filas en cero" if len(go) else "—")
        ahora = ("No asignada" if est == "No asignada" else resumen(gn, t) if t and conf != "E" else "—")
        fichas.append([c, padre(c, nom), e["categoria"], t * 1e3, t / total if conf != "E" else None, est, ant, ahora, crit, CONF[conf], txt])

    vo = ro.groupby("codigo_mip").mt.sum()
    vn = rn.groupby("codigo_mip").mt.sum()
    m0, m1 = multiplicadores(r["d"], keys, vo), multiplicadores(r["d"], keys, vn)
    r0, r1 = m0.rank(ascending=False), m1.rank(ascending=False)
    ramas = []
    for k in keys:
        an, ah = float(vo.get(k, 0)), float(vn.get(k, 0))
        ramas.append([k, r["nombres"][k], an * 1e3, ah * 1e3, (ah - an) * 1e3, an / x[k] * 1e6 if x[k] > 0 else None, ah / x[k] * 1e6 if x[k] > 0 else None,
                      m0[k] * 1e6, m1[k] * 1e6, int(r0[k]), int(r1[k])])
    ramas.sort(key=lambda f: -abs(f[4]))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Léeme"
    titulo(ws, "Revisión de la correspondencia inventario ↔ MIP · México 2018", "Aplicada en el libro AMB_Mexico_2018_GEI_COMPLETO.xlsx. «Antes» es la entrega del 23 de octubre de 2026.")
    t = rn.groupby(rn.codigo_mip == "HOGARES").mt.sum()
    lineas = [
        ("Qué cambia", f"Cambia a qué rama va cada emisión. El total no cambia: {total * 1e3:,.0f} Gg CO2e, igual al inventario."),
        ("Filas", f"De {len(ro):,} a {len(rn):,} parejas categoría × actividad."),
        ("Fichas", "; ".join(f"{k}: {v}" for k, v in sorted(conteo.items())) + f". Total: {len(fichas)} categorías."),
        ("Hogares", f"{float(vo['HOGARES']) * 1e3:,.0f} → {float(vn['HOGARES']) * 1e3:,.0f} Gg."),
        ("No asignada", f"{float(pv.no_asignada_Mt.sum()) * 1e3:,.0f} → {float(puente.no_asignada_Mt.sum()) * 1e3:,.0f} Gg ({puente.no_asignada_Mt.sum() / total:.1%} del total). Entran 2A4 y 2D2."),
        ("Rangos", f"Correlación de rangos del multiplicador de emisiones, antes y después: {m0.rank().corr(m1.rank()):.3f}."),
        ("Fuentes", "INEGyCEI 1990-2019 (valores, sin cambios). Informe INEGYCEI 1990-2022, SEMARNAT-INECC 2025 (qué contiene cada categoría; es una edición posterior). SENER, Balance Nacional de Energía 2018. INEGI, MIP 2018 por clase y SCIAN 2018. IPCC 2006 Vol. 3 Cap. 5 y Vol. 5 Cuadro 6.9."),
        ("Límite", "Cubre México 2018. Faltan 2008 y 2013, que requieren sus balances energéticos, y los otros cuatro países."),
        ("Hojas", "Comentarios del equipo · Fichas (una por categoría) · Reparto vigente · Antes y después · Conciliación BNE · Autotransporte · Para decidir."),
        ("Confianza", "A: definición oficial directa. B: dato oficial o conciliado. C: clave aproximada. N: sin evidencia, se declara no asignada."),
    ]
    for i, (k, v) in enumerate(lineas, 4):
        ws.cell(i, 1, k).font = Font(bold=True)
        ws.cell(i, 2, v).alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(i, 1).alignment = Alignment(vertical="top")
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 16, 110

    ws = wb.create_sheet("Comentarios del equipo")
    titulo(ws, "Respuesta a cada comentario", "Celdas del archivo AMB_Mexico_2018_GEI_COMPLETO_mk.xlsx, hoja Correspondencia.")
    tabla(ws, 4, ["Celda", "Filas marcadas", "Comentario", "Respuesta", "Evidencia y qué se hizo", "Estado"], [list(c) for c in COMENT], [8, 34, 34, 30, 80, 12], estado=6)
    ws.freeze_panes = "A5"

    ws = wb.create_sheet("Fichas")
    titulo(ws, f"Fichas: {len(fichas)} categorías del inventario", "Antes y Ahora: número de destinos y los tres principales con su participación.")
    u = tabla(ws, 4, ["Código IPCC", "Jerarquía en la fuente", "Categoría", "Gg CO2e", "% del total", "Estado", "Antes", "Ahora", "Criterio ahora", "Confianza", "Evidencia"],
              fichas, [10, 34, 32, 11, 8, 12, 28, 28, 38, 18, 76], num={4: "#,##0.0", 5: "0.00%"}, estado=6)
    ws.freeze_panes, ws.auto_filter.ref = "D5", f"A4:K{u}"

    ws = wb.create_sheet("Reparto vigente")
    titulo(ws, "Reparto vigente", "Una fila por pareja categoría × actividad con emisión.")
    filas = [[f.code, f.categoria, f.codigo_mip, f.actividad, f.regla, f.mt * 1e3, f.peso] for f in rn.itertuples()]
    u = tabla(ws, 4, ["Código IPCC", "Categoría", "Código MIP", "Actividad", "Criterio", "Gg CO2e", "Participación"], filas, [10, 40, 10, 58, 60, 12, 11], num={6: "#,##0.000", 7: "0.0%"})
    ws.freeze_panes, ws.auto_filter.ref = "A5", f"A4:G{u}"

    ws = wb.create_sheet("Antes y después")
    titulo(ws, "Por rama de la MIP, ordenado por el mayor cambio", "Intensidad y multiplicador en t CO2e por millón de pesos de 2018. Rango 1 = mayor multiplicador.")
    u = tabla(ws, 4, ["Código", "Rama", "Gg antes", "Gg ahora", "Diferencia", "Intensidad antes", "Intensidad ahora", "Multiplicador antes", "Multiplicador ahora", "Rango antes", "Rango ahora"],
              ramas, [8, 58, 11, 11, 11, 11, 11, 12, 12, 8, 8], num={3: "#,##0", 4: "#,##0", 5: "#,##0", 6: "#,##0.0", 7: "#,##0.0", 8: "#,##0.0", 9: "#,##0.0"})
    ws.freeze_panes, ws.auto_filter.ref = "C5", f"A4:K{u}"

    ws = wb.create_sheet("Conciliación BNE")
    titulo(ws, "¿Qué contiene cada categoría 1A2? Inventario frente al Balance Nacional de Energía 2018",
           "PJ del Cuadro 18 × estructura de la Figura 20 × factores de emisión de CO2 del informe (Tablas 11 y 13); coque de petróleo: IPCC.")
    co2 = E.set_index("code")["CO2"]
    filas = [[c, nom.get(c, ""), " + ".join(l), float(co2[c]), sum(B[k] for k in l), sum(B[k] for k in l) / float(co2[c])] for c, l in CONCILIA.items()]
    u = tabla(ws, 4, ["Categoría", "Nombre en el inventario", "Ramas del BNE", "Inventario Mt CO2", "BNE Mt CO2", "Razón"], filas, [10, 40, 70, 12, 12, 8], num={4: "0.000", 5: "0.000", 6: "0.000"})
    notas = ["Lectura: la razón cercana a 1 indica que la categoría contiene esas ramas.",
             "Sin cemento, 1A2i daría 0,13: el cemento está en 1A2i, no en 1A2m como suponía la versión entregada.",
             "1A2a excluye el gas de la siderurgia, que el inventario descuenta como gas a proceso (informe p. 52).",
             f"1A2m no se concilia: el residuo es {float(co2['1A2m']):.2f} Mt; vidrio + hule explican {B['Vidrio y productos de vidrio'] + B['Productos de hule']:.2f} Mt. El carbón de «otras ramas» del BNE (22,5 % de 800 PJ) daría más de lo que cabe. Por eso su confianza es C."]
    for i, n in enumerate(notas, u + 2):
        ws.cell(i, 1, n)
    f0 = u + 2 + len(notas) + 1
    tabla(ws, f0, ["Rama BNE", "", "Composición fósil (%)", "PJ", "Mt CO2", ""],
          [[k, "", ", ".join(f"{e} {p}" for e, p in comp.items()), pj, B[k], None] for k, (pj, comp) in BNE.items()], [10, 40, 70, 12, 12, 8], num={4: "0.00", 5: "0.000"})

    ws = wb.create_sheet("Autotransporte")
    titulo(ws, "1A3b Autotransporte: por qué cambia", "El balance da el combustible; la MIP da quién lo compra (clase 324110).")
    u = tabla(ws, 4, ["Combustible", "PJ (BNE Cuadro 16)", "t CO2/TJ", "Mt CO2"], [[n, pj, f, pj * f / 1e3] for n, (pj, f) in ROAD.items()], [46, 16, 14, 14, 16], num={2: "#,##0.00", 3: "0.00", 4: "0.00"})
    ws.cell(u + 1, 1, f"Total {sum(pj * f / 1e3 for pj, f in ROAD.values()):.2f} Mt CO2; inventario {float(co2['1A3b']):.2f} Mt CO2.")
    ws.cell(u + 3, 1, "Sensibilidad al supuesto de las flotas propias (participación en 1A3b)").font = Font(bold=True)
    uu = tabla(ws, u + 4, ["Escenario", "Hogares", "Carga 4841", "Taxis 4853", "Resto"], sensibilidad(a), [46, 16, 14, 14, 16], num={2: "0.0%", 3: "0.0%", 4: "0.0%", 5: "0.0%"})
    pgl = 34.7e-3
    pdl = 38.6e-3
    e_c0 = float(ro[(ro.code == "1A3b") & (ro.codigo_mip == "4841")].comb_CO2_Mt.sum())
    e_h0 = float(ro[(ro.code == "1A3b") & (ro.codigo_mip == "HOGARES")].comb_CO2_Mt.sum())
    e_c1 = float(rn[(rn.code == "1A3b") & (rn.codigo_mip == "4841")].comb_CO2_Mt.sum())
    e_h1 = float(rn[(rn.code == "1A3b") & (rn.codigo_mip == "HOGARES")].comb_CO2_Mt.sum())
    pr = lambda v, mt, ef, gj: v / (mt / ef * 1e3) * gj     # millones de pesos / PJ = pesos/GJ; × GJ por litro = pesos/L
    filas = [["Versión entregada", pr(a["refin"]["4841"], e_c0, FE_D, pdl), pr(a["h"], e_h0, FE_G, pgl)],
             ["Aplicado", pr(a["refin"]["4841"], e_c1, FE_D, pdl), pr(a["h"], e_h1, FE_G, pgl)]]
    ws.cell(uu + 2, 1, "Prueba de coherencia: pesos por litro implícitos = compras de la MIP / litros que supone la asignación").font = Font(bold=True)
    uuu = tabla(ws, uu + 3, ["Versión", "Carga: pesos/L diésel", "Hogares: pesos/L gasolina"], filas, [46, 16, 14, 14, 16], num={2: "0.0", 3: "0.0"})
    ws.cell(uuu + 1, 1, "A precios básicos, sin IEPS ni IVA. Dos combustibles de precio parecido no pueden diferir 2,5 veces: la versión entregada asignaba a carga más diésel del que existe.")

    ws = wb.create_sheet("Para decidir")
    titulo(ws, "Decisiones y pendientes")
    q5622 = float(vn["5622"]) / x["5622"] * 1e6
    dec = [
        ["Residuos municipales (27,9 Mt)", f"Se llevaron a 5622, la rama correcta por función. Pero el informe habla de sitios municipales y la MIP sólo trae clases privadas de residuos: 5622 queda con {q5622:,.0f} t por millón de pesos, la mayor intensidad de la economía.", "Alternativas: (a) 5622, como está; (b) No asignada; (c) rama de gobierno, si INEGI confirma dónde registra el servicio público.", "Pendiente del equipo"],
        ["Nombres de comercio", "4311 y 4611 se llaman «abarrotes y alimentos» en la MIP, pero son las únicas ramas de comercio: 2,9 billones de pesos cada una, por lo que contienen todo el comercio.", "Recomiendo anotarlo en el libro. Conviene confirmarlo en la documentación de INEGI.", "Recomendación"],
        ["Flotas propias", "Es el supuesto que más pesa en la revisión: 1A3b son 163,7 Mt. Se supone que los combustibles de comercio y servicios en la clase 324110 son de vehículos y que 24 % es diésel. Parte es gas licuado de edificios (1A4a), que la MIP no separa.", "La parte de hogares va de 52 % a 69 % y la de carga de 7,5 % a 14,6 % según el escenario (hoja Autotransporte). En todos, hogares supera el 43 % entregado y carga queda por debajo del 27 % entregado. Una encuesta de flotas o de uso de combustibles lo acotaría.", "Supuesto a validar"],
        ["N₂O de suelos", "Las participaciones de fuentes de N se leyeron de una gráfica de la edición posterior del inventario.", "Pedir los datos a INECC mejoraría 27,7 Mt.", "Mejorable"],
        ["Edición del informe", "Los valores son del INEGyCEI 1990-2019; la descripción de categorías, del informe 1990-2022. El informe 1990-2019 está en UNFCCC, que rechaza descargas automáticas.", "Si alguien del equipo lo baja manualmente, se pueden verificar las citas contra esa edición.", "Ayuda del equipo"],
        ["México 2008 y 2013", "No se recalcularon: requieren los balances energéticos de esos años.", "Siguiente paso, tras validar este piloto.", "Pendiente"],
        ["Otros cuatro países", "Se revisó sólo el patrón general. El reparto de 2D a casi toda la economía se repite en los cuatro.", "Aplicar el método por país cuando el equipo valide este formato.", "Pendiente"],
        ["Libro oficial", "Actualizado: código, libros y nota metodológica. En la hoja de correspondencia ya no hay filas en cero, las filas directas no muestran criterio y hay una columna con la rama del inventario, además de confianza y justificación.", "Aplicado.", "Hecho"],
    ]
    tabla(ws, 3, ["Tema", "Situación", "Opciones o recomendación", "Estado"], dec, [28, 80, 60, 18])
    ws.freeze_panes = "A4"

    p = SALIDA / "Fichas_correspondencia_Mexico_2018.xlsx"
    wb.save(p)
    print("Escrito:", p, "| fichas", len(fichas), conteo, "| filas reparto", len(rn))
    print("Cierre:", round(total * 1e3, 1), "| hogares", round(float(vn['HOGARES']), 2), "| no asignada", round(float(puente.no_asignada_Mt.sum()), 2))
    print("Intensidad 5622:", round(q5622))
    print(pd.DataFrame(sensibilidad(a)).round(3).to_string())
    print(filas)
    top = sorted(ramas, key=lambda f: f[10])[:10]
    print([(f[0], f[1][:26], round(f[8]), f[9], f[10]) for f in top])
    print("Corr rangos", round(m0.rank().corr(m1.rank()), 3))


FE_D, FE_G = 72.851, 73.791

if __name__ == "__main__":
    main()
