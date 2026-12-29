"""
Libro consolidado de la revisión de la correspondencia, cinco países y todos los años, ya aplicada a los libros oficiales:
reports/revision_correspondencia/Revision_correspondencia_todas_las_MIP.xlsx

Compara con la entrega del 23 de octubre de 2026. Falla si una categoría con emisión no tiene ficha, si algo no cierra con el
inventario, si hay filas en cero o si las trazas vigentes difieren de las reglas.
"""

from __future__ import annotations

import contextlib
import io

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import revision_comun as rc
import revision_correspondencia_arg as ra
import revision_correspondencia_bra as rb
import revision_correspondencia_col as rco
import revision_correspondencia_mex as rm
import revision_correspondencia_ury as ru
from ambiental_oecd import leer_libro
from ambiental_vectores import ficha
from src.ambiental_reparto import PARTES
from src.parsers import mexico_mip

SALIDA = rc.SALIDA / "Revision_correspondencia_todas_las_MIP.xlsx"
REF = {"argentina": 2018, "brasil": 2018, "colombia": 2018, "mexico": 2018, "uruguay": 2017}
NOMBRE = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "México", "uruguay": "Uruguay"}
LIBRO = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "uruguay": "Uruguay"}
CAB = PatternFill("solid", fgColor="1F3864")
TONO = {"Corregida": "FCE4D6", "No asignada": "FFF2CC", "Confirmada": "E2EFDA"}

