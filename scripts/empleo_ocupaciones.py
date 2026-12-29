"""
Ocupaciones de los sectores prioritarios, con las encuestas de hogares del mismo año del vector de empleo.

    py -3 scripts/empleo_ocupaciones.py [pais ...]      → reports/empleo/_ocupaciones.pkl

Para cada país (año del vector de empleo de scripts/empleo_multiplicadores.py):
    México 2018     ENIGH 2018: trabajo principal (id_trabajo = 1), SCIAN → rama de la MIP, SINCO 2011 (división, 1 dígito)
    Brasil 2015     PNAD Contínua 2015, 4 trimestres (V1028/4): V4013 CNAE domiciliar → actividad, V4010 COD (2 dígitos =
                    subgrupo principal de la CIUO-08)
    Argentina 2023  EPH 2023, 4 trimestres (PONDERA/4): PP04B_COD CAES → MIP, PP04D_COD CNO-2001 (carácter = 2 primeros
                    dígitos; calificación = 5.º)
    Colombia 2023   GEIH 2023 (meses disponibles): RAMA4D_R4 → 61 actividades, OFICIO_C8 (CIUO-08 A.C., 2 dígitos)
    Uruguay 2017    ECH 2017: f72_2 CIIU Rev. 4 → BCU (anexo escaneado, uruguay_ciiu_bcu.py),
                    f71_2 CIUO-08. Es además la fuente del VECTOR de empleo (Uruguay no publica empleo por actividad).

Salida por país: tabla larga (actividad × ocupación) con ocupados expandidos de la encuesta, la participación dentro de la
actividad y la estimación en escala de cuentas nacionales (participación × empleo de la actividad del vector), más sexo,
condición de asalariado y nivel de calificación armonizado:
    alta  = directivos, profesionales y técnicos (CIUO 1-3; SINCO 1-2; CNO calificación profesional o técnica)
    media = administrativos, comercio y servicios, agro calificado, oficios y operadores (CIUO 4-8 y 0; SINCO 3-8; CNO operativa)
    baja  = ocupaciones elementales (CIUO 9; SINCO 9; CNO no calificada)
"""

from __future__ import annotations

import io
import pickle
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import empleo_multiplicadores as em  # noqa: E402

ENC = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\encuestas")
OUT = ROOT / "reports" / "empleo"
CACHE = OUT / "_ocupaciones.pkl"
DATA = ROOT / "data" / "empleo"

CIUO08 = {
    "0": "Fuerzas armadas, policía y bomberos militares",
    "01": "Oficiales de las fuerzas armadas", "02": "Suboficiales de las fuerzas armadas",
    "03": "Otros miembros de las fuerzas armadas", "04": "Policías y bomberos militares",
    "11": "Directores ejecutivos, personal directivo de la administración pública y legisladores",
    "12": "Directores administrativos y comerciales", "13": "Directores y gerentes de producción y operaciones",
    "14": "Gerentes de hoteles, restaurantes, comercios y otros servicios",
    "21": "Profesionales de las ciencias y de la ingeniería", "22": "Profesionales de la salud",
    "23": "Profesionales de la enseñanza", "24": "Especialistas en organización de la administración pública y de empresas",
    "25": "Profesionales de tecnología de la información y las comunicaciones",
    "26": "Profesionales en derecho, ciencias sociales y culturales",
    "31": "Técnicos de las ciencias y la ingeniería", "32": "Técnicos de la salud",
    "33": "Técnicos en operaciones financieras y administrativas",
    "34": "Técnicos de servicios jurídicos, sociales, culturales y afines",
    "35": "Técnicos de la tecnología de la información y las comunicaciones",
    "41": "Oficinistas", "42": "Empleados en trato directo con el público",
    "43": "Empleados contables y encargados del registro de materiales", "44": "Otro personal de apoyo administrativo",
    "51": "Trabajadores de los servicios personales", "52": "Vendedores", "53": "Trabajadores de los cuidados personales",
    "54": "Personal de los servicios de protección",
    "61": "Agricultores y trabajadores agropecuarios calificados (mercado)",
    "62": "Trabajadores forestales calificados, pescadores y cazadores",
    "63": "Trabajadores agropecuarios, pescadores y recolectores de subsistencia",
    "71": "Oficiales y operarios de la construcción (excepto electricistas)",
    "72": "Oficiales y operarios de la metalurgia, la mecánica y afines", "73": "Artesanos y operarios de las artes gráficas",
    "74": "Trabajadores especializados en electricidad y electrotecnología",
    "75": "Operarios de alimentos, confección, ebanistería y otros oficios",
    "81": "Operadores de instalaciones fijas y máquinas", "82": "Ensambladores",
    "83": "Conductores de vehículos y operadores de equipos pesados móviles",
    "91": "Limpiadores y asistentes", "92": "Peones agropecuarios, pesqueros y forestales",
    "93": "Peones de la minería, la construcción, la manufactura y el transporte",
    "94": "Ayudantes de preparación de alimentos", "95": "Vendedores ambulantes de servicios y afines",
    "96": "Recolectores de desechos y otras ocupaciones elementales",
}
SINCO = {"1": "Funcionarios, directores y jefes", "2": "Profesionistas y técnicos",
         "3": "Trabajadores auxiliares en actividades administrativas",
         "4": "Comerciantes, empleados en ventas y agentes de ventas",
         "5": "Trabajadores en servicios personales y vigilancia",
         "6": "Trabajadores en actividades agrícolas, ganaderas, forestales, caza y pesca",
         "7": "Trabajadores artesanales, en la construcción y otros oficios",
         "8": "Operadores de maquinaria industrial, ensambladores, choferes y conductores de transporte",
         "9": "Trabajadores en actividades elementales y de apoyo"}
