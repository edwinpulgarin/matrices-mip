"""
Colombia: gasto de consumo por decil de hogares y categoría, con los microdatos de la ENPH 2016-17 (DANE, catálogo 566,
descarga abierta, archivos en encuestas/colombia/enph_2017/<id>.bin).

    py -3 scripts/aperturas_enph.py      → data/estructural/enph_2017_gasto_decil.csv y enph_2017_contraste.csv

1. Deciles de hogares por ingreso total (IT, FEX_C), como el cuadro 17 del DANE. La llave del hogar es DIRECTORIO.
2. Cada compra se lleva a valor mensual. Los capítulos del formulario de gastos menos frecuentes preguntan por el último mes,
   trimestre o año (PERIODO); si la frecuencia declarada es más larga que el período, se divide por ella (bimestral /2,
   trimestral /3, semestral /6, anual /12). Los cuadernillos diarios cubren 14 días en el hogar urbano y 7 en el
   personal urbano y en los rurales (deducido también de los totales).
3. Arriendo pagado (P5140) e imputado (P5110) y servicios públicos (P10272) salen de las preguntas al jefe del hogar.
4. De los microdatos sólo se toma la DISTRIBUCIÓN entre deciles de cada clase de gasto (CCIF, 4 dígitos); el nivel es el total
   nacional publicado (cuadro 13). Así un error de mensualización no pasa al resultado.
5. No es consumo en cuentas nacionales y se aparta: protección social (1240, cotizaciones) y servicios de intermediación
   financiera (1261, créditos). Su suma por decil sale por diferencia contra el gasto total del cuadro 17.
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ENC = Path(r"C:\Users\edwin\Documents\MIP V2\data\raw\encuestas") / "colombia"
DIR = ENC / "enph_2017"
OUT = ROOT / "data" / "estructural"
DECILES = [f"D{i}" for i in range(1, 11)]
NO_CONSUMO = ("1240", "1261")

# archivo: (id, código CCIF, valor, frecuencia)
DIARIOS = {"urbano": [(9859, "NH_CGDU_P1", "NH_CGDU_P8", "NH_CGDU_P9"), (9861, "NC4_CC_P1_1", "NC4_CC_P5", "NC4_CC_P6"),
                      (9854, "NH_CGDUCFH_P1_1", "NH_CGDUCFH_P5", "NH_CGDUCFH_P6"),
                      (12973, "NH_CGPUCFH_P1_S1", "NH_CGPUCFH_P5", "NH_CGPUCFH_P6")],
           "rural": [(9856, "NC2R_CA_P3", "NC2R_CA_P7_S1", "NC2R_CA_P8_S1"), (9852, "NC2R_CE_P2", "NC2R_CE_P7", "NC2R_CE_P8"),
                     (9853, "NH_CGPRCFH_P1S1", "NH_CGPRCFH_P5", "NH_CGPRCFH_P6"),
                     (9855, "NC2R_CA_P3", "NC2R_CA_P7_S1", "NC2R_CA_P8_S1")]}
DIAS = {"urbano": 14, "rural": 7}
SEMANAL = (9861,)                                                  # cuadernillo personal urbano: 7 días (tabaco, transporte)
# Período de referencia de cada capítulo (meses), deducido de los totales publicados: en las clases que sólo se preguntan en un
# capítulo, total del cuadro 13 / suma del microdato = 1, 1/3 ó 1/12 (p. ej. 0711 en I12: 0,0833).
PERIODO = {"B12": 12, "C12": 12, "D11": 3, "D12": 3, "D13": 3, "D14": 3, "D15": 3, "D16": 3, "E12": 12, "F12": 3, "F13": 12,
           "G11": 3, "G12": 12, "G13": 12, "G14": 12, "H12": 12, "I11": 3, "I12": 12, "J12": 3, "J13": 12, "J14": 3, "L12": 12}
# Casi sin registro en el microdato (4 % del total publicado): se reparte como los demás gastos de viaje.
SUSTITUTO = {"0960": ("0733", "0941", "1120")}
ANUALES_J14 = ("0713", "0921", "0922", "0923")                    # bienes duraderos del capítulo J14: último año
MESES = {"6": 2, "7": 3, "10": 6, "8": 12}
SERVICIOS = {"P10272S1A1": "0441", "P10272S2A1": "0442", "P10272S3A1": "0443", "P10272S4A1": "0451", "P10272S6A1": "0452",
             "P10272S5A1": "0830", "P10272S7A1": "0830", "P10272S8A1": "0830", "P10272S9A1": "0942"}
MERCADO = {"95": ("0112", "0113", "0114"), "96": ("0116", "0117"), "97": ("0111", "0115", "0118", "0119", "0121"), "98": ("01",)}

CATEGORIA = [                                                     # prefijo CCIF → categoría (gana el prefijo más largo)
    ("01", "Alimentos y bebidas no alcohólicas"), ("02", "Bebidas alcohólicas"), ("0220", "Tabaco"),
    ("03", "Vestido y calzado"), ("041", "Alquiler (incluye imputado)"), ("042", "Alquiler (incluye imputado)"),
    ("043", "Muebles y mantenimiento del hogar"), ("0441", "Agua y saneamiento"), ("0442", "Agua y saneamiento"),
    ("0443", "Agua y saneamiento"), ("0444", "Personales y otros"), ("045", "Electricidad, gas y combustibles"),
    ("05", "Muebles y mantenimiento del hogar"), ("0562", "Servicio doméstico"), ("06", "Salud"),
    ("07", "Vehículos y mantenimiento"), ("0722", "Combustible para vehículos"), ("073", "Transporte público"),
    ("08", "Comunicaciones"), ("09", "Recreación y cultura"), ("10", "Educación"), ("11", "Restaurantes y hoteles"),
    ("12", "Personales y otros"), ("125", "Seguros y servicios financieros"), ("1262", "Seguros y servicios financieros")]


# Actividad de la MIP (61) → clases de gasto de los hogares (prefijos CCIF) que son su producto. Las que no están (comercio,
# administración pública, construcción, bienes intermedios) usan la distribución del gasto total.
ACTIVIDAD = {
    "A0101-01": ("0116", "0117"), "A0101-02": ("0121",), "A0102": ("0112", "0114"), "A02": ("0454",), "A03": ("0113",),
    "017": ("0454",), "018": ("0452",), "023": ("0112", "0113"), "026": ("0115",), "027": ("0114",), "028": ("0111",),
    "029": ("0121",), "030": ("0118",), "033": ("0118",), "034": ("0116", "0117", "0119"), "036": ("0122", "021", "0220"),
    "037": ("031", "0520"), "039": ("032",), "040": ("0431",), "041": ("0561", "0954", "1213"), "042": ("095",),
    "043": ("0722",), "045": ("0561", "061", "1213"), "048": ("0552", "0721"), "049": ("0431", "0540"),
    "050": ("0431", "0552"), "052": ("053", "0820", "091"), "053": ("0551",), "054": ("071",), "055": ("0511",),
    "056": ("092", "0931", "0932", "123"), "058": ("0451",), "061": ("0452",), "062": ("0441",),
    "063+064+066": ("0442", "0443"), "069": ("0432",), "071": ("0723",), "072": ("0731", "0732", "0735", "0736"),
    "073": ("0734",), "075": ("0733",), "076": ("0724",), "077": ("0810",), "I": ("11",), "J": ("0830", "0942"),
    "K": ("125", "1262"), "089": ("0411", "0412", "0421", "0444"), "N": ("0960",), "100": ("10",), "101": ("10",),
    "Q": ("062", "063", "1253"), "R": ("0941", "0942", "0943"), "109": ("0562",)}


def por_actividad(C: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Distribución entre deciles del gasto que corresponde a cada actividad (filas) y su descripción."""
    s = {a: C[[c.startswith(p) for c in C.index]].sum() for a, p in ACTIVIDAD.items()}
    assert all(v.sum() > 0 for v in s.values())
    return pd.DataFrame(s).T.pipe(lambda t: t.div(t.sum(axis=1), axis=0)), pd.Series(
        {a: "CCIF " + ", ".join(p) for a, p in ACTIVIDAD.items()})


