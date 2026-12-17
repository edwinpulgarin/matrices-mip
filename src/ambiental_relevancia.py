"""
Relevancia de cada pareja categoría del inventario → actividad de la MIP.

Una categoría sólo puede llegar a las actividades donde su proceso ocurre: cada categoría IPCC tiene una LISTA cerrada de
sectores CIIU (por la definición IPCC y la descripción de la fuente). `depurar` quita del reparto las parejas fuera de la
lista y reparte lo que llevaban entre las que quedan dentro de la misma regla (el valor de la categoría no cambia).
Lo quitado se escribe en trazas/excluidas_{pais}_{anio}.csv.

Las funciones de clave IPCC común y de sector CIIU las usa también scripts/auditoria_correspondencia.py.
"""

from __future__ import annotations

import re
from collections import defaultdict

import pandas as pd

from src import ambiental_puentes as pu

GRUPO_B = {"mexico", "uruguay"}            # 3 = AFOLU (IPCC 2006), 4 = residuos.  Resto: 3 agro, 4 UTCUTS, 5 residuos
PARTES = ("comb_CO2_Mt", "comb_CH4N2O_Mt", "no_comb_Mt")


# ─────────────────────────────── códigos IPCC: tokens y clave común ───────────────────────────────


def tokens(code: str) -> list[str]:
    c = str(code).split("·")[0].strip()
    if "." in c:
        return [t for t in c.split(".") if t]
    crudo = re.findall(r"\(\w+\)|\d+|[A-Z]|[a-z]", c)
    out: list[str] = []
    for t in crudo:                                  # tras «dígito + letra», las i/v/x siguientes forman un romano
        rom = lambda u: re.fullmatch(r"[ivx]+", u) is not None
        if re.fullmatch(r"[ivx]", t) and len(out) >= 2:
            if re.fullmatch(r"[a-z]", out[-1]) and out[-2].isdigit():
                out.append(t)
                continue
            if rom(out[-1]) and re.fullmatch(r"[a-z]", out[-2]) and len(out) >= 3 and out[-3].isdigit():
                out[-1] += t
                continue
        out.append(t)
    return out


def clave(pais: str, code: str) -> str:
    """Clave IPCC 2006 común a los cinco países (energía e IPPU a 3-4 niveles; agro y residuos por proceso)."""
    t = tokens(code)
    t0 = re.sub(r"\D", "", t[0])
    if t0 == "1":
        extra = t[3] if len(t) > 3 and re.fullmatch(r"[a-z]", t[3]) else ""
        k = "1" + "".join(t[1:3]) + extra
        if k == "1A2g" and pais in ("colombia", "argentina"):       # numeración CRF: 1A2g = otras, i…viii
            return k + (t[4] if len(t) > 4 and re.fullmatch(r"[ivx]+", t[4]) else "")
        if k == "1A2g" and pais == "brasil":                        # MCTI: «Equipamentos de transporte» agrupa otras
            return "1A2g_BR"
        return k
    if t0 == "2":
        k = "2" + "".join(t[1:3])
        return k if k[:2] not in ("2F", "2G") else k[:2]
    agro, utcuts, resid = ("3", "3B", "4") if pais in GRUPO_B else ("3", "4", "5")
    if t0 == "3" and pais in GRUPO_B:
        if t[1] == "A":
            return {"1": "AGR.enterica", "2": "AGR.estiercol"}.get(t[2] if len(t) > 2 else "", "AGR.ganado")
        if t[1] == "B":
            return "UTCUTS"
        if t[1] == "C":
            n = t[2] if len(t) > 2 else ""
            return {"1": "AGR.quema", "2": "AGR.encalado", "3": "AGR.urea", "4": "AGR.suelos", "5": "AGR.suelos",
                    "6": "AGR.estiercol", "7": "AGR.arroz"}.get(n, "AGR.otro")
        return "UTCUTS"
    if t0 == "3":
        return {"A": "AGR.enterica", "B": "AGR.estiercol", "C": "AGR.arroz", "D": "AGR.suelos", "E": "AGR.quema",
                "F": "AGR.quema", "G": "AGR.encalado", "H": "AGR.urea"}.get(t[1], "AGR.otro")
    if t0 == "4" and pais not in GRUPO_B:
        return "UTCUTS"
    if t0 == resid:
        if t[1] == "A":
            return "RES.relleno"
        if t[1] == "B":
            return "RES.biologico"
        if t[1] == "C":
            return "RES.quema_abierta" if len(t) > 2 and t[2] == "2" else "RES.incineracion"
        if t[1] == "D":
            return "RES.aguas_dom" if len(t) > 2 and t[2] == "1" else ("RES.aguas_ind" if len(t) > 2 else "RES.aguas")
        return "RES.otro"
    return "OTRO." + "".join(t[:3])


