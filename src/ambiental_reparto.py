"""
Reparto trazable de un inventario oficial de GEI a las actividades de la MIP.

Cada script de país (scripts/ambiental_{arg,bra,col,mex,ury}.py) registra las categorías del inventario con su valor
oficial y la referencia a la celda de la fuente, y después dice a dónde va cada una: a una o varias actividades (con
qué pesos), a los hogares, a «no asignada» (sin actividad generadora única) o a «excluida» (uso de la tierra, fuera del
alcance). De ahí salen tres tablas que se escriben junto al vector y que el libro Excel muestra y verifica:

    completo_{pais}_{anio}.csv   vector por actividad (comb_CO2_Mt, comb_CH4N2O_Mt, no_comb_Mt, total_Mt)
    puente_{pais}_{anio}.csv     una fila por categoría: valor oficial = sectores + hogares + no asignada + excluida
    reparto_{pais}_{anio}.csv    una fila por categoría × actividad: el vector es la suma exacta de estas filas
    fuente_{pais}_{anio}.csv     la fuente oficial tal como se publica (filas del año), y las referencias a sus celdas
    ficha_{pais}_{anio}.csv      una fila por categoría: grado de confianza y justificación con su fuente (ambiental_vectores.py)

Unidades internas: Mt CO2eq (PCG del AR5). El libro las muestra en Gg.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

PARTES = ("comb_CO2_Mt", "comb_CH4N2O_Mt", "no_comb_Mt")
DATOS = Path(__file__).resolve().parents[1] / "data" / "ambiental"


@dataclass
class _Cat:
    code: str
    nombre: str
    partes: dict
    ref: list                      # [(fila de la fuente, columna de la fuente, factor a Gg CO2eq)]
    asignado: dict = field(default_factory=lambda: {p: 0.0 for p in PARTES})   # fracción repartida de cada parte (cierra en 1)
    destinos: dict = field(default_factory=lambda: {"sectores": 0.0, "hogares": 0.0, "no_asignada": 0.0,
                                                    "excluida": 0.0})
    reglas: list = field(default_factory=list)

    @property
    def total(self) -> float:
        return float(sum(self.partes.values()))


class Reparto:
    def __init__(self, keys: list[str], nombres: dict):
        self.keys = list(keys)
        self.nombres = nombres
        self.cats: dict[str, _Cat] = {}
        self.filas: list[tuple] = []

    # ─────────────────────────────── registro ───────────────────────────────
    def categoria(self, code: str, nombre: str, partes: dict, ref=None) -> None:
        """`partes`: Mt por columna de PARTES. `ref`: celdas de la fuente que dan el valor (ver fuente_csv)."""
        if code in self.cats:
            raise ValueError(f"categoría repetida: {code}")
        self.cats[code] = _Cat(code, nombre, {p: float(partes.get(p, 0.0)) for p in PARTES}, list(ref or []))

    def asignar(self, code: str, acts: list[str], w: pd.Series | None = None, frac: float = 1.0,
                regla: str = "", solo: tuple | None = None) -> None:
        """Lleva `frac` de la categoría a `acts`, en proporción a `w` (o directo si es una sola actividad).
        `solo`: partes a las que se aplica (por defecto, todas): p. ej. el CO2 a una actividad y el CH4+N2O a otra."""
        c = self.cats[code]
        partes = tuple(solo or PARTES)
        acts = list(acts)
        falt = [a for a in acts if a not in self.keys]
        if falt:
            raise KeyError(f"{code}: actividades fuera de la MIP {falt[:3]}")
        if len(acts) == 1:
            p = pd.Series(1.0, index=acts)
            regla = regla or "directo (una actividad)"
        else:
            w = (w if w is not None else pd.Series(1.0, index=acts)).reindex(acts).fillna(0.0).clip(lower=0)
            if w.sum() <= 0:
                raise ValueError(f"{code}: pesos nulos para {acts[:3]}")
            p = w / w.sum()
        for a, s in p.items():
            if s <= 0:
                continue
            self.filas.append((code, c.nombre, a, self.nombres.get(a, a), regla, frac * s,
                               *[c.partes[k] * frac * s if k in partes else 0.0 for k in PARTES]))
        self._marcar(c, "sectores", frac, partes)
        que = "" if solo is None else f"[{'+'.join(k.replace('_Mt', '') for k in partes)}] "
        c.reglas.append(f"{que}{frac:.1%} → {self._grupo(acts)} · {regla}" if frac < 1 else f"{que}{self._grupo(acts)} · {regla}")

    def _marcar(self, c: _Cat, destino: str, frac: float, partes=PARTES) -> None:
        for k in partes:
            c.asignado[k] += frac
            c.destinos[destino] += frac * c.partes[k]

    def hogares(self, code: str, frac: float = 1.0, regla: str = "combustión directa de los hogares") -> None:
        c = self.cats[code]
        self.filas.append((code, c.nombre, "HOGARES", "Hogares", regla, frac, *[c.partes[k] * frac for k in PARTES]))
        self._marcar(c, "hogares", frac)
        c.reglas.append(f"{frac:.1%} → hogares · {regla}" if frac < 1 else f"hogares · {regla}")

    def no_asignada(self, code: str, motivo: str, frac: float = 1.0) -> None:
        c = self.cats[code]
        self._marcar(c, "no_asignada", frac)
        c.reglas.append(f"no asignada · {motivo}")

    def excluida(self, code: str, motivo: str) -> None:
        c = self.cats[code]
        self._marcar(c, "excluida", 1.0)
        c.reglas.append(f"excluida · {motivo}")

    def _grupo(self, acts) -> str:
        return acts[0] if len(acts) == 1 else f"{len(acts)} actividades ({', '.join(acts[:3])}{'…' if len(acts) > 3 else ''})"

    # ─────────────────────────────── salidas ───────────────────────────────
    def verificar(self) -> None:
        malas = {k: c.asignado for k, c in self.cats.items()
                 if any(abs(c.asignado[p] - 1.0) > 1e-9 and c.partes[p] != 0 for p in PARTES)}
        if malas:
            raise AssertionError(f"categorías repartidas de forma incompleta o doble: {list(malas.items())[:5]}")

    def reparto(self) -> pd.DataFrame:
        return pd.DataFrame(self.filas, columns=["code", "categoria", "codigo_mip", "actividad", "regla", "peso",
                                                 *PARTES])

    def vector(self) -> pd.DataFrame:
        self.verificar()
        r = self.reparto()
        v = r.groupby("codigo_mip")[list(PARTES)].sum().reindex(self.keys + ["HOGARES"]).fillna(0.0)
        v["total_Mt"] = v[list(PARTES)].sum(axis=1)
        return v

    def puente(self) -> pd.DataFrame:
        self.verificar()
        filas = []
        for c in self.cats.values():
            filas.append((c.code, c.nombre, *[c.partes[k] for k in PARTES], c.total, c.destinos["sectores"],
                          c.destinos["hogares"], c.destinos["no_asignada"], c.destinos["excluida"],
                          " | ".join(c.reglas), repr(c.ref)))
        return pd.DataFrame(filas, columns=["code", "categoria", *PARTES, "total_Mt", "sectores_Mt", "hogares_Mt",
                                            "no_asignada_Mt", "excluida_Mt", "regla", "ref"])

    def totales(self) -> dict:
        p = self.puente()
        return {k: float(p[f"{k}_Mt"].sum()) for k in ("total", "sectores", "hogares", "no_asignada", "excluida")}

    def guardar(self, pais: str, anio: int, fuente: pd.DataFrame, meta: dict, n_redondeo: int = 9) -> pd.DataFrame:
        """Escribe vector, puente, reparto y fuente. `fuente`: la tabla oficial tal cual (filas del año);
        `meta`: institución, documento, url, archivo, unidad… (va arriba de la pestaña de la fuente)."""
        v = self.vector().round(n_redondeo)
        v["total_Mt"] = v[list(PARTES)].sum(axis=1).round(n_redondeo)       # = suma exacta de las partes (fórmula del libro)
        v.insert(0, "actividad", pd.Series({k: str(self.nombres.get(k, k)).replace("\n", " ")[:80] for k in self.keys})
                 .reindex(v.index).fillna("Hogares"))
        t = self.totales()
        v.loc["NO_ASIGNADA"] = ["Sin actividad generadora única (ver puente)", 0.0, 0.0, round(t["no_asignada"], n_redondeo),
                                round(t["no_asignada"], n_redondeo)]
        v.index.name = "codigo"
        v.to_csv(DATOS / f"completo_{pais}_{anio}.csv", encoding="utf-8")
        self.puente().to_csv(DATOS / "trazas" / f"puente_{pais}_{anio}.csv", index=False, encoding="utf-8")
        self.reparto().to_csv(DATOS / "trazas" / f"reparto_{pais}_{anio}.csv", index=False, encoding="utf-8")
        fuente.to_csv(DATOS / "trazas" / f"fuente_{pais}_{anio}.csv", index=False, encoding="utf-8")
        pd.Series(meta).to_csv(DATOS / "trazas" / f"fuente_meta_{pais}_{anio}.csv", header=["valor"], encoding="utf-8")
        return v


def leer_trazas(pais: str, anio: int) -> dict | None:
    d = DATOS / "trazas"
    f = d / f"puente_{pais}_{anio}.csv"
    if not f.exists():
        return None
    import ast
    p = pd.read_csv(f, dtype={"code": str}, keep_default_na=False)
    p["ref"] = p["ref"].map(ast.literal_eval)
    ff = d / f"ficha_{pais}_{anio}.csv"
    fichas = pd.read_csv(ff, dtype=str, keep_default_na=False).set_index("code") if ff.exists() else None
    return {
        "fichas": fichas,
        "puente": p,
        "reparto": pd.read_csv(d / f"reparto_{pais}_{anio}.csv", dtype={"code": str, "codigo_mip": str},
                               keep_default_na=False),
        "fuente": pd.read_csv(d / f"fuente_{pais}_{anio}.csv", dtype=str, keep_default_na=False),
        "meta": pd.read_csv(d / f"fuente_meta_{pais}_{anio}.csv", index_col=0, keep_default_na=False)["valor"].to_dict(),
    }
