"""
Informe HTML por INDICADOR → PAÍS → AÑO, para compartir con el equipo.

No calcula nada: lee los dos CSV que ya emiten otros scripts y los renderiza.
Misma separación de responsabilidades que `presentacion_html.py`.

  reports/comparacion_dom_total.csv       <- scripts/comparar_dom_total.py
  reports/estado_ras.csv                  <- scripts/estado_ras.py
  reports/ras_celdas.csv  (+ _top, _sectores)  <- scripts/ras_celdas.py
  reports/multiplicadores_oficiales.csv   <- scripts/validacion_R/validar_todo.R
  reports/agregados_vs_cou.csv            <- scripts/agregados_vs_cou.py

Cinco indicadores, y dentro de cada uno los países con todos sus años:

  0. Los totales contra el COU     VBP, VAB, consumo intermedio y demanda final
                                   de la fuente contra los de la matriz
  1. Multiplicador de producción   Σᵢ lᵢⱼ
  2. Coeficiente técnico           Σᵢ aᵢⱼ  (y su apertura directo / indirecto)
  -. Qué es el RAS y por qué       el explicativo, y la respuesta a por qué el
                                   ajuste pasó de 10 matrices a 2
  3. Efecto del balanceo RAS       cuánto movió el único paso no reproducible
                                   con aritmética directa entre hojas
  4. El RAS celda a celda          qué celdas movió y cuánto le hace eso al
                                   multiplicador, sobre las 10 donde corría
  5. Contra el multiplicador       nuestro Σᵢ lᵢⱼ contra el del instituto,
     oficial                       sector por sector, donde hay MIP publicada

Uso:  py -3 scripts/informe_dom_total_html.py
Sale: output/informes_html/informe_dom_total.html
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import pandas as pd

SALIDA = ROOT / "output" / "informes_html" / "informe_dom_total.html"
PAISES = ["Argentina", "Brasil", "Colombia", "México", "Uruguay"]
OFICIAL = "MIP oficial INEGI"


# ── formato ──────────────────────────────────────────────────────────────────

def num(x, dec=4):
    if pd.isna(x):
        return "—"
    return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")


def pct(x, dec=1, signo=False):
    if pd.isna(x):
        return "—"
    s = f"{x:+.{dec}f}" if signo else f"{x:.{dec}f}"
    return s.replace(".", ",") + " %"


def sci(x):
    return "—" if pd.isna(x) else f"{x:.1e}".replace(".", ",")


def rango(lo, hi, dec=1, unidad=" %"):
    """«98,6 %» si los dos extremos coinciden, «97,7–99,8 %» si no.

    El informe se regenera cada vez que cambia el pipeline y el número de
    matrices con RAS cambió de nueve a una: una plantilla que siempre escribe
    un rango termina diciendo «98–98 %».
    """
    a, b = num(lo, dec), num(hi, dec)
    return f"{a}{unidad}" if a == b else f"{a}–{b}{unidad}"


def esc(s):
    """Los nombres de sector vienen de la fuente y pueden traer `&` o comillas.

    Sin esto, «Serviços de arquitetura […] e P & D» del IBGE rompe el atributo
    `title` que lo lleva completo.
    """
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


# ── datos ────────────────────────────────────────────────────────────────────

def cargar():
    d = pd.read_csv(ROOT / "reports" / "comparacion_dom_total.csv")
    r = pd.read_csv(ROOT / "reports" / "estado_ras.csv")
    r = r.rename(columns={"mult": "ras_mult"})
    # Los libros oficiales de INEGI no pasan por el balanceo —la matriz ya viene
    # construida— así que no tienen fila en estado_ras y no deben heredar la del
    # año reconstruido: la clave del cruce excluye esa variante.
    d["_k"] = d.pais + "|" + d.anio.astype(str)
    r["_k"] = r.pais + "|" + r.anio.astype(str)
    cols = ["_k", "modo", "desbalance", "discrepancia", "mueve", "negativos"]
    d = d.merge(r[cols], on="_k", how="left")
    d.loc[d.variante == OFICIAL, ["modo", "desbalance", "discrepancia",
                                  "mueve", "negativos"]] = None
    d.loc[d.variante == OFICIAL, "modo"] = "no aplica"
    return d.drop(columns="_k")


def cargar_celdas():
    """El RAS antes y ahora, y su detalle: `scripts/ras_celdas.py`.

    `ras_celdas.csv` trae los dos barridos con una columna `estado`. El de
    «antes» es el que tiene sustancia —las 10 matrices donde el ajuste corría— y
    es el que el equipo quiere mirar; el de «ahora» dice cuáles quedan.
    """
    rep = ROOT / "reports"
    rc = pd.read_csv(rep / "ras_celdas.csv")
    top = pd.read_csv(rep / "ras_celdas_top.csv")
    sec = pd.read_csv(rep / "ras_sectores.csv")
    antes = (rc[rc.estado == "antes"].sort_values("desbalance_entrada_pct",
                                                  ascending=False)
             .reset_index(drop=True))
    return antes, top, sec


def cargar_agregados():
    """Los agregados contra el COU: `scripts/agregados_vs_cou.py`."""
    return pd.read_csv(ROOT / "reports" / "agregados_vs_cou.csv")


# Contrastes que NO se muestran en el informe, y por qué. El dato sigue estando
# —en `reports/multiplicadores_oficiales.csv` y en `validacion_oficiales.md`, que
# es el reporte del arnés— así que esto no lo oculta: sólo lo saca de la
# presentación, donde el contraste no es comparable con los demás.
#
# Colombia 2021: el DANE no publicó la MUPNI de ese año, así que el corte por
# origen se traslada desde 2019. Es el único de los seis contrastes donde no se
# está midiendo el motor contra el instituto sino el costo de un dato faltante, y
# ponerlo al lado de los que sí tienen el dato del año invita a leerlo como si
# fuera lo mismo.
SIN_CONTRASTE = {("Colombia", 2021)}


def cargar_oficiales():
    """El contraste contra las MIP publicadas: `validacion_R/validar_todo.R`."""
    mo = pd.read_csv(ROOT / "reports" / "multiplicadores_oficiales.csv")
    fuera = pd.Series([(p, a) in SIN_CONTRASTE
                       for p, a in zip(mo.pais, mo.anio)], index=mo.index)
    mo = mo[~fuera].copy()
    # doméstica antes que total dentro de cada año: es el orden en que hay que
    # leerlas, porque la doméstica es la que se publica
    mo["_o"] = (mo.objeto != "doméstica").astype(int)
    return (mo.sort_values(["pais", "anio", "_o"], kind="stable")
              .drop(columns="_o").reset_index(drop=True))


# ── gráfico: un pequeño múltiplo por país ────────────────────────────────────
# Años equiespaciados y rotulados, NO un eje temporal continuo: Argentina salta
# de 1997 a 2004 y a 2018, y una línea entre esos puntos inventaría una
# trayectoria que no medimos. Dos puntos por año, unidos, es lo que hay.

W, H = 720, 168
MI, MD, MT, MB = 52, 14, 16, 30


def mini(g, col_dom, col_tot, lo, hi, uid, eje_y, dec=2):
    """Un pequeño múltiplo con TODO rotulado: eje, series y valores extremos.

    El gráfico tiene que poder leerse solo, fuera del informe y en una captura
    de pantalla proyectada: quien lo mira no siempre tiene al lado la leyenda ni
    puede pasar el cursor por los puntos. Por eso lleva el nombre del eje, el
    nombre de cada serie escrito sobre su propio punto —no en una leyenda
    aparte— y el valor del primer y del último año, que son los que fijan la
    lectura de la trayectoria.
    """
    n = len(g)
    px = lambda i: MI + (W - MI - MD) * ((i + 0.5) / n)
    py = lambda v: MT + (H - MT - MB) * (1 - (v - lo) / (hi - lo))

    paso = (hi - lo) / 4
    grid, ejes = [], []
    for k in range(5):
        v = lo + k * paso
        y = py(v)
        grid.append(f'<line class="g" x1="{MI}" y1="{y:.1f}" x2="{W - MD}" y2="{y:.1f}"/>')
        ejes.append(f'<text class="ay" x="{MI - 9}" y="{y + 3.5:.1f}">{num(v, dec)}</text>')
    # nombre del eje vertical, girado sobre el margen izquierdo
    ejes.append(f'<text class="eje" transform="translate(13,{(MT + H - MB) / 2:.0f}) '
                f'rotate(-90)">{esc(eje_y)}</text>')

    marcas, etiq = [], []
    for i, (_, r) in enumerate(g.iterrows()):
        x, yd, yt = px(i), py(r[col_dom]), py(r[col_tot])
        marcas.append(
            f'<g class="par"><title>{r.anio:.0f} · doméstica {num(r[col_dom])} · '
            f'total {num(r[col_tot])} ({pct(100 * (r[col_tot] / r[col_dom] - 1), 1, True)})</title>'
            f'<line class="con" x1="{x:.1f}" y1="{yt:.1f}" x2="{x:.1f}" y2="{yd:.1f}"/>'
            f'<circle class="mk tot" cx="{x:.1f}" cy="{yt:.1f}" r="4.5"/>'
            f'<circle class="mk dom" cx="{x:.1f}" cy="{yd:.1f}" r="4.5"/>'
            f'<rect class="hit" x="{x - 14:.1f}" y="{MT}" width="28" '
            f'height="{H - MT - MB}"/></g>')
        marcas.append(f'<text class="ax" x="{x:.1f}" y="{H - 9}">{r.anio:.0f}</text>')

        # Valor rotulado sólo en los extremos: en el medio se pisarían entre sí.
        if i in (0, n - 1):
            anchor = "start" if i == 0 else "end"
            dx = 9 if i == 0 else -9
            etiq.append(f'<text class="val tot" text-anchor="{anchor}" '
                        f'x="{x + dx:.1f}" y="{yt - 8:.1f}">{num(r[col_tot], dec)}</text>')
            etiq.append(f'<text class="val dom" text-anchor="{anchor}" '
                        f'x="{x + dx:.1f}" y="{yd + 15:.1f}">{num(r[col_dom], dec)}</text>')

    # Nombre de cada serie, escrito sobre el punto del último año.
    xu, ru = px(n - 1), g.iloc[-1]
    etiq.append(f'<text class="serie tot" text-anchor="end" x="{xu - 9:.1f}" '
                f'y="{py(ru[col_tot]) - 21:.1f}">matriz total</text>')
    etiq.append(f'<text class="serie dom" text-anchor="end" x="{xu - 9:.1f}" '
                f'y="{py(ru[col_dom]) + 28:.1f}">matriz doméstica (publicada)</text>')

    return (f'<svg viewBox="0 0 {W} {H}" class="mini" role="img" '
            f'aria-labelledby="t{uid}"><title id="t{uid}">{esc(eje_y)}, '
            f'doméstica contra total, por año</title>'
            + "".join(grid) + "".join(ejes) + "".join(marcas) + "".join(etiq)
            + "</svg>")


# ── bloques ──────────────────────────────────────────────────────────────────

def bloque_mult(d, lo, hi):
    out = []
    for i, pais in enumerate(PAISES):
        g = d[d.pais == pais].sort_values(["anio", "variante"])
        fs = "".join(f"""<tr>
        <td class="yr">{r.anio:.0f}</td><td class="var">{r.variante}</td>
        <td class="n">{num(r.dom_mult_medio)}</td>
        <td class="n">{num(r.dom_mult_mediano)}</td>
        <td class="n">{num(r.dom_mult_max)}</td>
        <td class="n">{num(r.dom_mult_pond)}</td>
        <td class="n sep">{num(r.tot_mult_medio)}</td>
        <td class="n gap">{pct(r.dif_mult_medio_pct, 2, True)}</td>
        <td class="n">{pct(r.importado_pct)}</td></tr>""" for _, r in g.iterrows())
        out.append(f"""<article class="pais" id="mult-{i}">
      <h3>{pais}<span class="meta">{len(g)} años · {g.n.max():.0f} sectores</span></h3>
      {mini(g, 'dom_mult_medio', 'tot_mult_medio', lo, hi, f'm{i}',
            'Multiplicador de producción, medio')}
      <div class="scroll"><table>
        <thead><tr><th>Año</th><th>Fuente</th>
          <th class="n">Medio</th><th class="n">Mediano</th><th class="n">Máximo</th>
          <th class="n">Ponderado</th><th class="n sep">Si fuera total</th>
          <th class="n">Δ</th><th class="n">Importado % CI</th></tr></thead>
        <tbody>{fs}</tbody></table></div>
    </article>""")
    return out


def bloque_coef(d, lo, hi):
    out = []
    for i, pais in enumerate(PAISES):
        g = d[d.pais == pais].sort_values(["anio", "variante"])
        fs = "".join(f"""<tr>
        <td class="yr">{r.anio:.0f}</td><td class="var">{r.variante}</td>
        <td class="n">{num(r.dom_directo_medio)}</td>
        <td class="n">{num(r.dom_a_max)}</td>
        <td class="n">{num(r.dom_indirecto_medio)}</td>
        <td class="n">{num(r.dom_ci_sobre_vbp)}</td>
        <td class="n sep">{num(r.tot_directo_medio)}</td>
        <td class="n gap">{pct(r.dif_directo_medio_pct, 2, True)}</td>
        <td class="n gap">{pct(r.dif_indirecto_medio_pct, 1, True)}</td></tr>"""
                       for _, r in g.iterrows())
        out.append(f"""<article class="pais" id="coef-{i}">
      <h3>{pais}<span class="meta">{len(g)} años · {g.n.max():.0f} sectores</span></h3>
      {mini(g, 'dom_directo_medio', 'tot_directo_medio', lo, hi, f'c{i}',
            'Coeficiente técnico Σᵢaᵢⱼ, medio')}
      <div class="scroll"><table>
        <thead><tr><th>Año</th><th>Fuente</th>
          <th class="n">Σᵢaᵢⱼ medio</th><th class="n">Σᵢaᵢⱼ máx.</th>
          <th class="n">Indirecto</th><th class="n">CI / VBP</th>
          <th class="n sep">Σᵢaᵢⱼ total</th><th class="n">Δ directo</th>
          <th class="n">Δ indirecto</th></tr></thead>
        <tbody>{fs}</tbody></table></div>
    </article>""")
    return out


CHIP = {"no hizo falta": ("ok", "no hizo falta"),
        "discrepancia": ("med", "sólo discrepancia"),
        "RAS": ("alto", "RAS completo"),
        "no aplica": ("na", "no aplica")}

# ── derivaciones ─────────────────────────────────────────────────────────────
# Cada paso: (etiqueta, fórmula, qué es). Se renderizan como una tabla de pasos
# numerados. El orden es el orden en que se calculan, no el de exposición: quien
# quiera rehacer un número a mano puede seguirlos de arriba abajo.

CADENA = [
    ("Oferta", "q<sub>p</sub> = Σ<sub>j</sub> V[j,p]",
     "Producción de cada <b>producto</b> p, sumando lo que aporta cada industria. "
     "<code>V</code> es la tabla de oferta del COU, industria × producto."),
    ("Producción", "g<sub>j</sub> = Σ<sub>p</sub> V[j,p]",
     "Producción de cada <b>industria</b> j. Es la misma tabla sumada en la otra "
     "dirección, y es el vector con el que se normaliza después."),
    ("Valoración", "U<sup>b</sup> = U<sup>c</sup> − impuestos − márgenes",
     "La utilización del COU viene a precios de <b>comprador</b>; la matriz se "
     "arma a precios <b>básicos</b>. Se retiran los impuestos sobre los productos "
     "y los márgenes de comercio y transporte, que se reasignan a las filas de "
     "los servicios que los prestan (Cap. 7)."),
    ("Origen", "U = U<sup>b</sup> · s &nbsp;&nbsp; con s<sub>p</sub> = OPB<sub>p</sub> / (OPB<sub>p</sub> + M<sub>p</sub>)",
     "Se separa el insumo <b>nacional</b> del importado. El importado sale de las "
     "celdas y se acumula en la fila primaria «consumo intermedio importado» "
     "(Cap. 8). Donde la fuente mide el corte celda a celda se usa el dato y "
     "<code>s</code> no interviene."),
    ("Balanceo", "RAS sobre U hasta que cierren las dos identidades",
     "Sólo si el cuadro publicado entra sin cuadrar. Es el indicador 3 de este "
     "informe (Cap. 11)."),
    ("Participaciones", "D = V · diag(q)<sup>−1</sup>",
     "Qué fracción de cada producto aporta cada industria. Sus columnas suman 1. "
     "<b>Es el paso donde las celdas dejan de coincidir con la fuente</b>: el COU "
     "es rectangular (productos × industrias) y la MIP es cuadrada."),
    ("Matriz", "Z = D · U",
     "La matriz de consumos intermedios, industria × industria, a precios "
     "básicos y sólo con insumo nacional. Es el Modelo D del Handbook, «estructura "
     "fija de ventas de producto» (Cap. 12), el mismo que usa el DANE."),
]

PASOS_MULT = [
    ("Coeficientes", "A = Z · diag(g)<sup>−1</sup> &nbsp;&nbsp;⟹&nbsp;&nbsp; a<sub>ij</sub> = z<sub>ij</sub> / g<sub>j</sub>",
     "Cada columna se divide por la producción de su industria: cuánto insumo "
     "nacional del sector i por unidad producida por el sector j."),
    ("Leontief", "L = (I − A)<sup>−1</sup> = I + A + A² + A³ + …",
     "La serie converge porque A ≥ 0 y sus columnas suman menos que 1. Cada "
     "término es una vuelta de compras: A es lo que el sector compra, A² lo que "
     "compran sus proveedores, y así."),
    ("Multiplicador", "m<sub>j</sub> = Σ<sub>i</sub> l<sub>ij</sub>",
     "La suma de la <b>columna</b> j de L: producción total que se activa en el "
     "país por cada unidad de demanda final del sector j."),
    ("Medio", "m̄ = (1/n) · Σ<sub>j</sub> m<sub>j</sub>",
     "Promedio simple sobre los n sectores. Es el que se compara entre países y "
     "entre años."),
    ("Ponderado", "m̄<sub>w</sub> = Σ<sub>j</sub> m<sub>j</sub> · g<sub>j</sub> / Σ<sub>j</sub> g<sub>j</sub>",
     "Pesa cada sector por su producción. Responde a cuánto se mueve el país si "
     "la demanda crece como está repartida hoy, en vez de tratar igual a un "
     "sector marginal y a uno que es el 10 % de la economía."),
]

PASOS_COEF = [
    ("Directo", "d<sub>j</sub> = Σ<sub>i</sub> a<sub>ij</sub>",
     "La suma de la columna de A: la <b>primera vuelta</b> de compras. Es la "
     "fracción de cada peso producido que el sector gasta en insumos nacionales."),
    ("Descomposición", "m<sub>j</sub> = 1 &nbsp;+&nbsp; d<sub>j</sub> &nbsp;+&nbsp; (m<sub>j</sub> − 1 − d<sub>j</sub>)",
     "Los tres tramos suman exacto: el <b>1</b> es producir lo que se demanda, "
     "<b>d</b> es lo que ese sector le compra a otros, y el resto son las vueltas "
     "siguientes (A², A³, …). Es el <b>efecto indirecto</b>."),
    ("Máximo", "max<sub>j</sub> d<sub>j</sub>",
     "El sector más intensivo en insumos nacionales del año. Sirve para ver si el "
     "promedio esconde un caso extremo."),
    ("Intensidad", "CI / VBP = ΣΣ z<sub>ij</sub> / Σ<sub>j</sub> g<sub>j</sub>",
     "Qué fracción del valor bruto de producción es consumo intermedio nacional. "
     "Es el agregado del que el coeficiente técnico es el detalle sectorial."),
]

PASOS_RAS = [
    ("Identidad por producto", "q<sub>p</sub> + M<sub>p</sub> = Σ<sub>j</sub> u<sub>pj</sub> + Σ y<sub>p</sub>",
     "Todo lo que se ofrece de un producto —producción más importaciones— tiene "
     "que usarse: como insumo de alguna industria o como demanda final."),
    ("Identidad por industria", "g<sub>j</sub> = Σ<sub>p</sub> u<sub>pj</sub> + VA<sub>j</sub>",
     "Lo que produce una industria tiene que igualar lo que gasta: insumos más "
     "valor agregado, impuestos e insumo importado."),
    ("Desbalance de entrada", "máx |oferta − uso| / q",
     "Cuánto incumple esas dos identidades el cuadro <b>tal como lo publica el "
     "instituto</b>. Mide la calidad de la fuente, no la del cálculo: si el "
     "cuadro cierra solo, el RAS no corre."),
    ("Ajuste", "u<sub>pj</sub> ← r<sub>p</sub> · u<sub>pj</sub> · s<sub>j</sub>, iterando",
     "Se escalan filas y columnas alternadamente hasta que los dos márgenes "
     "cierren a la vez. Las celdas negativas —variación de existencias— quedan "
     "fuera y vuelven con su valor exacto (Box 11.3)."),
    ("Movió", "ΣΣ |u<sup>final</sup> − u<sup>inicial</sup>| / ΣΣ u",
     "Todo lo que el ajuste desplazó, sumado en valor absoluto sobre las celdas "
     "y medido contra el tamaño de la utilización. Es cuánto se apartó la matriz "
     "del dato publicado, en total; el indicador 4 lo abre celda por celda."),
]


PASOS_CELDAS = [
    ("Qué se compara", "u<sup>inicial</sup> = la utilización que publica el instituto",
     "El punto de partida es el cuadro leído, después de valorar a precios básicos "
     "y de separar el origen. Es el último estado en que cada celda todavía es el "
     "dato de la fuente."),
    ("Contra qué", "u<sup>final</sup> = la misma tabla después del RAS",
     "Escalar filas y columnas alternadamente hasta que la oferta y el uso cierren "
     "a la vez. Las celdas negativas quedan fuera y vuelven con su valor exacto."),
    ("Celdas tocadas", "#{ |Δu<sub>pj</sub>| &gt; 0 } / #{ u<sup>inicial</sup><sub>pj</sub> ≠ 0 }",
     "El denominador son las celdas que el ajuste <b>puede</b> mover: el RAS es "
     "multiplicativo, así que una celda en cero se queda en cero por construcción "
     "y contarla diluiría el número."),
    ("Cuánto se mueven", "mediana de |Δu<sub>pj</sub>| / |u<sup>inicial</sup><sub>pj</sub>|",
     "El cambio de la celda típica, en porcentaje de sí misma. La mediana y no el "
     "promedio: unas pocas celdas chicas con cambios grandes corren la media y no "
     "describen lo que pasa en el cuadro."),
    ("Concentración", "celdas que juntan el 50 % de ΣΣ|Δu|",
     "Si el ajuste se apoyara en un puñado de celdas habría que ir a mirarlas una "
     "por una. Cuantas más hagan falta para juntar la mitad del movimiento, más "
     "parejo está repartido."),
    ("Efecto en el uso", "m<sub>j</sub>(con RAS) − m<sub>j</sub>(sin RAS)",
     "La misma cadena dos veces cambiando sólo <code>U</code>. Es la pregunta que "
     "importa: cuánto de lo que el equipo lee depende del único paso no "
     "reproducible a mano."),
]

# Las tres causas del desbalance de entrada, cada una con su tratamiento. No es
# una lista de arreglos: es lo que hay que poder explicar cuando alguien
# pregunta por qué el RAS dejó de correr.
# Qué es el RAS, en el orden en que hay que contarlo a alguien que nunca lo vio.
# No es la definición del manual: es la respuesta a «¿por qué tocan ustedes el
# dato del instituto?», que es lo que en realidad se está preguntando.
QUE_ES_RAS = [
    ("El cuadro tiene dos identidades",
     "q<sub>p</sub> + M<sub>p</sub> = Σ<sub>j</sub> u<sub>pj</sub> + Σy<sub>p</sub>"
     " &nbsp;y&nbsp; g<sub>j</sub> = Σ<sub>p</sub> u<sub>pj</sub> + VA<sub>j</sub>",
     "Todo lo que se ofrece de un producto tiene que usarse, y todo lo que "
     "produce una industria tiene que igualar lo que gasta. Son las dos "
     "identidades del cuadro de oferta y utilización, y la MIP se construye "
     "suponiendo que se cumplen: si no se cumplen, la matriz que sale no cierra "
     "y sus multiplicadores no significan nada."),
    ("A veces el cuadro publicado no las cumple", "oferta − uso ≠ 0",
     "No es un error del instituto: publica cifras que vienen de fuentes "
     "distintas —encuestas, registros, balanza de pagos— y redondeadas, y el "
     "cuadro que difunde puede no cerrar al peso. Además nosotros lo "
     "transformamos: llevarlo a precios básicos y separar el insumo importado "
     "puede abrir un residuo que en el cuadro original no estaba."),
    ("El RAS lo cierra escalando filas y columnas",
     "u<sub>pj</sub> ← r<sub>p</sub> · u<sub>pj</sub> · s<sub>j</sub>, iterando",
     "Multiplica cada fila por un factor para que dé su total, después cada "
     "columna por otro para que dé el suyo, y repite hasta que las dos cosas se "
     "cumplan a la vez. Es el método del <b>Cap. 11 del Handbook</b>, el estándar "
     "internacional; conserva el signo y la estructura relativa del cuadro, y "
     "sólo redistribuye lo que haga falta para cerrarlo."),
    ("Por qué se lo quiere ver acotado",
     "es el único paso no reproducible con aritmética directa",
     "Todos los demás pasos —valorar, separar el origen, `Z = D·U`— se pueden "
     "rehacer a mano desde las hojas del libro. El RAS no: es iterativo. Por eso "
     "cada libro declara si lo usó y cuánto movió, y por eso el indicador 4 lo "
     "abre celda por celda. <b>Un paso legítimo que no se puede auditar a mano "
     "hay que publicarlo medido.</b>"),
    ("Y por qué preferimos no usarlo", "discrepancia estadística con nombre",
     "Cuando el residuo es chico hay una alternativa mejor: anotarlo en una "
     "columna propia de demanda final, «discrepancia estadística», como hacen "
     "las cuentas nacionales. <b>No se modifica ninguna celda leída</b>, el "
     "residuo queda en un solo lugar identificado y es reversible. El RAS queda "
     "para cuando el residuo es demasiado grande como para llamarlo así."),
]

PASOS_AGR = [
    ("Producción bruta", "Σ<sub>jp</sub> V[j,p] &nbsp;=&nbsp; Σ<sub>j</sub> x<sub>j</sub>",
     "La matriz de oferta del COU contra el vector de producción de la MIP. No "
     "interviene ningún supuesto: es el dato copiado."),
    ("Valor agregado bruto", "VAB<sup>COU</sup> = VAB<sup>MIP</sup>",
     "El VAB que declara el cuadro contra la fila primaria de la matriz. Tampoco "
     "pasa por ningún reparto."),
    ("Consumo intermedio",
     "Σ U<sup>comprador</sup> &nbsp;=&nbsp; ΣΣ Z + Σ zm + Σ impuestos",
     "El <b>puente de valoración completo</b>. El COU publica el uso a precios de "
     "comprador; la MIP lo lleva a básicos sacando los impuestos a una fila "
     "primaria y reasignando los márgenes entre filas. Que la suma vuelva al "
     "número del COU prueba que ahí no se perdió ni se inventó nada."),
    ("Demanda final",
     "Σ Y<sup>comprador</sup> &nbsp;=&nbsp; Σ f + Σ Y<sup>imp</sup> + impuestos",
     "El mismo puente, del otro lado del cuadro: lo que la cuña impositiva se "
     "llevó de las columnas de demanda final y no del uso intermedio."),
]

CAUSAS_RAS = [
    ("Ajuste CIF/FOB", "M<sub>p</sub> = IMPO<sub>p</sub> + Ajuste<sub>p</sub> &lt; 0",
     "Los bienes se importan a valor CIF, que ya lleva adentro el flete y el "
     "seguro, y la fuente lo descuenta imputándolo a las filas que <b>prestan</b> "
     "ese servicio. En esas filas la importación neta queda negativa —el INDEC "
     "2018 anota 7.513.861 de importación contra un ajuste de −12.050.618— y la "
     "oferta doméstica supera a la oferta total a precios básicos. Ese sobrante "
     "es flete nacional que se usó viajando dentro del valor de los bienes "
     "importados, y se anota con nombre en su propia columna de demanda final."),
    ("Origen medido en otra valoración",
     "participación a precios de comprador → celda a precios básicos",
     "Donde la fuente mide el corte por origen lo hace a precios de <b>comprador</b>, "
     "y la matriz se arma en <b>básicos</b>. La cuña de impuestos no pesa igual "
     "sobre el producto nacional que sobre el importado —el combustible uruguayo "
     "de 2017 se lleva el 40 % de su fila— así que la participación no se traslada "
     "sola. Lo que la fuente mide es el <b>patrón</b>: qué industrias compran "
     "nacional y cuáles importado. Lo que se sabe exacto es el <b>total</b> de la "
     "fila. El patrón medido se escala hasta dar ese total."),
    ("Producciones negativas", "V[j,p] &lt; 0",
     "Las fuentes publican alguna celda de producción negativa: son ajustes de "
     "reclasificación, no producción, y dejarlas dentro mete participaciones "
     "negativas en <code>D</code>. Llevarlas a cero tampoco sirve, porque sube la "
     "oferta del producto por ese monto. El monto se netea dentro de la misma fila "
     "de producto, contra su mayor productor: la oferta por producto queda idéntica "
     "a la de la fuente y <code>D</code> no tiene negativos."),
]

PASOS_OFI = [
    ("Homólogo", "matriz doméstica ↔ matriz doméstica",
     "Lo primero es que los dos objetos sean el mismo. El Cuadro 5 del DANE y la "
     "Tabela 15 del IBGE son domésticos; el Cuadro 7 y el Cuadro 8 son totales y "
     "por construcción dan más."),
    ("Partición común", "agregar Z y x, después A y L",
     "Cuando las clasificaciones no coinciden se agregan las dos matrices a la "
     "partición común de la tabla correlativa oficial. <b>La L se recalcula "
     "después de agregar</b>: sumar columnas de L daría otro número."),
    ("Multiplicador", "m<sub>j</sub> = Σ<sub>i</sub> l<sub>ij</sub>",
     "La suma de columna de cada Leontief, la nuestra y la del instituto. Brasil "
     "es el único donde la oficial se lee directo: el IBGE publica su L."),
    ("Diferencia", "100 · (m<sup>nuestro</sup><sub>j</sub> / m<sup>oficial</sup><sub>j</sub> − 1)",
     "Sector por sector. Se reporta la <b>mediana</b> del valor absoluto —el "
     "sector típico— junto al promedio y al peor caso, porque los tres dicen "
     "cosas distintas cuando la diferencia está concentrada."),
]


def _pasos(titulo, pasos, nota=""):
    fs = "".join(f"""      <tr><td class="pn">{i}</td><td class="pl">{a}</td>
        <td class="pf">{b}</td><td class="pd">{c}</td></tr>"""
                 for i, (a, b, c) in enumerate(pasos, 1))
    return f"""<details class="deriv" open>
      <summary>{titulo}</summary>
      <div class="scroll"><table class="pasos"><tbody>{fs}</tbody></table></div>
      {f'<p class="cap">{nota}</p>' if nota else ''}
    </details>"""


def bloque_ras(d):
    out = []
    mx = d.mueve.max()
    for i, pais in enumerate(PAISES):
        g = d[d.pais == pais].sort_values(["anio", "variante"])
        fs = []
        for _, r in g.iterrows():
            cl, txt = CHIP.get(r.modo if isinstance(r.modo, str) else "no aplica",
                               ("na", "—"))
            if pd.isna(r.mueve):
                barra = '<span class="cero">—</span>'
            else:
                ancho = 0.0 if mx == 0 else 100 * r.mueve / mx
                barra = (f'<span class="bar"><i style="width:{ancho:.1f}%"></i></span>'
                         if ancho > 0 else '<span class="cero">no movió</span>')
            fs.append(f"""<tr>
        <td class="yr">{r.anio:.0f}</td><td class="var">{r.variante}</td>
        <td><span class="chip {cl}">{txt}</span></td>
        <td class="n">{sci(r.desbalance)}</td>
        <td class="n">{pct(100 * r.mueve, 4) if not pd.isna(r.mueve) else "—"}</td>
        <td class="bc">{barra}</td>
        <td class="n">{"—" if pd.isna(r.negativos) else f"{r.negativos:.0f}"}</td>
        <td class="n">{pct(r.celdas_dA_neg_pct, 2)}</td>
        <td class="n">{sci(r.min_dcol_A)}</td></tr>""")
        out.append(f"""<article class="pais" id="ras-{i}">
      <h3>{pais}<span class="meta">{len(g)} años</span></h3>
      <div class="scroll"><table>
        <thead><tr><th>Año</th><th>Fuente</th><th>Balanceo</th>
          <th class="n">Desbalance de entrada</th><th class="n">Movió</th>
          <th>&nbsp;</th><th class="n">Celdas fijadas</th>
          <th class="n">Celdas de A que bajan</th>
          <th class="n">Mín. Δ Σᵢaᵢⱼ</th></tr></thead>
        <tbody>{"".join(fs)}</tbody></table></div>
    </article>""")
    return out


AGREG = ["Producción bruta (VBP)",
         "Valor agregado bruto (VAB)",
         "Consumo intermedio, precios de comprador",
         "Demanda final, precios de comprador",
         "Consumo intermedio nacional",
         "Consumo intermedio importado"]


def bloque_agregados(ag):
    """Una tarjeta por país: cada matriz, cada agregado, COU contra MIP."""
    out = []
    for i, pais in enumerate(PAISES):
        g = ag[ag.pais == pais]
        if not len(g):
            continue
        fs = []
        for anio, h in g.groupby("anio", sort=True):
            hi = h.set_index("agregado")
            celdas = []
            for a in AGREG:
                if a not in hi.index:
                    celdas.append('<td class="n">—</td><td class="n">—</td>')
                    continue
                r = hi.loc[a]
                if pd.isna(r.cou):
                    celdas.append('<td class="n" colspan="2">'
                                  '<span class="cero">no lo publica</span></td>')
                else:
                    exacto = abs(r.dif_pct) < 1e-6
                    celdas.append(
                        f'<td class="n">{num(r.cou, 0)}</td>'
                        f'<td class="n {"ok" if exacto else "gap"}">'
                        f'{"=" if exacto else pct(r.dif_pct, 4, True)}</td>')
            fs.append(f'<tr><td class="yr">{anio:.0f}</td>' + "".join(celdas) + "</tr>")
        enc = "".join(f'<th class="n sep" colspan="2">{a.replace(", precios de comprador", "")}</th>'
                      for a in AGREG)
        out.append(f"""<article class="pais" id="agr-{i}">
      <h3>{pais}<span class="meta">{h.unidad.iloc[0]}</span></h3>
      <div class="scroll"><table class="agr">
        <thead><tr><th rowspan="2">Año</th>{enc}</tr>
        <tr>{"".join('<th class="n sep">COU</th><th class="n">MIP − COU</th>' for _ in AGREG)}</tr></thead>
        <tbody>{"".join(fs)}</tbody></table></div>
    </article>""")
    return out


def _aviso_convergencia(rc):
    """Las matrices donde el RAS agota las iteraciones, dichas arriba de todo.

    Es la clase de cosa que no puede quedar sólo en una tarjeta: quien lea el
    indicador por encima tiene que enterarse igual de que hay un cuadro donde el
    ajuste no cierra del todo.
    """
    malas = rc[~rc.convergio.astype(bool)]
    if not len(malas):
        cuantas = ("En la única que queda" if len(rc) == 1 else f"En las {len(rc)}")
        return (f'<p>{cuantas} el ajuste <b>cierra</b>: las dos identidades quedan '
                'en el orden de la doble precisión.</p>')
    quienes = ", ".join(f"<b>{r.pais} {r.anio:.0f}</b>" for _, r in malas.iterrows())
    peor = malas.desbalance_post_pct.max()
    return (f'<p><span class="chip med">a tener en cuenta</span> En {quienes} el ajuste '
            f'<b>no llega a cerrar</b>: agota el tope de iteraciones y deja hasta un '
            f'{pct(peor, 3)} de la oferta de un producto sin cuadrar. El RAS admite '
            f'solución sólo si los márgenes son compatibles con el patrón de ceros del '
            f'cuadro, y ahí no lo son. El residuo cae en productos sin uso intermedio, '
            f'así que no entra en <code>Z</code> ni en el multiplicador —queda en la '
            f'demanda final del libro—, pero está declarado en cada tarjeta.</p>')


def bloque_celdas(rc, top):
    """Una tarjeta por matriz con RAS: el agregado arriba, las celdas debajo."""
    out = []
    for i, (_, r) in enumerate(rc.iterrows()):
        g = top[(top.pais == r.pais) & (top.anio == r.anio)]
        fs = "".join(f"""<tr>
        <td class="var" title="{esc(c.prod_cod)} · {esc(c.producto)}">{esc(str(c.producto)[:38])}</td>
        <td class="var" title="{esc(c.ind_cod)} · {esc(c.industria)}">{esc(str(c.industria)[:38])}</td>
        <td class="n">{num(c.antes, 0)}</td>
        <td class="n">{num(c.despues, 0)}</td>
        <td class="n gap">{num(c.delta, 0)}</td>
        <td class="n gap">{pct(c.delta_pct, 2, True)}</td></tr>""" for _, c in g.iterrows())
        # Un RAS que agota las iteraciones no es un detalle de implementación:
        # deja identidades abiertas y hay que decir cuáles, en la misma tarjeta
        # y no en una nota al pie.
        aviso = "" if r.convergio else f"""
      <p class="cap"><span class="chip med">no converge</span> El ajuste agotó las
      {num(r.iteraciones, 0)} iteraciones y dejó abierto un
      {pct(r.desbalance_post_pct, 3)} de la oferta en {esc(r.abiertos)}. El RAS
      tiene solución sólo si los márgenes son compatibles con el patrón de ceros
      del cuadro; acá no lo son. Son productos <b>sin uso intermedio</b> —toda su
      oferta va a una única columna de demanda final—, así que el residuo queda
      fuera de <code>Z</code> y no toca ni los coeficientes ni el multiplicador,
      pero sí queda en la demanda final del libro.</p>"""
        chip = ('<span class="chip med">requiere el ajuste</span>' if r.sigue_con_ras
                else '<span class="chip ok">cierra sin ajuste</span>')
        out.append(f"""<article class="pais" id="cel-{i}">
      <h3>{r.pais} {r.anio:.0f} {chip}<span class="meta">{r.n_prod:.0f} productos ×
        {r.n_ind:.0f} industrias · {num(r.iteraciones, 0)} iteraciones ·
        {esc(r.unidad)}</span></h3>{aviso}
      <div class="cifras">
        <div class="cif"><b>{pct(r.desbalance_entrada_pct, 2)}</b><span>desbalance
          con el que entraba el peor producto</span></div>
        <div class="cif"><b>{pct(r.pct_movidas, 1)}</b><span>de las
          {num(r.celdas_no_nulas, 0)} celdas no nulas se mueven</span></div>
        <div class="cif"><b>{pct(r.mediana_pct, 3)}</b><span>cambia la celda
          mediana, sobre sí misma</span></div>
        <div class="cif"><b>{num(r.celdas_50pct, 0)}</b><span>celdas juntan la mitad
          del ajuste ({num(r.celdas_90pct, 0)} el 90 %)</span></div>
        <div class="cif"><b>{pct(r.mult_dif_pct, 3, True)}</b><span>multiplicador
          medio, con RAS contra sin RAS</span></div>
      </div>
      <p class="cap">Suben {num(r.suben, 0)} celdas y bajan {num(r.bajan, 0)}; el ajuste
      completo mueve el {pct(r.mueve_pct, 4)} de la utilización. {num(r.negativos_fijos, 0)}
      celdas negativas quedaron fijas. El sector que más siente el balanceo es
      <b>{esc(r.peor_sector_nombre)}</b>, con {pct(r.peor_sector_dif_pct, 3, True)}.</p>
      <div class="scroll"><table>
        <thead><tr><th>Producto</th><th>Industria</th>
          <th class="n">Antes</th><th class="n">Después</th>
          <th class="n">Δ</th><th class="n">Δ %</th></tr></thead>
        <tbody>{fs}</tbody></table></div>
      <p class="cap">Las {len(g)} celdas que más se movieron, de
      {num(r.celdas_movidas, 0)}. El resto, en <code>output/libros_auxiliares/ras_celdas.xlsx</code>.</p>
    </article>""")
    return out


# Bandas de acuerdo entre nuestro multiplicador y el del instituto. El corte de
# 0,1 % es el redondeo con el que publican; el de 1 %, lo que cambiaría una
# lectura de política; arriba de 5 % ya son sectores que hay que mirar de a uno.
BANDAS = [(0.1, "≤ 0,1 %", "ok"), (1.0, "≤ 1 %", "ok"),
          (5.0, "≤ 5 %", "med"), (float("inf"), "> 5 %", "alto")]


def bloque_oficiales(mo):
    out = []
    claves = list(mo.groupby(["pais", "anio", "objeto"], sort=False).groups)
    for i, (pais, anio, objeto) in enumerate(claves):
        g = mo[(mo.pais == pais) & (mo.anio == anio) & (mo.objeto == objeto)]
        a = g.dif_pct.abs()
        medio_n, medio_o = g.mult_nuestro.mean(), g.mult_oficial.mean()

        # el límite inferior arranca por debajo de cero para que un sector que
        # reproduce el oficial exacto caiga en la primera banda y no se pierda
        prev, cel = -1.0, []
        for lim, etq, cl in BANDAS:
            k = int(((a > prev) & (a <= lim)).sum())
            cel.append(f'<div class="cif"><b class="{cl}">{k}</b>'
                       f'<span>sector{"" if k == 1 else "es"} {etq}</span></div>')
            prev = lim

        peor = g.reindex(a.sort_values(ascending=False).index).head(12)
        fs = "".join(f"""<tr>
        <td class="var" title="{esc(s.sector)} · {esc(s.nombre)}">{esc(str(s.nombre)[:46])}</td>
        <td class="n">{num(s.mult_nuestro)}</td>
        <td class="n sep">{num(s.mult_oficial)}</td>
        <td class="n gap">{num(s.dif)}</td>
        <td class="n gap">{pct(s.dif_pct, 2, True)}</td></tr>""" for _, s in peor.iterrows())

        out.append(f"""<article class="pais" id="ofi-{i}">
      <h3>{pais} {anio:.0f} · matriz {objeto}<span class="meta">{len(g)} sectores ·
        {esc(g.fuente.iloc[0])}</span></h3>
      <div class="cifras">
        <div class="cif"><b>{num(medio_n)} vs {num(medio_o)}</b><span>multiplicador
          medio, nuestro contra oficial</span></div>
        <div class="cif"><b>{pct(100 * (medio_n / medio_o - 1), 2, True)}</b>
          <span>diferencia en el promedio</span></div>
        <div class="cif"><b>{pct(a.median(), 3)}</b><span>diferencia del sector
          mediano</span></div>
        <div class="cif"><b>{pct(a.max(), 2)}</b><span>peor sector</span></div>
      </div>
      <div class="cifras">{"".join(cel)}</div>
      <div class="scroll"><table>
        <thead><tr><th>Sector</th><th class="n">Nuestro</th>
          <th class="n sep">Oficial</th><th class="n">Δ</th>
          <th class="n">Δ %</th></tr></thead>
        <tbody>{fs}</tbody></table></div>
      <p class="cap">Los {len(peor)} sectores que más se apartan, de {len(g)}. La serie
      completa está en <code>reports/multiplicadores_oficiales.csv</code>.</p>
    </article>""")
    return out


# ── página ───────────────────────────────────────────────────────────────────

def main():
    d = cargar()
    lo_m = min(d.dom_mult_medio.min(), d.tot_mult_medio.min())
    hi_m = max(d.dom_mult_medio.max(), d.tot_mult_medio.max())
    pad = 0.06 * (hi_m - lo_m)
    lo_m, hi_m = lo_m - pad, hi_m + pad
    lo_c = min(d.dom_directo_medio.min(), d.tot_directo_medio.min())
    hi_c = max(d.dom_directo_medio.max(), d.tot_directo_medio.max())
    padc = 0.06 * (hi_c - lo_c)
    lo_c, hi_c = lo_c - padc, hi_c + padc

    ras_si = int((d.modo == "RAS").sum())
    ras_no = int((d.modo == "no hizo falta").sum())
    ras_disc = int((d.modo == "discrepancia").sum())
    nav_p = "".join(f'<a href="#{{k}}-{i}">{p}</a>' for i, p in enumerate(PAISES))

    rc, top, sec = cargar_celdas()
    mo = cargar_oficiales()
    ag = cargar_agregados()
    nav_agr = "".join(f'<a href="#agr-{i}">{p}</a>' for i, p in enumerate(PAISES))
    ag_ok = ag.dropna(subset=["dif_pct"])
    nav_celdas = "".join(f'<a href="#cel-{i}">{r.pais} {r.anio:.0f}</a>'
                         for i, (_, r) in enumerate(rc.iterrows()))
    nav_ofi = "".join(
        f'<a href="#ofi-{i}">{p} {a:.0f}<span style="color:var(--muted)"> · {o}</span></a>'
        for i, (p, a, o) in enumerate(mo.groupby(["pais", "anio", "objeto"],
                                                 sort=False).groups))
    # La brecha de definición en Colombia, calculada acá y no escrita a mano:
    # es el mismo COU leído con las dos definiciones, así que sale de comparar
    # los dos objetos oficiales del mismo año.
    co = mo[mo.pais == "Colombia"].groupby(["anio", "objeto"]).mult_oficial.mean()
    mo_def = " y ".join(
        f"la total del {a:.0f} da {pct(100 * (co[(a, 'total')] / co[(a, 'doméstica')] - 1), 0, True)}"
        for a in sorted({k[0] for k in co.index}))

    html = PLANTILLA.format(
        cadena=_pasos("Del cuadro de oferta y utilización a la matriz Z",
                      CADENA,
                      "Los pasos 3 y 4 son los que cambian de fuente a fuente, y por eso "
                      "cada año declara cuál le tocó. Todo lo demás es idéntico en las 39."),
        p_mult=_pasos("Cómo se calcula el multiplicador", PASOS_MULT),
        p_coef=_pasos("Cómo se calcula el coeficiente técnico", PASOS_COEF),
        p_ras=_pasos("Cómo se mide el efecto del balanceo", PASOS_RAS),
        n=len(d),
        paises=len(PAISES),
        anios_min=int(d.anio.min()), anios_max=int(d.anio.max()),
        mult_dom_lo=num(d.dom_mult_medio.min(), 2), mult_dom_hi=num(d.dom_mult_medio.max(), 2),
        mult_tot_lo=num(d.tot_mult_medio.min(), 2), mult_tot_hi=num(d.tot_mult_medio.max(), 2),
        d_lo=pct(d.dif_mult_medio_pct.min(), 1, True),
        d_hi=pct(d.dif_mult_medio_pct.max(), 1, True),
        coef_lo=num(d.dom_directo_medio.min()), coef_hi=num(d.dom_directo_medio.max()),
        ras_si=ras_si, ras_disc=ras_disc, ras_no=ras_no,
        n_sut=ras_si + ras_disc + ras_no,
        ras_intactas=ras_disc + ras_no,
        ras_rotos=int((d.min_dA < -1e-9).sum()),
        min_col=num(d.min_dcol_A.min(), 2), min_mult=num(d.min_dmult.min(), 2),
        nav_mult=nav_p.replace("{k}", "mult"),
        nav_coef=nav_p.replace("{k}", "coef"),
        nav_ras=nav_p.replace("{k}", "ras"),
        b_mult="\n".join(bloque_mult(d, lo_m, hi_m)),
        b_coef="\n".join(bloque_coef(d, lo_c, hi_c)),
        b_ras="\n".join(bloque_ras(d)),
        p_celdas=_pasos("Cómo se mide el ajuste celda a celda", PASOS_CELDAS),
        p_que_es=_pasos("El balanceo, de la identidad contable a la decisión",
                        QUE_ES_RAS),
        rc_mult_lo=pct(rc.mult_dif_pct.abs().min(), 4),
        p_causas=_pasos("Tres particularidades de las fuentes, y cómo se tratan",
                        CAUSAS_RAS,
                        "Las tres se identifican abriendo el ajuste celda por celda, "
                        "que es el detalle que este indicador publica: en el agregado "
                        "no se distinguen de un residuo cualquiera."),
        p_agr=_pasos("Las cuatro identidades que se verifican", PASOS_AGR),
        agr_exactos=f"{int((ag_ok.dif_pct.abs() < 1e-6).sum()):,}".replace(",", " "),
        agr_total=f"{len(ag_ok):,}".replace(",", " "),
        agr_mat=len(ag.groupby(["pais", "anio"])),
        agr_peor=f"{ag_ok.dif_pct.abs().max():.1e}".replace(".", ",") + " %",
        agr_origen=int(ag[(ag.agregado == "Consumo intermedio importado")
                          & ag.cou.notna()].shape[0]),
        nav_agr=nav_agr,
        b_agr="\n".join(bloque_agregados(ag)),
        rc_resueltas=int((~rc.sigue_con_ras).sum()),
        p_ofi=_pasos("Cómo se compara contra la matriz del instituto", PASOS_OFI),
        rc_n=len(rc),
        rc_cuantas=("la única matriz" if len(rc) == 1 else f"las {len(rc)} matrices"),
        rc_paises=(f"{rc.pais.iloc[0]} {rc.anio.iloc[0]:.0f}" if len(rc) == 1
                   else " y ".join(sorted(rc.pais.unique()))),
        rc_pct=rango(rc.pct_movidas.min(), rc.pct_movidas.max(), 1),
        rc_med=rango(rc.mediana_pct.min(), rc.mediana_pct.max(), 2),
        rc_mult_max=pct(rc.mult_dif_pct.abs().max(), 3),
        rc_sect=f"{len(sec):,}".replace(",", " "),
        rc_sobre1=("ninguno" if int(rc.sectores_sobre_1pct.sum()) == 0
                   else f"sólo {int(rc.sectores_sobre_1pct.sum())}"),
        rc_celdas=f"{int(rc.celdas_movidas.sum()):,}".replace(",", " "),
        rc_aviso=_aviso_convergencia(rc),
        mo_casos=len(mo.groupby(["pais", "anio"]).size()),
        **{k: pct(mo[(mo.pais == p_) & (mo.anio == a_)
                     & (mo.objeto == "doméstica")].dif_pct.abs().median(), 2)
           for k, (p_, a_) in {"ofi_br": ("Brasil", 2015), "ofi_mx": ("México", 2013),
                               "ofi_co19": ("Colombia", 2019)}.items()},
        mo_fuera=" y ".join(f"{p_} {a_}" for p_, a_ in sorted(SIN_CONTRASTE)),
        mo_def=mo_def,
        nav_celdas=nav_celdas, nav_ofi=nav_ofi,
        b_celdas="\n".join(bloque_celdas(rc, top)),
        b_ofi="\n".join(bloque_oficiales(mo)),
    )
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(html, encoding="utf-8")
    print(f"[OK] {SALIDA.relative_to(ROOT)}  ({len(html):,} bytes, {len(d)} matrices)")


PLANTILLA = """<title>Indicadores de las 39 matrices</title>
<style>
  :root {{
    --ground:#F4F6F5; --surface:#FFFFFF; --sunk:#EDF1F0; --raise:#FBFCFC;
    --ink:#131B1A; --ink-2:#3D4A48; --muted:#5C6A68; --hair:#DCE3E1;
    --dom:#009486; --tot:#B0561F;
    /* El teal de las marcas da 3,76:1 sobre blanco: alcanza para un punto de
       11 px y para un número de 26 px, no para texto chico. Los textos usan
       este paso más oscuro (5,37:1) y las marcas siguen con --dom. */
    --dom-ink:#00786D;
    --ok:#2F7D5B; --med:#8A6D1F; --alto:#A33B1E;
    --serif:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
    --sans:"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,sans-serif;
    --mono:ui-monospace,"Cascadia Mono",Consolas,"DejaVu Sans Mono",monospace;
  }}
  @media (prefers-color-scheme: dark) {{
    :root:not([data-theme="light"]) {{
      --ground:#0D1211; --surface:#151D1C; --sunk:#111817; --raise:#1A2322;
      --ink:#E8EDEB; --ink-2:#C2CCCA; --muted:#94A3A0; --hair:#26302E;
      --dom:#1F9E90; --tot:#C87A38; --dom-ink:#4FBFB0;
      --ok:#5DAE86; --med:#C3A24E; --alto:#DB7C5E;
    }}
  }}
  :root[data-theme="dark"] {{
    --ground:#0D1211; --surface:#151D1C; --sunk:#111817; --raise:#1A2322;
    --ink:#E8EDEB; --ink-2:#C2CCCA; --muted:#94A3A0; --hair:#26302E;
    --dom:#1F9E90; --tot:#C87A38; --dom-ink:#4FBFB0;
    --ok:#5DAE86; --med:#C3A24E; --alto:#DB7C5E;
  }}

  body {{
    background:var(--ground); color:var(--ink); font-family:var(--sans);
    font-size:16px; line-height:1.6; margin:0;
    padding:0 clamp(16px,4vw,44px) 90px; -webkit-font-smoothing:antialiased;
  }}
  .wrap {{ max-width:1060px; margin:0 auto; }}
  p {{ max-width:66ch; color:var(--ink-2); }}
  b {{ color:var(--ink); font-weight:600; }}
  code {{ font-family:var(--mono); font-size:0.87em; background:var(--sunk);
    padding:0.1em 0.34em; border-radius:3px; color:var(--ink); }}

  header {{ padding:54px 0 32px; }}
  .eyebrow {{ font-family:var(--mono); font-size:11.5px; letter-spacing:0.13em;
    text-transform:uppercase; color:var(--muted); margin:0 0 16px; }}
  h1 {{ font-family:var(--serif); font-size:clamp(32px,5vw,50px); font-weight:600;
    line-height:1.08; letter-spacing:-0.015em; margin:0 0 16px; max-width:20ch;
    text-wrap:balance; }}
  .lede {{ font-size:18px; max-width:64ch; margin:0; }}

  .cifras {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(196px,1fr));
    gap:1px; background:var(--hair); border:1px solid var(--hair);
    border-radius:5px; overflow:hidden; margin:30px 0 0; }}
  .cif {{ background:var(--surface); padding:18px 20px; }}
  .cif b {{ display:block; font-family:var(--serif); font-size:26px; line-height:1.15;
    color:var(--dom); font-variant-numeric:tabular-nums; font-weight:600; }}
  .cif span {{ font-size:13px; color:var(--muted); }}
  .cif b.ok {{ color:var(--ok); }}
  .cif b.med {{ color:var(--med); }}
  .cif b.alto {{ color:var(--alto); }}
  .pais .cifras {{ margin:0 0 14px; }}
  .pais .cifras + .cifras {{ margin-top:-13px; }}
  .pais .cif b {{ font-size:21px; }}

  .ind {{ margin-top:64px; }}
  .ind > h2 {{ font-family:var(--serif); font-size:30px; font-weight:600; margin:0;
    letter-spacing:-0.012em; display:flex; align-items:baseline; gap:14px; }}
  .ind > h2 .k {{ font-family:var(--mono); font-size:12px; letter-spacing:0.09em;
    color:var(--muted); border:1px solid var(--hair); border-radius:99px;
    padding:3px 10px; flex:none; }}
  .formula {{ font-family:var(--mono); font-size:13.5px; color:var(--dom-ink);
    margin:10px 0 0; }}
  .nav {{ display:flex; flex-wrap:wrap; gap:7px; margin:18px 0 4px;
    padding-bottom:16px; border-bottom:1px solid var(--hair); }}
  .nav a {{ font-size:12.5px; color:var(--ink-2); text-decoration:none;
    border:1px solid var(--hair); background:var(--surface);
    border-radius:99px; padding:4px 13px; }}
  .nav a:hover, .nav a:focus-visible {{ border-color:var(--dom); color:var(--dom-ink); }}

  .pais {{ margin-top:34px; scroll-margin-top:20px; }}
  .pais h3 {{ font-size:15.5px; font-weight:600; margin:0 0 12px;
    display:flex; align-items:baseline; gap:12px; }}
  .pais h3::before {{ content:""; width:3px; height:13px; background:var(--dom);
    border-radius:1px; flex:none; }}
  .pais h3 .meta {{ font-family:var(--mono); font-size:11px; color:var(--muted);
    font-weight:400; letter-spacing:0.03em; }}

  .mini {{ width:100%; height:auto; display:block; background:var(--surface);
    border:1px solid var(--hair); border-radius:5px 5px 0 0; border-bottom:0; }}
  .mini .g {{ stroke:var(--hair); stroke-width:1; }}
  .mini .ay, .mini .ax {{ font-family:var(--mono); font-size:10px; fill:var(--muted); }}
  .mini .eje {{ font-family:var(--sans); font-size:10.5px; fill:var(--muted);
    text-anchor:middle; letter-spacing:0.02em; }}
  .mini .val {{ font-family:var(--mono); font-size:10px; font-weight:600;
    font-variant-numeric:tabular-nums; }}
  .mini .serie {{ font-family:var(--sans); font-size:10.5px; font-weight:600; }}
  .mini .val.dom, .mini .serie.dom {{ fill:var(--dom-ink); }}
  .mini .val.tot, .mini .serie.tot {{ fill:var(--tot); }}
  .mini .ay {{ text-anchor:end; }}
  .mini .ax {{ text-anchor:middle; }}
  .mini .con {{ stroke:var(--tot); stroke-width:2; opacity:0.38; }}
  .mini .mk {{ stroke:var(--surface); stroke-width:2; }}
  .mini .mk.dom {{ fill:var(--dom); }}
  .mini .mk.tot {{ fill:var(--tot); }}
  .mini .hit {{ fill:transparent; }}
  .mini .par:hover .mk {{ stroke-width:3; }}
  .mini .par:hover .con {{ opacity:0.8; }}
  .mini + .scroll {{ border-radius:0 0 5px 5px; }}

  .leyenda {{ display:flex; gap:18px; align-items:center; font-size:12.5px;
    color:var(--ink-2); margin:14px 0 0; flex-wrap:wrap; }}
  .leyenda i {{ width:10px; height:10px; border-radius:50%; display:inline-block;
    margin-right:6px; vertical-align:-1px; }}

  .scroll {{ overflow-x:auto; border:1px solid var(--hair); border-radius:5px;
    background:var(--surface); }}
  table {{ border-collapse:collapse; width:100%; font-size:13px; }}
  th, td {{ padding:8px 12px; text-align:left; border-bottom:1px solid var(--hair);
    white-space:nowrap; }}
  thead th {{ font-family:var(--mono); font-size:10px; letter-spacing:0.06em;
    text-transform:uppercase; color:var(--muted); font-weight:400;
    background:var(--sunk); vertical-align:bottom; }}
  tbody tr:last-child td {{ border-bottom:0; }}
  tbody tr:hover td {{ background:var(--raise); }}
  .n {{ text-align:right; font-family:var(--mono); font-variant-numeric:tabular-nums; }}
  td.yr {{ font-family:var(--mono); font-variant-numeric:tabular-nums; }}
  td.var {{ color:var(--muted); font-size:12px; }}
  .sep {{ border-left:1px solid var(--hair); }}
  td.gap {{ color:var(--tot); }}

  .chip {{ font-size:11.5px; padding:2px 9px; border-radius:99px;
    border:1px solid currentColor; white-space:nowrap; }}
  .chip.ok {{ color:var(--ok); }}
  .chip.med {{ color:var(--med); }}
  .chip.alto {{ color:var(--alto); }}
  .chip.na {{ color:var(--muted); }}
  td.bc {{ width:120px; }}
  .bar {{ display:block; width:100px; height:7px; background:var(--sunk);
    border-radius:2px; overflow:hidden; }}
  .bar i {{ display:block; height:100%; background:var(--alto); border-radius:2px; }}
  .cero {{ font-family:var(--mono); font-size:11px; color:var(--muted); }}

  /* ── derivaciones ── */
  .deriv {{ margin:18px 0 0; }}
  .deriv > summary {{
    cursor:pointer; font-size:13px; font-weight:600; color:var(--ink);
    padding:9px 14px; background:var(--sunk); border:1px solid var(--hair);
    border-radius:5px; list-style:none; display:flex; align-items:center; gap:9px;
  }}
  .deriv > summary::-webkit-details-marker {{ display:none; }}
  .deriv > summary::before {{
    content:"▸"; color:var(--dom-ink); font-size:11px; transition:transform .15s;
  }}
  .deriv[open] > summary::before {{ transform:rotate(90deg); }}
  .deriv > summary:focus-visible {{ outline:2px solid var(--dom); outline-offset:2px; }}
  .deriv[open] > summary {{ border-radius:5px 5px 0 0; border-bottom:0; }}
  .deriv .scroll {{ border-radius:0 0 5px 5px; }}
  table.pasos td {{ vertical-align:top; white-space:normal; }}
  td.pn {{
    width:26px; font-family:var(--mono); font-size:11px; color:var(--muted);
    text-align:right; padding-right:0;
  }}
  td.pl {{ width:130px; font-size:12.5px; font-weight:600; }}
  td.pf {{
    width:290px; font-family:var(--mono); font-size:12.5px; color:var(--dom-ink);
    line-height:1.75;
  }}
  td.pf sub, td.pf sup {{ font-size:0.72em; }}
  td.pd {{ font-size:12.5px; color:var(--ink-2); line-height:1.55; min-width:260px; }}

  .cap {{ font-size:12.5px; color:var(--muted); margin:9px 0 0; max-width:74ch; }}
  footer {{ margin-top:70px; border-top:1px solid var(--hair); padding-top:20px;
    font-size:12.5px; color:var(--muted); }}
  footer p {{ color:var(--muted); margin:0 0 6px; }}
