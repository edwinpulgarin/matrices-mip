"""Libro único: matriz ocupación × sector de la MIP (año foco de cada país) y empleo por ocupación generado por la
demanda final de cada sector (coeficientes de ocupación × L). Lee los libros de empleo/MIP_con_empleo/.
    py -3 scripts/empleo_ocupacion_sector.py"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "empleo" / "MIP_con_empleo"
FOCO = [("México", "Mexico", 2018), ("Brasil", "Brasil", 2015), ("Argentina", "Argentina", 2023), ("Colombia", "Colombia", 2023),
        ("Uruguay", "Uruguay", 2017)]
OUT = ROOT / "empleo" / "Ocupaciones_por_sector_MIP.xlsx"
with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
    pd.DataFrame({"Hoja": ["<País> ocup×sector", "<País> generado"],
                  "Contenido": ["Empleo por ocupación (filas) y sector de la MIP (columnas), escala de cuentas nacionales: "
                                "participación de la ocupación en el sector según la encuesta de hogares × empleo oficial "
                                "del sector (en Uruguay, empleo de la ECH 2017: no hay empleo oficial por actividad). Cada "
                                "columna suma el empleo del sector (fila TOTAL).",
                                "Empleo de cada ocupación (filas) en toda la economía por unidad de demanda final del sector "
                                "(columnas): (empleo de la ocupación / producción) · L, efectos directos e indirectos. La "
                                "unidad monetaria es la de la columna «e total» del libro del país (por millón o por mil "
                                "millones de moneda corriente)."]}).to_excel(xw, sheet_name="Notas", index=False)
    for pais, carp, anio in FOCO:
        f = B / carp / f"MIP_empleo_{carp}_{anio}.xlsx"
        O = pd.read_excel(f, sheet_name="Ocupación × actividad", header=3, dtype={"Ocupación": str})
        O = O[O["Ocupación"].notna()].copy()
        A = pd.read_excel(f, sheet_name="Empleo por actividad", header=3, dtype={"Código": str})
        L = pd.read_excel(f, sheet_name="L Leontief", header=3, dtype={"Código": str})
        codes = list(A["Código"])
        nom = dict(zip(A["Código"], A["Actividad"]))
        O.columns = [str(c) for c in O.columns]
        M = O.set_index(O["Ocupación"] + " · " + O["Nombre"])[codes]
        k = next(c for c in A.columns if str(c).startswith("e total"))
        esc = 1e3 if "mil millones" in k else (1e6 if "billón" in k else 1.0)
        x = A["Producción (millones)"].to_numpy(float)
        C = np.nan_to_num(M.to_numpy(float) / np.where(x > 0, x, np.nan)[None, :])
        Lm = L[[c for c in L.columns if str(c) in codes]].to_numpy(float)[:len(codes)]
        G = pd.DataFrame(C @ Lm * esc, index=M.index, columns=M.columns)
        etq = [f"{c} · {nom[c]}"[:90] for c in codes]
        M.columns = etq
        G.columns = etq
        M["TOTAL"] = M.sum(1)
        M.loc["TOTAL"] = M.sum()
        G.loc["TOTAL"] = G.sum()
        M.to_excel(xw, sheet_name=f"{pais} ocup×sector")
        G.to_excel(xw, sheet_name=f"{pais} generado")
        print(pais, anio, M.shape, k)
print("->", OUT)
