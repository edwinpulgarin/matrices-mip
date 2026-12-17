"""Ocupados expandidos de la GEIH por clase CIIU Rev. 4 A.C. y posición (gobierno/resto).  py -3 scripts/_geih_por_clase.py 2023"""
import io, sys, zipfile
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import empleo_multiplicadores as em
anio = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
partes = []
for z in sorted((em.EMP / "colombia" / f"geih{anio}").glob("*.zip")):
    try:
        zf = zipfile.ZipFile(z)
    except zipfile.BadZipFile:
        continue
    base = lambda x: x.replace("\\", "/").rsplit("/", 1)[-1].strip().lower()
    interno = next((x for x in zf.namelist() if base(x).startswith("csv") and base(x).endswith(".zip")), None)
    if interno:
        zf = zipfile.ZipFile(io.BytesIO(zf.read(interno)))
    n = next((x for x in zf.namelist() if base(x).startswith("ocupados") and base(x).endswith(".csv")), None)
    if n:
        d = pd.read_csv(io.BytesIO(zf.read(n)), sep=";", dtype=str, encoding="latin-1",
                        usecols=lambda k: k.upper() in ("RAMA4D_R4", "FEX_C18", "P6430"))
        d.columns = [c.upper() for c in d.columns]
        partes.append(d)
g = pd.concat(partes, ignore_index=True)
g["w"] = g.FEX_C18.str.replace(",", ".").astype(float) / len(partes)
g["clase"] = g.RAMA4D_R4.astype(str).str.strip().str.split(".").str[0].str.zfill(4)
g["gobierno"] = g.P6430.astype(str).str.strip() == "2"
t = g.groupby(["clase", "gobierno"]).agg(casos=("w", "size"), ocupados=("w", "sum")).reset_index()
out = em.ROOT / "data" / "empleo" / f"geih{anio}_ocupados_por_clase.csv"
t.to_csv(out, index=False)
print(len(partes), "meses;", len(t), "filas;", round(g.w.sum()), "ocupados ->", out)
