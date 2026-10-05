"""
Puentes entre las industrias de cada MIP y las 45 actividades ISIC Rev.4 en que
la OCDE publica las emisiones.

Cada industria de la MIP se asigna a UN CONJUNTO de actividades OCDE. Casi
siempre el conjunto tiene un solo elemento (la industria cabe entera en una
actividad). Cuando la industria cruza dos (p. ej. «Fabricación de otros
químicos», que mezcla químicos y farmacéuticos), el conjunto tiene varios y el
agregador (`agregar_mip`) FUSIONA esas actividades en un sector único: las
emisiones se suman y las industrias se suman. Así nunca se reparte una emisión
dentro de una actividad con un criterio inventado: o la industria cabe, o se
agranda el sector hasta que quepa.

Las reglas son por código de la clasificación nacional:
  · Argentina: CLANAE-2004 (≈ CIIU Rev.3.1) — dígitos iniciales del código.
  · Brasil: código IBGE de las 67/68 actividades (≈ CNAE 2.0 ≈ ISIC Rev.4).
  · México: SCIAN a 4 dígitos (rama).
"""

from __future__ import annotations

import re

NOMBRES = {
    "A01": "Agricultura y ganadería", "A02": "Silvicultura", "A03": "Pesca y acuicultura",
    "B05": "Carbón", "B06": "Petróleo y gas", "B07": "Minerales metálicos", "B08": "Otras minas y canteras",
    "B09": "Servicios de apoyo a la minería", "C10T12": "Alimentos, bebidas y tabaco",
    "C13T15": "Textiles, confecciones y cuero", "C16": "Madera", "C17_18": "Papel e impresión",
    "C19": "Coque y refinación de petróleo", "C20": "Químicos", "C21": "Farmacéuticos", "C22": "Caucho y plástico",
    "C23": "Minerales no metálicos (cemento, vidrio…)", "C241_2431": "Hierro y acero",
    "C242_2432": "Metales no ferrosos", "C25": "Productos de metal", "C26": "Electrónica y óptica",
    "C27": "Equipo eléctrico", "C28": "Maquinaria", "C29": "Automotores", "C301": "Construcción naval",
    "C30X301": "Otro equipo de transporte", "C31T33": "Muebles, otras manufacturas y reparación",
    "D": "Electricidad, gas y vapor", "E": "Agua, saneamiento y residuos", "F": "Construcción",
    "G": "Comercio", "H49": "Transporte terrestre y por tuberías", "H50": "Transporte acuático",
    "H51": "Transporte aéreo", "H52": "Almacenamiento y apoyo al transporte", "H53": "Correo y mensajería",
    "I": "Alojamiento y comidas", "J58T60": "Edición, cine, radio y TV", "J61": "Telecomunicaciones",
    "J62_63": "Informática y servicios de información", "K": "Finanzas y seguros", "L": "Inmobiliarias",
    "M": "Servicios profesionales y técnicos", "N": "Servicios administrativos y de apoyo",
    "O": "Administración pública y defensa", "P": "Educación", "Q": "Salud y servicios sociales",
    "R": "Artes y recreación", "S": "Otros servicios", "T": "Hogares como empleadores",
}


def _dig(code) -> str:
    m = re.match(r"\d+", str(code).strip().replace(" ", ""))
    return m.group(0) if m else ""


