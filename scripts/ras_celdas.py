"""
El RAS, celda a celda.

`estado_ras.py` contesta DÓNDE interviene el balanceo y cuánto mueve en
agregado. Este script abre ese agregado: para las matrices donde el RAS
efectivamente corre entrega la utilización antes y después del ajuste, celda
por celda, y mide qué le pasa al resultado que el equipo lee. El conjunto se
descubre corriendo el pipeline, no está fijado acá: cuando se identificó el
ajuste CIF/FOB y se corrigió el corte por origen medido, pasó de nueve
matrices a una.

Por qué la comparación sale limpia. En el Modelo D la matriz de participaciones
`D = V·q̂⁻¹` sale de la oferta, y el RAS deja `V` intacta; la producción `g`
también. O sea que entre la versión con RAS y la versión sin RAS lo ÚNICO que
cambia es `U`, y todo lo que se mueve después —`Z = D·U`, `A`, `L` y el
multiplicador— es consecuencia directa de esas celdas. El contrafáctico «sin
RAS» no es una matriz alternativa que haya que defender: es la misma cadena con
la utilización tal como la publica el instituto.

Cuatro salidas, de más agregada a más detallada:

  reports/ras_celdas.csv      una fila por matriz: cuántas celdas se mueven,
                              cuánto, qué tan concentrado está el ajuste y qué
                              le hace al multiplicador medio
  reports/ras_sectores.csv    una fila por sector: multiplicador con y sin RAS
  reports/ras_celdas_top.csv  las celdas que más se mueven, con nombres
  output/libros_auxiliares/ras_celdas.xlsx      el detalle COMPLETO: una hoja por matriz con
                              todas las celdas que el ajuste toca

Uso:  py -3 -u scripts/ras_celdas.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import numpy as np
import pandas as pd

from src.valoracion import valorar_argentina, ensamblar_directo
from src.balanceo import balancear
from src.transformacion import transformar
from src.analisis import calcular

from estado_ras import casos

TOP = 40          # celdas con nombre que se guardan por matriz para el informe


def _tabla_celdas(U0, U1, prod_name, ind_name, tol):
    """Todas las celdas que el ajuste toca, ordenadas por cuánto se movieron."""
    prod, ind = list(U0.index), list(U0.columns)
    t = pd.DataFrame({
        "prod_cod": np.repeat([str(p) for p in prod], len(ind)),
        "ind_cod": np.tile([str(i) for i in ind], len(prod)),
        "antes": U0.to_numpy().ravel(),
        "despues": U1.to_numpy().ravel()})
    t["delta"] = t.despues - t.antes
    t["abs"] = t.delta.abs()
    t = t[t["abs"] > tol].copy()
    # El cambio relativo sólo significa algo sobre una celda que tenía valor: el
    # RAS es multiplicativo, así que una celda en cero se queda en cero y una
    # celda de tres pesos puede duplicarse sin que eso mueva nada.
    t["delta_pct"] = np.where(t.antes.abs() > 0, 100 * t.delta / t.antes.abs(), np.nan)
    t["producto"] = [str(prod_name.get(c, c))[:60] for c in t.prod_cod]
    t["industria"] = [str(ind_name.get(c, c))[:60] for c in t.ind_cod]
    return t.sort_values("abs", ascending=False).reset_index(drop=True)


def _cuantas_para(v, frac):
    """Cuántas celdas hacen falta para juntar `frac` del ajuste total."""
    if not len(v):
        return 0
    acum = np.cumsum(v) / v.sum()
    return int(np.searchsorted(acum, frac) + 1)


def analizar(pais, anio, cargar, limpio, correcciones=True):
    d = cargar()
    ens = ensamblar_directo if limpio else valorar_argentina
    sut, _ = ens(d, correcciones=correcciones)
    sutb, rep = balancear(sut)
    if not rep.get("aplicado"):
        return None                       # sólo interesan las que usan RAS

    prod_name = {str(k): v for k, v in (d.get("prod_name") or {}).items()}
    ind_name = {str(k): v for k, v in (d.get("ind_name") or {}).items()}

    U0 = sut.U.reindex(index=sutb.U.index, columns=sutb.U.columns).fillna(0.0)
    U1 = sutb.U
    total_u = float(U0.abs().to_numpy().sum()) or 1.0
    # Umbral de «se movió»: relativo a la escala del cuadro, no absoluto. Las
    # fuentes vienen en unidades muy distintas —miles de pesos de 1997, millones
    # de pesos uruguayos— y un corte fijo contaría ruido de punto flotante en
    # unas y descartaría celdas reales en otras.
    tol = max(1e-9, 1e-12 * total_u)

    cel = _tabla_celdas(U0, U1, prod_name, ind_name, tol)
    no_nulas = int((U0.abs().to_numpy() > tol).sum())
    v = cel["abs"].to_numpy()
    grandes = cel.antes.abs() > 1e-4 * total_u

    # ── qué le hace al resultado ──────────────────────────────────────────
    # La misma cadena dos veces, cambiando sólo U. `D` y `g` son idénticas.
    nm = d.get("no_mercado")
    an0 = calcular(transformar(sut, "D", no_mercado=nm))
    an1 = calcular(transformar(sutb, "D", no_mercado=nm))
    m0 = an0.mult_produccion
    m1 = an1.mult_produccion.reindex(m0.index)
    dm = m1 - m0
    dm_pct = 100 * dm / m0.replace(0, np.nan)
    peor = dm.abs().idxmax()

    sect = pd.DataFrame({
        "pais": pais, "anio": anio,
        "sector": [str(s) for s in m0.index],
        "nombre": [str(ind_name.get(str(s), s))[:60] for s in m0.index],
        "mult_sin_ras": m0.to_numpy(), "mult_con_ras": m1.to_numpy(),
        "dif": dm.to_numpy(), "dif_pct": dm_pct.to_numpy()})

    cel.insert(0, "anio", anio)
    cel.insert(0, "pais", pais)

    # ── ¿el ajuste llegó a cerrar? ────────────────────────────────────────
    # No siempre. El RAS tiene solución sólo si los márgenes son compatibles
    # con el patrón de ceros del cuadro (Bacharach): si un bloque de filas usa
    # una sola columna y esa columna no tiene nada más, sus dos objetivos están
    # sobredeterminados y el ajuste oscila hasta agotar las iteraciones. Es un
    # dato que hay que publicar, no uno que descubra quien rehaga el cálculo.
    post = sutb.resumen_balance()
    resid = sutb.balance_producto()
    oferta = (sutb.V.sum(axis=0) + (sutb.M if sutb.M is not None else 0)).abs()
    rel_post = (resid.abs() / oferta.replace(0, np.nan)).fillna(0.0)
    # Sólo los que explican el desbalance que queda: un corte fijo listaría
    # también residuos de redondeo que no le dicen nada a quien va a mirarlos.
    corte = max(1e-6, 0.25 * float(rel_post.max()))
    abiertos = [f"{k} · {str(prod_name.get(str(k), k))[:44]} "
                + f"({100 * rel_post[k]:.3f} %)".replace(".", ",")
                for k in rel_post.sort_values(ascending=False).head(4).index
                if rel_post[k] > corte]

    resumen = {
        "pais": pais, "anio": anio, "unidad": sut.unidad,
        "n_prod": U0.shape[0], "n_ind": U0.shape[1],
        "celdas": int(U0.size), "celdas_no_nulas": no_nulas,
        "celdas_movidas": int(len(cel)),
        "pct_movidas": 100 * len(cel) / max(no_nulas, 1),
        "mueve_pct": 100 * float(v.sum()) / total_u,
        "peor_celda_abs": float(v[0]) if len(v) else 0.0,
        "peor_celda_pct_de_u": 100 * float(v[0]) / total_u if len(v) else 0.0,
        # el mayor cambio relativo, pero sólo entre celdas que pesan: una celda
        # con el 0,001 % del cuadro puede triplicarse sin decir nada
        "peor_pct_celda_grande": (float(cel.loc[grandes, "delta_pct"].abs().max())
                                  if bool(grandes.any()) else np.nan),
        "mediana_pct": float(cel.delta_pct.abs().median()) if len(cel) else 0.0,
        "celdas_50pct": _cuantas_para(v, 0.50),
        "celdas_90pct": _cuantas_para(v, 0.90),
        "suben": int((cel.delta > 0).sum()),
        "bajan": int((cel.delta < 0).sum()),
        "negativos_fijos": rep.get("celdas_fijas_negativas", 0),
        "iteraciones": rep.get("iteraciones_ras", 0),
        "convergio": bool(rep.get("convergio", True)),
        "error_ras": float(rep.get("error_relativo_ras", 0.0)),
        "desbalance_post_pct": 100 * float(post["max_rel_producto"]),
        "abiertos": " · ".join(abiertos),
        "mult_sin_ras": float(m0.mean()), "mult_con_ras": float(m1.mean()),
        "mult_dif_pct": 100 * (float(m1.mean()) / float(m0.mean()) - 1),
        "peor_sector_dif_pct": float(dm_pct.abs().max()),
        "peor_sector": str(peor),
        "peor_sector_nombre": str(ind_name.get(str(peor), peor))[:60],
        "sectores_sobre_1pct": int((dm_pct.abs() > 1).sum()),
        "desbalance_entrada_pct": 100 * float(sut.resumen_balance()["max_rel_producto"]),
        "correcciones": correcciones,
    }
    return resumen, cel, sect


def _barrido(correcciones):
    """Corre las 35 matrices y devuelve las que necesitan el RAS."""
    resumenes, detalles, sectores = [], [], []
    for pais, anio, cargar, limpio in casos():
        try:
            r = analizar(pais, anio, cargar, limpio, correcciones=correcciones)
        except Exception as e:
            print(f"[ERROR] {pais} {anio}: {type(e).__name__}: {e}")
            continue
        if r is None:
            continue
        res, cel, sect = r
        resumenes.append(res)
        detalles.append(cel)
        sectores.append(sect)
        print(f"[OK] {pais} {anio}: {res['celdas_movidas']:,} celdas movidas de "
              f"{res['celdas_no_nulas']:,} no nulas ({res['pct_movidas']:.1f} %), "
              f"multiplicador medio {res['mult_dif_pct']:+.3f} %")
        if not res["convergio"]:
            print(f"     [AVISO] el RAS no cerró en {res['iteraciones']:,} iteraciones: "
                  f"queda {res['desbalance_post_pct']:.3f} % abierto en "
                  f"{res['abiertos']}")
    return resumenes, detalles, sectores


def main():
    # ── Dos barridos, y el contraste entre ellos es el entregable ──────────
    # El equipo pidió VER el efecto del RAS, y para eso hace falta el estado en
    # que el RAS efectivamente actuaba. Se reconstruye corriendo el mismo
    # pipeline con `correcciones=False`, que apaga los tres arreglos que
    # eliminaron el desbalance de entrada: la columna del ajuste CIF/FOB, el
    # control de fila sobre el origen medido y el neteo de la producción
    # negativa. No es una versión vieja guardada en un archivo: es el mismo
    # código de hoy, con tres pasos apagados, así que la comparación es
    # reproducible y no depende de la memoria de nadie.
    print("=" * 62)
    print("ANTES — sin identificar las causas del desbalance de entrada")
    print("=" * 62)
    r_antes, d_antes, s_antes = _barrido(correcciones=False)

    print("\n" + "=" * 62)
    print("AHORA — con las tres causas tratadas en su lugar")
    print("=" * 62)
    resumenes, detalles, sectores = _barrido(correcciones=True)

    rep = ROOT / "reports"

    # El resumen lleva LOS DOS estados en un solo archivo, con una columna que
    # los distingue: el informe necesita poder mostrar el antes y el después
    # uno al lado del otro, y separarlos en dos CSV obligaría a cruzarlos.
    aún = {(r["pais"], r["anio"]) for r in resumenes}
    res = pd.DataFrame(r_antes + resumenes).sort_values(
        ["correcciones", "pais", "anio"]).reset_index(drop=True)
    res["estado"] = np.where(res.correcciones, "ahora", "antes")
    res["sigue_con_ras"] = [(p, a) in aún for p, a in zip(res.pais, res.anio)]
    res.to_csv(rep / "ras_celdas.csv", index=False, encoding="utf-8")

    # El detalle celda a celda sale del barrido ANTES, que es donde el RAS
    # efectivamente actúa y donde está lo que el equipo quiere mirar. Para
    # Argentina 1997 —la única que sigue— los dos barridos dan lo mismo.
    sec = pd.concat(s_antes, ignore_index=True)
    sec.to_csv(rep / "ras_sectores.csv", index=False, encoding="utf-8")

    det = pd.concat(d_antes, ignore_index=True)
    top = (det.sort_values("abs", ascending=False)
              .groupby(["pais", "anio"], sort=False).head(TOP))
    top.drop(columns="abs").to_csv(rep / "ras_celdas_top.csv", index=False,
                                   encoding="utf-8")

    # El detalle completo va a Excel y no a CSV: son decenas de miles de filas y
    # el equipo las quiere filtrar por sector, no cargarlas en un script.
    sal = ROOT / "output" / "libros_auxiliares" / "ras_celdas.xlsx"
    sal.parent.mkdir(exist_ok=True)
    cols = ["prod_cod", "producto", "ind_cod", "industria", "antes", "despues",
            "delta", "delta_pct"]
    with pd.ExcelWriter(sal, engine="openpyxl") as xw:
        res.to_excel(xw, sheet_name="Resumen", index=False)
        sec.to_excel(xw, sheet_name="Multiplicadores", index=False)
        for (pais, anio), g in det.groupby(["pais", "anio"], sort=True):
            g[cols].to_excel(xw, sheet_name=f"{pais[:3].upper()} {anio}", index=False)

    print(f"\n[OK] antes: {len(r_antes)} matrices con RAS · ahora: {len(resumenes)}")
    print(f"     {len(det):,} celdas de detalle sobre las {len(r_antes)} del «antes»")
    print("     reports/ras_celdas.csv · reports/ras_sectores.csv · "
          "reports/ras_celdas_top.csv")
    print(f"     {sal.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