HALLAZGOS = [
    # país, categoría, qué estaba mal, magnitud 2018 (Mt), corrección, tipo
    ("Argentina", "1B2bv Distribución de gas", "Un filtro por nombre («fabricación de gas») también atrapaba «gases comprimidos»: 49 % de la distribución de gas iba a química básica (2411).", 1.82, "Sólo la rama 402.", "Error de programación"),
    ("Argentina", "1B2biv Transporte de gas", "«tuberías» atrapaba también a la distribuidora: 87 % iba a la rama 402 y no a transporte por tuberías, contra la definición del INGEI.", 4.62, "Transporte por gasoductos (603).", "Error de programación"),
    ("Argentina", "1A3ei Bombeo en tuberías", "Mismo filtro: casi todo iba a distribución (402), que el INGEI excluye expresamente.", 1.67, "Transporte por tuberías (603).", "Error de programación"),
    ("Argentina", "2A1, 2A2 Cemento y cal", "11 % iba a envases de vidrio, por repartir entre minerales no metálicos según producción.", 0.76, "Rama con cemento y cal (ISIC D2694, citada por el INGEI).", "Asociación sin sustento"),
    ("Argentina", "1B1bi Carbón vegetal", "Estaba en siderurgia. El INGEI dice que es producción de carbón vegetal.", 0.37, "Silvicultura (020).", "Asociación errada"),
    ("Argentina", "1B2bvi Fugas tras el medidor", "Estaba en extracción de petróleo y gas. Son fugas en artefactos de los usuarios.", 0.33, "Residencial a hogares; resto no asignada.", "Asociación errada"),
    ("Argentina", "1A2gviii Industria no especificada", "2412, 2411 y 24130 recibían 8 Mt por el gas que usan como materia prima, no como combustible.", 8.0, "Clave sin gas de materia prima: esas tres ramas pasan de 8,0 a 2,8 Mt.", "Clave de reparto"),
    ("Argentina", "1A3b Autotransporte", "40 % a hogares también sobre el gasoil de camiones; todo el resto a 602. Además 1A3biii es GNC y no se trataba así.", 12.08, "Dos fondos por combustible y GNC a livianos.", "Clave de reparto"),
    ("Argentina", "2B5, 2B7, 2B9 Química", "58 % iba a la rama 242 (pinturas, farmacia, jabones).", 0.33, "Química básica (2411).", "Asociación errada"),
    ("Brasil", "1.A.3.b Autotransporte", "Todo lo no familiar iba a transporte terrestre: 4900 recibía 96 % del diésel aunque comercio compra 12.606 M R$.", 28.46, "Dos fondos por combustible, con flotas.", "Clave de reparto"),
    ("Brasil", "5.D.2 Aguas industriales", "Por producción: otros alimentos (1093) y química (2091) recibían 2,66 Mt, y no están entre las nueve industrias que el MCTI estima.", 2.66, "1091, 1700 y 1100 según MCTI p. 52.", "Clave de reparto"),
    ("Brasil", "1.A.2.g Otras industrias", "Construcción (4180) quedaba en cero porque el balance no la nombra.", 1.07, "Se incluye por compras por combustible.", "Omisión"),
    ("Colombia", "1.A.3.b Buses, camiones, tractocamiones, taxis", "46 % de cada clase iba a hogares, sin mirar el vehículo: 6,3 Mt de buses y camiones en los hogares.", 6.27, "El inventario dice qué vehículo es: 072 y flotas.", "Asociación errada"),
    ("Colombia", "1.A.3.b Autos particulares, motos", "54 % iba a transporte público (072).", 6.65, "Hogares y flotas por compras de gasolina.", "Asociación errada"),
    ("Colombia", "5.C.2 Quema abierta", "Estaba en la empresa de aseo. IDEAM (p. 49) dice que la hacen los pobladores rurales.", 1.41, "Hogares.", "Asociación errada"),
    ("Colombia", "1.A.2.g.vii Maquinaria móvil", "Por todo el CO2 del balance: 26 % a minerales no metálicos por sus hornos.", 3.51, "Compras de diésel de industria, minería y construcción.", "Clave de reparto"),
    ("Colombia", "4(II).D.1 Humedales", "Un padre con texto pegado al código se leyó como hoja: 0,037 Mt contados dos veces en lo excluido. No afecta el vector.", 0.037, "Se quita. El total coincide con el nacional.", "Error de programación"),
    ("México", "1A3b Autotransporte", "La carga general (4841) recibía más que todo el diésel carretero del país.", 25.21, "Dos fondos por combustible; el BNE cierra 1,000 con el inventario en los tres años.", "Clave de reparto"),
    ("México", "4A Residuos sólidos", "46 % a recolección y 33 % a remediación; los rellenos están en 5622.", 21.46, "5622 (5621 en 2008, única rama). Ver «Para decidir».", "Asociación errada"),
    ("México", "1A2i Minería", "El cemento está aquí y no en 1A2m: 3273 recibía 7,8 Mt de menos.", 7.83, "Cemento + minería según BNE; concilia 1,03-1,10.", "Asociación errada"),
    ("México", "Ramas en cero", "635 filas con cero en 2018: ramas asociadas a categorías sin emisión.", None, "Se eliminan: 1.594 filas pasan a unas 400.", "Ruido"),
    ("México", "1A2c Química", "El BNE (2011, p. 149) incluye plásticos (3261) en «Industria química»; 3261 caía en 1A2m.", None, "Se pasa a química.", "Clave de reparto"),
    ("México", "1A3b Flotas", "Rentas inmobiliarias (5311) entraban como flotas: en 2008 eran el mayor comprador de esos servicios.", None, "Se quitan; lo mismo en los otros países.", "Clave de reparto"),
    ("Uruguay", "3.A.1 Fermentación entérica", "35 % a lechería por repartir según producción. El inventario trae el dato: lechero 4,9 %.", 7.16, "Por especie, con las filas del propio inventario.", "Clave de reparto"),
    ("Uruguay", "3.C.4, 3.C.5 N2O de suelos", "Por producción: soja más que lechería. El Folleto del INGEI dice que predomina el pastoreo.", 1.21, "Pastoreo 78,5 %; resto por compras de abonos.", "Clave de reparto"),
    ("Uruguay", "1.A.2 Industria", "Construcción recibía 41 %. El balance da 0,05 Mt de gasoil a toda la industria. Cemento quedaba corto: el coque de petróleo es suyo.", 0.38, "Encuesta Industrial MIEM 2013 y coque a cemento.", "Clave de reparto"),
    ("Uruguay", "1.A.4 Otros sectores", "Los servicios incluían transporte de carga y pasajeros.", None, "Se quitan.", "Error de programación"),
    ("Uruguay", "4.D.2 Aguas industriales", "Por producción: papel 16 %. DINACEA no lo lista; cárnica es 66 %.", 0.03, "Proporciones DINACEA 2018.", "Clave de reparto"),
    ("Uruguay", "3.C Suelos", "«Otros cultivos de cereales» (maíz, sorgo…) quedaba fuera por un filtro «^cultivo»: sin emisión de suelos.", None, "Se incluye.", "Error de programación"),
    ("Uruguay", "2.G.1 SF6", "No asignada, mientras en los otros cuatro países va a electricidad.", 0.001, "Empresa eléctrica.", "Inconsistencia"),
    ("Todos", "2.D Lubricantes y parafinas", "Por toda la economía según combustibles: 59-103 ramas. Es lo que señaló el equipo en México.", None, "Industria y transporte, con la fila de producto si existe; sin evidencia, no asignada.", "Asociación errada"),
]