NIVEL = ["alta", "media", "baja"]


def _cno():
    t = pd.read_csv(DATA / "cno2001_eph.csv", dtype=str)
    cat = dict(zip(t[t.variable == "Categoría"].value, t[t.variable == "Categoría"].label))
    cal = dict(zip(t[t.variable == "Calificación"].value, t[t.variable == "Calificación"].label))
    return cat, cal


def nivel_ciuo(cod: str) -> str | None:
    c = str(cod)[:1]
    return {"1": "alta", "2": "alta", "3": "alta", "9": "baja"}.get(c, "media" if c in "045678" and c else None)


# ─────────────────────────────── encuestas por país ───────────────────────────────

def mexico(codes):
    d = ENC / "mexico"
    rd = lambda f, **kw: pd.read_csv(io.BytesIO(zipfile.ZipFile(d / f).read(
        next(x for x in zipfile.ZipFile(d / f).namelist() if x.endswith(".csv")))), encoding="utf-8-sig", low_memory=False, **kw)
    ch = rd("enigh2018_concentradohogar.zip", usecols=["folioviv", "foliohog", "factor"], dtype={"folioviv": str})
    pob = rd("enigh2018_poblacion.zip", usecols=["folioviv", "foliohog", "numren", "sexo"], dtype={"folioviv": str})
    tr = rd("enigh2018_trabajos.zip", usecols=["folioviv", "foliohog", "numren", "id_trabajo", "subor", "pago", "scian", "sinco"],
            dtype={"folioviv": str, "scian": str, "sinco": str})
    tr = tr[tr.id_trabajo == 1].merge(pob, on=["folioviv", "foliohog", "numren"]).merge(ch, on=["folioviv", "foliohog"])
    sinco = tr.sinco.astype(str).str.strip().str.zfill(4)
    return pd.DataFrame({"codigo": tr.scian.astype(str).str.strip().str.split(".").str[0], "publico": False,
                         "w": tr.factor.astype(float), "mujer": tr.sexo == 2,
                         "asal": (tr.subor == 1) & (tr.pago.astype(str).str.strip() == "1"),     # subordinado y con pago (definición ENOE)
                          "ocup": sinco.str[:1], "nivel": sinco.str[:1].map(
                             lambda c: "alta" if c in "12" else "baja" if c == "9" else "media" if c in "345678" else None)}), \
        SINCO, ("ENIGH 2018 (INEGI), trabajo principal de los ocupados; ocupación SINCO 2011 por división (1 dígito). La "
                "ENOE, encuesta de empleo de referencia, no se pudo descargar por script; la ENIGH tiene el mismo SCIAN y SINCO.")


