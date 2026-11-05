"""
Correspondencia inventario ↔ MIP: piezas comunes a los cinco países.

Las comparaciones «antes y después» leen la entrega del 23 de octubre de 2026, guardada en `data/ambiental/_anteriores/`.

Reglas comunes:
 · El total de cada categoría es siempre el del inventario: los balances y la MIP sólo reparten DENTRO de una categoría.
 · Sin evidencia de quién emite → «No asignada». Se conoce el grupo pero no el reparto → clave y confianza C.
 · Ninguna fila con cero: una categoría sin emisión no genera asociación con ninguna rama.
 · Las claves de compras se podan al 98 %: no se reparten centésimas de Gg a ramas donde no hay contenido físico.

Confianza:  A dato directo o rama única por definición · B fuente oficial con un supuesto menor o año vecino ·
            C grupo conocido, reparto por clave · N no asignada por falta de evidencia.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src.ambiental_reparto import PARTES, Reparto  # noqa: E402

SALIDA = ROOT / "reports" / "revision_correspondencia"
VIGENTE = ROOT / "data" / "ambiental" / "trazas"
TRAZAS = ROOT / "data" / "ambiental" / "_anteriores" / "entrega_2026-10-23" / "trazas"     # lo entregado antes de la revisión

# kg de DQO por tonelada de producto = W (m³/t) × DQO (kg/m³): IPCC 2006, Vol. 5, Cap. 6, Cuadro 6.9.
# Donde el cuadro no da W se usa 7 m³/t (valor de lácteos). La producción en valor se usa como aproximación de las toneladas.
DQO_IPCC = {"alcohol": 24 * 11, "cerveza": 6.3 * 2.9, "cafe": 7 * 9, "lacteos": 7 * 2.7, "pescado": 13 * 2.5, "carne": 13 * 4.1,
            "org": 67 * 3, "refino": 0.6 * 1, "plastico": 0.6 * 3.7, "pulpa": 162 * 9, "jabon": 7 * 0.85, "almidon": 9 * 10,
            "azucar": 9 * 3.2, "aceites": 3.1 * 0.85, "jugos": 20 * 5, "vino": 23 * 1.5}


def poda(w: pd.Series, cubre: float = 0.98) -> pd.Series:
    """Ramas mínimas que cubren `cubre` de la clave."""
    w = w[w > 0].sort_values(ascending=False)
    if w.empty:
        return w
    n = int((w.cumsum() / w.sum() < cubre).sum()) + 1
    return w.iloc[:n]


def fondos_ruta(g_co2: float, d_co2: float, h: float, gas_ruta: pd.Series, die_ruta: pd.Series, flota_g: pd.Series,
                flota_d: pd.Series, h_d: float = 0.0) -> dict:
    """Autotransporte por dos fondos de combustible (mismo método que México 2018).

    Gasolina: hogares + ramas de pasajeros/taxi + flotas propias. Diésel: carga y pasajeros + flotas propias.
    El CO2 de cada combustible (balance energético) se reparte dentro de su fondo por el valor comprado de ese combustible:
    así no se mezclan precios entre combustibles ni se manda diésel de carga a los hogares.
    Devuelve la participación de hogares y los pesos por rama, sobre el total de autotransporte."""
    tot = g_co2 + d_co2
    fg = h + gas_ruta.sum() + flota_g.sum()
    fd = die_ruta.sum() + flota_d.sum() + h_d
    s_g, s_d = g_co2 / tot, d_co2 / tot
    w = pd.Series(dtype=float)
    for serie, s, f in ((gas_ruta, s_g, fg), (flota_g, s_g, fg), (die_ruta, s_d, fd), (flota_d, s_d, fd)):
        if len(serie) and f > 0:
            w = w.add(serie * s / f, fill_value=0.0)
    sin_flota_d = h_d / (die_ruta.sum() + h_d) if die_ruta.sum() + h_d > 0 else 0.0
    return dict(s_hog=s_g * h / fg + (s_d * h_d / fd if fd > 0 else 0.0), w=w, precio_g=fg / g_co2,
                precio_d=fd / d_co2 if d_co2 else np.nan,
                s_hog_sin_flotas=s_g * h / (h + gas_ruta.sum()) + s_d * sin_flota_d)


def antes(pais: str, anio: int) -> pd.DataFrame:
    r = pd.read_csv(TRAZAS / f"reparto_{pais}_{anio}.csv", dtype={"code": str, "codigo_mip": str}, keep_default_na=False)
    r["mt"] = r[list(PARTES)].astype(float).sum(axis=1)
    return r


def estado(pais: str, anio: int, R: Reparto) -> pd.DataFrame:
    """Compara, categoría por categoría, el destino de la entrega anterior y el vigente. Una fila por categoría."""
    a = antes(pais, anio)
    pa = pd.read_csv(TRAZAS / f"puente_{pais}_{anio}.csv", dtype={"code": str}, keep_default_na=False).set_index("code")
    n = R.reparto()
    n["mt"] = n[list(PARTES)].sum(axis=1)
    pn = R.puente().set_index("code")
    filas = []
    for code in pn.index:
        t = float(pn.loc[code, "total_Mt"])
        ga = a[a.code == code].groupby("codigo_mip").mt.sum()
        ga = ga[ga.abs() > 1e-12]
        gn = n[n.code == code].groupby("codigo_mip").mt.sum()
        gn = gn[gn.abs() > 1e-12]
        na_a = float(pa.loc[code, "no_asignada_Mt"]) if code in pa.index else 0.0
        na_n = float(pn.loc[code, "no_asignada_Mt"])
        exc = float(pn.loc[code, "excluida_Mt"])
        if abs(t) < 1e-12:
            est = "Sin emisión"
        elif abs(exc - t) < 1e-9:
            est = "Fuera del alcance"
        else:
            dif = (ga.reindex(ga.index.union(gn.index)).fillna(0) - gn.reindex(ga.index.union(gn.index)).fillna(0)).abs().sum() + abs(na_a - na_n)
            if abs(na_n - t) < 1e-9:
                est = "No asignada" if dif > 1e-6 * max(abs(t), 1e-9) else "No asignada (ya estaba)"
            else:
                est = "Corregida" if dif > 1e-3 * abs(t) else "Confirmada"
        filas.append(dict(pais=pais, anio=anio, code=code, categoria=pn.loc[code, "categoria"], total_Gg=t * 1e3, estado=est,
                          ramas_antes=len(ga), ramas_ahora=len(gn), hogares_Gg=float(pn.loc[code, "hogares_Mt"]) * 1e3,
                          no_asignada_Gg=na_n * 1e3,
                          destinos="; ".join(f"{k} {v / gn.sum():.0%}" for k, v in gn.sort_values(ascending=False).head(6).items()) if len(gn) else "",
                          regla=pn.loc[code, "regla"]))
    return pd.DataFrame(filas)


def controles(pais: str, anio: int, R: Reparto, total_inventario: float) -> dict:
    """Controles nuevos: cierre con el inventario, sin filas cero, sin pesos negativos."""
    t = R.totales()
    n = R.reparto()
    n["mt"] = n[list(PARTES)].sum(axis=1)
    return dict(pais=pais, anio=anio, inventario_Mt=total_inventario, sectores_Mt=t["sectores"], hogares_Mt=t["hogares"],
                no_asignada_Mt=t["no_asignada"], excluida_Mt=t["excluida"],
                cierre_Mt=t["sectores"] + t["hogares"] + t["no_asignada"] + t["excluida"] - total_inventario,
                filas=len(n), filas_cero=int((n.mt.abs() < 1e-12).sum()), pesos_negativos=int((n.peso < 0).sum()))


def cambios(pais: str, anio: int, R: Reparto, n: int = 14) -> pd.DataFrame:
    a = antes(pais, anio).groupby("codigo_mip").mt.sum()
    b = R.reparto()
    b["mt"] = b[list(PARTES)].sum(axis=1)
    b = b.groupby("codigo_mip").mt.sum()
    d = pd.DataFrame({"antes": a, "ahora": b}).fillna(0.0)
    d["dif"] = d.ahora - d.antes
    d["nombre"] = pd.Series({k: str(v)[:42] for k, v in R.nombres.items()})
    return d.reindex(d.dif.abs().sort_values(ascending=False).index).head(n).round(3)


def _norm(s) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


# Rama (por nombre normalizado) → industria del Cuadro 6.9 del IPCC. El orden importa: gana la primera que coincide.
_DQO_NOMBRE = [
    (r"destil|alcohol", "alcohol"), (r"cerveza|malta", "cerveza"), (r"vino", "vino"), (r"lact|leche", "lacteos"),
    (r"carne|chacin|frigor", "carne"), (r"pescado", "pescado"), (r"aceites|grasas", "aceites"), (r"azucar", "azucar"),
    (r"moliner|almidon", "almidon"), (r"frutas|hortaliza|legumbres", "jugos"), (r"cafe", "cafe"),
    (r"papel|pasta de|celulosa", "pulpa"), (r"sustancias quimicas basicas|gases comprimidos|quimica basica", "org"),
    (r"plasticos en formas primarias|materias primas plasticas", "plastico"), (r"jabon|limpieza", "jabon"),
]


def dqo_nombre(nombre: str) -> float:
    """kg de DQO por tonelada según el nombre de la rama; 0 si el Cuadro 6.9 no la incluye."""
    import re
    n = re.split(r"[.;]", _norm(nombre))[0]                     # sólo la primera actividad del rótulo
    for p, k in _DQO_NOMBRE:
        if re.search(p, n):
            return DQO_IPCC[k]
    return 0.0


def multiplicadores(Z: pd.DataFrame, x: pd.Series, e: pd.Series) -> pd.Series:
    keys = list(x.index)
    Zv = Z.reindex(index=keys, columns=keys).fillna(0.0).astype(float).values
    xv = x.astype(float).values
    xi = np.divide(1.0, xv, out=np.zeros_like(xv), where=xv > 0)
    L = np.linalg.inv(np.eye(len(keys)) - Zv * xi)
    return pd.Series((e.reindex(keys).fillna(0.0).values * xi) @ L, index=keys)
