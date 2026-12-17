"""
Controles de la correspondencia inventario ↔ MIP sobre los vectores y trazas vigentes (data/ambiental/).

    py -3 tests/test_correspondencia.py

Cada país-año debe cumplir: el vector es la suma del reparto; cada categoría cierra con su valor oficial; ninguna fila en cero
ni peso negativo; toda categoría con emisión tiene confianza y justificación; lo no asignado lleva confianza N. Además, reglas
concretas que ya fallaron alguna vez: no pueden volver.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pandas as pd

D = Path(__file__).resolve().parents[1] / "data" / "ambiental"
PARTES = ["comb_CO2_Mt", "comb_CH4N2O_Mt", "no_comb_Mt"]
ESPERADOS = 35


def leer(pais: str, anio: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    t = D / "trazas"
    v = pd.read_csv(D / f"completo_{pais}_{anio}.csv", dtype={"codigo": str}, keep_default_na=False).set_index("codigo")
    p = pd.read_csv(t / f"puente_{pais}_{anio}.csv", dtype={"code": str}, keep_default_na=False).set_index("code")
    r = pd.read_csv(t / f"reparto_{pais}_{anio}.csv", dtype={"code": str, "codigo_mip": str}, keep_default_na=False)
    f = pd.read_csv(t / f"ficha_{pais}_{anio}.csv", dtype=str, keep_default_na=False).set_index("code")
    return v, p, r, f


def casos() -> list[tuple[str, int]]:
    c = [re.match(r"completo_(\w+)_(\d{4})", x.stem).groups() for x in D.glob("completo_*_*.csv")]
    return sorted((p, int(a)) for p, a in c)


def test_estructura() -> None:
    cs = casos()
    assert len(cs) == ESPERADOS, len(cs)
    for pais, anio in cs:
        v, p, r, f = leer(pais, anio)
        et = f"{pais} {anio}"
        r["mt"] = r[PARTES].sum(axis=1)
        # el vector es la suma del reparto
        s = r.groupby("codigo_mip").mt.sum()
        dif = (v.drop(index="NO_ASIGNADA").total_Mt - s.reindex(v.index.drop("NO_ASIGNADA")).fillna(0.0)).abs().max()
        assert dif < 1e-6, (et, "vector ≠ reparto", dif)
        # cierre de cada categoría
        c = (p.total_Mt - p.sectores_Mt - p.hogares_Mt - p.no_asignada_Mt - p.excluida_Mt).abs().max()
        assert c < 1e-9, (et, "categoría sin cerrar", c)
        g = r.groupby("code").mt.sum().reindex(p.index).fillna(0.0)
        assert (g - p.sectores_Mt - p.hogares_Mt).abs().max() < 1e-9, (et, "puente ≠ reparto")
        # sin filas en cero ni pesos negativos
        assert (r.mt.abs() > 1e-12).all(), (et, "fila en cero")
        assert (r.peso >= 0).all(), (et, "peso negativo")
        # fichas
        con = p.total_Mt.abs() > 1e-12
        assert set(p.index) == set(f.index), (et, "fichas ≠ categorías")
        assert (f.loc[p.index[con], "justificacion"].str.len() > 0).all(), (et, "categoría sin justificación")
        assert f.loc[p.index[con], "confianza"].isin(list("ABCNE")).all(), (et, "confianza inválida")
        na = con & ((p.no_asignada_Mt - p.total_Mt).abs() < 1e-9)
        assert (f.loc[p.index[na], "confianza"] == "N").all(), (et, "no asignada sin confianza N")
        # las referencias a la fuente siguen siendo interpretables
        for x in p.ref:
            ast.literal_eval(x)


def _destino(r: pd.DataFrame, code: str) -> pd.Series:
    g = r[r.code == code].copy()
    g["mt"] = g[PARTES].sum(axis=1)
    return g.groupby("codigo_mip").mt.sum() / g.mt.sum()


def test_errores_corregidos() -> None:
    # México: el cemento está en 1A2i; los rellenos, en 5622; no se reparte acero entre más ramas
    _, _, r, _ = leer("mexico", 2018)
    assert "3273" in _destino(r, "1A2i").index
    assert list(_destino(r, "4A1").index) == ["5622"]
    assert list(_destino(r, "1A2a").index) == ["3311"]
    assert "5311" not in _destino(r, "1A3b").index, "rentas inmobiliarias no operan flotas"

    # Colombia: la clase de vehículo manda; quema abierta a hogares
    _, _, r, _ = leer("colombia", 2018)
    for c in ("1.A.3.b.iii.1", "1.A.3.b.iii.3", "1.A.3.b.i.2"):
        assert list(_destino(r, c).index) == ["072"], c
    assert "072" not in _destino(r, "1.A.3.b.i.1").index
    assert "HOGARES" not in _destino(r, "1.A.3.b.iii.2").index
    assert list(_destino(r, "5.C.2.a" if (r.code == "5.C.2.a").any() else r[r.code.str.startswith("5.C.2")].code.iloc[0]).index) == ["HOGARES"]

    # Argentina: gas: los filtros por nombre no atrapan gases comprimidos; distribución ≠ transporte
    v, _, r, _ = leer("argentina", 2018)
    d = _destino(r, "1B2bv")
    assert len(d) == 1 and d.index[0] != "2411", d
    assert not (set(_destino(r, "1B2biv").index) & set(d.index))
    assert not (set(_destino(r, "1A3ei").index) & set(d.index))

    # Uruguay: la lechería recibe el metano lechero del inventario (≈5 %), no 35 %
    _, _, r, _ = leer("uruguay", 2017)
    e = _destino(r, "3.A.1")
    n = pd.read_csv(D / "completo_uruguay_2017.csv").set_index("codigo").actividad
    leche = [k for k in e.index if str(n[k]).lower().startswith("producción de leche") or str(n[k]).lower().startswith("produccion de leche")]
    assert leche and 0.03 < e[leche].sum() < 0.08, e

    # Brasil: construcción ya no queda en cero; aguas industriales sólo en las ramas del MCTI
    v, _, r, _ = leer("brasil", 2018)
    assert v.loc["4180", "total_Mt"] > 0
    assert set(_destino(r, "5.D.2").index) == {"1091", "1100", "1700"}

    # Auditoría 2026-11-16
    # Brasil 2010 y 2015: hogares e industrias con la misma base de precios (antes hogares a básicos, industrias a comprador)
    for y in (2010, 2015):
        _, p, _, _ = leer("brasil", y)
        s = p.loc["1.A.3.b", "hogares_Mt"] / p.loc["1.A.3.b", "total_Mt"]
        assert s > 0.345, (y, s)
    # Argentina: 1A2giv es la división 20 (sin muebles); 1A2gii, divisiones 34-35 (sin alquiler de equipo de transporte)
    for y in (1997, 2004, 2018):
        v, _, r, _ = leer("argentina", y)
        nombres = v.actividad.str.lower()
        assert not any("mueble" in nombres.get(k, "") for k in _destino(r, "1A2giv").index), y
        if (r.code == "1A2gii").any():
            assert not any(nombres.get(k, "").startswith("alquiler") for k in _destino(r, "1A2gii").index), y
    # Colombia: aguas residuales de textiles a la industria textil
    _, _, r, _ = leer("colombia", 2018)
    assert list(_destino(r, "5.D.2.v").index) == ["037"]

    # Relevancia (pedido del equipo, 2026-11-16): cada pareja dentro de la lista cerrada de su categoría
    sys.path.insert(0, str(D.parents[1]))
    from src import ambiental_relevancia as rel
    for pais, anio in casos():
        _, _, r, _ = leer(pais, anio)
        for c, a, n in r[r.codigo_mip != "HOGARES"][["code", "codigo_mip", "actividad"]].drop_duplicates().itertuples(index=False):
            ok = rel.lista(pais, c)
            sec = rel.sector(pais, anio, a, n)
            assert ok is None or (sec & ok) or rel.es_excepcion(pais, c, sec), (pais, anio, c, a, n)
    # Argentina: arroz al cultivo de cereales (1997) y nada del proceso agrícola a servicios agropecuarios
    v, _, r, _ = leer("argentina", 1997)
    assert list(_destino(r, "3C").index) == ["1"]
    for y in (1997, 2004):
        v, _, r, _ = leer("argentina", y)
        agro = r[r.code.str.match(r"^3[CDFH]")]
        assert not agro.actividad.str.lower().str.contains("servicios agr").any(), y
    # Argentina (2026-12-17): las fugas tras el medidor son de los usuarios del gas; el filtro no puede dejarlas en la refinería
    for y in (1997, 2004, 2018, 2022):
        _, _, r, _ = leer("argentina", y)
        for c in r[r.code.str.startswith("1B2bvi")].code.unique():
            d = _destino(r, c).drop("HOGARES", errors="ignore")
            assert len(d) >= 20, (y, c, len(d))
    # Cierre (2026-11-27): la cera de parafina va a hogares (velas, IPCC 2006 Vol. 3 §5.3.2.2)
    _, p, _, f = leer("uruguay", 2017)
    assert abs(p.loc["2.D.2", "hogares_Mt"] - p.loc["2.D.2", "total_Mt"]) < 1e-12 and f.loc["2.D.2", "confianza"] == "C"
    # Cierre: ninguna categoría queda sin asignar en ningún país-año (sólo el uso de la tierra queda excluido)
    for pais, anio in casos():
        _, p, _, f = leer(pais, anio)
        assert p["no_asignada_Mt"].abs().max() < 1e-9, (pais, anio)
        assert not (f["confianza"] == "N").any(), (pais, anio)


if __name__ == "__main__":
    test_estructura()
    test_errores_corregidos()
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"OK: {ESPERADOS} país-año y reglas corregidas")