def brasil(codes):
    t = zipfile.ZipFile(em.EMP / "brasil" / "Dicionario_e_input_20221031.zip").read("input_PNADC_trimestral.txt").decode("latin-1")
    vars_ = ["V1028", "V2007", "V4010", "V4012", "V4013", "VD4009"]
    spec = []
    for v in vars_:
        m = re.search(r"@(\d+)\s+" + v + r"\s+\$?(\d+)\.", t)
        spec.append((int(m.group(1)) - 1, int(m.group(1)) - 1 + int(m.group(2))))
    partes = []
    for z in sorted((em.EMP / "brasil").glob("PNADC_0?2015_*.zip")):
        zf = zipfile.ZipFile(z)
        n = next(a for a in zf.namelist() if a.lower().endswith(".txt"))
        trozos = []
        for df in pd.read_fwf(zf.open(n), colspecs=spec, names=vars_, dtype=str, chunksize=200_000):   # por partes: memoria
            trozos.append(df[df.V4013.notna() & (df.V4013.str.strip() != "")])
        partes.append(pd.concat(trozos, ignore_index=True))
    df = pd.concat(partes, ignore_index=True)
    trim = len(partes)
    cod = df.V4010.astype(str).str.strip().str.zfill(4)
    ocup = np.where(cod.str[:1] == "0", "0", cod.str[:2])
    return pd.DataFrame({"codigo": df.V4013.str.strip().str.zfill(5), "publico": df.V4012.str.strip().isin(["2", "4"]),
                         "w": pd.to_numeric(df.V1028, errors="coerce") / trim,
                         "mujer": df.V2007.str.strip() == "2", "asal": df.VD4009.str.strip().isin([f"{i:02d}" for i in range(1, 8)]),
                         "ocup": ocup, "nivel": pd.Series(ocup).map(nivel_ciuo).values}), CIUO08, \
        (f"PNAD Contínua 2015 (IBGE), {trim} trimestres, peso V1028/{trim}; CNAE domiciliar (5 díg.) → actividad (tradutor IBGE); ocupación "
         "COD (V4010), 2 dígitos = subgrupo principal de la CIUO-08 (en el COD el gran grupo 0 reúne fuerzas armadas, policía "
         "y bomberos militares).")


def argentina(codes):
    cat, _ = _cno()
    partes = []
    for t in (1, 2, 3, 4):
        z = zipfile.ZipFile(em.EMP / "argentina" / f"EPH_usu_{t}_Trim_2023_txt.zip")
        n = next(a for a in z.namelist() if "individual" in a.lower())
        d = pd.read_csv(io.BytesIO(z.read(n)), sep=";", low_memory=False, dtype=str)
        partes.append(d[d.ESTADO.str.strip() == "1"])
    d = pd.concat(partes, ignore_index=True)

    cno = d.PP04D_COD.fillna("").str.strip().str.zfill(5)
    cal = cno.str[4]
    return pd.DataFrame({"codigo": em.caes_norm(d.PP04B_COD), "publico": d.PP04A.fillna("").str.strip() == "1",
                         "w": pd.to_numeric(d.PONDERA, errors="coerce") / 4, "mujer": d.CH04.str.strip() == "2",
                         "asal": d.CAT_OCUP.str.strip() == "3", "ocup": cno.str[:2].where(cno.str[:2].isin(cat.keys())),
                         "nivel": cal.map({"1": "alta", "2": "alta", "3": "media", "4": "baja"})}), cat, \
        ("EPH 2023 (INDEC), 4 trimestres, PONDERA/4, aglomerados urbanos; rama CAES → MIP; ocupación CNO-2001: carácter "
         "ocupacional (2 primeros dígitos de PP04D_COD) y calificación (5.º dígito). Etiquetas del CNO: tabla del paquete "
         "R «eph» (data/empleo/cno2001_eph.csv).")