# ─────────────────────────────── actividad de la MIP → sector ISIC (OCDE) ───────────────────────────────

_AR97 = [(1, 9, "A01"), (10, 10, "A02"), (11, 11, "A03"), (12, 12, "B06"), (13, 13, "B07"), (14, 14, "B08"),
         (15, 31, "C10T12"), (32, 39, "C13T15"), (40, 41, "C16"), (42, 47, "C17_18"), (48, 48, "C19"), (49, 52, "C20"),
         (53, 53, "C21"), (54, 56, "C20"), (57, 59, "C22"), (60, 64, "C23"), (65, 65, "C241_2431"),
         (66, 66, "C242_2432"), (67, 67, "C241_2431"), (68, 71, "C25"), (72, 76, "C28"), (77, 77, "C26"),
         (78, 82, "C27"), (83, 85, "C26"), (86, 88, "C29"), (89, 90, "C30X301"), (91, 92, "C31T33"), (93, 94, "D"),
         (95, 95, "E"), (96, 96, "F"), (97, 98, "G"), (99, 100, "I"), (101, 103, "H49"), (104, 104, "H50"),
         (105, 105, "H51"), (106, 106, "H52"), (107, 107, "H53"), (108, 108, "J61"), (109, 110, "K"), (111, 111, "M"),
         (112, 112, "L"), (113, 113, "O"), (114, 115, "P"), (116, 117, "Q"), (118, 118, "M"), (119, 119, "Q"),
         (120, 120, "E"), (121, 121, "S"), (122, 122, "R"), (123, 123, "S"), (124, 124, "T")]

_AR04 = {"11": "A01", "12": "A01", "14": "A01", "15": "A01", "16": "A01", "20": "A02", "50": "A03",
         "101": "B05", "111": "B06", "112": "B09"}                 # CLANAE 2004 sin el cero inicial

_KW_C = [("refinac|coque", "C19"), ("abono|químic|quimic|limpieza|pintura|tocador", "C20"), ("farmac", "C21"),
         ("caucho|plástic", "C22"), ("vidrio|cemento|refractar|hormig|arcilla|cerámic", "C23"),
         ("metales comunes", "C241_2431+C242_2432"), ("elaborados de metal", "C25"), ("informátic|electrónic", "C26"),
         ("vehículos automotores", "C29"), ("otros tipos de equipo de transp", "C30X301"),
         ("mueble|instrumentos|joya|reparación e instal", "C31T33"), ("papel|impresi", "C17_18"),
         ("madera|aserrad", "C16"), ("textil|prendas|cuero|calzado|hilander", "C13T15"), (".", "C10T12")]


def sector(pais: str, anio: int, code: str, nombre: str) -> set[str]:
    if code == "HOGARES":
        return {"HOG"}
    n = str(nombre).lower()
    if pais == "argentina" and anio == 1997:
        i = int(code)
        return {next(s for a, b, s in _AR97 if a <= i <= b)}
    if pais == "uruguay":
        L = code.split(".")[0]
        if L == "A":
            return {"A02"} if "silvic" in n else ({"A03"} if "pesca" in n else {"A01"})
        if L == "B":
            return {"B07", "B08"}
        if L == "C":
            return set(next(s for k, s in _KW_C if re.search(k, n)).split("+"))
        if L == "H":
            return ({"H49"} if "terrestre" in n and "no terrestre" not in n else {"H50", "H51"} if "no terrestre" in n
                    else {"H52"} if re.search("almacen|complement", n) else {"H53"})
        if L == "J":
            return {"J61"} if "telecom" in n else {"J58T60", "J62_63"}
        return {L}
    if pais == "argentina" and code in _AR04:
        return {_AR04[code]}
    fn = {"argentina": pu.argentina, "brasil": pu.brasil, "mexico": pu.mexico, "colombia": pu.colombia}[pais]
    try:
        return set(fn(code, nombre))
    except Exception:
        return {"?"}