</style>

<div class="wrap">
  <header>
    <p class="eyebrow">CEPAL · Reconstrucción de MIP desde COU · UN Handbook F74 Rev. 1</p>
    <h1>Los indicadores de las {n} matrices, indicador por indicador</h1>
    <p class="lede">Todo lo que se publica se deriva de la <b>Z doméstica</b>: las celdas
    llevan sólo insumo de origen nacional y el importado va en una fila primaria. Acá
    está cada indicador abierto por país y por año, y al lado, cuánto valdría si se
    hubiera usado la matriz total.</p>
    <div class="cifras">
      <div class="cif"><b>{n}</b><span>matrices, {paises} países, {anios_min}–{anios_max}</span></div>
      <div class="cif"><b>{mult_dom_lo}–{mult_dom_hi}</b><span>rango del multiplicador medio (doméstica)</span></div>
      <div class="cif"><b>{d_lo} a {d_hi}</b><span>cuánto subiría con la matriz total</span></div>
      <div class="cif"><b>{ras_no} · {ras_disc} · {ras_si}</b><span>sin balanceo · sólo discrepancia · RAS completo</span></div>
      <div class="cif"><b>{rc_mult_max}</b><span>lo más que vale el RAS sobre un multiplicador medio</span></div>
      <div class="cif"><b>{mo_casos}</b><span>años con MIP oficial contra la cual medir</span></div>
      <div class="cif"><b class="ok">{agr_exactos}/{agr_total}</b><span>agregados que cierran exacto contra el COU</span></div>
    </div>
  </header>

  <section class="ind" id="origen">
    <h2><span class="k">PUNTO DE PARTIDA</span>De dónde sale cada número</h2>
    <p>Todos los indicadores se calculan sobre la misma matriz <code>Z</code>, y esa
    matriz sale del cuadro de oferta y utilización que publica cada instituto. Ésta es
    la cadena completa, en el orden en que se ejecuta. La sección siguiente verifica
    que los totales de esa cadena son los del cuadro original.</p>
    {cadena}

    <h3 style="margin-top:30px">Qué mide cada fuente y qué se estima</h3>
    <p>Dos pasos de la cadena dependen de cuánto detalle publique el instituto. Donde
    publica el dato celda a celda, se usa el dato. Donde lo publica sólo por producto
    —un número por fila— se aplica el criterio que prescribe el propio Handbook:
    repartirlo dentro de la fila con la misma tasa. Cada año declara cuál le tocó.</p>
    <div class="leyenda">
      <span><span class="chip ok">medido</span> valoración y origen vienen celda a celda</span>
      <span><span class="chip med">origen medido</span> sólo el corte nacional/importado</span>
      <span><span class="chip alto">proporcionalidad</span> ambos se estiman por fila</span>
    </div>
    <p class="cap">«Proporcionalidad» es el <i>proportional adjustment</i> del §7.76 para
    impuestos y márgenes, y el <i>import proportionality assumption</i> del §8.33 para el
    origen. El propio §8.33 advierte que el método «works much better with large numbers
    of products (for example, 10,000) as opposed to, say, fewer than 100 products», y
    nuestras aperturas van de 66 a 262 productos; el §8.38 pide usarlo sólo después de
    agotar el dato directo, que es exactamente el orden que sigue el repositorio.</p>
  </section>

  <section class="ind" id="agregados">
    <h2><span class="k">LA PRUEBA DE ENTRADA</span>Los totales, contra el cuadro del instituto</h2>
    <p class="formula">Σ V = Σ x &nbsp;·&nbsp; VAB<sup>COU</sup> = VAB<sup>MIP</sup> &nbsp;·&nbsp; Σ U = ΣΣ Z + Σ zm + Σ impuestos</p>
    <p>Antes de discutir un multiplicador conviene contestar la pregunta simple:
    <b>¿los totales dan lo mismo que la fuente?</b> Los coeficientes dependen del
    modelo y se pueden discutir; los totales no dependen de nada. Si no cierran, hay
    un problema de lectura y todo lo demás sobra.</p>
    <p>Cada fila de abajo es una <b>identidad contable</b>, no un parecido. La columna
    <b>COU</b> sale del archivo del instituto antes de que el pipeline toque nada; la
    columna <b>MIP</b>, de la matriz publicada.</p>
    {p_agr}
    <div class="cifras">
      <div class="cif"><b class="ok">{agr_exactos} de {agr_total}</b><span>contrastes que
        cierran exacto, sobre {agr_mat} matrices</span></div>
      <div class="cif"><b>{agr_peor}</b><span>peor diferencia de todas, que es
        precisión de punto flotante</span></div>
      <div class="cif"><b>{agr_origen}</b><span>matrices donde la fuente además
        publica el corte por origen, y también cierra</span></div>
    </div>
    <p>Las dos primeras filas —producción bruta y valor agregado— <b>no pasan por
    ningún supuesto</b>: son la oferta y el VAB del COU, copiados. Las dos siguientes
    son el <b>puente de valoración completo</b>: el COU publica el uso a precios de
    comprador y la MIP lo lleva a básicos sacando los impuestos a una fila primaria y
    reasignando los márgenes de comercio y transporte entre filas. Que la suma vuelva a
    dar el número del COU demuestra que en ese camino no se perdió ni se inventó nada,
    y es lo que hace auditable el Cap. 7.</p>
    <p>Las dos últimas sólo tienen contra qué compararse donde la fuente <b>mide</b> el
    corte nacional / importado celda a celda. Donde no lo mide, la casilla queda vacía
    y lo dice: ése es justamente el dato que el §8.33 tiene que suplir, y compararlo
    contra una cifra que nosotros mismos derivamos no probaría nada.</p>
    <div class="nav">{nav_agr}</div>
    {b_agr}
    <p class="cap">«=» significa que la diferencia está por debajo de 1e-6 %. Las
    cifras van en la unidad de cada fuente. Detalle completo en
    <code>reports/agregados_vs_cou.md</code>.</p>
  </section>

  <section class="ind">
    <h2><span class="k">INDICADOR 1</span>Multiplicador de producción</h2>
    <p class="formula">mⱼ = Σᵢ lᵢⱼ &nbsp;·&nbsp; L = (I − A)⁻¹ &nbsp;·&nbsp; UN Handbook Cap. 20</p>
    <p>Cuánta producción total se activa por cada unidad de demanda final del sector
    <code>j</code>. Sobre la matriz doméstica mide producción <b>del propio país</b>:
    es la lectura de profundidad de la cadena local.</p>
    {p_mult}
    <div class="leyenda">
      <span><i style="background:var(--dom)"></i>Z doméstica <b>(publicado)</b></span>
      <span><i style="background:var(--tot)"></i>Z total (nacional + importada)</span>
      <span style="color:var(--muted)">Eje vertical común a los cinco países. Pasá el
      cursor por cada año para ver las cifras.</span>
    </div>
    <div class="nav">{nav_mult}</div>
    {b_mult}
  </section>

  <section class="ind">
    <h2><span class="k">INDICADOR 2</span>Coeficiente técnico</h2>
    <p class="formula">aᵢⱼ = zᵢⱼ / xⱼ &nbsp;·&nbsp; A = Z · diag(g)⁻¹ &nbsp;·&nbsp; UN Handbook Cap. 20</p>
    <p>Cuánto insumo nacional del sector <code>i</code> hace falta por unidad producida
    por el sector <code>j</code>. La suma de la columna es el <b>efecto directo</b>: la
    primera vuelta de compras. El resto del multiplicador es el <b>efecto indirecto</b>,
    las vueltas siguientes, y es el que más se altera al cambiar la definición de la
    matriz.</p>
    {p_coef}
    <div class="leyenda">
      <span><i style="background:var(--dom)"></i>Z doméstica <b>(publicado)</b></span>
      <span><i style="background:var(--tot)"></i>Z total (nacional + importada)</span>
    </div>
    <div class="nav">{nav_coef}</div>
    {b_coef}
  </section>

  <section class="ind">
    <h2><span class="k">EL BALANCEO</span>Qué es el RAS y por qué lo usamos</h2>
    <p>Es el paso que más preguntas genera, así que conviene explicarlo antes de
    mostrar sus cifras: <b>es el único momento de toda la cadena en que se modifica una
    celda que el instituto publicó</b>. Todo lo demás copia, valora o multiplica.</p>
    {p_que_es}
    <h3 style="margin-top:34px">Por qué el ajuste interviene en {ras_si} de {n_sut}
      matrices</h3>
    <p>Porque el balanceo es el <b>último recurso</b> de la cadena, no un paso fijo. Un
    cuadro entra sin cerrar por razones concretas, y cada una tiene un tratamiento
    contable propio que no requiere tocar celdas. El pipeline aplica ese tratamiento y
    reserva el RAS para lo que queda.</p>
    <p>Son tres particularidades que las fuentes publican y que hay que llevar a su
    lugar en la matriz: el <b>ajuste CIF/FOB</b>, el <b>corte por origen medido en otra
    valoración</b> y las <b>producciones negativas</b>. Resueltas donde corresponde, el
    cuadro entra cumpliendo las identidades: {ras_no} de {n_sut} matrices cierran solas
    y {ras_disc} anotan un residuo con nombre en la demanda final, sin modificar una
    celda leída.</p>
    <p>El indicador 4 abre el balanceo celda por celda sobre las {rc_n} matrices cuyo
    cuadro entra sin cerrar, y ahí queda fijado el orden de magnitud del que se está
    hablando: aun dejándolo cerrar todo el desbalance de entrada, <b>el RAS mueve el
    multiplicador medio entre {rc_mult_lo} y {rc_mult_max}</b>. Es un paso acotado y
    medido, no una fuente de diferencias.</p>
    <p class="cap"><b>Qué no explica el RAS.</b> Conviene tenerlo claro porque es la
    confusión fácil. Las diferencias de nuestras matrices contra las <b>MIP oficiales</b>
    —Argentina 1997 es el caso más visible— no vienen del balanceo, y se puede
    demostrar: el RAS mueve <code>U</code>, y las sumas de columna de <code>Z</code>
    son las sumas de columna de <code>U</code>; contra el cuadro 12 del INDEC nuestras
    <b>columnas coinciden hasta 6,8e-06</b> y la diferencia está toda en las filas. Las
    filas son la matriz <code>D</code>, o sea el detalle de productos con que se reparte
    cada producto entre industrias. Es el mismo problema que Colombia tenía y que se
    cerró pasando de 66 a 392 productos, no con balanceo.</p>
  </section>

  <section class="ind">
    <h2><span class="k">INDICADOR 3</span>Cuánto interviene el balanceo, matriz por matriz</h2>
    <p class="formula">min Σ |uᵢⱼ − u⁰ᵢⱼ| sujeto a las dos identidades &nbsp;·&nbsp; UN Handbook Cap. 11</p>
    <p><b>{ras_intactas} de las {n_sut} matrices que pasan por el cuadro de oferta y
    utilización se arman sin modificar una sola celda leída</b> —{ras_no} entran
    cuadradas y {ras_disc} anotan su residuo como discrepancia estadística en la
    demanda final— y {ras_si} necesita el ajuste. El RAS es el <b>único paso de toda la cadena que no se puede rehacer con
    aritmética directa entre hojas</b>, así que es el que un auditor quiere ver acotado.
    Sólo corre si el cuadro publicado entra sin cumplir las identidades: el «desbalance
    de entrada» mide la calidad del cuadro del instituto, no la del pipeline. Cuando el
    residuo es macro y no estructural se anota como discrepancia estadística en la
    demanda final, sin tocar ninguna celda de la utilización.</p>
    {p_ras}
    <p>Las dos últimas columnas son la consecuencia medida: correr el balanceo por
    separado en cada versión de la matriz rompe la monotonía <b>en celdas sueltas</b> de
    <code>A</code> —en {ras_rotos} de las {n} matrices, y son exactamente aquellas donde
    el RAS actúa—, pero <b>nunca en la suma de la columna</b>, que es el coeficiente
    técnico, ni en el multiplicador: el mínimo de las dos es {min_col} en las {n}.</p>
    <div class="leyenda">
      <span><span class="chip ok">no hizo falta</span> el cuadro cierra solo</span>
      <span><span class="chip med">sólo discrepancia</span> residuo macro a demanda final</span>
      <span><span class="chip alto">RAS completo</span> se ajustaron celdas de U</span>
      <span><span class="chip na">no aplica</span> matriz ya publicada por el instituto</span>
    </div>
    <div class="nav">{nav_ras}</div>
    {b_ras}
    <p class="cap">«Movió» es todo lo que el ajuste desplazó, sumado en valor absoluto
    sobre las celdas y medido contra el tamaño de la utilización; la barra lo escala
    contra el mayor de las {n} matrices. «Celdas fijadas» son las negativas que quedan
    fuera del RAS —variación de existencias legítima— y vuelven con su valor exacto.</p>
  </section>

  <section class="ind">
    <h2><span class="k">INDICADOR 4</span>El RAS, celda a celda</h2>
    <p class="formula">u<sub>pj</sub> ← r<sub>p</sub> · u<sub>pj</sub> · s<sub>j</sub> &nbsp;·&nbsp; Δu<sub>pj</sub> = u<sup>final</sup><sub>pj</sub> − u<sup>inicial</sup><sub>pj</sub></p>
    <p>Acá está el balanceo abierto celda por celda sobre <b>las {rc_n} matrices cuyo
    cuadro de origen entra sin cumplir las identidades</b> —{rc_paises}—: la utilización
    antes y después, cuánto se movió cada celda y qué le hace eso al multiplicador.</p>
    <p>Es deliberadamente <b>la cota superior</b>: mide lo que el RAS movería si se lo
    dejara cerrar todo el desbalance de entrada, sin tratar antes las tres
    particularidades de la sección anterior. Publicado así, el número no depende de
    ninguna decisión de método — es el techo del efecto que el ajuste puede tener sobre
    estas matrices. Cada tarjeta declara con qué desbalance entra el cuadro y si, con
    esas tres tratadas, la matriz cierra sola.</p>
    {p_causas}
    {p_celdas}
    <p>Sobre lo que el ajuste hacía, hay que leer dos números y no uno, porque dicen
    cosas opuestas y los dos son ciertos. <b>El RAS tocaba casi todas las celdas</b>
    —{rc_pct} de las que no están en cero, porque escalar una fila entera mueve todo lo
    que hay en ella— pero <b>las movía muy poco</b>: la celda mediana cambiaba
    {rc_med}. No era un ajuste que reescribiera el cuadro; era uno que lo empujaba
    parejo hasta cerrarlo.</p>
    <p>Y lo que importa para el uso: sobre el <b>multiplicador medio</b> el ajuste
    completo vale a lo sumo <b>{rc_mult_max}</b>. De los {rc_sect} sectores de las
    {rc_n} matrices, {rc_sobre1} pasa del 1 % de diferencia entre correr el balanceo y
    no correrlo. <b>El resultado que el equipo lee no depende del ajuste</b> —ni siquiera
    en su cota superior—, y eso es lo que esta medición deja documentado.</p>
    {rc_aviso}
    <details class="deriv">
      <summary>Ver el detalle de las {rc_n} matrices, celda por celda</summary>
      <div class="scroll" style="padding:4px 16px 18px">
        <div class="nav">{nav_celdas}</div>
        {b_celdas}
      </div>
    </details>
    <p class="cap">El contrafáctico «sin RAS» no es una matriz alternativa: en el Modelo
    D la matriz de participaciones <code>D = V·q̂⁻¹</code> sale de la oferta y el RAS deja
    <code>V</code> intacta, igual que la producción <code>g</code>. Entre las dos
    versiones lo único que cambia es <code>U</code>, así que todo lo que se mueve
    después es consecuencia directa de estas celdas. El detalle completo —las
    {rc_celdas} celdas que el ajuste toca, con nombre de producto y de industria— está
    en <code>output/libros_auxiliares/ras_celdas.xlsx</code>, una hoja por matriz.</p>
  </section>

  <section class="ind">
    <h2><span class="k">INDICADOR 5</span>Contra el multiplicador que publica el instituto</h2>
    <p class="formula">m<sup>nuestro</sup><sub>j</sub> − m<sup>oficial</sup><sub>j</sub> &nbsp;·&nbsp; sector por sector</p>
    <p>De las {n} matrices, {mo_casos} tienen un homólogo oficial contra el que medir el
    multiplicador: los demás años no tienen MIP publicada por el instituto, así que no
    hay contra qué contrastarlos. Todo esto corre en <b>R</b>, leyendo los libros ya
    publicados y los archivos oficiales, sin compartir una línea con el motor en
    Python.</p>
    {p_ofi}
    <p><b>Antes de comparar cualquier número hay que fijar la definición</b>, porque es
    lo que más ruido causa. La matriz que publicamos es la <b>doméstica</b> —el insumo
    importado va en fila primaria— y su homólogo es el Cuadro 5 del DANE o la Tabela 15
    del IBGE, no el Cuadro 7. La <b>total</b> trata el insumo importado como endógeno y
    da necesariamente más: en Colombia, {mo_def}. Esa brecha no es error de nadie; cada
    fila de abajo declara con cuál de las dos está comparada.</p>
    <p><b>Lo que hace comparable un contraste es una sola cosa: que la fuente mida el
    corte por origen de ese año.</b> Los {mo_casos} años de abajo son todos años donde
    lo mide, y ahí el multiplicador reproduce al del instituto en el orden de la décima
    de punto: el sector mediano queda a {ofi_br} en Brasil, {ofi_mx} en México y
    {ofi_co19} en Colombia 2019.</p>
    <p class="cap">Donde la fuente <b>no</b> mide el origen del año, la diferencia ya no
    mide el motor sino el costo del dato que falta, y ponerla al lado de las otras
    invita a leerla como si fuera lo mismo. Por eso {mo_fuera} queda fuera de este
    cuadro —el DANE no publicó la MUPNI de ese año y el corte se traslada desde 2019—;
    la cifra está igual en <code>reports/multiplicadores_oficiales.csv</code> y en
    <code>reports/validacion_oficiales.md</code>.</p>
    <div class="nav">{nav_ofi}</div>
    {b_ofi}
    <p class="cap">El multiplicador <b>no se agrega sumando</b>. Donde las dos
    clasificaciones no coinciden —Colombia publica a 68 actividades y el COU trae 61— se
    agregan <code>Z</code> y <code>x</code> a la partición común del anexo 2 del DANE y
    recién ahí se recalculan <code>A</code> y <code>L</code>, con la misma operación de
    los dos lados. Generado por <code>scripts/validacion_R/validar_todo.R</code>.</p>
  </section>

  <footer>
    <p>Generado por <code>scripts/informe_dom_total_html.py</code> desde
    <code>reports/comparacion_dom_total.csv</code>, <code>reports/estado_ras.csv</code>,
    <code>reports/ras_celdas.csv</code> (con su detalle y sus sectores) y
    <code>reports/multiplicadores_oficiales.csv</code>. La página no calcula: todas las
    cifras salen de esos archivos.</p>
    <p>Industria × industria, Modelo D (estructura fija de ventas de producto), precios
    básicos, matriz doméstica. Argentina 1997 y 2004–2023 · Brasil 2010–2021 ·
    Colombia 2014–2024 · México 2008, 2012, 2013 y 2018 · Uruguay 2012, 2016 y 2017.</p>
  </footer>
</div>
"""

if __name__ == "__main__":
    main()