def categoria(c4: str) -> str:
    return max((p for p in CATEGORIA if c4.startswith(p[0])), key=lambda p: len(p[0]))[1]


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.str.strip().str.replace(",", "."), errors="coerce")


def _leer(i: int, cols: list[str]) -> pd.DataFrame:
    z = zipfile.ZipFile(DIR / f"{i}.bin")
    n = next(a for a in z.namelist() if a.endswith((".csv", ".txt")))
    b = z.read(n)
    d = pd.read_csv(io.BytesIO(b), sep="\t" if n.endswith(".txt") else ";", dtype=str, usecols=["DIRECTORIO", *cols],
                    encoding="utf-8-sig" if b[:3] == b"\xef\xbb\xbf" else "latin-1")
    return d.apply(lambda s: s.str.strip())


def _cuadros() -> tuple[pd.DataFrame, pd.DataFrame]:
    import openpyxl
    from src.crudo import a_xlsx
    wb = openpyxl.load_workbook(a_xlsx(ENC / "total-nacional-enph-2017.xls"), read_only=True, data_only=True)
    clase = {}
    for r in wb["Cuadro 13_Clase_Nacional"].iter_rows(values_only=True):
        t = [c for c in r if c is not None]
        if t and str(t[0]).startswith("Cabeceras"):
            break
        if len(t) > 4 and str(t[0])[:4].isdigit():
            clase[str(t[0])[:4]] = (str(t[0])[4:].strip(), float(t[3]))
    c17 = {}
    for r in wb["Cuadro 17"].iter_rows(values_only=True, min_row=17, max_row=27):
        if r[0] and str(r[0]).startswith("Decil"):
            c17["D" + str(r[0]).split()[1]] = (float(r[1]), float(r[3]), float(r[9]))
    return (pd.DataFrame(clase, index=["nombre", "total"]).T,
            pd.DataFrame(c17, index=["hogares", "ingreso", "gasto"]).T.reindex(DECILES))