SERV = {"G", "H52", "H53", "I", "J58T60", "J61", "J62_63", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "E"}
CMAN = {"C10T12", "C13T15", "C16", "C17_18", "C19", "C20", "C21", "C22", "C23", "C241_2431", "C242_2432", "C25", "C26",
        "C27", "C28", "C29", "C301", "C30X301", "C31T33"}
MET = {"C25", "C26", "C27", "C28", "C29", "C301", "C30X301"}
MIN = {"B05", "B06", "B07", "B08", "B09"}
TODO = None                                                     # cualquier actividad (y hogares sólo si B2 lo admite)

ESPERADO = {
    "1A1a": {"D"}, "1A1b": {"C19"}, "1A1c": {"B05", "B06", "B09", "C19", "C241_2431", "A02", "C20"},
    "1A2a": {"C241_2431"}, "1A2b": {"C242_2432"}, "1A2c": {"C20", "C21"}, "1A2d": {"C17_18"}, "1A2e": {"C10T12"},
    "1A2f": {"C23"}, "1A2g": MET, "1A2h": MET, "1A2i": MIN, "1A2j": {"C16"}, "1A2k": {"F"}, "1A2l": {"C13T15"},
    "1A2m": CMAN, "1A2": CMAN | MIN | {"F"},
    "1A2gi": MET, "1A2gii": MET, "1A2giii": MIN, "1A2giv": {"C16"}, "1A2gv": {"F"}, "1A2gvi": {"C13T15"},
    "1A2gvii": CMAN | MIN | {"F", "A01"}, "1A2gviii": CMAN | MIN | {"F"}, "1A2g_BR": CMAN | MIN | {"F"},
    "1A3a": {"H51"}, "1A3b": TODO, "1A3c": {"H49"}, "1A3d": {"H50"}, "1A3e": {"H49", "B06", "D"}, "1A3": TODO,
    "1A4a": SERV | {"H49"}, "1A4b": {"HOG", "T"}, "1A4c": {"A01", "A02", "A03"}, "1A4": TODO, "1A5": TODO, "1A1": {"D", "C19", "B06", "B05"},
    "1B1": {"B05", "C19", "C241_2431"}, "1B2a": {"B06", "B09", "C19", "H49"}, "1B2b": {"B06", "B09", "D", "H49", "C19", "HOG"},
    "1B2c": {"B06", "B09", "C19"}, "1B2": {"B06", "B09", "C19", "D", "H49"}, "1B3": {"B06", "C19"},
    "2A1": {"C23"}, "2A2": {"C23"}, "2A3": {"C23"}, "2A4": CMAN | {"B08"}, "2B1": {"C20"}, "2B2": {"C20"},
    "2B3": {"C20"}, "2B4": {"C20"}, "2B5": {"C20"}, "2B6": {"C20"}, "2B7": {"C20"}, "2B8": {"C20", "C19", "C22"},
    "2B9": {"C20"}, "2B10": {"C20"}, "2C1": {"C241_2431"}, "2C2": {"C241_2431"}, "2C3": {"C242_2432"},
    "2C4": {"C242_2432"}, "2C5": {"C242_2432"}, "2C6": {"C242_2432"}, "2C7": {"C242_2432", "C241_2431"},
    "2D": TODO, "2E1": {"C26"}, "2E2": {"C26"}, "2E3": {"C26"}, "2F": TODO, "2G": TODO, "2H1": {"C17_18"}, "2H2": {"C10T12"},
    "AGR.enterica": {"A01"}, "AGR.estiercol": {"A01"}, "AGR.ganado": {"A01"}, "AGR.arroz": {"A01"},
    "AGR.suelos": {"A01", "A02"}, "AGR.quema": {"A01"}, "AGR.encalado": {"A01", "A02"}, "AGR.urea": {"A01"},
    "RES.relleno": {"E"}, "RES.biologico": {"E"}, "RES.incineracion": {"E", "Q", "O"} | CMAN,
    "RES.quema_abierta": {"E", "HOG"}, "RES.aguas_dom": {"E", "HOG"}, "RES.aguas_ind": CMAN | {"A01", "B06", "C19"},
    "RES.aguas": {"E", "HOG"} | CMAN,
}
# Excepciones con justificación en la ficha: (país, prefijo del código, sector) → motivo
EXCEPCION = {
    ("mexico", "1A2i", "C23"): "INEGyCEI reporta el cemento en 1A2i (Informe 1990-2022 p. 52; BNE cemento+minería = 1,03)",
    ("argentina", "1B1b", "A02"): "INGEI, Descripción: producción de carbón vegetal",
    ("argentina", "1B1b", "C16"): "INGEI, Descripción: producción de carbón vegetal",
    ("mexico", "1A2c", "C22"): "BNE 2011 p. 149: «Industria química» incluye plásticos (3261)",
    ("argentina", "1B1a", "B06"): "MIP 1997, rama 12: «Extracción de petróleo, gas, carbón y uranio» (incluye el carbón)",
    ("argentina", "1A2d", "J58T60"): "INGEI remite a las divisiones 21 y 22 de la CIIU Rev. 3; la 22 incluye la edición",
    ("brasil", "1.A.2.d", "C16"): "ficha: NIR 2024 Quadro 4.2 incluye madera en 1A2d (documento no archivado en el repo)",
}
HOG_OK = ("1A3b", "1A3", "1A4b", "1A4", "1A5", "1B2b", "1B2", "2D", "2F", "RES.quema_abierta", "RES.aguas_dom", "RES.aguas")


