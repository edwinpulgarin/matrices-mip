"""
Brasil — emisiones de GEI por actividad de la MIP (67 actividades en 2010 y 2015; 68 en el resto) desde el inventario
oficial del MCTI.

 · Emisiones: «Estimativas Anuais de Emissões de Gases de Efeito Estufa no Brasil», 6ª edição (MCTI/SIRENE, 2022),
   anexo de tablas por subcategoría IPCC y por gas, 1990-2020 (`src/inventario_bra.py`, transcripción validada contra
   la jerarquía del propio cuadro). Gg de cada gas → Gg CO2eq con el PCG del AR5 (CH4 28, N2O 265, gases F del AR5),
   la misma métrica que los inventarios de los otros cuatro países. Sin el sector 4 (uso de la tierra).
 · Este módulo lee el inventario y define los grupos; las reglas de cada categoría están en
   `scripts/revision_correspondencia_bra.py`. Una categoría → una actividad: valor oficial, sin reparto. Una categoría →
   varias: la combustión se reparte con el CO2 que el Balanço Energético Nacional (EPE, oficial) atribuye a cada actividad
   (`scripts/ambiental_bra.py::combustion`).
 · Transporte carretero: dos fondos por combustible del BEN (gasolina y diésel), con hogares, transporte terrestre y
   flotas de comercio y servicios.
 · 1.A.1.c junta el autoconsumo de E&P, las coquerías (dentro de las siderúrgicas) y las carvoarias y destilerías
   (NIR 2024, §4.6 y §5.5.1.1): el CO2 de coquería es el del BEN en el sector energético por gas de coquería, coque,
   carbón y alquitrán → siderurgia (2491); el resto del CO2 → extracción de petróleo y gas (0680); el CH4+N2O (casi
   todo de quema de leña y bagazo) → producción forestal (0280, carbón vegetal) y biocombustibles (1992) por producción.
 · El inventario agrupa en 1.A.2.g («equipamentos de transporte») la maquinaria, la construcción, los vehículos fuera
   de ruta y otras industrias; y en 1.A.2.d la madera (NIR 2024, Quadro 4.2). El puente lo respeta.
 · 2021: el MCTI no publica todavía la serie por subcategoría para 2021 (la 6ª edição llega a 2020 y el NIR 2024 sólo
   trae años seleccionados por sector). No se genera vector: no hay dato oficial.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src import inventario_bra as ib

ANIOS = list(range(2010, 2021))
PCG = {"CO2": 1, "CH4": 28, "N2O": 265, "HFC-23": 12400, "HFC-32": 677, "HFC-125": 3170, "HFC-134a": 1300,
       "HFC-143a": 4800, "HFC-152a": 138, "HFC-227ea": 3350, "HFC-365mfc": 804, "CF4": 6630, "C2F6": 11100, "SF6": 23500}
META = {
    "Institución": "Ministério da Ciência, Tecnologia e Inovação — MCTI (SEPEF, Coordenação-Geral de Ciência do Clima e Sustentabilidade; SIRENE)",
    "Documento": "Estimativas Anuais de Emissões de Gases de Efeito Estufa no Brasil, 6ª edição (2022). Anexo: Tabelas 1-10 e 14-16",
    "URL": ib.URL,
    "Archivo en el repositorio": "data/ambiental/inventarios/bra/mcti_estimativas_anuais_6ed.pdf (transcripción: mcti_6ed_anexo_tabelas.csv)",
    "Unidades": "Gg de cada gas (como en el PDF). El puente convierte a Gg CO2eq con el PCG del AR5 (CH4 28, N2O 265, HFC/PFC/SF6 del AR5)",
    "Qué se muestra": "Las tablas del anexo tal como vienen: una fila por tabla, gas y categoría IPCC; una columna por año (1990-2020)",
    "Transcripción": "El PDF se leyó por coordenadas; cada categoría padre es igual a la suma de sus subcategorías en todos los años y gases (0 discrepancias)",
    "Contexto": "NIR 2024 (BTR1, 1990-2022): recalcula la serie pero sólo publica años seleccionados por sector; 2021 sin dato por subcategoría",
}

SERV = ["4500", "4580", "4680", "5280", "5500", "5600", "5800", "5980", "6100", "6280", "6480", "6800", "6980", "7180",
        "7380", "7700", "7880", "8000", "8400", "8591", "8592", "8691", "8692", "9080", "9480"]
FOOD = ["1091", "1092", "1093", "1100", "1200"]
COQUE = ["gas de ciudad y coquería", "coque de carbón", "carbón metalúrgico", "carbón vapor", "alcatrán"]
OUTRAS = ["2200", "2500", "2600", "2700", "2800", "2991", "2992", "3000", "3180", "3300", "4180"]

MAPA = [   # prefijo IPCC (el más largo gana) → (actividades | HOGARES | RUTA | None | EXCL, clave)
    ("1.A.1.a", ["3500"], "comb"), ("1.A.1.b", ["1991"], "comb"), ("1.A.1.c", "ESP_1A1c", None),
    ("1.A.2.a", ["2491"], "comb"), ("1.A.2.b", ["2492"], "comb"), ("1.A.2.c", ["2091", "2092", "2093", "2100"], "comb"),
    ("1.A.2.d", ["1600", "1700", "1800"], "comb"), ("1.A.2.e", FOOD, "comb"), ("1.A.2.f", ["2300"], "comb"),
    ("1.A.2.g", OUTRAS, "comb"), ("1.A.2.i", ["0580", "0791", "0792"], "comb"), ("1.A.2.l", ["1300", "1400", "1500"], "comb"),
    ("1.A.3.a", ["5100"], "comb"), ("1.A.3.b", "RUTA", None), ("1.A.3.c", ["4900"], "comb"), ("1.A.3.d", ["5000"], "comb"),
    ("1.A.3.e", ["4900"], "comb"), ("1.A.4.a", SERV, "comb"), ("1.A.4.b", "HOGARES", None),
    ("1.A.4.c", ["0191", "0192", "0280"], "comb"), ("1.A.5", None, None),
    ("1.B.1", ["0580"], "x"), ("1.B.2", ["0680"], "x"), ("1.C", ["0680"], "x"),
    ("2.A", ["2300"], "x"), ("2.B", ["2091"], "x"), ("2.C.1", ["2491"], "x"), ("2.C.2", ["2491"], "x"),
    ("2.C", ["2492"], "x"), ("2.D", "TODAS", "comb"), ("2.E", ["2600"], "x"), ("2.F", None, None),
    ("2.G", ["3500"], "x"), ("2.H", FOOD + ["1700"], "x"),
    ("3.A", ["0192"], "x"), ("3.B", ["0192"], "x"), ("3.C", ["0191"], "x"),
    ("3.D.1.b", ["0192"], "x"), ("3.D.1.c", ["0192"], "x"), ("3.D.1.d.viii", ["0192"], "x"), ("3.D.1", ["0191"], "x"),
    ("3.D.2.a.ii", ["0192"], "x"), ("3.D.2.a.iii", ["0192"], "x"), ("3.D.2.b.ii", ["0192"], "x"),
    ("3.D.2.b.iii", ["0192"], "x"), ("3.D.2.b.iv.8", ["0192"], "x"), ("3.D.2", ["0191"], "x"),
    ("3.F", ["0191"], "x"), ("3.G", ["0191"], "x"), ("3.H", ["0191"], "x"),
    ("5.D.2", FOOD + ["1700", "1992", "2091"], "x"), ("5", ["3680"], "x"),
]


def _regla(code: str):
    for p, g, k in sorted(MAPA, key=lambda t: -len(t[0])):
        if code == p or code.startswith(p + "."):
            return g, k
    raise KeyError(code)


def fuente_ancha() -> pd.DataFrame:
    d = ib.anexo()
    w = ib.ancho(d)
    pag = d.groupby(["tabela", "gas", "code"])["pagina_pdf"].min()
    w.insert(5, "página del PDF", [int(pag[(t, g, c)]) for t, g, c in zip(w.tabela, w.gas, w.code)])
    w.columns = [str(c) for c in w.columns]
    return w


def categorias(anio: int, W: pd.DataFrame) -> pd.DataFrame:
    """Categorías hoja con CO2, resto y total en Mt CO2eq (AR5) y las filas de la fuente que las forman."""
    codes = list(dict.fromkeys(W.code))
    hoja = [c for c in codes if not any(o.startswith(c + ".") for o in codes)]
    y = str(anio)
    reg = []
    for c in hoja:
        f = W[W.code == c]
        co2 = float(f.loc[f.gas == "CO2", y].sum()) / 1e3
        tot = float((f[y] * f.gas.map(PCG)).sum()) / 1e3
        ref = [(int(i), y, float(PCG[g])) for i, g in zip(f.index, f.gas)]
        reg.append((c, f.categoria.iloc[0], co2, tot, ref))
    return pd.DataFrame(reg, columns=["code", "categoria", "CO2", "total", "ref"])


def main() -> None:
    from ambiental_vectores import generar
    generar(["brasil"], [int(v) for v in sys.argv[1:]] or None)


if __name__ == "__main__":
    main()