DECIDIR = [
    ("Residuos municipales en México (5622)", "27,9 Mt en 2018. El informe habla de sitios municipales y la MIP sólo trae clases privadas de residuos: 5622 queda con unas 5.076 t por millón de pesos.",
     "Mantener en 5622, No asignada, o rama de gobierno si INEGI confirma dónde registra el servicio público.", "Se mantiene en 5622 hasta preguntar a INEGI."),
    ("Flotas propias en autotransporte (todos)", "Es el supuesto que más pesa: comercio recibe 19,3 Mt de autotransporte en México 2018 y 13,3 Mt en Brasil 2018. En México la clave es inestable: comercio compra mucho más combustible en 2018 que en 2013. La columna «sin flotas» de la hoja Autotransporte acota el efecto en los hogares.",
     "Mantener flotas, o llevar el fondo de comerciales a transporte de carga.", "Se mantienen: las emisiones son de quien opera el vehículo. Revisar con encuestas de flota si las hay."),
    ("Aguas domésticas sin red (todos)", "Toda la categoría va a saneamiento. Fosas y descargas directas son de los hogares, no de una empresa: Brasil 27,6 Mt, Argentina 5,3 Mt.",
     "Mantener en saneamiento, o separar a hogares con la cobertura de alcantarillado.", "Se mantiene en saneamiento; separar sólo si el equipo quiere ese tratamiento en los cinco países."),
    ("Quema a cielo abierto en Brasil (5.C)", "México y Colombia la llevan a hogares. El MCTI publica incineración y quema juntas: 1,3 Mt.",
     "Mantener en 3680, o buscar la separación en el Cuarto Inventario.", "Se mantiene hasta tener el dato."),
    ("Pastoreo en Uruguay (78,5 %)", "El folleto dice 78,5 % «del N2O del sector», pero así no cabrían urea y fertilizantes. Se aplicó a las directas.",
     "Confirmar con el Informe Nacional de Inventario.", "Se aplicó a las directas. Falta pedir el dato a DINACEA."),
    ("Proporciones fijas en varios años", "Se aplicó la participación de un año a toda la serie: Brasil 5.D.2 (2020), Uruguay 4.D.2 (2018), Uruguay encuesta (2013), México N2O de suelos (2018, de una gráfica de otra edición).",
     "Aceptar, o pedir las series.", "Se aceptó con confianza B o C."),
]


def corrida():
    import os
    import pickle
    cache = os.environ.get("REVISION_CACHE")
    if cache and os.path.exists(cache):
        return pickle.load(open(cache, "rb"))
    salida = _corrida()
    if cache:
        pickle.dump(salida, open(cache, "wb"))
    return salida


def _corrida():
    salida = {}
    for pais, f in (("colombia", rco.corrida), ("brasil", rb.corrida), ("argentina", ra.corrida), ("uruguay", ru.corrida), ("mexico", lambda: rm.corrida((2008, 2013, 2018)))):
        with contextlib.redirect_stdout(io.StringIO()):
            e, c = f()
        salida[pais] = (e, c)
    return salida