def esperado(k: str):
    for n in range(len(k), 1, -1):
        if k[:n] in ESPERADO:
            return ESPERADO[k[:n]]
    return TODO


# ─────────────────────────────── listas cerradas (más estrictas que ESPERADO) ───────────────────────────────
# Criterio: cuando la clave de reparto es la compra del propio combustible que se quema, la compra ES la evidencia del
# proceso y entra toda actividad que lo compra, salvo las que no operan nada: L (alquiler imputado e inmobiliarias) y
# T (hogares como empleadores). Cuando la clave es un sustituto (lubricantes, parafina, solventes), la lista se limita a
# las actividades donde el proceso es típico.
TODAS = set(pu.NOMBRES) | {"?"}
# Flotas propias en autotransporte: compran gasolina y diésel de estación y los queman en sus vehículos.
FLOTAS = TODAS - {"L", "T"}
# Combustión estacionaria comercial e institucional (calderas, cocinas, calefacción, plantas de emergencia): los servicios.
COMERCIAL = SERV - {"L", "T"}
# Lubricantes, parafina y solventes: la oxidación ocurre al usarlos en motores y maquinaria (no en el taller que los vende).
MOTORES = CMAN | MIN | {"A01", "A02", "A03", "D", "E", "F", "H49", "H50", "H51", "H52", "H53"}

LISTA = {
    "1A3b": FLOTAS, "1A3": FLOTAS | {"H50", "H51"},
    "1A4a": COMERCIAL, "1A4": COMERCIAL | {"A01", "A02", "A03"},
    "2D1": MOTORES,                                   # lubricantes
    "2D2": CMAN,                                      # cera de parafina: velas, envases, recubrimientos
    "2D3": CMAN | {"F", "G", "S"},                    # solventes: pinturas, imprenta, limpieza, construcción, tintorerías
    "2D4": CMAN | MIN | {"F"},
    "2D": MOTORES,                                    # agregado (Brasil: «Produtos não energéticos»)
}