def argentina(code, name="") -> set[str]:
    d = _dig(code)
    p2 = d[:2]
    t = {
        "01": {"A01"}, "02": {"A02"}, "05": {"A03"}, "10": {"B05"}, "11": {"B06"}, "13": {"B07"}, "14": {"B08"},
        "15": {"C10T12"}, "16": {"C10T12"}, "17": {"C13T15"}, "18": {"C13T15"}, "19": {"C13T15"},
        "20": {"C16"}, "21": {"C17_18"}, "23": {"C19"}, "25": {"C22"}, "26": {"C23"}, "28": {"C25"},
        "30": {"C26"}, "31": {"C27"}, "32": {"C26"}, "33": {"C26", "C31T33"}, "34": {"C29"},
        "35": {"C301", "C30X301"}, "36": {"C31T33"}, "40": {"D"}, "41": {"E"}, "45": {"F"},
        "50": {"G"}, "51": {"G"}, "52": {"G"}, "55": {"I"}, "61": {"H50"}, "62": {"H51"}, "63": {"H52"},
        "65": {"K"}, "66": {"K"}, "67": {"K"}, "70": {"L"}, "71": {"N"}, "72": {"J62_63"}, "73": {"M"},
        "74": {"M", "N"}, "75": {"O"}, "80": {"P"}, "85": {"Q"}, "90": {"E"}, "91": {"S"}, "92": {"R"},
        "93": {"S"}, "95": {"T"},
    }
    if p2 == "11":
        return {"B06", "B09"} if d.startswith("112") else {"B06"}
    if p2 == "22":
        return {"J58T60"} if d.startswith("221") else {"C17_18"}
    if p2 == "24":
        return {"C20", "C21"} if d == "242" else {"C20"}
    if p2 == "27":
        if d.startswith("271"):
            return {"C241_2431"}
        if d.startswith("272"):
            return {"C242_2432"}
        return {"C241_2431", "C242_2432"}
    if p2 == "29":
        return {"C27"} if d.startswith("293") else {"C28"}
    if p2 == "37":
        return {"E", "C31T33"}
    if p2 == "52":
        return {"S"} if d.startswith("526") else {"G"}
    if p2 == "60":
        return {"H49"}
    if p2 == "64":
        return {"H53"} if d.startswith("641") else ({"J58T60"} if d.startswith("642") else
                                                      ({"J61", "J62_63"} if d.startswith("644") else {"J61"}))
    return t[p2]


def brasil(code, name="") -> set[str]:
    d = _dig(code).zfill(4)
    p2, p4 = d[:2], d
    if p4 == "0280":
        return {"A02", "A03"}
    if p2 == "06":
        return {"B06", "B09"}
    if p4 == "1992":
        return {"C19", "C20"}
    if p2 == "24":
        return {"C241_2431"} if p4 == "2491" else {"C242_2432"}
    if p2 == "52":
        return {"H52", "H53"}
    t = {
        "01": {"A01"}, "05": {"B05"}, "07": {"B07"}, "08": {"B08"}, "10": {"C10T12"}, "11": {"C10T12"},
        "12": {"C10T12"}, "13": {"C13T15"}, "14": {"C13T15"}, "15": {"C13T15"}, "16": {"C16"},
        "17": {"C17_18"}, "18": {"C17_18"}, "19": {"C19"}, "20": {"C20"}, "21": {"C21"}, "22": {"C22"},
        "23": {"C23"}, "25": {"C25"}, "26": {"C26"}, "27": {"C27"}, "28": {"C28"}, "29": {"C29"},
        "30": {"C301", "C30X301"}, "31": {"C31T33"}, "32": {"C31T33"}, "33": {"C31T33"}, "35": {"D"}, "36": {"E"},
        "41": {"F"}, "45": {"G"}, "46": {"G"}, "47": {"G"}, "49": {"H49"}, "50": {"H50"}, "51": {"H51"},
        "55": {"I"}, "56": {"I"}, "58": {"J58T60"}, "59": {"J58T60"}, "61": {"J61"}, "62": {"J62_63"},
        "64": {"K"}, "68": {"L"}, "69": {"M"}, "71": {"M"}, "73": {"M"}, "77": {"N"}, "78": {"N"},
        "80": {"N"}, "84": {"O"}, "85": {"P"}, "86": {"Q"}, "90": {"R"}, "94": {"S"}, "97": {"T"},
    }
    return t[p2]


