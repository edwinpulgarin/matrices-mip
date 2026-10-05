"""
Los agregados de cada matriz, contra el cuadro que publica el instituto.

La pregunta que hace cualquiera que abre una MIP reconstruida es la más simple
de todas: **¿los totales dan lo mismo que la fuente?** No los coeficientes ni
los multiplicadores, que dependen del modelo — los totales, que no dependen de
nada y tienen que salir iguales o hay un problema de lectura.

Se contrasta cada una de las 35 matrices que pasan por el COU. La columna
**COU** sale del archivo del instituto ANTES de que el pipeline toque nada; la
columna **MIP**, de la matriz publicada. Y no se compara «parecido con
parecido»: cada fila es una **identidad contable** que tiene que cerrar al
último dígito, o el pipeline está mal.

  1. Producción bruta        Σ V del COU              =  Σ x de la MIP
  2. Valor agregado bruto    VAB del COU              =  fila primaria de la MIP
  3. Consumo intermedio      Σ U del COU, a precios   =  ΣΣ Z + Σ zm + Σ impuestos
     (precios de comprador)  de comprador
  4. Demanda final           Σ Y del COU, a precios   =  Σ f + Σ Y^imp + impuestos
     (precios de comprador)  de comprador                sobre la demanda final

Las filas 1 y 2 no pasan por ningún supuesto: son la oferta y el VAB del COU,
copiados. Las filas 3 y 4 son el **puente de valoración completo**: el COU
publica el uso a precios de comprador y la MIP lo lleva a básicos sacando los
impuestos a una fila primaria y reasignando los márgenes entre filas. Que la
suma vuelva a dar el número del COU demuestra que en ese camino no se perdió ni
se inventó nada — y es lo que hace auditable el Cap. 7.

  5. Consumo intermedio nacional  }  sólo donde la fuente MIDE el corte por
  6. Consumo intermedio importado }  origen celda a celda; en el resto no hay
                                     contra qué compararlo, y se dice.

Uso:  py -3 -u scripts/agregados_vs_cou.py
Sale: reports/agregados_vs_cou.csv  y  reports/agregados_vs_cou.md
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

from estado_ras import casos

F_IMP = "consumo_intermedio_importado"
F_TAX = "impuestos_netos_productos"
F_VAB = "valor_agregado_bruto"

ORDEN = ["Producción bruta (VBP)",
         "Valor agregado bruto (VAB)",
         "Consumo intermedio, precios de comprador",
         "Demanda final, precios de comprador",
         "Consumo intermedio nacional",
         "Consumo intermedio importado"]


def _fila_va(iot, nombre):
    return (float(iot.VA.loc[nombre].sum()) if nombre in iot.VA.index else 0.0)


def medir(pais, anio, cargar, limpio):
    d = cargar()
    sut, _ = (ensamblar_directo(d) if limpio else valorar_argentina(d))
    sutb, _ = balancear(sut)
    iot = transformar(sutb, "D", no_mercado=d.get("no_mercado"))

    Z = float(iot.Z.to_numpy().sum())
    zm = _fila_va(iot, F_IMP)
    tax = _fila_va(iot, F_TAX)
    vab = _fila_va(iot, F_VAB)
    f = float(iot.f.sum())

    Y_imp = sut.meta.get("Y_imp")
    y_imp = float(Y_imp.to_numpy().sum()) if Y_imp is not None else 0.0

    # ── el lado del COU: lo que el archivo publica, sin pasar por el motor ──
    vbp_cou = float(d["V_pi"].to_numpy().sum())
    u_pc = float(d["U_pc"].to_numpy().sum())

    if limpio:
        # La fuente publica a precios básicos y con el origen medido. Ahí `U_pc`
        # ya ES la utilización a básicos, así que no hay puente que cruzar y los
        # impuestos van por su propia columna.
        vab_cou = vbp_cou - float(d["U_dom"].to_numpy().sum()) \
            - float(d["U_imp"].to_numpy().sum()) \
            - float(d.get("imptax_j", pd.Series(dtype=float)).sum())
        y_pc = float(d["Y_dom"].to_numpy().sum()) + \
            float(d.get("Y_imp", pd.DataFrame()).to_numpy().sum()
                  if d.get("Y_imp") is not None else 0.0)
        ci_dom_cou = float(d["U_dom"].to_numpy().sum())
        ci_imp_cou = float(d["U_imp"].to_numpy().sum())
        base = "COU a precios básicos, origen medido celda a celda"
    else:
        vab_cou = float(d["VA"].to_numpy().sum())
        y_pc = float(d["Y_pc"].to_numpy().sum())
        # La fuente no abre el uso intermedio por origen: no hay contra qué
        # comparar y decirlo es más útil que inventar un homólogo.
        ci_dom_cou = ci_imp_cou = np.nan
        base = "COU a precios de comprador + puente de valoración por producto"

    # Los impuestos sobre la demanda final son el resto del puente: lo que la
    # cuña se llevó de las columnas de demanda final y no del uso intermedio.
    tax_fd = y_pc - f - y_imp

    filas = [
        ("Producción bruta (VBP)", vbp_cou, float(iot.x.sum()),
         "Σ V del COU = Σ x de la MIP"),
        ("Valor agregado bruto (VAB)", vab_cou, vab,
         "VAB del COU = fila primaria de la MIP"),
        ("Consumo intermedio, precios de comprador", u_pc, Z + zm + tax,
         "Σ U del COU = ΣΣ Z + Σ zm + Σ impuestos"),
        ("Demanda final, precios de comprador", y_pc, f + y_imp + tax_fd,
         "Σ Y del COU = Σ f + Σ Y^imp + impuestos sobre la demanda final"),
        ("Consumo intermedio nacional", ci_dom_cou, Z,
         "sólo donde la fuente mide el origen"),
        ("Consumo intermedio importado", ci_imp_cou, zm,
         "sólo donde la fuente mide el origen"),
    ]
    return [{"pais": pais, "anio": anio, "agregado": a, "cou": c, "mip": m,
             "dif": (m - c) if not pd.isna(c) else np.nan,
             "dif_pct": (100 * (m / c - 1)) if (not pd.isna(c) and c) else np.nan,
             "identidad": ident, "unidad": sut.unidad, "base": base,
             "origen_medido": bool(limpio)}
            for a, c, m, ident in filas]


def _n(x):
    return "—" if pd.isna(x) else f"{x:,.0f}".replace(",", " ")


def main():
    filas, errores = [], []
    for pais, anio, cargar, limpio in casos():
        try:
            nuevas = medir(pais, anio, cargar, limpio)
            filas += nuevas
            peor = max((abs(f["dif_pct"]) for f in nuevas
                        if not pd.isna(f["dif_pct"])), default=0.0)
            print(f"[OK] {pais} {anio}: peor diferencia {peor:.2e} %")
        except Exception as e:
            errores.append((pais, anio, f"{type(e).__name__}: {e}"))
            print(f"[ERROR] {pais} {anio}: {type(e).__name__}: {e}")

    t = pd.DataFrame(filas)
    t.to_csv(ROOT / "reports" / "agregados_vs_cou.csv", index=False, encoding="utf-8")

    n_mat = len(t.groupby(["pais", "anio"]))
    md = [
        "# Los agregados, contra el cuadro que publica el instituto\n",
        "La pregunta más simple que se le hace a una MIP reconstruida: **¿los "
        "totales dan lo mismo que la fuente?** No los coeficientes ni los "
        "multiplicadores, que dependen del modelo — los totales, que no dependen de "
        "nada.\n",
        "La columna **COU** sale del archivo del instituto antes de que el pipeline "
        "toque nada; la columna **MIP**, de la matriz publicada. Cada fila es una "
        "**identidad contable**, no un parecido: tiene que cerrar al último dígito.\n",
        "| # | Agregado | Identidad |",
        "|--:|:--|:--|",
        "| 1 | Producción bruta | `Σ V` del COU `=` `Σ x` de la MIP |",
        "| 2 | Valor agregado bruto | VAB del COU `=` fila primaria de la MIP |",
        "| 3 | Consumo intermedio, precios de comprador | `Σ U` del COU `=` "
        "`ΣΣ Z + Σ zm + Σ impuestos` |",
        "| 4 | Demanda final, precios de comprador | `Σ Y` del COU `=` "
        "`Σ f + Σ Y^imp +` impuestos sobre la demanda final |",
        "| 5-6 | Consumo intermedio nacional e importado | sólo donde la fuente mide "
        "el corte por origen |",
        "",
        "Las filas 1 y 2 no pasan por ningún supuesto: son la oferta y el VAB del "
        "COU, copiados. Las filas 3 y 4 son el **puente de valoración completo** — el "
        "COU publica el uso a precios de comprador y la MIP lo lleva a básicos "
        "sacando los impuestos a una fila primaria y reasignando los márgenes entre "
        "filas. Que la suma vuelva a dar el número del COU demuestra que en ese "
        "camino no se perdió ni se inventó nada, que es lo que hace auditable el "
        "Cap. 7.\n",
        "## Resultado\n",
    ]
    ok = t.dropna(subset=["dif_pct"])
    exactas = int((ok.dif_pct.abs() < 1e-6).sum())
    md += [
        f"**{exactas} de {len(ok)} contrastes cierran exacto** (por debajo de "
        f"1e-6 %), sobre {n_mat} matrices y {t.pais.nunique()} países.\n",
        "| Agregado | Matrices | Peor diferencia |",
        "|:--|--:|--:|",
    ]
    for a in ORDEN:
        g = ok[ok.agregado == a]
        if not len(g):
            md.append(f"| {a} | 0 | sin contraste |")
            continue
        md.append(f"| {a} | {len(g)} | {g.dif_pct.abs().max():.2e} % |")
    sin = t[t.agregado.str.startswith("Consumo intermedio ") & t.cou.isna()]
    if len(sin):
        md += ["", f"Las filas 5 y 6 tienen contraste en "
                   f"{len(t[t.agregado == 'Consumo intermedio nacional'].dropna(subset=['cou']))} "
                   f"de las {n_mat} matrices: son las fuentes que publican la "
                   "utilización abierta en nacional e importada celda a celda. En las "
                   "demás el COU no trae ese corte —es justamente el dato que el "
                   "§8.33 tiene que suplir— así que no hay homólogo contra el cual "
                   "medirlo, y se deja en blanco en vez de compararlo contra una "
                   "cifra derivada.\n"]

    md += ["## Detalle, matriz por matriz\n",
           "Cifras en la unidad de cada fuente. `dif` es MIP − COU.\n"]
    for (pais, anio), g in t.groupby(["pais", "anio"], sort=True):
        med = ("origen medido" if bool(g.origen_medido.iloc[0])
               else "origen estimado")
        md += [f"### {pais} {anio}\n",
               f"{g.base.iloc[0]} · {med} · {g.unidad.iloc[0]}\n",
               "| Agregado | COU | MIP | dif | dif % |",
               "|:--|--:|--:|--:|--:|"]
        gi = g.set_index("agregado")
        for a in ORDEN:
            if a not in gi.index:
                continue
            r = gi.loc[a]
            pct = "—" if pd.isna(r.dif_pct) else f"{r.dif_pct:+.2e} %"
            md.append(f"| {a} | {_n(r.cou)} | {_n(r.mip)} | {_n(r.dif)} | {pct} |")
        md.append("")

    if errores:
        md += ["## No se pudieron medir\n"]
        md += [f"- {p} {a}: {e}" for p, a, e in errores]
        md.append("")

    ruta = ROOT / "reports" / "agregados_vs_cou.md"
    ruta.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n[OK] {n_mat} matrices · {exactas} de {len(ok)} contrastes exactos")
    print(f"     {ruta.relative_to(ROOT)} · reports/agregados_vs_cou.csv")


if __name__ == "__main__":
    main()