# Fugas de gas tras el medidor (INGEI 1B2bvi): ocurren en las instalaciones de quien consume el gas, no en la cadena del gas
# (IPCC 2006, Vol. 2, Cuadro 4.2.4). La clave es la compra de gas por red: entra todo el que compra, salvo L y T.
USUARIOS_GAS = TODAS - {"L", "T"}


def lista(pais: str, code: str):
    if pais == "argentina" and str(code).startswith("1B2bvi"):
        return USUARIOS_GAS
    k = clave(pais, code)
    for n in range(len(k), 1, -1):
        if k[:n] in LISTA:
            return LISTA[k[:n]]
    return esperado(k)


def es_excepcion(pais: str, code: str, sec: set) -> bool:
    return any(pp == pais and str(code).startswith(pre) and sc in sec for (pp, pre, sc) in EXCEPCION)


def depurar(R, pais: str, anio: int) -> pd.DataFrame:
    """Quita del reparto las parejas fuera de la lista cerrada y reparte su emisión dentro de la misma regla."""
    filas = R.filas
    por_code = defaultdict(list)
    for i, f in enumerate(filas):
        por_code[f[0]].append(i)
    quitar = set()
    for code, idx in por_code.items():
        ok = lista(pais, code)
        if ok is None:
            continue
        for i in idx:
            act, nom = filas[i][2], filas[i][3]
            if act == "HOGARES":
                continue
            sec = sector(pais, anio, act, nom)
            if not (sec & ok) and not es_excepcion(pais, code, sec):
                quitar.add(i)
    nuevas = [list(f) for f in filas]
    fuera = []
    for code, idx in por_code.items():
        q = [i for i in idx if i in quitar]
        if not q:
            continue
        sect = [i for i in idx if nuevas[i][2] != "HOGARES"]
        quedan = [i for i in sect if i not in quitar]
        if not quedan:
            raise ValueError(f"{pais} {anio} {code}: ninguna actividad del reparto está en la lista cerrada")
        grupos = defaultdict(list)
        for i in sect:
            grupos[nuevas[i][4]].append(i)
        huerfano = [0.0, 0.0, 0.0]
        for regla, ids in grupos.items():
            kept = [i for i in ids if i not in quitar]
            for j in range(3):
                tot = sum(nuevas[i][6 + j] for i in ids)
                kt = sum(nuevas[i][6 + j] for i in kept)
                if not kept or (kt <= 0 and tot > 0):
                    huerfano[j] += tot
                    continue
                if kt > 0:
                    for i in kept:
                        nuevas[i][6 + j] *= tot / kt
            if kept:
                tp = sum(nuevas[i][5] for i in ids)
                kp = sum(filas[i][5] for i in kept)
                for i in kept:
                    nuevas[i][5] = filas[i][5] * tp / kp if kp > 0 else filas[i][5]
        for j in range(3):                                         # reglas que quedaron vacías: a las que quedan
            if huerfano[j]:
                base = sum(nuevas[i][6 + j] for i in quedan)
                if base <= 0:
                    raise ValueError(f"{pais} {anio} {code}: no hay dónde reasignar {PARTES[j]}")
                for i in quedan:
                    nuevas[i][6 + j] *= (base + huerfano[j]) / base
        mt = 0.0
        for i in q:
            m = sum(filas[i][6:9])
            mt += m
            fuera.append(dict(code=code, categoria=filas[i][1], codigo_mip=filas[i][2], actividad=filas[i][3],
                              regla=filas[i][4], Mt=m, sector="+".join(sorted(sector(pais, anio, filas[i][2], filas[i][3])))))
        R.cats[code].reglas.append(f"lista cerrada: fuera {len(q)} actividades sin el proceso ({mt * 1e3:,.1f} Gg, "
                                   f"repartidos entre las que quedan)")
    R.filas = [tuple(f) for i, f in enumerate(nuevas) if i not in quitar]
    return pd.DataFrame(fuera, columns=["code", "categoria", "codigo_mip", "actividad", "regla", "Mt", "sector"])