def colombia(codes):
    g, meses = em._geih(2023)
    g.columns = [c.upper() for c in g.columns]
    # sexo: archivo de características generales
    sex = []
    for z in sorted((em.EMP / "colombia" / "geih2023").glob("*.zip")):
        zf = zipfile.ZipFile(z)
        base = lambda x: x.replace("\\", "/").rsplit("/", 1)[-1].lower()
        interno = next((x for x in zf.namelist() if base(x).startswith("csv") and base(x).endswith(".zip")), None)
        if interno:
            zf = zipfile.ZipFile(io.BytesIO(zf.read(interno)))
        n = next((x for x in zf.namelist() if base(x).startswith("caracter") and base(x).endswith(".csv")), None)
        if n:
            c = pd.read_csv(io.BytesIO(zf.read(n)), sep=";", dtype=str, encoding="latin-1", low_memory=False,
                            usecols=lambda k: k.upper() in ("DIRECTORIO", "SECUENCIA_P", "ORDEN", "P3271", "MES"))
            c.columns = [k.upper() for k in c.columns]
            sex.append(c)
    sex = pd.concat(sex, ignore_index=True).drop_duplicates(["DIRECTORIO", "SECUENCIA_P", "ORDEN", "MES"])
    g = g.merge(sex, on=["DIRECTORIO", "SECUENCIA_P", "ORDEN", "MES"], how="left")
    pos = g.P6430.astype(str).str.strip()
    ofi = g.OFICIO_C8.astype(str).str.strip().str.split(".").str[0].str.zfill(4)
    ocup = np.where(ofi.str[:1] == "0", "0", ofi.str[:2])
    return pd.DataFrame({"codigo": g.RAMA4D_R4.astype(str).str.strip().str.split(".").str[0].str.zfill(4),
                         "publico": (pos == "2").values,
                         "w": g.FEX_C18.astype(str).str.replace(",", ".").astype(float) / meses,
                         "mujer": g.P3271.astype(str).str.strip() == "2", "asal": pos.isin(["1", "2", "3"]),
                         "ocup": ocup, "nivel": pd.Series(ocup).map(nivel_ciuo).values}), CIUO08, \
        (f"GEIH 2023 (DANE), {meses} meses, FEX_C18/{meses}; RAMA4D_R4 → 61 actividades; ocupación OFICIO_C8 (CIUO-08 "
         "adaptada para Colombia), 2 dígitos = subgrupo principal.")


PAISES = {"mexico": mexico, "brasil": brasil, "argentina": argentina, "colombia": colombia}


# ─────────────────────────────── agregación ───────────────────────────────

def repartir(df: pd.DataFrame, clave: str, anio: int, codes) -> tuple[pd.DataFrame, dict]:
    """Asigna cada persona a su(s) sector(es) de la MIP con el puente común (scripts/empleo_puente.py): código más
    fino, condicional público/privado, reparto por insumo de trabajo de cuentas nacionales, códigos incompletos como su
    grupo. Devuelve una fila por persona y sector (columna «codigo» = sector MIP; «codigo_enc» = código de la encuesta)."""
    import empleo_puente as pu
    p, _ = pu.peso(clave, anio, list(codes))
    D, res = pu.asignar(df, clave, list(codes), p)
    return D.rename(columns={"codigo": "codigo_enc"}).rename(columns={"codigo_mip": "codigo"}), res


def procesar(clave: str) -> dict:
    R = em.calcular(clave)
    T = R["T"]
    codes = list(T.codigo)
    x = pd.Series(T.x.values, index=codes)
    E = pd.Series(T.empleo.values, index=codes)
    df, nombres, fuente = PAISES[clave](codes)
    df = df[df.w > 0]
    D, res = repartir(df, clave, R["F"]["anio"], codes)
    sin = float(res.get("Sin sector MIP", 0.0))
    D["ocup"] = D.ocup.fillna("?")
    # por actividad × ocupación
    t = D.groupby(["codigo", "ocup"]).agg(ocupados=("w", "sum"), casos=("w", "size")).reset_index()
    t["part"] = t.ocupados / t.groupby("codigo").ocupados.transform("sum")
    t["empleo_cn"] = t.part * t.codigo.map(E)
    t["nombre"] = t.ocup.map(nombres).fillna("Sin dato / no clasificable")
    # perfil por actividad
    wsum = lambda m: (D.w * m).groupby(D.codigo).sum() / D.w.groupby(D.codigo).sum()
    perf = pd.DataFrame({"ocupados_enc": D.groupby("codigo").w.sum(), "casos": D.groupby("codigo").size(),
                         "mujeres": wsum(D.mujer), "asalariados": wsum(D.asal)})
    for nv in NIVEL:
        perf[f"nivel_{nv}"] = wsum(D.nivel == nv)
    perf = perf.reindex(codes)
    prio = T.set_index("codigo").prioritario
    # perfil agregado prioritarios vs resto (escala de cuentas nacionales)
    t["prioritario"] = t.codigo.map(prio)
    agg = t.groupby(["prioritario", "ocup", "nombre"]).empleo_cn.sum().reset_index()
    agg["part"] = agg.empleo_cn / agg.groupby("prioritario").empleo_cn.transform("sum")
    print(f"· {R['F']['nombre']} {R['F']['anio']}: {len(df):,} casos, sin rama mapeable {sin:.1%}, "
          f"{t.ocup.nunique()} ocupaciones, prioritarios {int(prio.sum())}")
    return dict(F=R["F"], T=T, t=t, perf=perf, agg=agg, fuente=fuente, sin_rama=sin, nombres=nombres)


