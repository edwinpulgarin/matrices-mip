"""Colombia 2014-2024 — reglas oficiales de correspondencia IDEAM ↔ MIP (61 actividades). Las ejecuta scripts/ambiental_vectores.py."""

from __future__ import annotations

import contextlib
import io
import sys

import pandas as pd

import revision_comun as rc
import ambiental_col as ao
import ambiental_colombia as ac
from ambiental_oecd import leer_libro
from src.ambiental_reparto import Reparto
from src import ambiental_hfc as hfc
from src import ambiental_cierre as cierre
from src.parsers import colombia as co

PAIS = "colombia"
ANIOS = ao.ANIOS
SERV_FLOTA = [k for k in ao.SERV if k != "089"]            # 089: rentas inmobiliarias, no operan flotas
CONSTR = ["067", "068", "069"]
GASOL = ["330202", "330201"]                  # gasolina motor y mezclada con etanol
DIES_RUTA = ["330205"]                        # biodiésel mezclado: el diésel que vende la estación
DIES_TODO = ["330203", "330204", "330205"]
LUB = ["330204"]                              # la fila incluye aceites lubricantes
FERT = ["340200"]
# Clases del inventario por tipo de usuario (IDEAM, Inventario 1990-2021, Tabla 2, p. 55: 1.A.3.bi-biv)
A_072 = ("1.A.3.b.i.2", "1.A.3.b.iii.1", "1.A.3.b.iii.3")      # taxis y servicio público, buses, tractocamiones
CAMION = "1.A.3.b.iii.2"                                       # camiones y volquetas
PRIV = ("1.A.3.b.i.1", "1.A.3.b.i.3", "1.A.3.b.ii.1", "1.A.3.b.iv.1", "1.A.3.b.v.4")  # particulares, camperos, camionetas, motos


