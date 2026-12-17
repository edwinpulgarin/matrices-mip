"""
Correspondencia actividad del COU del BCU (A.1 … S.x, las 95 actividades de la MIP de Uruguay) ↔ clase CIIU Rev. 4
(5 dígitos), extraída por OCR del anexo escaneado BCU_COU_2016_CIIU4.pdf (48 páginas: agrupación, actividad BCU, clase CIIU).

    py -3 scripts/uruguay_ciiu_bcu.py      → data/empleo/uruguay_bcu_ciiu4.csv  (bcu, ciiu5, pasadas, pagina)

El PDF no tiene capa de texto. Se rasteriza cada página (300 y 400 dpi) y Tesseract devuelve cada palabra con su posición
(modos de segmentación 6, 4 y 11). En cada renglón se empareja la clase CIIU de 5 dígitos con el código BCU más cercano en
vertical. Cada pasada pierde renglones distintos (el OCR a veces se come el punto de «A.2» o lee mal un dígito), así que se
unen las seis y se guarda en cuántas apareció cada par. Sólo se aceptan códigos BCU que existen en la clasificación oficial.
Al final, `cotejar()` compara el resultado con una lectura visual independiente de las 48 páginas y corrige las diferencias.
"""

from __future__ import annotations

import io
import re
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\uruguay")
PDF = RAW / "BCU_COU_2016_CIIU4.pdf"
CLASIF = RAW / "cou_2017" / "URY_2017_Detallada_Produccion_pb_K.xlsx"
OUT = ROOT / "data" / "empleo" / "uruguay_bcu_ciiu4.csv"
TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
RX_BCU = re.compile(r"^[A-U][.,]?\d{1,2}[.,]?$")      # «A2» = A.2 (el punto se pierde a menudo)
RX_CIIU = re.compile(r"^\d{5}$")


def pagina(png: Path, psm: str) -> pd.DataFrame:
    tsv = subprocess.run([TESS, str(png), "stdout", "--psm", psm, "tsv"], capture_output=True, check=True).stdout
    d = pd.read_csv(io.BytesIO(tsv), sep="\t", quoting=3, dtype={"text": str}, keep_default_na=False)
    d = d[d.text.str.strip() != ""].copy()
    d["text"] = d.text.str.strip().str.replace(",", ".", regex=False).str.replace("O", "0", regex=False)
    d["yc"] = d.top + d.height / 2
    W = d.left.max() + d.width.max()
    bcu = d[d.text.str.match(RX_BCU) & (d.left < 0.55 * W)]
    ciiu = d[d.text.str.match(RX_CIIU) & (d.left > 0.5 * W)]
    filas = []
    for _, c in ciiu.iterrows():
        cand = bcu.assign(dy=(bcu.yc - c.yc).abs())
        cand = cand[cand.dy < 2.5 * c.height]
        if len(cand):
            t = re.sub(r"[.,]", "", cand.nsmallest(1, "dy").text.iloc[0])
            filas.append((f"{t[0]}.{t[1:]}", c.text))
    return pd.DataFrame(filas, columns=["bcu", "ciiu5"])


def main():
    validos = set(pd.read_excel(CLASIF, sheet_name="Clasificación_Actividades", header=None).iloc[:, 0]
                  .dropna().astype(str).str.strip())
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for dpi in ("300", "400"):
            subprocess.run(["pdftoppm", "-png", "-r", dpi, "-gray", str(PDF), str(Path(tmp) / f"d{dpi}")], check=True)
        for png in sorted(Path(tmp).glob("d*-*.png")):
            for psm in ("6", "4", "11"):
                df = pagina(png, psm)
                df["pagina"] = int(png.stem.split("-")[1])
                df["pasada"] = f"{png.stem.split('-')[0]}-psm{psm}"
                out.append(df)
    R = pd.concat(out, ignore_index=True)
    R = R[R.bcu.isin(validos)]
    votos = R.groupby(["bcu", "ciiu5"]).agg(pasadas=("pasada", "nunique"), pagina=("pagina", "min")).reset_index()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    votos.sort_values(["pagina", "bcu", "ciiu5"]).to_csv(OUT, index=False, encoding="utf-8")
    print(f"→ {OUT.relative_to(ROOT)}: {len(votos)} pares, {votos.bcu.nunique()} actividades BCU, "
          f"{votos.ciiu5.nunique()} clases CIIU; pares vistos en una sola de las 6 pasadas: {(votos.pasadas == 1).sum()}")
    faltan = sorted(validos - set(votos.bcu))
    print("actividades sin ningún renglón:", faltan)