def ruta_hogares() -> pd.DataFrame:
    """Parte de hogares en autotransporte: entrega anterior, vigente y sin flotas, año de referencia."""
    filas = []
    with contextlib.redirect_stdout(io.StringIO()):
        I = ra.aa.ingei(ra.aa.ingei_filas())
        a = ra.calcular(2018, I)["aux"]
        b = rb.calcular(2018, rb.am.fuente_ancha())["aux"]
        u = ru.calcular(2017)["aux"]
        c = rco.calcular(2018, rco.ao.ideam_completo())
        m = rm.calcular(2018)
    for pais, y, nuevo, sin, nota in (
        ("argentina", 2018, a["s_hog"], a["sin_flotas"], "Líquidos; el GNC va aparte."),
        ("brasil", 2018, b["s_hog"], b["sin_flotas"], ""),
        ("uruguay", 2017, u["s_hog"], u["sin_flotas"], ""),
    ):
        filas.append((pais, y, nuevo, sin, nota))
    pc = c["R"].puente().set_index("code")
    ruta = pc[pc.index.str.startswith("1.A.3.b")]
    filas.append(("colombia", 2018, float(ruta.hogares_Mt.sum() / ruta.total_Mt.sum()), float(ruta.loc[list(k for k in rco.PRIV if k in ruta.index), "total_Mt"].sum() / ruta.total_Mt.sum()),
                  "Clases privadas al 100 % sin flotas."))
    s = m["aux"]["s_hog"]
    filas.append(("mexico", 2018, s, m["aux"]["gas_co2"] / (m["aux"]["gas_co2"] + m["aux"]["die_co2"]) * m["aux"]["h"] / (m["aux"]["h"] + m["aux"]["refin"][["4853"]].sum()), ""))
    d = pd.DataFrame(filas, columns=["pais", "anio", "vigente", "sin_flotas", "nota"])
    ent = []
    for _, r in d.iterrows():
        o = rc.antes(r.pais, r.anio)
        pref = {"argentina": "1A3b", "brasil": "1.A.3.b", "colombia": "1.A.3.b", "mexico": "1A3b", "uruguay": "1.A.3"}[r.pais]
        g = o[o.code.str.startswith(pref)]
        ent.append(g[g.codigo_mip == "HOGARES"].mt.sum() / g.mt.sum())
    d.insert(2, "entregada", ent)
    return d


def correlacion(pais: str, anio: int) -> float:
    """Correlación de rangos de los multiplicadores de emisiones, entrega anterior frente a vigente."""
    if pais == "mexico":
        d = mexico_mip.parse(anio)
        keys = [str(k) for k in d["ind_code"]]
        x, Z = d["x"].astype(float).reindex(keys), d["Z"]
    else:
        m = leer_libro(rc.ROOT / "matrices" / LIBRO[pais] / f"MIP_{LIBRO[pais]}_{anio}_LIBRO.xlsx")
        keys = [str(k) for k in m["codes"]]
        x, Z = m["x"].reindex(m["codes"]), m["Z"]
        x.index = keys
        Z = Z.copy()
        Z.index, Z.columns = [str(k) for k in Z.index], [str(k) for k in Z.columns]
    a = rc.antes(pais, anio).groupby("codigo_mip").mt.sum()
    n = pd.read_csv(rc.VIGENTE / f"reparto_{pais}_{anio}.csv", dtype={"code": str, "codigo_mip": str}, keep_default_na=False)
    b = n[list(PARTES)].sum(axis=1).groupby(n.codigo_mip).sum()
    if not set(keys) & set(b.index):
        return float("nan")
    m0 = rc.multiplicadores(Z, x.fillna(0.0), a)
    m1 = rc.multiplicadores(Z, x.fillna(0.0), b)
    return float(m0.rank().corr(m1.rank()))