def calcular(anio: int, D: pd.DataFrame) -> dict:
    m = leer_libro(rc.ROOT / "matrices" / "Colombia" / f"MIP_Colombia_{anio}_LIBRO.xlsx")
    keys = m["codes"]
    x = m["x"].reindex(keys).fillna(0.0)
    wcomb, s_priv = ao.pesos_comb(anio)
    wcomb = wcomb.reindex(keys).fillna(0.0)
    anio_cou = min(anio, 2014 + co.MUPNI_K_MAX)
    with contextlib.redirect_stdout(io.StringIO()):
        d = co.parse_detallado(ac.RAW, anio_cou, verbose=False)
    U, Y = d["U_pc"].astype(float), d["Y_dom"].astype(float)

    def fila(prods) -> pd.Series:
        return U.loc[[p for p in prods if p in U.index]].sum(axis=0).reindex(keys).fillna(0.0)

    h = float(Y.loc[[p for p in GASOL if p in Y.index], "Gasto de consumo final"].sum())
    fg = fila(GASOL)
    fd = fila(DIES_RUTA)
    flota = [k for k in SERV_FLOTA if k in keys]
    v_g = fg[flota]
    s_hog_priv = h / (h + v_g.sum())                                 # clases privadas: hogares frente a flotas de servicios
    usuarios_camion = ["072"] + flota + CONSTR                       # «volquetas» es transporte de obra
    w_cam = poda_ok(fd[usuarios_camion])

    fuente, E = ao.ideam(anio, D)
    R = Reparto(keys, m["names"])
    txt = {"comb": "CO2 de combustión del balance energético UPME por actividad", "x": "producción de la MIP"}
    usos_lub = [k for k in keys if k not in ("043", "045", "HOGARES") and k not in ao.SERV] + ["071", "076"]
    usos_lub = list(dict.fromkeys(usos_lub))
    cult = ao.CULT
    pend_2f = []

    for _, r in E.iterrows():
        code = r["code"]
        if code == "4(II).D.1.Humedales":
            continue                                                 # no es hoja: el parser oficial la cuenta doble con 4(II).D.1.b
        partes = ({"comb_CO2_Mt": r["CO2"], "comb_CH4N2O_Mt": r["total"] - r["CO2"]} if code.startswith("1.A") else {"no_comb_Mt": r["total"]})
        R.categoria(code, r["categoria"], partes, ref=[(int(r["fila"]), "Emisiones brutas", 1.0)])
        if abs(r["total"]) < 1e-12:
            continue
        g, clave = ao._regla(code)
        if g == "EXCL":
            R.excluida(code, "uso de la tierra (sector 4), fuera del alcance, igual en los cinco países")
        elif code in A_072:
            R.asignar(code, ["072"], regla="el inventario identifica la clase de vehículo: servicio público, buses o tractocamiones")
        elif code == CAMION:
            R.asignar(code, list(w_cam.index), w_cam, regla="camiones y volquetas: compras de diésel de estación (330205) de transporte, flotas de comercio y servicios, y construcción")
        elif code in PRIV:
            R.hogares(code, s_hog_priv, f"gasolina de los hogares frente a flotas de servicios ({s_hog_priv:.1%})")
            w = rc.poda(v_g)
            R.asignar(code, list(w.index), w, frac=1 - s_hog_priv, regla="flotas propias: compras de gasolina (330201, 330202) de comercio y servicios")
        elif code.startswith("1.A.3.b"):
            raise KeyError(code)
        elif code == "1.A.2.g.vii":
            w = rc.poda(fila(DIES_TODO)[ao.INDUSTRIA])
            R.asignar(code, list(w.index), w, regla="maquinaria móvil fuera de ruta: compras de diésel (330203-330205) de industria, minería y construcción")
        elif code == "1.A.4.a.i":
            w = rc.poda(wcomb[ao.SERV])
            R.asignar(code, list(w.index), w, regla=txt["comb"])
        elif code == "2.D.1":
            w = rc.poda(fila(LUB)[usos_lub])
            R.asignar(code, list(w.index), w, regla="compras de la fila 330204 (incluye aceites lubricantes), en industria y transporte, sin refinación ni química")
        elif code == "2.D.2":
            cierre.parafina(R, code)
        elif code == "2.A.4.b":
            cierre.sosa(R, PAIS, anio, code)
        elif code.startswith("5.C.2"):
            R.hogares(code, 1.0, "quema a cielo abierto por pobladores rurales (IDEAM, p. 49; Encuesta de Calidad de Vida)")
        elif code.startswith(("3.D.1.a", "3.D.2.a.i", "3.D.2.b.i", "3.H", "3.G")) and code not in ("3.D.2.a.ii", "3.D.2.a.iii", "3.D.2.b.ii", "3.D.2.b.iii", "3.D.2.b.iv", "3.D.2.b.v"):
            R.asignar(code, cult, fila(FERT)[cult], regla="compras de la fila 340200 Abonos y plaguicidas, entre cultivos")
        elif code.startswith("2.F"):
            pend_2f.append(code)                                     # gases fluorados: al final, cuando 1A3b ya está repartido
        elif code.startswith("1.A.5"):
            cierre.no_especificado(R, PAIS, anio, code)
        elif g is None:
            raise KeyError(f"colombia {anio} {code}: categoría sin regla")
        elif g == "HOGARES":
            R.hogares(code)
        else:
            acts = g
            w = (wcomb if clave == "comb" else x)[acts]
            regla = txt[clave]
            if len(acts) > 1 and w.sum() <= 0:
                w, regla = x[acts], "producción de la MIP (el balance no tiene CO2 en el grupo)"
            R.asignar(code, acts, w, regla=regla)
    hfc.repartir(R, PAIS, anio, pend_2f)
    R.verificar()
    return dict(R=R, m=m, keys=keys, x=x, E=E, aux=dict(s_hog=s_hog_priv, s_priv_beco=s_priv, h=h))


def poda_ok(w: pd.Series) -> pd.Series:
    return rc.poda(w)


def corrida(anios=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    D = ao.ideam_completo()
    est, ctrl = [], []
    for y in anios or ANIOS:
        r = calcular(y, D)
        R = r["R"]
        est.append(rc.estado(PAIS, y, R))
        ctrl.append(rc.controles(PAIS, y, R, float(R.puente().total_Mt.sum())))
        if y == 2018 or len(anios or ANIOS) == 1:
            print(rc.cambios(PAIS, y, R).to_string())
            print({k: round(v, 3) for k, v in r["aux"].items()}, {k: round(v, 2) for k, v in R.totales().items()})
    return pd.concat(est), pd.DataFrame(ctrl)


if __name__ == "__main__":
    a = [int(v) for v in sys.argv[1:]] or None
    e, c = corrida(a)
    print(c.round(3).to_string())
    print(e.groupby(["anio", "estado"]).size().unstack().to_string())
