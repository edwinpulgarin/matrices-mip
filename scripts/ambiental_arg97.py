"""
Argentina 1997 — emisiones de GEI por rama de la MIP oficial del INDEC (124 ramas) desde el inventario oficial.

Mismo inventario que `ambiental_arg.py`; cambia la clasificación de la MIP, que en 1997 es la de la matriz simétrica
publicada por el INDEC (no hay COU). Las reglas de cada categoría están en `revision_correspondencia_arg.py::calcular97`:

 · grupos de ramas por código de la MIP 1997;
 · combustión repartida dentro de cada grupo por las compras de combustibles en la MIP doméstica (ramas 12 petróleo,
   gas y carbón; 48 refinación; 94 gas), como en México;
 · ganado (3A, 3B y suelos por deposición de estiércol) por la especie del código IPCC: porcinos y aves → rama 7
   (producción de granja); bovinos, ovinos, caprinos, equinos y camélidos → rama 6 (cría de ganado);
 · carretero: dos fondos por combustible, con consumo final de la rama 48, transporte terrestre y flotas.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


ANIO = 1997
r_ = lambda a, b: [str(i) for i in range(a, b + 1)]
G = {
    # arroz = cultivo de cereales (1); los servicios agropecuarios (8) no tienen el proceso agrícola
    "CULT": r_(1, 5), "ARROZ": ["1"], "CRIA": ["6", "7"], "AGRO": r_(1, 11), "CARBON": ["12"], "OILGAS": ["12"],
    "MINERIA": ["13", "14"], "FOOD": r_(15, 31), "TEXT": r_(32, 39), "WOOD": ["40", "41"], "PAPER": r_(42, 47),
    "PULP": ["42"], "REFIN": ["48"], "CHEM": r_(49, 56), "ABONOS": ["50"], "PLASTPRIM": ["51"], "MINNM": r_(60, 64),
    "STEEL": ["65", "67"], "STEEL_BAS": ["65"], "NONFE": ["66"], "TEQ": r_(86, 90),
    "MANUF": [c for c in r_(15, 92) if c != "48"], "ELEC": ["93"], "GASDIST": ["94"], "CONSTR": ["96"],
    "RAIL": ["101", "102"], "ROAD": ["101", "102"], "PIPE": ["103"], "WATER": ["104"], "AIR": ["105"],
    "WASTE": ["120"], "SERV": ["95"] + r_(97, 100) + r_(106, 124),
}
G["INDUSTRIA"] = G["MANUF"] + G["MINERIA"] + G["CARBON"] + G["CONSTR"]
G["TODAS"] = r_(1, 124)
COMB = ["12", "48", "94"]
# especie en el código IPCC del INGEI: 1 bovinos, 2 ovinos, 3 porcinos, 4a búfalos, 4b camélidos, 4d caprinos,
# 4e caballos, 4f mulas, 4g aves. Porcinos y aves → producción de granja (7); el resto → cría de ganado (6).
_ESPECIE = re.compile(r"^3(?:A|B|D1c|D1bi|D2aiii|D2biii|D2aii|D2bii)([1-4])([a-h]?)")


def _rama_ganado(code: str) -> str | None:
    if code.startswith("3B5"):
        return "7" if code.startswith("3B5h") else "6"
    m = _ESPECIE.match(code)
    if not m:
        return None
    sp, sub = m.groups()
    return "7" if sp == "3" or (sp == "4" and sub == "g") else "6"


def main() -> None:
    from ambiental_vectores import generar
    generar(["argentina"], [ANIO])


if __name__ == "__main__":
    main()
