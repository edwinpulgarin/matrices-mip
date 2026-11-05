"""
Brasil — inventario oficial de GEI del MCTI: «Estimativas Anuais de Emissões de Gases de Efeito Estufa no Brasil»,
6ª edição (MCTI/SIRENE, 2022), anexo de tablas por subcategoría IPCC 2006 y por gas, 1990-2020, en Gg de cada gas.

    data/ambiental/inventarios/bra/mcti_estimativas_anuais_6ed.pdf      (fuente, tal como se publica)
    data/ambiental/inventarios/bra/mcti_6ed_anexo_tabelas.csv            (las tablas 1-10 y 14-16 transcritas)

El PDF no trae las tablas como objetos: se leen por coordenadas. Cada fila numérica se asigna al último código IPCC
que está a su altura o por encima (las celdas de etiqueta son altas y el número va arriba). La transcripción se
valida con la jerarquía del propio cuadro: cada categoría tiene que ser la suma de sus subcategorías, en cada año y gas.

Unidades: el PDF usa punto de miles y coma decimal («11.102,2» = 11102.2 Gg).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "data" / "ambiental" / "inventarios" / "bra" / "mcti_estimativas_anuais_6ed.pdf"
CSV = ROOT / "data" / "ambiental" / "inventarios" / "bra" / "mcti_6ed_anexo_tabelas.csv"
URL = ("https://www.gov.br/mcti/pt-br/acompanhe-o-mcti/sirene/publicacoes/estimativas-anuais-de-emissoes-gee/"
       "arquivos/6a-ed-estimativas-anuais.pdf")

# tabla del anexo → gas (la 7 trae varios gases fluorados, cada uno en su fila)
GAS = {1: "CO2", 2: "CH4", 3: "N2O", 4: "CO2", 5: "CH4", 6: "N2O", 7: "F", 8: "CO2", 9: "CH4", 10: "N2O",
       14: "CO2", 15: "CH4", 16: "N2O"}
SECTOR = {1: "Energia", 2: "Energia", 3: "Energia", 4: "IPPU", 5: "IPPU", 6: "IPPU", 7: "IPPU", 8: "Agropecuária",
          9: "Agropecuária", 10: "Agropecuária", 14: "Resíduos", 15: "Resíduos", 16: "Resíduos"}
_CODE = re.compile(r"(?<![\w.])(\d)\s?\.\s?(?:([A-Z])\s?\.\s?(?:(\d{1,2})\s?\.\s?(?:([a-zA-Z])\s?\.\s?(?:([ivx]+)\s?\.\s?"
                   r"(?:(\d)\s?\.\s?(?:([a-z])\s?\.)?)?)?)?)?)?")
_NUM = re.compile(r"^(-|\d{1,3}(\.\d{3})*(,\d+)?|\d+,\d+)$")
_GASW = re.compile(r"^(HFC-\w+|CF|C|SF)$")


def _num(t: str) -> float:
    return 0.0 if t == "-" else float(t.replace(".", "").replace(",", "."))


def _lineas(ws):
    L: dict[float, list] = {}
    for w in sorted(ws, key=lambda w: w["top"]):
        k = next((k for k in L if abs(k - w["top"]) <= 2.2), None)
        L.setdefault(w["top"] if k is None else k, []).append(w)
    return sorted((k, sorted(v, key=lambda w: w["x0"])) for k, v in L.items())


def _gas_f(ws, k_txt: str) -> str:
    """Nombre del gas fluorado de la tabla 7 (CF4 y C2F6 vienen con el subíndice en otra palabra)."""
    t = k_txt
    return {"CF": "CF4", "C": "C2F6", "SF": "SF6"}.get(t, t)


def transcribir() -> pd.DataFrame:
    """Lee el PDF y devuelve el anexo en formato largo: tabla, sector, gas, code, categoria, anio, Gg."""
    import pdfplumber

    reg = []
    tab = None
    with pdfplumber.open(PDF) as pdf:
        for pi, p in enumerate(pdf.pages):
            txt = p.extract_text() or ""
            m = re.search(r"Tabela (\d+)\s*[-–]", txt)
            if m:
                tab = int(m.group(1))
            if tab not in GAS:
                continue
            words = p.extract_words(x_tolerance=1.5)
            yrs = [w for w in words if re.fullmatch(r"(19|20)\d\d", w["text"])]
            if len(yrs) < 10:
                continue
            ytop = min(w["top"] for w in yrs)
            hdr = sorted([w for w in yrs if abs(w["top"] - ytop) < 3], key=lambda w: w["x0"])
            anios = [int(w["text"]) for w in hdr]
            xnum = hdr[0]["x0"] - 8
            body = [w for w in words if ytop + 3 < w["top"] < 780]
            izq = [w for w in body if w["x0"] < xnum]
            der = [w for w in body if w["x0"] >= xnum]
            codes = []                                            # (y, code, texto de la línea)
            gases = []                                            # (y, gas) — sólo tabla 7
            for k, ws in _lineas(izq):
                s = " ".join(w["text"] for w in ws)
                for mm in _CODE.finditer(s):
                    g = [x for x in mm.groups() if x]
                    if len(g) > 3:
                        g[3] = g[3].lower()
                    codes.append([k, ".".join(g), ""])
                if tab == 7:
                    gases += [(k, _gas_f(ws, w["text"])) for w in ws if _GASW.match(w["text"])]
            # etiqueta = texto de la(s) línea(s) entre un código y el siguiente, sin el código
            lineas = _lineas(izq)
            for i, c in enumerate(codes):
                y1 = codes[i + 1][0] if i + 1 < len(codes) else 1e9
                t = " ".join(" ".join(w["text"] for w in ws) for k, ws in lineas if c[0] - 0.5 <= k < y1 - 0.5)
                t = _CODE.sub("", t, count=1).strip()
                c[2] = re.sub(r"\s+", " ", t)
            for k, ws in _lineas(der):
                t = [w["text"] for w in ws]
                if len(t) != len(hdr) or not all(_NUM.match(x) for x in t):
                    continue
                cand = [c for c in codes if c[0] <= k + 5]
                if not cand:
                    raise ValueError(f"página {pi + 1}: fila numérica sin código {t[:3]}")
                y, code, etq = cand[-1]
                gas = GAS[tab]
                if tab == 7:
                    gas = min(gases, key=lambda g: abs(g[0] - k))[1]
                for a, v in zip(anios, t):
                    reg.append((tab, SECTOR[tab], gas, code, etq, a, _num(v), pi + 1))
    d = pd.DataFrame(reg, columns=["tabela", "setor", "gas", "code", "categoria", "anio", "Gg", "pagina_pdf"])
    # una misma categoría aparece en las dos mitades (1990-2005 y 2006-2020): la etiqueta es la de la primera aparición
    d["categoria"] = d.groupby(["tabela", "gas", "code"])["categoria"].transform("first")
    return d


def validar(d: pd.DataFrame, tol: float = 0.6) -> pd.DataFrame:
    """Padre = suma de hijos directos, por tabla, gas y año. Devuelve las discrepancias mayores a `tol` Gg
    (los cuadros redondean a 1-3 decimales; las sumas pueden diferir en unidades del último dígito)."""
    malos = []
    for (tab, gas, a), g in d.groupby(["tabela", "gas", "anio"]):
        v = g.groupby("code")["Gg"].sum()
        codes = list(v.index)
        desc = lambda h, c: h.startswith(c + ".")
        for c in codes:
            # descendientes más cercanos: el cuadro a veces salta un nivel (1.A.3 → 1.A.3.a.ii, aviación doméstica)
            hijos = [h for h in codes if desc(h, c) and not any(desc(h, k) and desc(k, c) for k in codes)]
            if hijos:
                dif = v[c] - v[hijos].sum()
                if abs(dif) > max(tol, 2e-3 * abs(v[c])):
                    malos.append((tab, gas, a, c, v[c], v[hijos].sum(), dif))
    return pd.DataFrame(malos, columns=["tabela", "gas", "anio", "code", "valor", "suma_hijos", "dif"])


def anexo(recalcular: bool = False) -> pd.DataFrame:
    if recalcular or not CSV.exists():
        d = transcribir()
        d.to_csv(CSV, index=False, encoding="utf-8")
    return pd.read_csv(CSV, dtype={"code": str})


def ancho(d: pd.DataFrame) -> pd.DataFrame:
    """El anexo como se ve en el PDF: una fila por tabla, gas y categoría; una columna por año."""
    w = d.pivot_table(index=["tabela", "setor", "gas", "code", "categoria"], columns="anio", values="Gg",
                      aggfunc="sum", sort=False)
    return w.reset_index()
