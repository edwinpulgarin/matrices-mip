"""
Puente rama de actividad de la encuesta de hogares → sector de la MIP. Una sola regla para los cinco países; la usan el
cálculo (empleo_mip, empleo_multiplicadores, empleo_ocupaciones) y el Excel de correspondencias, de modo que la tabla
que se muestra es exactamente la que se aplica.

Regla (en este orden):
  1. Nivel más fino. Cada persona se asigna con el código más detallado que trae la encuesta. Cada persona tiene UN solo
     código: no hay doble conteo entre niveles.
  2. DIRECTA: el código corresponde a un solo sector de la MIP.
  3. CONDICIONAL: el mismo código va a dos sectores según el empleador sea público o privado (la MIP los separa). Se
     resuelve con la variable de la encuesta; no es un reparto.
  4. REPARTO: la clasificación de la encuesta es más agregada que la de la MIP (el código abarca varios sectores). La
     persona se reparte en proporción al INSUMO DE TRABAJO de cuentas nacionales de esos sectores:
        México, Brasil   empleo oficial por sector (INEGI puestos de trabajo; IBGE ocupações)
        Argentina        puestos de trabajo del INDEC por sección, distribuidos dentro de la sección por el VAB
                         (el INDEC no publica empleo ni remuneraciones por actividad de la MIP)
        Uruguay          VAB (el BCU no publica empleo por actividad; remuneraciones sólo para 11 agrupaciones)
        Colombia         no hay códigos de reparto (la CIIU 4 A.C. de 4 dígitos es tan o más fina que la MIP)
  5. INCOMPLETO: la persona trae un código menos detallado que el de las demás (sólo la división, o un «no
     especificado» dentro de un sector). Se reparte como se reparten, en la misma encuesta, las personas de ese grupo que
     sí traen el código completo. Si no hay ninguna, como en 4.
  6. SIN SECTOR: fuera de la producción interna (extraterritoriales, trabajo en el extranjero) o actividad no
     declarada del todo. Se excluye; como el nivel de empleo lo da cuentas nacionales, no reduce el empleo.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]
OF = ROOT / "data" / "empleo" / "oficiales"

DIRECTA, CONDICIONAL, REPARTO, INCOMPLETO, SIN = ("Directa", "Condicional (público / privado)",
                                                  "Reparto por insumo de trabajo", "Código incompleto",
                                                  "Sin sector MIP")
COLS = ["codigo", "descripcion", "nivel", "tipo", "dest_priv", "dest_pub", "grupo", "regla"]


def _fila(codigo, descripcion, nivel, tipo, priv, pub=None, grupo=(), regla=""):
    return dict(codigo=str(codigo), descripcion=str(descripcion), nivel=nivel, tipo=tipo, dest_priv=list(priv),
                dest_pub=list(pub if pub is not None else priv), grupo=list(grupo), regla=regla)


def _clasificar(priv, pub):
    if not priv and not pub:
        return SIN
    if set(priv) != set(pub):
        return CONDICIONAL
    return REPARTO if len(set(priv)) > 1 else DIRECTA


# ═══════════════════════════════════ tablas por país ═══════════════════════════════════

def tabla_colombia() -> pd.DataFrame:
    import _co_oficial as co
    import empleo_multiplicadores as em
    est = co.estructura().set_index("clase").desc
    g = ROOT / "data" / "empleo" / "geih2023_ocupados_por_clase.csv"
    extra = set(pd.read_csv(g, dtype={"clase": str}).clase) if g.exists() else set()
    of = co.oficial().drop_duplicates("clase").set_index("clase").dane_nombre
    filas = []
    for c in sorted(set(est.index) | set(of.index) | extra - {"0000"}):
        priv = [d] if (d := em.ciiu4_a_mip_col(c, False)) else []
        pub = [d] if (d := em.ciiu4_a_mip_col(c, True)) else []
        t = _clasificar(priv, pub)
        regla = {CONDICIONAL: "Empleado del gobierno (GEIH P6430 = 2) → educación de no mercado; resto → de mercado.",
                 SIN: "Fuera de la producción de cuentas nacionales."}.get(t, "")
        desc = est.get(c) or (f"Clase de la versión 2012 de la CIIU 4 A.C., abierta en la actualización 2022 "
                              f"(agrupación DANE: {str(of.get(c, ''))[:70]})")
        filas.append(_fila(c, desc, "Clase (4 díg.)", t, priv, pub, regla=regla))
    return pd.DataFrame(filas, columns=COLS)


# Argentina. CAES-MERCOSUR 1.0 (EPH, base CIIU Rev. 4) → ClaNAE-97 de la MIP (base CIIU Rev. 3). Clases que cambian
# respecto de la regla de su división, según la ubicación de la actividad en la CIIU Rev. 3 (correspondencia ONU 4 → 3.1):
AR_CLASE = {
    "4806": (["502"], "Venta de combustibles para vehículos: CIIU Rev. 3 clase 5050, división 50 (vehículos)."),
    "4808": (["521/5"], "Tiendas no especializadas: comercio minorista."),
    "4809": (["521/5"], "Tiendas no especializadas: comercio minorista."),
    "4810": (["521/5"], "Puestos móviles y venta fuera de tiendas: comercio minorista."),
    "4811": (["521/5"], "Venta a distancia (correo, internet): comercio minorista."),
    "8102": (["011/014"], "Paisajismo y jardinería: CIIU Rev. 3 clase 0140, servicios agrícolas."),
    "9501": (["72"], "Reparación de computadoras: CIIU Rev. 3 clase 7250, informática."),
}


def tabla_argentina() -> pd.DataFrame:
    import empleo_multiplicadores as em
    c = pd.read_csv(OF / "INDEC_caes_mercosur_1_0.csv", dtype=str)
    c = c[c.caes_version.astype(str).str.startswith("1")].drop_duplicates("PP04B_COD")
    lab = c.set_index("PP04B_COD").PP04B_label

    def resolver(dest):
        priv = [d.replace("PU/PR", "PR").strip() for d in dest]
        pub = [d.replace("PU/PR", "PU").strip() for d in dest]
        return priv, pub
    cuatro = {}
    for k in [k for k in lab.index if len(k) == 4]:
        if k in ("9900", "9999"):
            cuatro[k] = ([], [], "Organismos extraterritoriales." if k == "9900" else "Actividad no declarada.")
            continue
        dest, nota = AR_CLASE.get(k, (em._CAES.get(k) or em._CAES.get(k[:2]) or [], ""))
        priv, pub = resolver(dest)
        if not nota and any("PU/PR" in d for d in dest):
            nota = "Establecimiento estatal (EPH PP04A = 1) → público; resto → privado."
        cuatro[k] = (priv, pub, nota)
    filas = []
    for k in lab.index:
        if len(k) == 4:
            priv, pub, nota = cuatro[k]
            filas.append(_fila(k, lab[k], "Clase (4 díg.)", _clasificar(priv, pub), priv, pub, regla=nota))
        else:
            hijos = [h for h in cuatro if h[:2] == k and cuatro[h][0]]
            priv = sorted({d for h in hijos for d in cuatro[h][0]})
            pub = sorted({d for h in hijos for d in cuatro[h][1]})
            t = _clasificar(priv, pub)
            if t in (REPARTO,) or (t == CONDICIONAL and (len(priv) > 1 or len(pub) > 1)):
                t = INCOMPLETO
                nota = "Solo la división: se reparte como las personas de la división con la clase completa."
            else:
                nota = "Solo la división, pero toda la división va al mismo sector."
            filas.append(_fila(k, lab[k].capitalize(), "División (2 díg.)", t, priv, pub, grupo=hijos, regla=nota))
    return pd.DataFrame(filas, columns=COLS)


# México. Catálogo de actividad de la ENIGH 2018 (trabajos.scian; SCIAN 2013 adaptado a encuestas en hogares) → ramas
# SCIAN de la MIP del INEGI. Construida código por código con el catálogo oficial (los números no siempre coinciden:
# 1122 = acuicultura en la ENIGH, explotación de porcinos en la MIP).
_r = lambda *a: list(a)
MX = {
    "1110": _r("1111", "1112", "1113", "1114", "1119"), "1121": _r("1121", "1122", "1123", "1124", "1129"),
    "1122": _r("1125"), "1130": _r("1131", "1132", "1133"), "1141": _r("1141"), "1142": _r("1142"),
    "1150": _r("1151", "1152", "1153"),
    "2110": _r("2111"), "2121": _r("2121"), "2122": _r("2122"), "2123": _r("2123"), "2131": _r("2131"),
    "2132": _r("2131"), "2210": _r("2211"), "2221": _r("2213"), "2222": _r("2212"),
    "2361": _r("2361"), "2363": _r("2362"), "2370": _r("2371", "2372", "2373", "2379"),
    "2381": _r("2381", "2382", "2383", "2389"), "2382": _r("2381", "2382"),
    "3110": _r("3111", "3112", "3113", "3114", "3115", "3116", "3117", "3118", "3119"), "3120": _r("3121", "3122"),
    "3130": _r("3131", "3132", "3133"), "3140": _r("3141", "3149"), "3150": _r("3151", "3152", "3159"),
    "3160": _r("3161", "3162", "3169"), "3210": _r("3211", "3212", "3219"), "3220": _r("3221", "3222"),
    "3230": _r("3231"), "3240": _r("3241"), "3250": _r("3251", "3252", "3253", "3254", "3255", "3256", "3259"),
    "3260": _r("3261", "3262"), "3270": _r("3271", "3272", "3273", "3274", "3279"),
    "3310": _r("3311", "3312", "3313", "3314", "3315"),
    "3320": _r("3321", "3322", "3323", "3324", "3325", "3326", "3327", "3328", "3329"),
    "3330": _r("3331", "3332", "3333", "3334", "3335", "3336", "3339"),
    "3340": _r("3341", "3342", "3343", "3344", "3345", "3346"), "3350": _r("3351", "3352", "3353", "3359"),
    "3360": _r("3361", "3362", "3363", "3364", "3365", "3366", "3369"), "3370": _r("3371", "3372", "3379"),
    "3380": _r("3391", "3399"),
    **{k: _r("4311") for k in ("4310", "4320", "4330", "4340", "4350", "4360", "4370")},
    **{k: _r("4611") for k in ("4611", "4612", "4620", "4631", "4632", "4641", "4642", "4651", "4652", "4661", "4662",
                               "4671", "4672", "4681", "4682", "4690")},
    "4810": _r("4811", "4812"), "4820": _r("4821"), "4830": _r("4831", "4832"), "4840": _r("4841"),
    "4850": _r("4851", "4852", "4853", "4854", "4855", "4859"), "4860": _r("4862", "4869"),
    "4870": _r("4871", "4872", "4879"), "4881": _r("4881", "4882", "4883", "4884", "4885", "4889"),
    "4882": _r("4881", "4882", "4883"), "4910": _r("4911"), "4920": _r("4921", "4922"), "4930": _r("4931"),
    "5110": _r("5111", "5112"), "5120": _r("5121", "5122"), "5150": _r("5151", "5152"),
    "5170": _r("5173", "5174", "5179"), "5180": _r("5182"), "5190": _r("5191"),
    "5210": _r("5211"), "5221": _r("5221"), "5222": _r("5223", "5224", "5225"), "5223": _r("5222"),
    "5230": _r("5231", "5232", "5239"), "5240": _r("5241", "5242"),
    "5310": _r("5311", "5312", "5313"), "5321": _r("5321"), "5322": _r("5322", "5323", "5324"), "5330": _r("5331"),
    "5411": _r("5411", "5412", "5413", "5414", "5415", "5416", "5418", "5419"), "5412": _r("5417"),
    "5413": _r("5419"), "5414": _r("5419"), "5510": _r("5511"),
    "5611": _r("5611", "5613", "5614", "5619"), "5612": _r("5617"), "5613": _r("5617"), "5614": _r("5616"),
    "5615": _r("5615"), "5616": _r("5612"), "5620": _r("5621", "5622", "5629"),
    **{k: _r("6111") for k in ("6111", "6112", "6119")}, **{k: _r("6112") for k in ("6121", "6122")},
    **{k: _r("6113") for k in ("6131", "6132", "6139")},
    **{k: _r("6114", "6115", "6116") for k in ("6141", "6142")}, "6150": _r("6117"),
    **{k: _r("6211", "6212", "6213", "6214", "6215", "6216", "6219") for k in ("6211", "6212", "6219")},
    **{k: _r("6221", "6222", "6223") for k in ("6221", "6222")},
    **{k: _r("6231", "6232", "6233", "6239") for k in ("6231", "6232")},
    **{k: _r("6241", "6242", "6243") for k in ("6241", "6242", "6249")}, **{k: _r("6244") for k in ("6251", "6252")},
    "7111": _r("7111"), "7112": _r("7112"), "7113": _r("7113", "7114"), "7114": _r("7115"), "7115": _r("7115"),
    "7120": _r("7121"), "7131": _r("7131", "7139"), "7132": _r("7132"),
    "7210": _r("7211", "7212", "7213"), "7221": _r("7223", "7225"), "7222": _r("7225"), "7223": _r("7224"),
    "8111": _r("8111"), "8112": _r("8112", "8113", "8114"), "8121": _r("8121", "8122", "8129"), "8122": _r("8124"),
    "8123": _r("8111"), "8124": _r("8129"), "8125": _r("8123"), "8130": _r("8131", "8132"), "8140": _r("8141"),
    "9311": _r("9311"),
    **{k: _r("9312", "9313", "9314", "9315", "9316", "9317", "9318") for k in ("9312", "9313", "9314", "9319")},
}
MX_NOTA = {
    "1122": "En la ENIGH 1122 es acuicultura (en la MIP, 1122 es porcinos).",
    "1121": "En la ENIGH 1121 es toda la cría de animales (en la MIP, 1121 es solo bovinos).",
    "2132": "Perforación de pozos: SCIAN 2013 la incluye en 2131.", "2363": "Edificación no residencial = rama 2362.",
    "2221": "Agua = rama 2213.", "2222": "Gas por ductos = rama 2212.", "5223": "Banca de desarrollo = rama 5222.",
    "5413": "Veterinarios: SCIAN 541941, rama 5419.", "5414": "Fotografía: SCIAN 54192, rama 5419.",
    "5612": "Limpieza: rama 5617.", "5613": "Limpieza y áreas verdes: rama 5617.", "5614": "Seguridad: rama 5616.",
    "5616": "Servicios combinados de apoyo: rama 5612.", "7114": "Artistas independientes: rama 7115.",
    "7115": "Artistas ambulantes: rama 7115.", "7222": "Alimentos en unidades ambulantes: rama 7225.",
    "7223": "Centros nocturnos: rama 7224.", "8122": "Estacionamientos: rama 8124.",
    "8123": "Lavado de autos: SCIAN 811192, rama 8111.", "8124": "Revelado de fotos: rama 8129.",
    "8125": "Cementerios: rama 8123.", "4681": "Venta al por menor de vehículos y combustibles: comercio minorista.",
    "9312": "La ENIGH clasifica la administración pública por orden de gobierno y la MIP por función: se reparte.",
}
MX_INCOMPLETO = {"1199": "11", "2129": ("2122", "2123"), "2399": "23", "3399": ("31", "32", "33"), "4399": "43",
                 "4699": "46", "6199": "61", "6299": "62", "8119": ("8111", "8112"), "9399": "93"}
MX_SIN = {"980": "Trabajo en el extranjero.", "1003": "Quehaceres del propio hogar: no es empleo en la producción.",
          "1006": "Mendicidad.", "1008": "No trabajó.", "9320": "Organismos extraterritoriales.",
          "9700": "«Trabajador de otro trabajador»: el catálogo no indica la actividad.",
          "9999": "Actividad no especificada en todo el catálogo."}


def tabla_mexico() -> pd.DataFrame:
    c = pd.read_csv(OF / "INEGI_ENIGH2018_catalogo_scian.csv", dtype=str).set_index("scian").descripcion
    filas = []
    for k, desc in c.items():
        if k in MX_SIN:
            filas.append(_fila(k, desc, "Catálogo ENIGH", SIN, [], regla=MX_SIN[k]))
        elif k in MX_INCOMPLETO:
            pref = MX_INCOMPLETO[k]
            pref = (pref,) if isinstance(pref, str) else pref
            hijos = [h for h in MX if any(h.startswith(p) for p in pref)]
            dest = sorted({d for h in hijos for d in MX[h]})
            filas.append(_fila(k, desc, "Catálogo ENIGH", INCOMPLETO, dest, grupo=hijos,
                               regla="«Insuficientemente especificada»: se reparte como las personas del mismo grupo con código completo."))
        else:
            dest = MX[k]
            filas.append(_fila(k, desc, "Catálogo ENIGH", _clasificar(dest, dest), dest, regla=MX_NOTA.get(k, "")))
    return pd.DataFrame(filas, columns=COLS)


# Brasil. CNAE-Domiciliar 2.0 (PNAD V4013, 5 díg.) → atividades do SCN (IBGE, Tradutor atividade × CNAE 2.0). Donde la
# división CNAE corresponde a varias actividades, la clase domiciliar se ubica por su contenido (agrupa clases CNAE 2.0):
BR_CLASE = {
    **{f"011{i:02d}": ["0191"] for i in range(1, 20)}, **{f"012{i:02d}": ["0192"] for i in range(1, 10)},
    "01401": ["0191"], "01402": ["0192"], "01500": ["0192"],
    "07001": ["0792"], "07002": ["0791", "0792"],
    "10010": ["1091"], "10030": ["1091"], "10092": ["1092"],
    **{k: ["1093"] for k in ("10021", "10022", "10091", "10093", "10099")},
    "19010": ["1991"], "19020": ["1991"], "19030": ["1992"],
    "20010": ["2092"], "20020": ["2093"], "20090": ["2091", "2092"],
    "24001": ["2491"], "24002": ["2492"], "24003": ["2492"],
    "29001": ["2991"], "29002": ["2991", "2992"], "29003": ["2992"],
}
BR_NOTA = {"07002": "Incluye minério de ferro (0791) y otros metálicos (0792).",
           "20090": "Otros químicos: orgánicos e inorgánicos (2091) y defensivos, tintas y otros (2092).",
           "29002": "Cabines, carrocerias e reboques (2991) y peças (2992).", "01500": "Caça: CNAE 0170, atividade 0192.",
           "10030": "Laticínios: atividade 1091.", "10093": "Café: atividade 1093."}


@lru_cache(maxsize=1)
def _tradutor_br() -> pd.DataFrame:
    from src.crudo import a_xlsx
    t = pd.read_excel(a_xlsx(OF / "IBGE_Tradutor_Atividade_CNAE.xls"), header=None, dtype=str).iloc[2:, :4]
    t.columns = ["scn", "scn_nom", "cnae", "cnae_nom"]
    t = t.dropna(subset=["cnae"])
    t["scn"], t["cnae"] = t.scn.str.strip(), t.cnae.str.strip().str.zfill(4)
    return t[t.scn.str.fullmatch(r"\d{4}")]


def tabla_brasil() -> pd.DataFrame:
    sys.path.insert(0, str(ROOT))
    from src.crudo import a_xlsx
    t = _tradutor_br()
    por_div = t.assign(d=t.cnae.str[:2]).groupby("d").scn.apply(lambda s: sorted(set(s)))
    e = pd.read_excel(a_xlsx(OF / "IBGE_Estrutura_Atividade_CNAE_Domiciliar_2_0.xls"), header=None, dtype=str).iloc[2:]
    e.columns = ["sec", "div", "cl", "den"]
    e = e[e.cl.astype(str).str.strip().str.fullmatch(r"\d{5}")]
    filas = []
    for k, den in zip(e.cl.str.strip(), e.den.str.strip()):
        d2 = k[:2]
        if k in ("00000", "99000"):
            filas.append(_fila(k, den, "Classe (5 díg.)", SIN, [],
                               regla="Atividades mal definidas." if k == "00000" else "Organismos extraterritoriais."))
        elif k == "01999":
            hijos = [h for h in BR_CLASE if h[:2] == "01"]
            filas.append(_fila(k, den, "Classe (5 díg.)", INCOMPLETO, ["0191", "0192"], grupo=hijos,
                               regla="Agropecuária sin especificar: se reparte como las personas de la división con clase completa."))
        elif d2 in ("85", "86", "87"):
            par = por_div.get(d2, [])
            pub = [p for p in par if p.endswith("91")]
            priv = [p for p in par if p.endswith("92")]
            filas.append(_fila(k, den, "Classe (5 díg.)", CONDICIONAL, priv, pub,
                               regla="Empregado do setor público o militar (PNAD V4012 = 4 ó 2) → pública; resto → privada."))
        else:
            dest = BR_CLASE.get(k) or (["4680"] if d2 == "48" else por_div.get(d2, []))
            nota = BR_NOTA.get(k, "Comércio (CNAE 45-47 sin vehículos) = 4680." if d2 == "48" else "")
            filas.append(_fila(k, den, "Classe (5 díg.)", _clasificar(dest, dest), dest, regla=nota))
    return pd.DataFrame(filas, columns=COLS)


# Uruguay, COU 2012 (107 actividades). El anexo CIIU del BCU es el del COU 2016 (95 actividades); las actividades de 2012
# son las mismas o más finas, así que cada clase del anexo pasa a 2012 renumerando o, si la actividad de 2016 junta
# varias de 2012, según la clase CIIU (denominaciones de ambos COU). Ninguna actividad de 2012 junta varias de 2016,
# salvo comercio: G.4 2012 = G.4 (compraventa y reexportaciones) + G.5 de 2016.
_UY12_RENUM = {"C.12": "C.13", "C.13": "C.14", "C.14": "C.15", "C.15": "C.16", "C.17": "C.19", "C.20": "C.24",
               "C.21": "C.25", "C.22": "C.26", "C.23": "C.27", "C.24": "C.28", "C.25": "C.29", "C.26": "C.30",
               "C.27": "C.31", "C.28": "C.32", "C.31": "C.37", "C.32": "C.38", "C.33": "C.39", "C.34": "C.40",
               "C.36": "C.42", "C.37": "C.43", "C.38": "C.44", "G.5": "G.4", "H.1": "H.2", "H.2": "H.1", "N.2": "N.3"}
_UY12_DIVIDE = {  # actividad 2016 → [(prefijo de la clase CIIU, actividad 2012)], el primer prefijo que coincide
    "C.10": [("1074", "C.12"), ("", "C.10")],                      # fideería aparte
    "C.16": [("131", "C.17"), ("139", "C.18")],                    # hilandería, tejeduría y acabado / otros textiles
    "C.18": [("151", "C.20"), ("152", "C.21")],                    # cueros y marroquinería / calzado
    "C.19": [("1610", "C.22"), ("162", "C.23")],                   # aserrado / productos de madera
    "C.29": [("2394", "C.34"), ("", "C.36")],                      # cemento, cal y yeso / hormigón y otros n.c.p.
    "C.30": [("2310", "C.33"), ("239", "C.35")],                   # vidrio / refractarios, arcilla y cerámica
    "C.35": [("30", "C.41"), ("33", "C.45")],                      # otro equipo de transporte / reparación e instalación
    "M.1": [("69", "M.2"), ("70", "M.2"), ("", "M.1")],            # jurídicas, contabilidad, oficinas principales
    "N.3": [("78", "N.2"), ("80", "N.4"), ("81", "N.5"), ("82", "N.6")],
    "O.1": [("8430", "O.2"), ("", "O.1")],                         # seguridad social obligatoria
    "R.1": [("9200", "R.1"), ("", "R.2")],                         # juegos de azar / arte y recreación
}


def uruguay_2012(bcu16: str, ciiu: str) -> str:
    """Actividad del COU 2012 de una clase CIIU que el anexo del BCU (COU 2016) asigna a la actividad bcu16."""
    for pref, dest in _UY12_DIVIDE.get(bcu16, []):
        if ciiu.startswith(pref):
            return dest
    if bcu16 in _UY12_DIVIDE:
        raise ValueError(f"Uruguay 2012: la clase {ciiu} de {bcu16} no tiene regla")
    return _UY12_RENUM.get(bcu16, bcu16)


def tabla_uruguay(base: int = 2016) -> pd.DataFrame:
    u = pd.read_csv(ROOT / "data" / "empleo" / "uruguay_bcu_ciiu4.csv", dtype=str)
    if base == 2012:
        u["bcu"] = [uruguay_2012(b, c) for b, c in zip(u.bcu, u.ciiu5)]
    u["c4"] = u.ciiu5.str[:4]
    filas = []
    for c4, g in u.groupby("c4"):
        dest = sorted(set(g.bcu))
        filas.append(_fila(c4, f"Clases {', '.join(sorted(g.ciiu5))} del anexo BCU", "Clase CIIU (4 díg.)",
                           _clasificar(dest, dest), dest,
                           regla="La ECH trae 4 dígitos y el anexo del BCU 5: la clase abarca varias actividades."
                           if len(dest) > 1 else ""))
    return pd.DataFrame(filas, columns=COLS)


TABLAS = {"colombia": tabla_colombia, "argentina": tabla_argentina, "mexico": tabla_mexico, "brasil": tabla_brasil,
          "uruguay": tabla_uruguay, "uruguay_2012": lambda: tabla_uruguay(2012)}


@lru_cache(maxsize=None)
def tabla(pais: str) -> pd.DataFrame:
    return TABLAS[pais]()


def variante(pais: str, codes: list[str]) -> str:
    """Tabla que corresponde a la clasificación del libro: Uruguay 2012 tiene 107 actividades (C.45 = reparación)."""
    if pais == "mexico_estimada":                            # MIP estimadas del INEGI: mismo catálogo ENIGH
        return "mexico"
    return "uruguay_2012" if pais == "uruguay" and "C.45" in codes else pais


# ═══════════════════════════════════ ponderador de cuentas nacionales ═══════════════════════════════════

def peso(pais: str, anio: int, codes: list[str]) -> tuple[pd.Series, str]:
    """Insumo de trabajo de cuentas nacionales por sector de la MIP, para repartir los códigos de varios sectores."""
    import empleo_multiplicadores as em
    from estructural import _vectores
    F = em.FUENTES[pais]
    ruta = ROOT / "matrices" / F.get("carpeta", F["pais"]) / F["libro"].format(anio=anio)
    if pais == "mexico":
        return em.empleo_mexico(anio, codes)[0].reindex(codes).fillna(0.0), "puestos de trabajo por rama (INEGI)"
    if pais == "mexico_estimada":
        return (em.empleo_mexico_estimada(anio, codes)[0].reindex(codes).fillna(0.0),
                "puestos remunerados y no dependientes por rama (INEGI, Cuenta de Bienes y Servicios)")
    if pais == "brasil":
        return em.empleo_brasil(anio, codes)[0].reindex(codes).fillna(0.0), "ocupações por atividade (IBGE, TRU)"
    va = _vectores(ruta, codes).va.clip(lower=0.0)
    if pais == "argentina":
        sec = em._cgi_secciones(anio)
        manuf = [c for c in codes if c not in {a for _, acts in em._AR_SECCION for a in acts}]
        p = pd.Series(0.0, index=codes)
        for s, acts in (dict(em._AR_SECCION) | {"D": tuple(manuf)}).items():
            acts = [a for a in acts if a in codes and a != "701 A"]
            if va[acts].sum() > 0:
                p[acts] = sec.get(s, 0.0) * va[acts] / va[acts].sum()
        return p, "puestos de trabajo del INDEC por sección, distribuidos en la sección por el VAB de la MIP"
    return va, "valor agregado bruto de la MIP (no hay empleo ni remuneraciones por actividad publicados)"


# ═══════════════════════════════════ asignación ═══════════════════════════════════

ALIAS = {"brasil": {"4500": "4580", "4680": "4580"}}          # libros de 67 actividades: comercio unificado


def _en_libro(dest: list[str], codes: list[str], pais: str) -> list[str]:
    cs, out = set(codes), []
    for d in dest:
        d = d if d in cs else ALIAS.get(pais, {}).get(d, d)
        if d in cs:
            out.append(d)
            continue
        for n in (3, 2):                                     # rama de otra versión del clasificador (p. ej. MIP 2008)
            alt = [c for c in codes if c[:n] == d[:n]]
            if alt:
                out += alt
                break
    return sorted(set(out))


def asignar(df: pd.DataFrame, pais: str, codes: list[str], p: pd.Series) -> tuple[pd.DataFrame, dict]:
    """df: una fila por persona con «codigo» (normalizado), «publico» (bool) y «w». Devuelve una fila por persona y
    sector («codigo_mip», w ya repartido) y un resumen del peso de cada tipo de correspondencia."""
    T = tabla(variante(pais, codes)).set_index("codigo")
    p = p.reindex(codes).fillna(0.0)
    df = df.copy()
    df["codigo"] = df.codigo.astype(str)
    df["publico"] = df.publico.fillna(False).astype(bool)
    claves = df.groupby(["codigo", "publico"]).w.sum()

    def tipo_de(k):
        if k in T.index:
            return k
        for n in (3, 2):                                     # código que no está en la tabla: el de su grupo
            cand = [c for c in T.index if c[:n] == k[:n] and T.loc[c, "tipo"] != SIN and len(c) > n]
            if cand:
                return ("?", tuple(cand))
        return None

    frac, resumen, pend = [], {}, []
    for (k, pub), w in claves.items():
        ref = tipo_de(k)
        if ref is None:
            resumen[SIN] = resumen.get(SIN, 0.0) + w
            continue
        if isinstance(ref, tuple):
            pend.append((k, pub, w, list(ref[1])))
            continue
        r = T.loc[ref]
        if r.tipo == INCOMPLETO:
            pend.append((k, pub, w, r.grupo))
            continue
        dest = _en_libro(r.dest_pub if pub else r.dest_priv, codes, pais)
        resumen[r.tipo] = resumen.get(r.tipo, 0.0) + w
        if not dest:
            continue
        q = p[dest] / p[dest].sum() if p[dest].sum() > 0 else pd.Series(1.0 / len(dest), index=dest)
        frac += [(k, pub, d, float(v)) for d, v in q.items()]
    F = pd.DataFrame(frac, columns=["codigo", "publico", "codigo_mip", "frac"])
    if pend:                                                 # códigos incompletos: como su grupo con código completo
        completo = df.merge(F, on=["codigo", "publico"])
        completo["w"] *= completo.frac
        extra = []
        for k, pub, w, grupo in pend:
            g = completo[completo.codigo.isin(grupo)].groupby("codigo_mip").w.sum()
            if g.sum() <= 0:
                dest = _en_libro(sorted({d for h in grupo if h in T.index for d in T.loc[h, "dest_priv"]}), codes, pais)
                g = p[dest] if dest and p[dest].sum() > 0 else pd.Series(1.0, index=dest)
            resumen[INCOMPLETO] = resumen.get(INCOMPLETO, 0.0) + w
            extra += [(k, pub, d, float(v / g.sum())) for d, v in g.items()]
        F = pd.concat([F, pd.DataFrame(extra, columns=F.columns)], ignore_index=True)
    out = df.merge(F, on=["codigo", "publico"])
    out["w"] = out.w * out.frac
    tot = float(claves.sum())
    return out.drop(columns="frac"), {k: v / tot for k, v in resumen.items()}
