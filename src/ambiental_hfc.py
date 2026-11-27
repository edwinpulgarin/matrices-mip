"""
Reparto de los gases fluorados de 2.F (sustitutos de las SAO: refrigeración y aire acondicionado, espumas, extintores,
aerosoles, solventes) entre las actividades de la MIP y los hogares.

Método (fuente principal: Eurostat, Technical Note EEEA/2017/01, «Allocating emissions of fluorinated gases to NACE
industries in air emissions accounts», febrero de 2017, cap. 4, pp. 17-24, y ejemplos de Bélgica, Países Bajos, Noruega,
Portugal, Suecia y Suiza, cap. 5; Eurostat, Manual for air emissions accounts 2015, §290-294):

 1. Cada categoría se lleva a su APLICACIÓN (subcategoría IPCC). Las emisiones de 2.F de los inventarios son, sobre
    todo, fugas de los equipos en uso («from stocks»): se asignan a quien usa el equipo, no a quien lo fabrica.
 2. Cuando el inventario no separa la aplicación (México 2F1, Uruguay 2.F.1, Brasil 2.F, Argentina 2F1e y 2F1f), se
    reparte con la matriz gas → aplicación del inventario de Colombia del mismo año (IDEAM, que publica 2.F.1.a-f por
    gas). Las mezclas se reconocen por su componente marcador: R-404A y R-507A → HFC-143a; R-410A y R-407C → HFC-32.
    Es la opción que el manual de Eurostat admite cuando falta información propia (§289: usar la estructura de un país
    de economía parecida). Confianza C.
 3. Cada aplicación va a una lista cerrada de sectores CIIU (columna «From stocks» de las tablas de Eurostat) y, dentro
    de la lista, se reparte por una clave de la MIP («National accounts use tables», como pide la nota):

    a Refrigeración comercial    G, I                         compras de electricidad      (Noruega: 47, 56; Eurostat: G46-47, I55-56)
    b Refrigeración doméstica    hogares                                                   (Eurostat, Portugal, Suecia, Noruega)
    c Refrigeración industrial   A03, C10-12, C19, C20, C21   compras de electricidad      (Eurostat: A03, C10-11, C19-21)
    d Transporte refrigerado     H49, G, C10-12               producción                   (Eurostat: G46-47, H49; Suiza 10/30/30/30)
    e Aire acondicionado móvil   el reparto de 1A3b del país  (hogares y flotas)           (Eurostat; Suecia y Suiza: «la misma clave del transporte por carretera»)
    f Aire acondicionado estac.  servicios y hogares          electricidad comprada (ramas) y consumida (hogares)   (Eurostat: hogares y NACE por uso; Noruega)
    2F2 Espumas                  C22                          producción                   (Eurostat, columna de fabricación: celda abierta, se emite al fabricar)
    2F3 Extintores               O 50 %, hogares 50 %                                      (Suecia; Eurostat: O84 y hogares)
    2F4 Aerosoles                hogares                                                   (inhaladores y cuidado personal: Eurostat, los seis países)
    2F5 Solventes                C24-C28                      producción                   (Eurostat; Suiza)
    2F6 Otras aplicaciones       C26, C27, Q                  producción                   (IPCC 2006 Vol. 3 §7.7: pruebas electrónicas, dieléctricos, usos médicos)

En la refrigeración doméstica y los aerosoles no hay reparto: van enteros a los hogares. Las claves de compras se podan al
98 % como en el resto de la correspondencia.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

from src import ambiental_relevancia as rel

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data" / "ambiental" / "inventarios"
NOTA = "Eurostat EEEA/2017/01, p. 20"
CARPETA = {"argentina": "Argentina", "brasil": "Brasil", "colombia": "Colombia", "mexico": "Mexico", "uruguay": "Uruguay"}

APLIC = {"a": "refrigeración comercial", "b": "refrigeración doméstica", "c": "refrigeración industrial",
         "d": "transporte refrigerado", "e": "aire acondicionado móvil", "f": "aire acondicionado estacionario",
         "esp": "espumas", "inc": "protección contra incendios", "aer": "aerosoles", "sol": "solventes", "otr": "otras aplicaciones"}
R2F1 = ("a", "b", "c", "d", "e", "f")
# Mezclas → componente marcador (Colombia publica componentes, no mezclas). IPCC 2006, Vol. 3, Cap. 7, Cuadro 7.8.
MARCADOR = {"HFC-404A": "HFC-143a", "HFC-507a": "HFC-143a", "HFC-507A": "HFC-143a", "HFC-410A": "HFC-32",
            "HFC-407C": "HFC-32", "HFC-134": "HFC-134a"}
# Gases que Colombia no tiene en 2.F.1 o que tienen una aplicación típica propia (IPCC 2006, Vol. 3, §7.4-7.6)
PROPIA_2F1 = {"HFC-245fa": "f", "HFC-152a": "HFC-134a"}            # 245fa: enfriadores centrífugos; 152a: se trata como 134a
PROPIA_2F = {"HFC-245fa": "esp", "HFC-365mfc": "esp", "HFC-365mfc/227ea": "esp", "HFC-152a": "esp", "HFC-227ea": "inc"}
PCG_AR5 = {"HFC-23": 12400, "HFC-32": 677, "HFC-125": 3170, "HFC-134a": 1300, "HFC-143a": 4800, "HFC-152a": 138,
           "HFC-227ea": 3350, "HFC-236fa": 8060, "HFC-245fa": 858, "HFC-365mfc": 804, "HFC-43-10mee": 1650,
           "CF4": 6630, "C2F6": 11100, "C3F8": 8900}


# ─────────────────────────────── matriz gas → aplicación (IDEAM) ───────────────────────────────

def _app_col(code: str) -> str | None:
    c = code.split(" ")[0].rstrip(".")
    m = re.fullmatch(r"2\.F\.1\.([a-f])", c)
    if m:
        return m.group(1)
    for p, a in (("2.F.2", "esp"), ("2.F.3", "inc"), ("2.F.4", "aer"), ("2.F.5", "sol"), ("2.F.6", "otr")):
        if c == p or c.startswith(p + "."):
            return a
    return None


@lru_cache(maxsize=None)
def _ideam() -> pd.DataFrame:
    d = pd.read_csv(INV / "col" / "ideam_ingei_series_1990_2024.csv")
    d["code"] = d["CLASIFICACION"].astype(str).str.split(" ").str[0].str.rstrip(".")
    d = d[d.code.str.startswith("2.F.")]
    hojas = [c for c in d.code.unique() if not any(o != c and o.startswith(c + ".") for o in d.code.unique())]
    d = d[d.code.isin(hojas)].copy()
    d["app"] = d.code.map(_app_col)
    return d


@lru_cache(maxsize=None)
def matriz_col(anio: int) -> pd.DataFrame:
    """Gg CO2eq por aplicación (filas) y gas (columnas) en el inventario de Colombia: el año más cercano en que las seis
    aplicaciones de 2.F.1 tienen emisión (en los primeros años de la serie faltan algunas)."""
    d = _ideam()
    gases = [c for c in d.columns if c.endswith("_eq") and re.match(r"(HFC|PFC|R-116)", c)]
    anios = sorted(d["AÑO"].unique(), key=lambda y: (abs(y - anio), -y))
    for y in anios:
        t = d[d["AÑO"] == y].groupby("app")[gases].sum()
        if all(a in t.index and t.loc[a].sum() > 0 for a in R2F1):
            t.columns = [c[:-3] for c in t.columns]
            t.attrs["anio"] = int(y)
            return t.loc[:, t.sum() > 0]
    raise ValueError("IDEAM sin 2.F")


def por_gas(anio: int, gases: dict, alcance: str) -> dict:
    """Reparte emisiones por gas (Gg o Mt CO2eq, mismas unidades a la salida) entre aplicaciones.
    alcance «2F1»: sólo refrigeración y A/C (a…f); «2F»: todas las aplicaciones de 2.F."""
    M = matriz_col(anio)
    filas = list(R2F1) if alcance == "2F1" else list(M.index)
    M = M.reindex(filas).fillna(0.0)
    agregado = M.sum(axis=1) / M.to_numpy().sum()
    propia = PROPIA_2F1 if alcance == "2F1" else PROPIA_2F
    out: dict = {}
    for g, v in gases.items():
        if v == 0:
            continue
        g0 = MARCADOR.get(g, g)
        if g0 in propia and propia[g0] not in M.columns:
            g0 = propia[g0]
        if g0 in APLIC:                                        # aplicación propia directa
            out[g0] = out.get(g0, 0.0) + v
            continue
        col = M[g0] if g0 in M.columns and M[g0].sum() > 0 else None
        s = col / col.sum() if col is not None else agregado
        for a, f in s.items():
            if f > 0:
                out[a] = out.get(a, 0.0) + v * f
    return out


# ─────────────────────────────── gases por país ───────────────────────────────

def gases_mexico(anio: int) -> dict:
    s = pd.read_excel(INV / "mex" / "INEGyCEI_1990-2019_IPCC_2006_IIN.xlsx", sheet_name=str(anio), header=None)
    fila = s[s[0].astype(str).str.strip().str.startswith("[2F1]")].iloc[0]
    nombres = s.iloc[4]
    return {str(nombres[j]).strip(): float(fila[j]) for j in range(4, len(fila))
            if isinstance(nombres[j], str) and pd.notna(fila[j]) and float(fila[j]) != 0}


def gases_brasil(anio: int) -> dict:
    d = pd.read_csv(INV / "bra" / "mcti_6ed_anexo_tabelas.csv", dtype=str)
    d = d[(d.code == "2.F") & (d.anio.astype(int) == anio) & ~d.gas.isin(["CO2", "CH4", "N2O"])]
    return {g: float(v) * PCG_AR5[g] for g, v in zip(d.gas, d.Gg.astype(float)) if float(v) != 0}


def gases_uruguay(filas: pd.DataFrame) -> dict:
    f = filas[filas["Subcategoría"].astype(str).str.startswith("2.F.1")]
    return f.groupby("GEI")["Gg CO2-eq (GWP) [número]"].sum().astype(float).to_dict()


def aplicaciones(pais: str, anio: int, code: str, gases: dict | None = None) -> dict:
    """Fracciones de la categoría por aplicación (suman 1)."""
    c = str(code).replace(".", "")
    if pais == "colombia":
        out = {_app_col(code): 1.0}
    elif c.startswith("2F1") and len(c) == 4 and c[3] in R2F1:           # 2F1a … 2F1f
        if pais == "argentina" and c[3] in "ef":                         # INGEI: «e» = transporte + A/C móvil; «f» = el resto
            M = matriz_col(anio)
            parte = ["d", "e"] if c[3] == "e" else ["a", "b", "c", "f"]
            t = M.reindex(parte).fillna(0.0).sum(axis=1)
            out = (t / t.sum()).to_dict()
        else:
            out = {c[3]: 1.0}
    elif c == "2F1" or (pais == "brasil" and c == "2F"):
        if not gases:
            raise ValueError(f"{pais} {anio} {code}: hacen falta los gases para separar aplicaciones")
        out = por_gas(anio, gases, "2F1" if c == "2F1" else "2F")
    else:
        out = {{"2F2": "esp", "2F3": "inc", "2F4": "aer", "2F5": "sol", "2F6": "otr"}[c[:3]]: 1.0}
    s = sum(out.values())
    return {a: v / s for a, v in out.items() if v > 0}


# ─────────────────────────────── claves de la MIP ───────────────────────────────

@lru_cache(maxsize=None)
def _libro(pais: str, anio: int):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from ambiental_oecd import leer_libro
    carpeta = ROOT / "matrices" / CARPETA[pais]
    f = carpeta / f"MIP_{CARPETA[pais]}_{anio}_LIBRO_OFICIAL.xlsx"
    return leer_libro(f if f.exists() else carpeta / f"MIP_{CARPETA[pais]}_{anio}_LIBRO.xlsx")


def _poda(w: pd.Series, cubre: float = 0.98) -> pd.Series:
    w = w[w > 0].sort_values(ascending=False)
    if w.empty:
        return w
    n = int((w.cumsum() / w.sum() < cubre).sum()) + 1
    return w.iloc[:n]


def claves(R, pais: str, anio: int) -> dict:
    m = _libro(pais, anio)
    keys = list(R.keys)
    falt = set(keys) - set(m["codes"])
    if falt:
        raise KeyError(f"{pais} {anio}: actividades del reparto que no están en el libro MIP {sorted(falt)[:5]}")
    sec = {k: rel.sector(pais, anio, k, R.nombres.get(k, m["names"].get(k, ""))) for k in keys}
    el = [k for k in m["codes"] if "D" in rel.sector(pais, anio, k, m["names"][k])
          and re.search(r"(?i)el[eé]c?tric|electricidad", str(m["names"][k]))]
    if not el:
        raise KeyError(f"{pais} {anio}: no se encontró la rama de electricidad")
    elec = m["Z"].loc[el].sum(axis=0).reindex(keys).fillna(0.0)
    p3 = [c for c in m["Y"].columns if c.startswith("P.3")][0]
    elec_h = float(m["Y"].loc[el, p3].sum())
    return dict(sec=sec, elec=elec, elec_h=elec_h, x=m["x"].reindex(keys).fillna(0.0), ramas_elec=el)


def _de(sec: dict, quiere: set) -> list[str]:
    return [k for k, s in sec.items() if s & quiere]


def distribucion_ruta(R, pais: str, anio: int) -> tuple[float, pd.Series]:
    """Reparto final de 1A3b (autotransporte) del país-año: participación de hogares y pesos por actividad.
    Excluye las actividades fuera de la lista cerrada de 1A3b (L, T), como hará `depurar`."""
    tot = pd.Series(dtype=float)
    for k in ("1A3b", "1A3"):                                    # Uruguay sólo publica 1.A.3 (tres dígitos)
        ok = rel.lista(pais, k)
        for f in R.filas:
            if rel.clave(pais, f[0]) == k:
                tot.loc[f[2]] = tot.get(f[2], 0.0) + sum(f[6:9])
        if not tot.empty:
            break
    if tot.empty:
        raise ValueError(f"{pais}: el autotransporte (1A3b o 1A3) todavía no está repartido")
    hog = float(tot.pop("HOGARES")) if "HOGARES" in tot.index else 0.0
    sec = {k: rel.sector(pais, anio, k, R.nombres.get(k, "")) for k in tot.index}
    tot = tot[[k for k in tot.index if ok is None or sec[k] & ok or sec[k] == {"?"}]]
    tot = tot[tot > 0]
    s = hog / (hog + tot.sum())
    return s, tot


# ─────────────────────────────── reparto ───────────────────────────────

def repartir(R, pais: str, anio: int, codes: list[str], gases: dict | None = None) -> None:
    """Asigna cada categoría 2.F de `codes`. Llamar después de repartir 1A3b y antes de R.verificar()."""
    codes = [c for c in codes if abs(R.cats[c].total) > 1e-12]
    if not codes:
        return
    K = claves(R, pais, anio)
    sec, elec, x = K["sec"], K["elec"], K["x"]
    M = matriz_col(anio)
    origen = ""
    for code in codes:
        apps = aplicaciones(pais, anio, code, gases if str(code).replace(".", "") in ("2F1", "2F") else None)
        if pais != "colombia" and (str(code).replace(".", "") in ("2F1", "2F") or pais == "argentina" and str(code).replace(".", "")[:4] in ("2F1e", "2F1f")):
            origen = f" (aplicación según la matriz gas → aplicación de IDEAM {M.attrs['anio']})"
        else:
            origen = ""
        for app, frac in sorted(apps.items(), key=lambda t: -t[1]):
            pre = f"{APLIC[app]}{origen}: "
            if app in ("b", "aer"):
                R.hogares(code, frac, pre + f"equipos y productos de los hogares ({NOTA})")
            elif app == "otr":
                from src import ambiental_cierre as cierre
                cierre.otras_hfc(R, pais, anio, code, frac, pre)
            elif app == "e":
                s, w = distribucion_ruta(R, pais, anio)
                R.hogares(code, frac * s, pre + f"misma participación de hogares que el autotransporte 1A3b ({s:.1%})")
                w = _poda(w)
                R.asignar(code, list(w.index), w, frac=frac * (1 - s), regla=pre + "mismo reparto que el autotransporte 1A3b (flotas propias y transporte)")
            elif app == "f":
                acts = _de(sec, rel.COMERCIAL)
                w = elec[acts]
                s = K["elec_h"] / (K["elec_h"] + w.sum())
                R.hogares(code, frac * s, pre + f"electricidad de los hogares frente a la de los servicios ({s:.1%})")
                w = _poda(w)
                R.asignar(code, list(w.index), w, frac=frac * (1 - s), regla=pre + "compras de electricidad de los servicios")
            elif app == "inc":
                o = _de(sec, {"O"})
                R.asignar(code, o, x[o], frac=frac * 0.5, regla=pre + "administración pública y defensa, 50 % (Suecia; Eurostat: O84)")
                R.hogares(code, frac * 0.5, pre + "hogares, 50 % (Suecia; Eurostat)")
            else:
                quiere, clave_w, txt = {
                    "a": ({"G", "I"}, elec, "comercio, alojamiento y restaurantes; compras de electricidad"),
                    "c": ({"A03", "C10T12", "C19", "C20", "C21"}, elec, "pesca, alimentos y bebidas, refinación, química y farmacéutica; compras de electricidad"),
                    "d": ({"H49", "G", "C10T12"}, x, "transporte terrestre, comercio y alimentos; producción"),
                    "esp": ({"C22"}, x, "caucho y plástico (espumas de celda abierta: se emiten al fabricar); producción"),
                    "sol": ({"C241_2431", "C242_2432", "C25", "C26", "C27", "C28"}, x, "metalurgia, productos metálicos, electrónica y maquinaria; producción"),
                }[app]
                acts = _de(sec, quiere)
                if not acts:
                    raise ValueError(f"{pais} {anio} {code}: ninguna actividad para {APLIC[app]}")
                w = _poda(clave_w[acts]) if clave_w[acts].sum() > 0 else x[acts]
                R.asignar(code, list(w.index), w, frac=frac, regla=pre + f"{txt} ({NOTA})")