def mexico(code, name="") -> set[str]:
    d = _dig(code)
    p3, p4 = d[:3], d[:4]
    esp = {
        "1125": {"A03"}, "1131": {"A02"}, "1132": {"A02"}, "1133": {"A02"}, "1141": {"A03"}, "1142": {"A01"},
        "1151": {"A01"}, "1152": {"A01"}, "1153": {"A02"},
        "2121": {"B05"}, "2122": {"B07"}, "2123": {"B08"}, "2131": {"B06", "B09"},
        "2211": {"D"}, "2212": {"D"}, "2213": {"E"}, "2221": {"E"}, "2222": {"D"},
        "5171": {"J61"}, "5172": {"J61"}, "5173": {"J61"}, "5174": {"J61"}, "5179": {"J61", "J62_63"},
        "3254": {"C21"}, "3311": {"C241_2431"}, "3312": {"C241_2431"}, "3313": {"C242_2432"},
        "3314": {"C242_2432"}, "3315": {"C241_2431", "C242_2432"},
        "3364": {"C30X301"}, "3365": {"C30X301"}, "3366": {"C301"}, "3369": {"C30X301"},
        "4871": {"H49"}, "4872": {"H50"}, "4879": {"H49", "H50"},
        "5112": {"J58T60"}, "5415": {"J62_63"}, "5331": {"N"}, "8111": {"G"}, "8141": {"T"},
    }
    if p4 in esp:
        return esp[p4]
    t = {
        "111": {"A01"}, "112": {"A01"}, "113": {"A02"}, "114": {"A03"}, "115": {"A01"},
        "211": {"B06"}, "213": {"B06", "B09"}, "221": {"D"}, "236": {"F"}, "237": {"F"}, "238": {"F"},
        "311": {"C10T12"}, "312": {"C10T12"}, "313": {"C13T15"}, "314": {"C13T15"}, "315": {"C13T15"},
        "316": {"C13T15"}, "321": {"C16"}, "322": {"C17_18"}, "323": {"C17_18"}, "324": {"C19"},
        "325": {"C20"}, "326": {"C22"}, "327": {"C23"}, "332": {"C25"}, "333": {"C28"}, "334": {"C26"},
        "335": {"C27"}, "336": {"C29"}, "337": {"C31T33"}, "339": {"C31T33"}, "431": {"G"}, "461": {"G"},
        "481": {"H51"}, "482": {"H49"}, "483": {"H50"}, "484": {"H49"}, "485": {"H49"}, "486": {"H49"},
        "488": {"H52"}, "491": {"H53"}, "492": {"H53"}, "493": {"H52"}, "511": {"J58T60"},
        "512": {"J58T60"}, "515": {"J58T60"}, "517": {"J61"}, "518": {"J62_63"}, "519": {"J62_63"},
        "521": {"K"}, "522": {"K"}, "523": {"K"}, "524": {"K"}, "531": {"L"}, "532": {"N"}, "533": {"N"},
        "541": {"M"}, "551": {"M"}, "561": {"N"}, "562": {"E"}, "611": {"P"}, "621": {"Q"}, "622": {"Q"},
        "623": {"Q"}, "624": {"Q"}, "711": {"R"}, "712": {"R"}, "713": {"R"}, "721": {"I"}, "722": {"I"},
        "811": {"S"}, "812": {"S"}, "813": {"S"}, "931": {"O"},
    }
    return t[p3]


PUENTES = {"Argentina": argentina, "Brasil": brasil, "México": mexico}


def colombia(code, name="") -> set[str]:
    """61 actividades del DANE (CIIU Rev.4 agrupada). Se identifican por su código DANE."""
    c = str(code).strip().replace(" ", "").split("+")[0]
    t = {
        "A0101-01": {"A01"}, "A0101-02": {"A01"}, "A0102": {"A01"}, "A02": {"A02"}, "A03": {"A03"},
        "017": {"B05"}, "018": {"B06", "B09"}, "019": {"B07"}, "020": {"B08"}, "022": {"B09"},
        "023": {"C10T12"}, "026": {"C10T12"}, "027": {"C10T12"}, "028": {"C10T12"}, "029": {"C10T12"},
        "030": {"C10T12"}, "033": {"C10T12"}, "034": {"C10T12"}, "036": {"C10T12"},
        "037": {"C13T15"}, "039": {"C13T15"}, "040": {"C16"}, "041": {"C17_18"}, "042": {"C17_18"},
        "043": {"C19"}, "045": {"C20", "C21"}, "048": {"C22"}, "049": {"C23"},
        "050": {"C241_2431", "C242_2432", "C25"}, "052": {"C26", "C27"}, "053": {"C28", "C31T33"},
        "054": {"C29", "C301", "C30X301"}, "055": {"C31T33"}, "056": {"C31T33"},
        "058": {"D"}, "061": {"D"}, "062": {"E"}, "063": {"E"}, "065": {"E"},
        "067": {"F"}, "068": {"F"}, "069": {"F"}, "070": {"G"}, "071": {"G"},
        "072": {"H49"}, "073": {"H50"}, "075": {"H51"}, "076": {"H52"}, "077": {"H53"},
        "I": {"I"}, "J": {"J58T60", "J61", "J62_63"}, "K": {"K"}, "089": {"L"}, "M": {"M"}, "N": {"N"},
        "O": {"O"}, "100": {"P"}, "101": {"P"}, "Q": {"Q"}, "R": {"R", "S"}, "109": {"T"},
    }
    return t[c]


PUENTES["Colombia"] = colombia
