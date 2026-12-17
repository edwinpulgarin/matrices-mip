"""
Procesamiento de las encuestas de hogares para las aperturas de la MIP.

    py -3 scripts/aperturas_encuestas.py [pais ...]      → reports/aperturas/_encuestas.pkl

Para cada país entrega:
    lab      DataFrame (actividad de la MIP × grupo de trabajador k): participación de cada grupo en el ingreso laboral de
             los ASALARIADOS de la actividad (filas suman 1). Grupos k: sexo × área (Hombre/Mujer × Urbano/Rural); donde la
             encuesta es sólo urbana (EPH), sólo sexo.
    n_obs    Series: casos de la encuesta detrás de cada fila de `lab` (si < MIN_OBS se usa la estructura nacional).
    P        DataFrame (grupo de ingreso g × k): parte del ingreso laboral asalariado del grupo k que recibe cada grupo de
             ingreso de los hogares (columnas suman 1).
    gasto    DataFrame (g × categoría de gasto): gasto de consumo total por grupo de ingreso (moneda de la encuesta).
    ingreso  Series (g): ingreso total por grupo (misma moneda).   hogares  Series (g)
    notas    lista de textos con fuente y decisiones.

Fuentes (año vinculado a la MIP):
    México 2018     ENIGH 2018 (INEGI): ingresos P001-P009 del trabajo principal subordinado, SCIAN del trabajo, sexo,
                    tam_loc = 4 (< 2 500 hab.) = rural; deciles de hogares por ingreso corriente; gasto por rubro.
    Argentina 2018  EPH 2018 (4 trimestres, urbana): P21 de asalariados (CAT_OCUP = 3), CH04, rama CAES → MIP, decil
                    per cápita familiar DECCFR. ENGHo 2017-18: gasto por división COICOP (gc_01..gc_12), ingreso,
                    decil per cápita dinpch_t.
    Brasil 2018     PNAD Contínua 2018, visita 1: VD4016 de empleados (VD4009 01-07), V2007, V1022, CNAE V4013 → MIP;
                    grupos = las 7 clases de rendimiento familiar de la POF 2017-18 (aplicadas a VD5007). POF 2017-18,
                    Tabela 1.1.1: gasto de consumo por tipo y clase, número de familias.
    Colombia 2017   GEIH 2017 (empalme, 12 meses): P6500 de asalariados (P6430 1, 2, 3), P6020, CLASE (2 = resto =
                    rural), RAMA4D_R4 → MIP; deciles por ingreso laboral per cápita del hogar. ENPH 2016-17 (cuadros
                    publicados 4 y 6): ingreso y gasto por decil per cápita; la composición del gasto por decil NO está en
                    los cuadros (sólo en los microdatos) ⇒ composición nacional común a todos los deciles.
    Uruguay 2017    ECH 2017: PT2 de asalariados (f73 1-2), e26, region_4 (4 = rural), f72_2 → MIP. Sin ENGIH 2016-17 ⇒ no
                    hay apertura del consumo por grupo de ingreso.

La rama de la encuesta se lleva al sector de la MIP con scripts/empleo_puente.py, igual que el empleo.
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
import estructural as E  # noqa: E402

ENC = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\encuestas")
OUT = ROOT / "reports" / "aperturas"
CACHE = OUT / "_encuestas.pkl"
MIN_OBS = 30
K4 = ["Hombre urbano", "Hombre rural", "Mujer urbano", "Mujer rural"]
DECILES = [f"D{i}" for i in range(1, 11)]


def _deciles(valor: pd.Series, peso: pd.Series) -> pd.Series:
    """Deciles ponderados (1-10) ordenando por `valor` (hogares)."""
    o = valor.sort_values(kind="mergesort").index
    acum = peso.loc[o].cumsum() / peso.sum()
    d = np.minimum(np.ceil(acum * 10 - 1e-12), 10).clip(lower=1).astype(int)
    return pd.Series(d.values, index=o).reindex(valor.index)


def _lab(df: pd.DataFrame, clave: str, codes: list[str], K: list[str]) -> tuple[pd.DataFrame, pd.Series]:
    """df: una fila por asalariado con «codigo», «publico», «k» y «monto» (ingreso × peso). La rama se lleva al sector de
    la MIP con el puente común (scripts/empleo_puente.py), el mismo del empleo: código más fino; directa; condicional
    público/privado; reparto por insumo de trabajo. Con menos de MIN_OBS casos, la estructura de su grupo (los mismos
    grupos de respaldo del empleo) y, en último caso, la nacional."""
    import empleo_mip as mi
    import empleo_puente as pu
    peso, _ = pu.peso(clave, E.PAISES[clave]["anio"], codes)
    D, res = pu.asignar(df[["codigo", "publico", "k", "monto"]].rename(columns={"monto": "w"}), clave, codes, peso)
    S, origen = mi._shares(D.rename(columns={"codigo": "_rama", "codigo_mip": "codigo"}), "k", codes, clave)
    lab = S.reindex(columns=K).fillna(0.0)
    nobs = D.groupby("codigo_mip").size().reindex(codes).fillna(0).astype(int)
    lab.attrs["nivel"] = origen.reindex(codes).replace("total de ocupados", "nacional")
    lab.attrs["puente"] = res
    return lab, nobs


def _P(df: pd.DataFrame, G: list[str], K: list[str]) -> pd.DataFrame:
    t = df.groupby(["g", "k"]).monto.sum().unstack("k").reindex(index=G, columns=K).fillna(0.0)
    return t / t.sum()


# ─────────────────────────────── México: ENIGH 2018 ───────────────────────────────

def _csv(zipruta: Path, **kw) -> pd.DataFrame:
    z = zipfile.ZipFile(zipruta)
    n = next(x for x in z.namelist() if x.endswith(".csv"))
    return pd.read_csv(io.BytesIO(z.read(n)), encoding="utf-8-sig", low_memory=False, **kw)


def mexico(codes, x):
    d = ENC / "mexico"
    ch = _csv(d / "enigh2018_concentradohogar.zip", dtype={"folioviv": str, "foliohog": str})
    ch["hog"] = ch.folioviv + "-" + ch.foliohog.astype(str)
    ch["g"] = _deciles(ch.ing_cor, ch.factor).map(lambda i: f"D{i}")
    ch["rural"] = ch.tam_loc == 4
    pob = _csv(d / "enigh2018_poblacion.zip", usecols=["folioviv", "foliohog", "numren", "sexo"],
               dtype={"folioviv": str, "foliohog": str})
    tr = _csv(d / "enigh2018_trabajos.zip", usecols=["folioviv", "foliohog", "numren", "id_trabajo", "subor", "scian"],
              dtype={"folioviv": str, "foliohog": str, "scian": str})
    tr = tr[(tr.id_trabajo == 1) & (tr.subor == 1)]
    ing = _csv(d / "enigh2018_ingresos.zip", usecols=["folioviv", "foliohog", "numren", "clave", "ing_tri"],
               dtype={"folioviv": str, "foliohog": str})
    ing = ing[ing.clave.isin([f"P00{i}" for i in range(1, 10)])].groupby(["folioviv", "foliohog", "numren"]).ing_tri.sum()
    df = tr.merge(ing.rename("ing").reset_index(), on=["folioviv", "foliohog", "numren"]).merge(
        pob, on=["folioviv", "foliohog", "numren"])
    df["hog"] = df.folioviv + "-" + df.foliohog.astype(str)
    df = df.merge(ch[["hog", "factor", "g", "rural"]], on="hog")
    df = df[df.ing > 0]
    df["k"] = np.where(df.sexo == 1, "Hombre", "Mujer") + np.where(df.rural, " rural", " urbano")
    df["monto"] = df.ing * df.factor
    df["codigo"], df["publico"] = df.scian.astype(str).str.strip().str.split(".").str[0], False
    lab, nobs = _lab(df, "mexico", codes, K4)
    P = _P(df, DECILES, K4)
    w = ch.factor
    cat = {
        "Alimentos en el hogar": ch.ali_dentro, "Alimentos fuera del hogar": ch.ali_fuera, "Tabaco": ch.tabaco,
        "Vestido y calzado": ch.vesti_calz, "Alquiler (incluye estimado)": ch.alquiler + ch.estim_alqu + ch.pred_cons,
        "Agua": ch.agua, "Energía y combustibles del hogar": ch.energia,
        "Cuidados y artículos del hogar": ch.cuidados + ch.utensilios + ch.enseres, "Salud": ch.salud,
        "Vehículos y mantenimiento": ch.adqui_vehi + ch.mantenim + ch.refaccion, "Combustible para vehículos": ch.combus,
        "Transporte público": ch.publico + ch.foraneo, "Comunicaciones": ch.comunica,
        "Educación y esparcimiento": ch.educa_espa, "Personales y otros": ch.personales + ch.transf_gas,
    }
    gasto = pd.DataFrame({k: (v * w).groupby(ch.g).sum() for k, v in cat.items()}).reindex(DECILES)
    ingreso = ((ch.ing_cor + 0) * w).groupby(ch.g).sum().reindex(DECILES)
    hogares = w.groupby(ch.g).sum().reindex(DECILES)
    notas = [f"ENIGH 2018 (INEGI), nueva serie: {len(df):,} asalariados con trabajo principal subordinado e ingreso > 0; "
             "ingreso = claves P001-P009 (trimestral); catálogo de actividad de la ENIGH → rama "
             "de la MIP con la correspondencia común del proyecto (los códigos que abarcan varias ramas se reparten por "
             "puestos de trabajo del INEGI); rural = localidades de "
             "menos de 2 500 habitantes (tam_loc = 4). Deciles de hogares por ingreso corriente (factor de expansión). "
             "Gasto trimestral por rubro del concentrado del hogar; el alquiler incluye la estimación del alquiler de la "
             "vivienda propia, como en cuentas nacionales."]
    return dict(lab=lab, n_obs=nobs, P=P, gasto=gasto, ingreso=ingreso, hogares=hogares, K=K4, G=DECILES, notas=notas)


# ─────────────────────────────── Argentina: EPH 2018 + ENGHo 2017-18 ───────────────────────────────

def argentina(codes, x):
    partes = []
    for t in (1, 2, 3, 4):
        z = zipfile.ZipFile(em.EMP / "argentina" / f"EPH_usu_{t}_Trim_2018_txt.zip")
        n = next(a for a in z.namelist() if "individual" in a.lower())
        d = pd.read_csv(io.BytesIO(z.read(n)), sep=";", low_memory=False, dtype=str)
        d = d[(d.ESTADO.str.strip() == "1") & (d.CAT_OCUP.str.strip() == "3")]
        p21 = pd.to_numeric(d.P21.str.replace(",", "."), errors="coerce")
        w = pd.to_numeric(d.PONDIIO, errors="coerce") / 4.0
        dec = pd.to_numeric(d.DECCFR, errors="coerce")
        partes.append(pd.DataFrame({"codigo": em.caes_norm(d.PP04B_COD),
                                    "publico": d.PP04A.fillna("").str.strip() == "1",
                                    "k": np.where(d.CH04.str.strip() == "1", "Hombre", "Mujer"), "ing": p21, "w": w,
                                    "dec": dec}))
    df = pd.concat(partes, ignore_index=True)
    df = df[(df.ing > 0) & (df.w > 0)]

    df["monto"] = df.ing * df.w
    K = ["Hombre", "Mujer"]
    lab, nobs = _lab(df, "argentina", codes, K)
    dfd = df[df.dec.between(1, 10)].assign(g=lambda t: "D" + t.dec.astype(int).astype(str))
    P = _P(dfd, DECILES, K)
    z = zipfile.ZipFile(ENC / "argentina" / "engho2018_hogares.zip")
    h = pd.read_csv(io.BytesIO(z.read("engho2018_hogares.txt")), sep="|", low_memory=False)
    h = h[h.dinpch_t.between(1, 10)]
    h["g"] = "D" + h.dinpch_t.astype(int).astype(str)
    div = {"gc_01": "01 Alimentos y bebidas no alcohólicas", "gc_02": "02 Bebidas alcohólicas y tabaco",
           "gc_03": "03 Prendas de vestir y calzado", "gc_04": "04 Vivienda, agua, electricidad, gas",
           "gc_05": "05 Equipamiento y mantenimiento del hogar", "gc_06": "06 Salud", "gc_07": "07 Transporte",
           "gc_08": "08 Comunicaciones", "gc_09": "09 Recreación y cultura", "gc_10": "10 Educación",
           "gc_11": "11 Restaurantes y hoteles", "gc_12": "12 Bienes y servicios diversos"}
    gasto = pd.DataFrame({v: (h[k] * h.pondera).groupby(h.g).sum() for k, v in div.items()}).reindex(DECILES)
    ingreso = (h.ingtoth * h.pondera).groupby(h.g).sum().reindex(DECILES)
    hogares = h.pondera.groupby(h.g).sum().reindex(DECILES)
    notas = [f"EPH 2018 (INDEC), 4 trimestres, aglomerados urbanos: {len(df):,} asalariados (CAT_OCUP = 3) con P21 > 0, "
             "ponderador de ingresos PONDIIO/4; rama CAES-MERCOSUR → MIP (correspondencia común del proyecto; pública o "
             "privada según PP04A; varias actividades: insumo de trabajo). La EPH no cubre población rural ⇒ apertura sólo por sexo. Deciles: DECCFR (ingreso per "
             "cápita familiar, total de aglomerados).",
             "ENGHo 2017-18 (INDEC): gasto de consumo mensual por división COICOP (gc_01..gc_12), ingreso total del hogar "
             "(ingtoth), deciles de ingreso per cápita del total del país (dinpch_t), ponderador pondera."]
    return dict(lab=lab, n_obs=nobs, P=P, gasto=gasto, ingreso=ingreso, hogares=hogares, K=K, G=DECILES, notas=notas)


# ─────────────────────────────── Brasil: PNAD Contínua 2018 + POF 2017-18 ───────────────────────────────

POF_CLASES = ["Hasta 1 908", "1 908 a 2 862", "2 862 a 5 724", "5 724 a 9 540", "9 540 a 14 310", "14 310 a 23 850",
              "Más de 23 850"]
POF_CORTES = [1908, 2862, 5724, 9540, 14310, 23850]


def _pnadc() -> pd.DataFrame:
    spec = {}
    for ln in (ENC / "brasil" / "input_PNADC_2018_visita1.txt").read_text(encoding="latin-1").splitlines():
        m = re.match(r"\s*@(\d+)\s+(\w+)\s+\$?(\d+)\.", ln)
        if m:
            spec[m.group(2)] = (int(m.group(1)) - 1, int(m.group(1)) - 1 + int(m.group(3)))
    vars_ = ["UPA", "V1008", "V1014", "V1022", "V1032", "V2007", "V4012", "V4013", "VD4009", "VD4016", "VD5007"]
    vars_ = [v for v in vars_ if v in spec]
    z = zipfile.ZipFile(ENC / "brasil" / "PNADC_2018_visita1.zip")
    n = next(a for a in z.namelist() if a.lower().endswith(".txt"))
    df = pd.read_fwf(io.BytesIO(z.read(n)), colspecs=[spec[v] for v in vars_], names=vars_, dtype=str)
    return df


def brasil(codes, x):
    df = _pnadc()
    for c in ("V1032", "VD4016", "VD5007"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["g"] = pd.cut(df.VD5007.fillna(0), [-np.inf] + POF_CORTES + [np.inf], labels=POF_CLASES, right=True).astype(str)
    dom = df.drop_duplicates(["UPA", "V1008"] + (["V1014"] if "V1014" in df else []))
    emp = df[df.VD4009.isin([f"{i:02d}" for i in range(1, 8)]) & (df.VD4016 > 0)].copy()
    emp["k"] = np.where(emp.V2007 == "1", "Hombre", "Mujer") + np.where(emp.V1022 == "1", " urbano", " rural")
    emp["monto"] = emp.VD4016 * emp.V1032
    emp["codigo"] = emp.V4013.astype(str).str.strip().str.zfill(5)
    emp["publico"] = emp.V4012.astype(str).str.strip().isin(["2", "4"])
    lab, nobs = _lab(emp, "brasil", codes, K4)
    P = _P(emp, POF_CLASES, K4)
    import openpyxl
    f = next((ENC / "brasil" / "pof_tab").glob("Tab 1.1.1*"))
    rows = [r for r in openpyxl.load_workbook(f, read_only=True, data_only=True)["1.1.1"].iter_rows(values_only=True)]
    tab = {}
    for r in rows:
        if r[0] and isinstance(r[1], (int, float)):
            tab.setdefault(str(r[0]).strip(), [float(v) for v in r[2:9]])
    fam = np.array(tab["Número de famílias"])
    cats = {"Alimentação": "Alimentación", "Habitação": "Vivienda", "Vestuário": "Vestuario", "Transporte": "Transporte",
            "Higiene e Cuidados Pessoais": "Higiene y cuidados personales", "Assistência a saúde": "Salud",
            "Educação": "Educación", "Recreação e cultura": "Recreación y cultura", "Fumo": "Tabaco",
            "Serviços pessoais": "Servicios personales", "Despesas diversas": "Gastos diversos"}
    # la vivienda se abre en alquiler / servicios / equipamiento usando sus subrubros
    sub = {"Aluguel": "Alquiler (incluye imputado)", "Serviços e taxas": "Servicios del hogar (energía, agua, teléfono)"}
    gasto = {}
    for k, v in cats.items():
        clave = next(c for c in tab if c.startswith(k[:18]))
        gasto[v] = np.array(tab[clave]) * fam
    for k, v in sub.items():
        gasto[v] = np.array(tab[k]) * fam
    gasto["Equipamiento y mantenimiento del hogar"] = gasto["Vivienda"] - gasto["Alquiler (incluye imputado)"] - \
        gasto["Servicios del hogar (energía, agua, teléfono)"]
    del gasto["Vivienda"]
    gasto = pd.DataFrame(gasto, index=POF_CLASES)
    ingreso = (dom.VD5007.fillna(0) * dom.V1032).groupby(dom.g).sum().reindex(POF_CLASES)
    hogares = pd.Series(fam, index=POF_CLASES)
    notas = [f"PNAD Contínua 2018, visita 1 (IBGE): {len(emp):,} empleados (VD4009 01-07, incluye domésticos y sector "
             "público) con rendimiento habitual del trabajo principal VD4016 > 0, peso V1032; CNAE domiciliar "
             "(clase, 5 dígitos) → actividad de la MIP con la correspondencia común del proyecto (educación y salud: pública "
             "o privada según V4012; varias actividades: ocupaciones del IBGE); urbano/rural = "
             "V1022. Grupos de ingreso = las 7 clases de rendimiento familiar mensual de la POF (R$ de 2018), aplicadas al "
             "rendimiento habitual del domicilio VD5007.",
             "POF 2017-18 (IBGE), Tabela 1.1.1: gasto de consumo medio mensual familiar por tipo y clase de rendimiento, "
             "multiplicado por el número de familias de cada clase. La vivienda se abre en alquiler (incluye el no "
             "monetario, equivalente al imputado), servicios y tasas, y el resto (equipamiento y mantenimiento). El "
             "ingreso por clase sale de la PNAD (rendimiento habitual), por eso la POF no publica deciles: se usan sus 7 "
             "clases como grupos."]
    return dict(lab=lab, n_obs=nobs, P=P, gasto=gasto, ingreso=ingreso, hogares=hogares, K=K4, G=POF_CLASES, notas=notas)


# ─────────────────────────────── Colombia: GEIH 2017 + ENPH 2016-17 ───────────────────────────────

def colombia(codes, x):
    z = zipfile.ZipFile(ENC / "colombia" / "GEIH_Empalme_2017.zip")
    oc, pe, ot = [], [], []
    for n in z.namelist():
        if not n.endswith(".zip"):
            continue
        m = zipfile.ZipFile(io.BytesIO(z.read(n)))
        f_oc = next(a for a in m.namelist() if a.endswith("Ocupados.CSV"))
        f_pe = next(a for a in m.namelist() if "personas" in a.lower() and a.endswith(".CSV"))
        f_ot = next(a for a in m.namelist() if "otros ingresos" in a.lower() and a.endswith(".CSV"))
        t = pd.read_csv(io.BytesIO(m.read(f_ot)), sep=",", encoding="latin-1", low_memory=False, dtype=str)
        t.columns = [c.upper() for c in t.columns]
        mens = [c for c in t.columns if re.fullmatch(r"P7500S\dA1", c)]                       # mensuales
        anua = [c for c in t.columns if re.fullmatch(r"(P7510S\d|P750S\d|P1661S\d)A1", c)]    # últimos 12 meses
        num_ = lambda c: pd.to_numeric(t[c].str.replace(",", "."), errors="coerce").fillna(0)
        t["otros"] = sum(num_(c) for c in mens) + sum(num_(c) for c in anua) / 12
        ot.append(t[["DIRECTORIO", "SECUENCIA_P", "HOGAR", "otros"]])
        o = pd.read_csv(io.BytesIO(m.read(f_oc)), sep=",", encoding="latin-1", low_memory=False, dtype=str)
        if o.shape[1] < 5:
            o = pd.read_csv(io.BytesIO(m.read(f_oc)), sep=";", encoding="latin-1", low_memory=False, dtype=str)
        p = pd.read_csv(io.BytesIO(m.read(f_pe)), sep=",", encoding="latin-1", low_memory=False, dtype=str,
                        usecols=lambda c: c in ("DIRECTORIO", "SECUENCIA_P", "ORDEN", "HOGAR", "P6020", "FEX_C"))
        o.columns = [c.upper() for c in o.columns]
        oc.append(o[[c for c in ("DIRECTORIO", "SECUENCIA_P", "ORDEN", "HOGAR", "CLASE", "FEX_C", "RAMA4D_R4", "P6430",
                                 "P6500", "INGLABO", "MES") if c in o.columns]])
        pe.append(p)
    oc = pd.concat(oc, ignore_index=True)
    pe = pd.concat(pe, ignore_index=True)
    meses = oc.MES.nunique() if "MES" in oc else 12
    num = lambda s: pd.to_numeric(s.astype(str).str.replace(",", "."), errors="coerce")
    oc["w"] = num(oc.FEX_C) / meses
    oc["inglabo"] = num(oc.INGLABO) if "INGLABO" in oc else num(oc.P6500)
    pe["w"] = num(pe.FEX_C) / meses
    llave = ["DIRECTORIO", "SECUENCIA_P", "HOGAR"]
    for t in (oc, pe):
        t["hog"] = t[llave].astype(str).agg("-".join, axis=1)
    ot = pd.concat(ot, ignore_index=True)
    ot["hog"] = ot[llave].astype(str).agg("-".join, axis=1)
    tam = pe.groupby("hog").size()
    ytot = oc.groupby("hog").inglabo.sum().reindex(tam.index).fillna(0) +         ot.groupby("hog").otros.sum().reindex(tam.index).fillna(0)
    wh = pe.groupby("hog").w.first()
    dec = _deciles(ytot, wh)            # como el cuadro 17 de la ENPH: deciles por ingreso total del hogar
    oc = oc.merge(pe[llave + ["ORDEN", "P6020"]], on=llave + ["ORDEN"], how="left")
    asal = oc[oc.P6430.astype(str).str.strip().isin(["1", "2", "3"]) & (num(oc.P6500) > 0)].copy()
    asal["k"] = np.where(asal.P6020.astype(str).str.strip() == "1", "Hombre", "Mujer") + \
        np.where(asal.CLASE.astype(str).str.strip() == "1", " urbano", " rural")
    asal["monto"] = num(asal.P6500) * asal.w
    asal["codigo"] = asal.RAMA4D_R4.astype(str).str.strip().str.split(".").str[0].str.zfill(4)
    asal["publico"] = asal.P6430.astype(str).str.strip() == "2"
    lab, nobs = _lab(asal, "colombia", codes, K4)
    asal["g"] = "D" + asal.hog.map(dec).astype(int).astype(str)
    P = _P(asal, DECILES, K4)
    # ENPH: cuadros publicados (deciles por ingreso per cápita): 4 = ingreso, 6 = gasto
    import openpyxl
    from src.crudo import a_xlsx
    wb = openpyxl.load_workbook(a_xlsx(ENC / "colombia" / "total-nacional-enph-2017.xls"), read_only=True, data_only=True)

    c17 = {}
    for r in wb["Cuadro 17"].iter_rows(values_only=True, min_row=17, max_row=27):
        if r[0] and str(r[0]).startswith("Decil"):
            c17["D" + str(r[0]).split()[1]] = (float(r[1]), float(r[3]), float(r[9]))
    ingreso = pd.Series({g: c17[g][1] for g in DECILES})
    gasto = pd.DataFrame({"Gasto total": pd.Series({g: c17[g][2] for g in DECILES})})
    hogares = pd.Series({g: c17[g][0] for g in DECILES})
    notas = [f"GEIH 2017, empalme (DANE), 12 meses: {len(asal):,} asalariados (P6430 1 particular, 2 gobierno, 3 "
             "doméstico) con salario P6500 > 0, FEX_C/12; RAMA4D_R4 (CIIU Rev. 4 A.C.) → 61 actividades (correspondencia "
             "común del proyecto); rural = CLASE 2 (centros poblados y rural disperso). Deciles de hogares por ingreso "
             "total del hogar (ingreso laboral + otros ingresos: arriendos, pensiones y pensión alimentaria mensuales; "
             "ayudas, remesas e intereses de los últimos 12 meses / 12), igual criterio que el cuadro 17 de la ENPH.",
             "ENPH 2016-17 (DANE), cuadro 17: ingreso total y gasto total de la unidad de gasto por decil de ingreso "
             "total (millones de pesos al mes; incluye lo no monetario, como cuentas nacionales). La composición del gasto por decil sólo está "
             "en los microdatos (15 archivos por frecuencia de gasto) ⇒ aquí todos los deciles comparten la composición "
             "nacional de cuentas nacionales; queda como mejora pendiente."]
    return dict(lab=lab, n_obs=nobs, P=P, gasto=gasto, ingreso=ingreso, hogares=hogares, K=K4, G=DECILES, notas=notas)


# ─────────────────────────────── Uruguay: ECH 2017 (sin encuesta de gasto) ───────────────────────────────

def uruguay(codes, x):
    """Sólo la apertura de la remuneración. El gasto por decil exige la ENGIH 2016-17, que no está disponible: los hogares
    quedan como un grupo único con propensión media a consumir = 1."""
    d = em.ech_uruguay(2017)
    n = lambda c: pd.to_numeric(d[c], errors="coerce")
    a = d[n("f73").isin([1, 2]) & (n("pt2") > 0)].copy()
    a["k"] = np.where(a.e26 == 1, "Hombre", "Mujer") + np.where(a.region_4 == 4, " rural", " urbano")
    a["monto"], a["codigo"], a["publico"] = a.pt2 * a.w, a.ciiu4, False
    lab, nobs = _lab(a, "uruguay", codes, K4)
    G = ["Hogares"]
    notas = [f"ECH 2017 (INE): {len(a):,} asalariados (f73 = 1 privado, 2 público) con ingreso de la ocupación principal "
             "PT2 > 0 (líquido, mensual), ponderador pesoano; rama f72_2 (CIIU Rev. 4) → actividad del BCU con la "
             "correspondencia común del proyecto (varias actividades: valor agregado); rural = region_4 = 4 (zona rural).",
             "Sin encuesta de gasto: la ENGIH 2016-17 no está disponible ⇒ un solo hogar agregado, sin apertura por grupo "
             "de ingreso, con propensión media a consumir = 1 (el tipo II es una cota superior)."]
    return dict(lab=lab, n_obs=nobs, P=pd.DataFrame(1.0, index=G, columns=K4), gasto=pd.DataFrame({"Gasto total": [1.0]}, index=G),
                ingreso=pd.Series([1.0], index=G), hogares=pd.Series([np.nan], index=G), K=K4, G=G, notas=notas)


PAISES = {"mexico": mexico, "argentina": argentina, "brasil": brasil, "colombia": colombia, "uruguay": uruguay}


def procesar(claves=None) -> dict:
    R = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}
    ES = E.calcular_todo()
    for c in claves or list(PAISES):
        print(f"· {c}")
        r = ES[c]
        x = pd.Series(r["T"].x.values, index=r["codes"])
        R[c] = PAISES[c](r["codes"], x)
        e = R[c]
        print(f"  lab {e['lab'].shape}, nivel: {e['lab'].attrs['nivel'].str.split().str[0].value_counts().to_dict()} {({k: round(v, 3) for k, v in e['lab'].attrs['puente'].items()})}; "
              f"P {e['P'].shape}; gasto {e['gasto'].shape}")
        print("  ", e["lab"].mul(r["T"].x.values, axis=0).sum().div(r["T"].x.sum()).round(3).to_dict())
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps(R))
    return R


if __name__ == "__main__":
    procesar([a for a in sys.argv[1:]] or None)