# Renglones que el OCR no recupera en ninguna pasada (la «I» de I.1/I.2 sale como «1» o «l»; A.4 y O.1 caen en saltos de
# página). Transcritos a la vista del PDF: A.4 páginas 2-3, I.1 e I.2 página 35, O.1 páginas 44-45.
MANUAL = {
    "A.4": ["01110", "01300", "01500", "01611", "01612", "01619", "01630", "01640"],
    "I.1": ["55110", "55120", "55130", "55191", "55192", "55199", "55200", "55901", "55909"],
    "I.2": ["56101", "56102", "56103", "56104", "56109", "56210", "56290", "56301", "56302", "56309"],
    "O.1": ["84110", "84120", "84130", "84210", "84220", "84230", "84300"],
}


def depurar():
    """Agrega los renglones transcritos y descarta pares vistos en una sola pasada cuya división CIIU no aparece en ningún
    otro par de la misma actividad (lecturas erróneas de un dígito, p. ej. C.25 → 59935)."""
    v = pd.read_csv(OUT, dtype={"bcu": str, "ciiu5": str})
    v = v[v.bcu != "Código"]
    v["origen"] = "OCR"
    firmes = v[v.pasadas >= 2]
    div_ok = set(zip(firmes.bcu, firmes.ciiu5.str[:2]))
    dudosos = v[(v.pasadas == 1) & ~pd.Series([(b, c[:2]) in div_ok for b, c in zip(v.bcu, v.ciiu5)], index=v.index)]
    v = v.drop(dudosos.index)
    man = pd.DataFrame([(b, c, 0, None, "transcrito del PDF") for b, cs in MANUAL.items() for c in cs],
                       columns=["bcu", "ciiu5", "pasadas", "pagina", "origen"])
    v = pd.concat([v[~v.bcu.isin(MANUAL)], man], ignore_index=True).drop_duplicates(["bcu", "ciiu5"])
    v.to_csv(OUT, index=False, encoding="utf-8")
    print(f"depurado: {len(dudosos)} pares dudosos descartados ({', '.join(dudosos.bcu + '→' + dudosos.ciiu5)}); "
          f"{len(man)} transcritos; total {len(v)} pares, {v.bcu.nunique()} actividades, {v.ciiu5.nunique()} clases")



VISUAL = OUT.with_name("uruguay_bcu_ciiu4_lectura_visual.txt")      # transcripción independiente de las 48 páginas


def cotejar():
    """Cruza la lectura OCR con la lectura visual del anexo completo y deja la tabla igual al PDF: quita los renglones que el
    OCR leyó mal y agrega los que no recuperó. `python scripts/uruguay_ciiu_bcu.py --cotejar` (no necesita el PDF)."""
    ref = {}
    for l in VISUAL.read_text(encoding="utf-8").splitlines():
        if l and not l.startswith("#"):
            pag, resto = l.split("|")
            b, cs = resto.split(": ")
            ref.update({(b, c): int(pag) for c in cs.split()})
    v = pd.read_csv(OUT, dtype={"bcu": str, "ciiu5": str})
    k = list(zip(v.bcu, v.ciiu5))
    sobran = [x for x in k if x not in ref]
    faltan = [x for x in ref if x not in set(k)]
    v = v[[x in ref for x in k]]
    v = pd.concat([v, pd.DataFrame([(b, c, 0, None, "transcrito del PDF") for b, c in faltan], columns=v.columns)],
                  ignore_index=True)
    v["pagina"] = [ref[x] for x in zip(v.bcu, v.ciiu5)]
    v.to_csv(OUT, index=False, encoding="utf-8")
    print(f"cotejo con el PDF: {len(ref)} renglones; mal leídos y quitados {sobran}; agregados {faltan}; total {len(v)}")


if __name__ == "__main__":
    import sys
    if "--cotejar" not in sys.argv:
        if "--depurar" not in sys.argv:
            main()
        depurar()
    cotejar()