def main(claves=None):
    C = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}
    for c in claves or [k for k in PAISES if k != "mexico_estimada"]:   # la serie estimada no tiene año foco
        C[c] = procesar(c)
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps(C))
    return C


if __name__ == "__main__":
    main([a for a in sys.argv[1:]] or None)


# ─────────────────────────────── Uruguay (ECH) ───────────────────────────────

def uruguay(codes, anio=2017):
    d = em.ech_uruguay(anio)
    ciuo = pd.to_numeric(d.f71_2, errors="coerce").astype("Int64").astype(str).str.zfill(4)
    ocup = np.where(ciuo.str[:1] == "0", "0", ciuo.str[:2])
    return pd.DataFrame({"codigo": d.ciiu4, "publico": False, "w": d.w, "mujer": pd.to_numeric(d.e26, errors="coerce") == 2,
                         "asal": pd.to_numeric(d.f73, errors="coerce").isin([1, 2]), "ocup": ocup,
                         "nivel": pd.Series(ocup).map(nivel_ciuo).values}), CIUO08, \
        (f"ECH {anio} (INE), ocupados en su ocupación principal, pesoano; f72_2 CIIU Rev. 4 → BCU; ocupación f71_2 (CIUO-08), "
         "2 dígitos = subgrupo principal.")


PAISES["uruguay"] = uruguay
PAISES["mexico_estimada"] = mexico   # serie de MIP estimadas por el INEGI: misma ENIGH, mismo puente


# ─────────────────────────────── hojas del libro de empleo ───────────────────────────────