def hoja(wb, titulo, cab, filas, anchos, nota=None, fmt=None, estado=None):
    ws = wb.create_sheet(titulo)
    f = 1
    if nota:
        ws.cell(1, 1, nota).alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=min(len(cab), 8))
        ws.row_dimensions[1].height = 48
        f = 3
    for j, c in enumerate(cab, 1):
        k = ws.cell(f, j, c)
        k.fill, k.font = CAB, Font(bold=True, color="FFFFFF")
        k.alignment = Alignment(wrap_text=True, vertical="center")
    for i, r in enumerate(filas, f + 1):
        for j, v in enumerate(r, 1):
            if isinstance(v, (np.floating, np.integer)):
                v = v.item()
            if isinstance(v, float) and np.isnan(v):
                v = None
            k = ws.cell(i, j, v)
            if isinstance(v, str) and len(v) > 40:
                k.alignment = Alignment(wrap_text=True, vertical="top")
            else:
                k.alignment = Alignment(vertical="top")
            if fmt and j in fmt and v is not None:
                k.number_format = fmt[j]
        if estado:
            t = TONO.get(str(r[estado - 1]))
            if t:
                ws.cell(i, estado).fill = PatternFill("solid", fgColor=t)
    for j, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(j)].width = a
    ws.freeze_panes = ws.cell(f + 1, 1)
    ws.auto_filter.ref = f"A{f}:{get_column_letter(len(cab))}{f + len(filas)}"
    return ws


