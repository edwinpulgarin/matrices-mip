"""Correlativa oficial DANE (nomenclatura de actividades base 2015, 61 agrupaciones) → clase CIIU Rev. 4 A.C. → código MIP."""
import re
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
NOMEN = ROOT / "data" / "empleo" / "oficiales" / "DANE_nomenclatura-act-productos.xlsx"
ESTR = ROOT / "data" / "empleo" / "oficiales" / "DANE_Estructura-detallada-CIIU-4AC-2022.xlsx"
# código de la agrupación DANE (61) → código de la actividad en nuestra MIP
DANE_A_MIP = {"001 - 008, 013": "A0101-01", "003": "A0101-02", "009 - 012": "A0102", "014, 015": "A02", "016": "A03",
              "018, 021": "018", "023 - 025": "023", "028, 032, 035": "028", "030, 031": "030", "037, 038": "037",
              "043, 044": "043", "045 - 047": "045", "050, 051": "050", "053, 057": "053", "058 - 060": "058",
              "063, 064, 066": "063+064+066", "072, 074": "072", "078 - 080": "I", "081 - 084": "J", "085 - 088": "K",
              "090 - 093": "M", "094 - 097": "N", "098, 099": "O", "102, 103": "Q", "104 - 108": "R"}


def oficial() -> pd.DataFrame:
    """Una fila por (clase, agrupación DANE). parcial=True si la clase lleva «*» (se reparte entre agrupaciones)."""
    b = pd.read_excel(NOMEN, sheet_name=0, header=None, dtype=str).dropna(axis=1, how="all").iloc[:, 10:15]
    b.columns = ["cod", "nom", "clases", "grupos", "div"]
    filas, cod, nom = [], None, None
    for _, r in b.iloc[3:].iterrows():
        if isinstance(r.cod, str) and not r.cod.startswith("SECCI"):
            cod, nom = r.cod.strip(), str(r.nom).strip()
        if isinstance(r.clases, str) and cod:
            for c in re.findall(r"\d{4}\*?", r.clases):
                filas.append((c[:4], c.endswith("*"), cod, nom))
    d = pd.DataFrame(filas, columns=["clase", "parcial", "dane", "dane_nombre"]).drop_duplicates()
    d["mip"] = d.dane.map(lambda k: DANE_A_MIP.get(k, k))
    return d


def estructura() -> pd.DataFrame:
    e = pd.read_excel(ESTR, header=None, dtype=str).iloc[2:]
    e.columns = ["div", "grupo", "clase", "desc"]
    e["seccion"] = e["div"].where(e["div"].astype(str).str.startswith("SECCI")).ffill().str.replace("SECCIÓN ", "")
    e["division"] = e["div"].where(e["div"].astype(str).str.fullmatch(r"\d{2}")).ffill()
    return e[e.clase.notna()][["seccion", "division", "clase", "desc"]].assign(clase=lambda x: x.clase.str.strip())