def hogares() -> pd.DataFrame:
    h = _leer(10156, ["FEX_C", "IT", "GTUG", "P5110", "P5140"]).set_index("DIRECTORIO").apply(_num)
    o = h.IT.sort_values(kind="mergesort").index
    d = np.minimum(np.floor(h.FEX_C.loc[o].cumsum() / h.FEX_C.sum() * 10 - 1e-12), 9).astype(int) + 1
    h["g"] = "D" + d.reindex(h.index).astype(str)
    return h


def compras(h: pd.DataFrame) -> pd.DataFrame:
    """Una fila por compra: hogar, clase CCIF (4 dígitos) y valor mensual."""
    L = []
    d = _leer(9860, ["CAP", "P10270", "VALOR", "P10270S3"])
    v, c4 = _num(d.VALOR), d.P10270.str[:4]
    per = d.CAP.map(PERIODO).fillna(1).mask(d.CAP.eq("J14") & c4.isin(ANUALES_J14), 12)
    L.append(pd.DataFrame({"hog": d.DIRECTORIO, "c4": c4, "v": v / np.maximum(per, d.P10270S3.map(MESES).fillna(1))}))
    for area, fs in DIARIOS.items():
        for i, art, val, fr in fs:
            d = _leer(i, [art, val, fr])
            f = d[fr].map({"4": 2.0, "5": 1.0, "6": 1 / 2, "7": 1 / 3}).fillna(30 / (7 if i in SEMANAL else DIAS[area]))
            L.append(pd.DataFrame({"hog": d.DIRECTORIO, "c4": d[art].str[:4], "v": _num(d[val]) * f}))
    s = _leer(12972, list(SERVICIOS) + [c[:-1] + "2" for c in SERVICIOS])
    for c, c4 in SERVICIOS.items():
        v, m = _num(s[c]), _num(s[c[:-1] + "2"])
        L.append(pd.DataFrame({"hog": s.DIRECTORIO, "c4": c4, "v": v.where(v > 100) / m.where(m.between(1, 12), 1)}))
    L.append(pd.DataFrame({"hog": h.index, "c4": "0411", "v": h.P5140.where(h.P5140 > 100)}))
    L.append(pd.DataFrame({"hog": h.index, "c4": "0421", "v": h.P5110.where(h.P5110 > 100)}))
    G = pd.concat(L, ignore_index=True).dropna()
    G = G[G.v > 0]
    nac = (G.v * G.hog.map(h.FEX_C)).groupby(G.c4).sum()           # mercados sin detalle: con la estructura nacional del grupo
    for i in (9865, 9858):
        d = _leer(i, ["NC2_CC_P4", "NC2_CC_P4S1"])
        for k, pre in MERCADO.items():
            x = d[d.NC2_CC_P4 == k]
            p = nac[[c for c in nac.index if c.startswith(pre)]]
            for c4, sh in (p / p.sum()).items():
                G = pd.concat([G, pd.DataFrame({"hog": x.DIRECTORIO, "c4": c4, "v": _num(x.NC2_CC_P4S1) * sh})], ignore_index=True)
    return G[G.v > 0]