def agregar_hojas(ruta: Path, clave: str, R: dict | None = None):
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    C = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}
    if clave not in C:
        C[clave] = procesar(clave)
        CACHE.write_bytes(pickle.dumps(C))
    o = C[clave]
    T = o["T"].set_index("codigo")
    wb = load_workbook(ruta)
    for h in ("Ocupaciones prioritarios", "Perfil ocupacional", "Ocupación por actividad"):
        if h in wb.sheetnames:
            del wb[h]
    ENC_ = PatternFill("solid", fgColor="1F4E78")
    AZ = "1F4E78"

    def cab(ws, fila, cols):
        for j, (h, w) in enumerate(cols, 1):
            c = ws.cell(fila, j, h)
            c.fill, c.font = ENC_, Font(bold=True, color="FFFFFF")
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
            ws.column_dimensions[c.column_letter].width = w
        ws.row_dimensions[fila].height = 42

    def titulo(ws, t, sub):
        ws["A1"] = t
        ws["A1"].font = Font(bold=True, size=14, color=AZ)
        ws["A2"] = sub
        ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells("A2:P2")
        ws.row_dimensions[2].height = 75

    nota = (o["fuente"] + f" Sin rama mapeable: {o['sin_rama']:.1%} de los ocupados de la encuesta. La encuesta reparte; el total de "
            "cada actividad es el del vector de empleo (columna «Empleo»). Calificación armonizada: alta = directivos, "
            "profesionales y técnicos; media = administrativos, servicios y ventas, agro calificado, oficios y operadores; "
            "baja = ocupaciones elementales. Actividades con menos de 30 casos: leer con cautela (columna «Casos»).")
    t, perf = o["t"], o["perf"]
    # 1. ocupaciones de los sectores prioritarios
    ws = wb.create_sheet("Ocupaciones prioritarios")
    titulo(ws, f"Ocupaciones de los sectores prioritarios · {o['F']['nombre']} {o['F']['anio']}", nota)
    cols = [("Código", 10), ("Actividad", 42), ("Empleo", 12), ("Casos en la encuesta", 10), ("% mujeres", 9),
            ("% asalariados", 10), ("% calificación alta", 10), ("% media", 9), ("% baja", 9),
            ("Ocupación principal", 36), ("%", 7), ("Segunda ocupación", 36), ("%", 7), ("Tercera ocupación", 36), ("%", 7)]
    cab(ws, 4, cols)
    P = o["T"][o["T"].prioritario].sort_values("e_total", ascending=False)
    for i, s in enumerate(P.itertuples(), 5):
        pf = perf.loc[s.codigo] if s.codigo in perf.index else None
        top = t[(t.codigo == s.codigo) & (t.ocup != "?")].nlargest(3, "part")
        vals = [s.codigo, s.actividad, float(s.empleo), int(pf.casos) if pf is not None and pd.notna(pf.casos) else None]
        vals += [float(pf[k]) if pf is not None and pd.notna(pf[k]) else None
                 for k in ("mujeres", "asalariados", "nivel_alta", "nivel_media", "nivel_baja")]
        for _, r in top.iterrows():
            vals += [f"{r.ocup} · {r.nombre}", float(r.part)]
        for j, v in enumerate(vals, 1):
            c = ws.cell(i, j, v)
            if j == 3:
                c.number_format = "#,##0"
            elif j in (5, 6, 7, 8, 9) or (j >= 11 and j % 2 == 1):
                c.number_format = "0.0%"
            if j == 4 and v is not None and v < 30:
                c.fill = PatternFill("solid", fgColor="FCE4D6")
    ws.freeze_panes = "C5"
    # 2. perfil ocupacional: prioritarios vs resto (escala del vector de empleo)
    ws = wb.create_sheet("Perfil ocupacional")
    titulo(ws, "Perfil ocupacional: sectores prioritarios frente al resto de la economía",
           "Empleo estimado por ocupación = participación de la ocupación en cada actividad (encuesta) × empleo de la actividad "
           "(vector de empleo), sumado sobre los sectores prioritarios y sobre el resto. " + o["fuente"])
    a = o["agg"].pivot_table(index=["ocup", "nombre"], columns="prioritario", values="empleo_cn", aggfunc="sum").fillna(0.0)
    a.columns = ["resto" if not c else "prior" for c in a.columns]
    for k in ("prior", "resto"):
        if k not in a:
            a[k] = 0.0
    a["p_prior"] = a.prior / a.prior.sum()
    a["p_resto"] = a.resto / a.resto.sum()
    a["dif"] = a.p_prior - a.p_resto
    a["en_prior"] = a.prior / (a.prior + a.resto)
    a = a.sort_values("prior", ascending=False).reset_index()
    cols = [("Código", 8), ("Ocupación", 58), ("Empleo en sectores prioritarios", 14), ("% del empleo prioritario", 12),
            ("Empleo en el resto", 14), ("% del resto", 10), ("Diferencia (p. p.)", 11), ("% de la ocupación en prioritarios", 13)]
    cab(ws, 4, cols)
    for i, r in enumerate(a.itertuples(), 5):
        for j, (v, f) in enumerate([(r.ocup, None), (r.nombre, None), (r.prior, "#,##0"), (r.p_prior, "0.0%"),
                                    (r.resto, "#,##0"), (r.p_resto, "0.0%"), (100 * r.dif, "+0.0;-0.0"), (r.en_prior, "0.0%")], 1):
            c = ws.cell(i, j, v.item() if isinstance(v, np.generic) else v)
            if f:
                c.number_format = f
    ws.freeze_panes = "C5"
    # 3. tabla larga
    ws = wb.create_sheet("Ocupación por actividad")
    titulo(ws, "Ocupaciones por actividad (todas las actividades)", nota)
    cols = [("Código", 10), ("Actividad", 42), ("Prioritario", 10), ("Ocupación", 8), ("Nombre", 50),
            ("Ocupados (encuesta)", 14), ("Casos", 8), ("% de la actividad", 10), ("Empleo estimado", 13)]
    cab(ws, 4, cols)
    tt = t.drop(columns="prioritario", errors="ignore").merge(o["T"][["codigo", "actividad", "prioritario"]], on="codigo").sort_values(["codigo", "part"], ascending=[True, False])
    for i, r in enumerate(tt.itertuples(), 5):
        for j, (v, f) in enumerate([(r.codigo, None), (r.actividad, None), ("sí" if r.prioritario else "", None),
                                    (r.ocup, None), (r.nombre, None), (r.ocupados, "#,##0"), (int(r.casos), "0"),
                                    (r.part, "0.0%"), (r.empleo_cn, "#,##0")], 1):
            c = ws.cell(i, j, v.item() if isinstance(v, np.generic) else v)
            if f:
                c.number_format = f
    ws.auto_filter.ref = f"A4:I{4 + len(tt)}"
    ws.freeze_panes = "C5"
    wb.save(ruta)
    print(f"  + hojas de ocupaciones en {ruta.name}")