def main():
    S = corrida()
    E = pd.concat([v[0] for v in S.values()])
    C = pd.concat([v[1] for v in S.values()])
    assert (C.cierre_Mt.abs() < 1e-6).all(), C[C.cierre_Mt.abs() >= 1e-6]
    assert (C.filas_cero == 0).all() and (C.pesos_negativos == 0).all()
    for _, c in C.iterrows():                                        # lo que se compara aquí tiene que ser lo que está en los libros
        v = pd.read_csv(rc.VIGENTE / f"puente_{c.pais}_{c.anio}.csv", dtype={"code": str}, keep_default_na=False)
        assert abs(v.sectores_Mt.sum() - c.sectores_Mt) < 1e-6 and abs(v.hogares_Mt.sum() - c.hogares_Mt) < 1e-6, (c.pais, c.anio, "trazas vigentes ≠ reglas")

    conf, evid, faltan = [], [], set()
    for _, r in E.iterrows():
        try:
            c_, t_ = ficha(r.pais, r.code, r.total_Gg / 1e3, r.no_asignada_Gg / 1e3)
        except KeyError:
            faltan.add((r.pais, r.code, r.categoria))
            c_, t_ = "", ""
        conf.append(c_); evid.append(t_)
    assert not faltan, f"categorías sin ficha: {sorted(faltan)}"
    E["confianza"], E["evidencia"] = conf, evid

    # Consistencia ficha ↔ resultado: una categoría no asignada debe decir N, y viceversa
    bad = E[(E.estado.str.startswith("No asignada")) & (~E.confianza.isin(["N"]))]
    print("Fichas no asignadas con otra confianza:", bad[["pais", "anio", "code", "confianza"]].drop_duplicates(["pais", "code"]).to_string() if len(bad) else 0)
    bad2 = E[(E.confianza == "N") & (~E.estado.str.startswith("No asignada"))]
    print("Confianza N con destino:", bad2[["pais", "anio", "code", "estado"]].drop_duplicates(["pais", "code"]).to_string() if len(bad2) else 0)

    corr = {p: correlacion(p, y) for p, y in REF.items()}
    ruta = ruta_hogares()
    print(corr)
    print(ruta.round(3).to_string())

    res = []
    for _, c in C.iterrows():
        o = rc.antes(c.pais, c.anio)
        g = E[(E.pais == c.pais) & (E.anio == c.anio)]
        pa = pd.read_csv(rc.TRAZAS / f"puente_{c.pais}_{c.anio}.csv", dtype={"code": str}, keep_default_na=False)
        res.append((NOMBRE[c.pais], c.anio, c.inventario_Mt - c.excluida_Mt, c.sectores_Mt, c.hogares_Mt, c.no_asignada_Mt, c.cierre_Mt, len(o), c.filas, int((o.mt.abs() < 1e-12).sum()),
                    float(pa.hogares_Mt.astype(float).sum()), float(pa.no_asignada_Mt.astype(float).sum()),
                    int((g.estado == "Confirmada").sum()), int((g.estado == "Corregida").sum()), int(g.estado.str.startswith("No asignada").sum()), int((g.estado == "Fuera del alcance").sum()), int((g.estado == "Sin emisión").sum()),
                    float(g.loc[g.estado == "Corregida", "total_Gg"].abs().sum() / 1e3 / max(c.inventario_Mt - c.excluida_Mt, 1e-9))))

    wb = Workbook()
    ws = wb.active
    ws.title = "Léeme"
    t = ["Revisión de la correspondencia inventario ↔ MIP: cinco países, todos los años",
         "",
         "QUÉ ES. Revisión categoría por categoría de a qué rama de cada MIP se asocia cada emisión, con su justificación. Ya está aplicada: los 36 libros de matrices_ambientales/ usan estas reglas. México 2012 se agregó el 21 de diciembre de 2026 con las mismas reglas que 2008; como no estaba en la entrega anterior, no tiene «antes» y solo aparece en la hoja «México conciliación». «Antes» es la entrega del 23 de octubre de 2026, guardada en matrices_ambientales/_anteriores/entrega_2026-10-23/.",
         "QUÉ NO CAMBIA. El total de cada categoría sigue siendo el valor oficial del inventario. Lo que cambia es a qué rama llega. La hoja Resumen muestra el cierre exacto.",
         "",
         "REGLAS. Sin evidencia de quién emite → «No asignada». Grupo conocido pero reparto incierto → clave y confianza C. Balances y MIP sólo reparten dentro de una categoría. Ninguna fila en cero. Claves podadas al 98 %.",
         "CONFIANZA. A definición o dato directo. B fuente oficial con un supuesto menor. C clave aproximada. N no asignada por falta de evidencia. E fuera del alcance. 0 sin emisión ese año.",
         "ESTADO. Corregida: cambia el destino en más de 0,1 % de la categoría. Confirmada: se mantiene.",
         "",
         "HOJAS. Resumen: cierres y conteos. Errores encontrados: los más importantes. Fichas: una por categoría en el año de referencia, con evidencia. Autotransporte. México: conciliación. Antes y después: por rama. Por año: todas las categorías. Reparto vigente: todas las asociaciones. Para decidir: lo que se dejó con la opción recomendada y conviene confirmar.",
         "",
         "ALCANCE Y LÍMITES. Una asociación con confianza A o B está sustentada en una fuente. Una con C es la mejor aproximación disponible, no un dato medido. «Perfecto» no es alcanzable en las categorías C sin datos que las fuentes públicas no traen.",
         "",
         "FUENTES NUEVAS. SENER: BNE 2018 (Cuadros 41-42) y BNE 2011 (Cuadro 49). IDEAM: Inventario 1990-2021. MCTI: Estimativas Anuais 6ª ed. INGEI Argentina: columna Descripción. INGEI Uruguay y Folleto 1990-2022. PNUD URU/18/G31 Producto 2 con planilla de DINACEA. MIEM: Encuesta Industrial 2013. IPCC 2006 Vol. 3 Cap. 5 y Vol. 5 Cap. 6. INEGI: MIP por clase 2008, 2013, 2018 y SCIAN."]
    for i, l in enumerate(t, 1):
        k = ws.cell(i, 1, l)
        k.alignment = Alignment(wrap_text=True, vertical="top")
        if i == 1:
            k.font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 130

    hoja(wb, "Resumen", ["País", "Año", "Inventario sin uso de la tierra (Mt)", "Sectores (Mt)", "Hogares (Mt)", "No asignada (Mt)", "Cierre con inventario (Mt)", "Filas antes", "Filas ahora", "Filas en cero antes",
                         "Hogares antes (Mt)", "No asignada antes (Mt)", "Confirmadas", "Corregidas", "No asignadas", "Fuera del alcance", "Sin emisión", "Peso de las corregidas"],
         res, [11, 7, 13, 10, 10, 10, 10, 8, 8, 8, 10, 10, 10, 10, 10, 9, 8, 10],
         fmt={3: "#,##0.00", 4: "#,##0.00", 5: "#,##0.00", 6: "#,##0.00", 7: "0.000000", 11: "#,##0.00", 12: "#,##0.00", 18: "0%"})
    hoja(wb, "Errores encontrados", ["País", "Categoría", "Qué estaba mal", "Mt afectadas (año de referencia)", "Corrección", "Tipo"], HALLAZGOS, [11, 34, 80, 12, 48, 22], fmt={4: "0.00"})

    ref = E[[REF[p] == a for p, a in zip(E.pais, E.anio)]]
    a_tot = {}
    for p, y in REF.items():
        o = rc.antes(p, y)
        a_tot[p] = o
    fichas = []
    for _, r in ref.iterrows():
        o = a_tot[r.pais]
        g = o[o.code == r.code].groupby("codigo_mip").mt.sum().sort_values(ascending=False)
        g = g[g.abs() > 1e-12]
        ant = "; ".join(f"{k} {v / g.sum():.0%}" for k, v in g.head(5).items()) + (f" … ({len(g)} ramas)" if len(g) > 5 else "") if len(g) else ""
        fichas.append((NOMBRE[r.pais], r.anio, r.code, r.categoria, r.total_Gg, r.estado, r.confianza, ant, r.destinos, r.evidencia, r.regla))
    fichas = [f for f in fichas if f[5] != "Sin emisión"]
    hoja(wb, "Fichas", ["País", "Año", "Categoría", "Nombre en el inventario", "Gg CO2eq", "Estado", "Confianza", "Antes", "Ahora", "Justificación y fuente", "Clave aplicada"],
         fichas, [10, 6, 13, 34, 11, 13, 9, 34, 34, 80, 50], fmt={5: "#,##0.0"}, estado=6,
         nota="Una ficha por categoría con emisión en el año de referencia (2018; Uruguay 2017). Los demás años usan la misma regla, con sus datos: ver «Por año».")

    filas_r = [(NOMBRE[r.pais], r.anio, r.entregada, r.vigente, r.sin_flotas, corr[r.pais], r.nota) for _, r in ruta.iterrows()]
    hoja(wb, "Autotransporte", ["País", "Año", "Hogares: entrega del 23 de octubre", "Hogares: vigente", "Hogares: sin flotas", "Correlación de rangos de multiplicadores, entrega anterior frente a vigente (todas las categorías)", "Nota"],
         filas_r, [11, 7, 11, 11, 11, 24, 40], fmt={3: "0.0%", 4: "0.0%", 5: "0.0%", 6: "0.000"},
         nota="Parte de los hogares en el autotransporte. La columna «sin flotas» manda el combustible de comercio y servicios fuera de la clave: es la cota superior del supuesto más importante.")

    filas_m = []
    for y in (2008, 2012, 2013, 2018):
        b = rm.bne(y)
        co2 = rm.inegycei(y).set_index("code")["CO2"]
        for c_, l in rm.CONCILIA.items():
            s = sum(b["B"][k] for k in l)
            filas_m.append((y, c_, " + ".join(l), float(co2[c_]), s, s / float(co2[c_]) if co2[c_] else None))
        s = sum(pj * f / 1e3 for pj, f in b["ROAD"].values())
        filas_m.append((y, "1A3b", "Autotransporte, por combustible", float(co2["1A3b"]), s, s / float(co2["1A3b"])))
        s = b["B"]["Vidrio y productos de vidrio"] + b["B"]["Productos de hule"]
        otras = next(v for n, v in rm.em.industria(y).items() if n.startswith("Otras ramas"))
        s += rm.em.co2_rama(otras)
        filas_m.append((y, "1A2m", "Vidrio + hule + otras ramas", float(co2["1A2m"]), s, s / float(co2["1A2m"])))
    hoja(wb, "México conciliación", ["Año", "Categoría", "Ramas del BNE", "Inventario (Mt CO2)", "BNE × factores (Mt CO2)", "Razón"], filas_m, [7, 9, 70, 12, 12, 8], fmt={4: "0.00", 5: "0.00", 6: "0.000"},
         nota="Prueba de que cada categoría de 1A2 corresponde a esas ramas. 1A2a en 2008, 2012 y 2013 no concilia (2,7-3,0): el inventario registra menos que el coque del balance, pero la rama es una sola y no afecta el destino. 2012, 2013 y 2018: BNE 2018, Cuadro 42. 2008: BNE 2011, Cuadro 49.")

    filas_a = []
    for p, y in REF.items():
        n = pd.read_csv(rc.VIGENTE / f"reparto_{p}_{y}.csv", dtype={"code": str, "codigo_mip": str}, keep_default_na=False)
        n["mt"] = n[list(PARTES)].astype(float).sum(axis=1)
        a = rc.antes(p, y)
        nomb = dict(zip(pd.concat([a.codigo_mip, n.codigo_mip]), pd.concat([a.actividad, n.actividad])))
        d = pd.DataFrame({"a": a.groupby("codigo_mip").mt.sum(), "b": n.groupby("codigo_mip").mt.sum()}).fillna(0.0)
        d["dif"] = d.b - d.a
        for k, r in d.reindex(d.dif.abs().sort_values(ascending=False).index).iterrows():
            filas_a.append((NOMBRE[p], y, k, str(nomb.get(k, k))[:70], r.a, r.b, r.dif))
    hoja(wb, "Antes y después", ["País", "Año", "Código", "Rama", "Antes (Mt)", "Ahora (Mt)", "Diferencia (Mt)"], filas_a, [10, 6, 12, 60, 11, 11, 11], fmt={5: "#,##0.000", 6: "#,##0.000", 7: "#,##0.000"})

    pa = E[E.estado != "Sin emisión"]
    hoja(wb, "Por año", ["País", "Año", "Categoría", "Nombre", "Gg CO2eq", "Estado", "Confianza", "Ramas antes", "Ramas ahora", "Hogares (Gg)", "No asignada (Gg)", "Destinos ahora"],
         [(NOMBRE[r.pais], r.anio, r.code, r.categoria, r.total_Gg, r.estado, r.confianza, r.ramas_antes, r.ramas_ahora, r.hogares_Gg, r.no_asignada_Gg, r.destinos) for _, r in pa.iterrows()],
         [10, 6, 13, 34, 11, 13, 9, 7, 7, 10, 10, 60], fmt={5: "#,##0.0", 10: "#,##0.0", 11: "#,##0.0"}, estado=6)

    fr = []
    for _, c in C.iterrows():
        n = pd.read_csv(rc.VIGENTE / f"reparto_{c.pais}_{c.anio}.csv", dtype={"code": str, "codigo_mip": str}, keep_default_na=False)
        n["gg"] = n[list(PARTES)].astype(float).sum(axis=1) * 1e3
        for _, r in n.iterrows():
            fr.append((NOMBRE[c.pais], int(c.anio), r.code, r.categoria, r.codigo_mip, r.actividad, r.gg, float(r.peso), r.regla))
    hoja(wb, "Reparto vigente", ["País", "Año", "Categoría", "Nombre", "Código MIP", "Rama", "Gg CO2eq", "Parte de la categoría", "Clave"], fr, [10, 6, 13, 30, 12, 44, 11, 9, 70], fmt={7: "#,##0.00", 8: "0.0%"})

    hoja(wb, "Para decidir", ["Asunto", "Qué pasa", "Opciones", "Lo aplicado"], DECIDIR, [34, 80, 50, 44])
    rc.SALIDA.mkdir(parents=True, exist_ok=True)
    wb.save(SALIDA)
    resumen = pd.DataFrame(res, columns=["pais", "anio", "inv", "sect", "hog", "na", "cierre", "f0", "f1", "cero0", "hog0", "na0", "conf", "corr", "noas", "fa", "se", "peso"])
    print(resumen.round(2).to_string())
    print(pa[pa.anio.isin([2017, 2018])].groupby(["pais", "confianza"]).size().unstack().fillna(0).astype(int).to_string())
    print("Libro:", SALIDA)


if __name__ == "__main__":
    main()