def calcular() -> dict:
    h = hogares()
    cl, c17 = _cuadros()
    tot = pd.DataFrame({"hogares": h.FEX_C.groupby(h.g).sum() / 1e3, "ingreso": (h.IT * h.FEX_C).groupby(h.g).sum() / 1e6,
                        "gasto": (h.GTUG * h.FEX_C).groupby(h.g).sum() / 1e6}).reindex(DECILES)
    G = compras(h)
    G["c4"] = G.c4.replace({"0422": "0421"})
    cl.loc["0421", "total"] += cl.loc["0422", "total"]            # propia y cedida: una sola pregunta (P5110)
    cl = cl.drop(index="0422")
    M = (G.v * G.hog.map(h.FEX_C) / 1e6).groupby([G.c4, G.hog.map(h.g)]).sum().unstack().reindex(
        index=cl.index, columns=DECILES).fillna(0.0)
    consumo = [c for c in cl.index if c not in NO_CONSUMO]
    sin = [c for c in consumo if M.loc[c].sum() <= 0]
    assert not sin, f"clases sin microdato: {sin}"
    contraste = pd.DataFrame({"nombre": cl.nombre, "cuadro13": cl.total.astype(float), "microdato": M.sum(axis=1)})
    contraste["razon"] = contraste.microdato / contraste.cuadro13
    for c, otras in SUSTITUTO.items():
        M.loc[c] = M.loc[list(otras)].sum() / M.loc[list(otras)].sum().sum() * contraste.microdato[c]
    C = M.loc[consumo].mul(contraste.cuadro13[consumo] / contraste.microdato[consumo], axis=0)
    gasto = C.groupby(categoria).sum().T.reindex(DECILES)
    resto = c17.gasto - gasto.sum(axis=1)
    sigma, rotulo = por_actividad(C)
    return dict(sigma=sigma, rotulo=rotulo, gasto=gasto, no_consumo=resto, contraste=contraste, deciles=tot, c17=c17)


def main() -> None:
    R = calcular()
    OUT.mkdir(parents=True, exist_ok=True)
    t = R["gasto"].copy()
    t["No es consumo (1240 y 1261, por diferencia)"] = R["no_consumo"]
    t.insert(0, "Ingreso total", R["c17"].ingreso)
    t.insert(0, "Hogares (miles)", R["c17"].hogares)
    t.rename_axis("decil").round(3).to_csv(OUT / "enph_2017_gasto_decil.csv", encoding="utf-8")
    R["contraste"].rename_axis("clase").round(4).to_csv(OUT / "enph_2017_contraste.csv", encoding="utf-8")
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 200)
    print((R["deciles"] / R["c17"] - 1).abs().max())
    k = R["contraste"]
    k = k[~k.index.isin(NO_CONSUMO)]
    print("Σ microdato / cuadro 13:", round(k.microdato.sum() / k.cuadro13.sum(), 4))
    e = (k.razon - 1).abs()
    for u in (0.02, 0.05, 0.1, 0.2):
        print(f"gasto en clases con desvío < {u:.0%}: {k.cuadro13[e < u].sum() / k.cuadro13.sum():.1%}")
    print(k[e > 0.1].sort_values("cuadro13", ascending=False).head(25).round(3).to_string())
    print((R["gasto"].div(R["gasto"].sum(axis=1), axis=0) * 100).round(1).T.to_string())
    print("no consumo:", R["no_consumo"].round(0).to_dict(), round(R["no_consumo"].sum()))


if __name__ == "__main__":
    main()
