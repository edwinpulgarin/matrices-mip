"""
Informe HTML autocontenido del componente de empleo (MIP con cuenta satélite de empleo).

    py -3 scripts/empleo_informe.py   → output/informes_html/informe_empleo.html

Usa el estilo de scripts/estructural_informe_plantilla.html (mismo bloque <style>) y los libros de empleo/MIP_con_empleo/.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
BASE = ROOT / "empleo" / "MIP_con_empleo"
OUT = ROOT / "output" / "informes_html" / "informe_empleo.html"
FOCO = {"México": 2018, "Brasil": 2015, "Argentina": 2023, "Colombia": 2023, "Uruguay": 2017}
CARPETA = {"México": "Mexico", "Brasil": "Brasil", "Argentina": "Argentina", "Colombia": "Colombia",
           "Uruguay": "Uruguay"}


def libro(p, a):
    return BASE / CARPETA[p] / f"MIP_empleo_{CARPETA[p]}_{a}.xlsx"


def actividades(p, a):
    d = pd.read_excel(libro(p, a), sheet_name="Empleo por actividad", header=3, dtype={"Código": str})
    ecol = next(c for c in d.columns if str(c).startswith("e total"))
    pr = pd.read_excel(libro(p, a), sheet_name="Prioritarios y ocupaciones", header=3, dtype={"Código": str})
    pr = pr[pr["Código"].notna() & pr["Actividad"].notna() & pr["Motivo"].notna()]
    occ = {}
    for _, r in pr.iterrows():
        tops = []
        for k, kp in (("Ocupación principal", "%"), ("Segunda", "%.1"), ("Tercera", "%.2")):
            if k in pr.columns and isinstance(r.get(k), str):
                tops.append([re.sub(r"^\S+ · ", "", r[k]), float(r[kp])])
        occ[str(r["Código"])] = tops
    filas = []
    for _, r in d.iterrows():
        c = str(r["Código"])
        filas.append(dict(c=c, a=str(r["Actividad"]), E=round(float(r["Empleo"])), m=round(float(r["% mujeres"]), 4),
                          s=round(float(r["% asalariados"]), 4), h=round(float(r["% calificación alta"]), 4),
                          b=round(float(r["% baja"]), 4), mu=None if pd.isna(r["Multiplicador de empleo"]) else
                          round(float(r["Multiplicador de empleo"]), 3), e=round(float(r[ecol]), 4),
                          px=round(float(r["Empleo"]) and float(r["% del empleo total"]) or 0, 5),
                          p=r["Prioritario"] == "sí", mo=str(r["Motivo"]) if isinstance(r["Motivo"], str) else "",
                          o=occ.get(c, [])))
    return dict(filas=filas, escala=str(ecol).split("por ", 1)[1].rstrip(")"))


def main():
    P = pd.read_csv(BASE / "resumen_panel.csv")
    panel = P[["pais", "anio", "empleo", "mujeres", "asalariados", "calif_alta", "calif_media", "calif_baja", "mult_empleo",
               "prioritarios", "empleo_exportaciones", "unidad", "actividades", "encuesta"]].round(5).to_dict(orient="records")
    exp = {f"{p} {a}": actividades(p, a) for p, a in FOCO.items()}
    tipo2 = json.loads((ROOT / "reports" / "metodologia_empleo" / "datos.json").read_text(encoding="utf-8"))["tipo2"]
    datos = dict(panel=panel, foco=FOCO, explorador=exp, tipo2=tipo2)
    plantilla = (ROOT / "scripts" / "estructural_informe_plantilla.html").read_text(encoding="utf-8")
    estilo = re.search(r"<style>.*?</style>", plantilla, re.S).group(0)
    fuentes = re.search(r'<link rel="preconnect".*?display=swap">', plantilla, re.S).group(0)
    html = HTML.replace("{{N}}", str(len(P))).replace("{{FUENTES}}", fuentes).replace("{{ESTILO}}", estilo).replace(
        "{{DATOS}}", json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    OUT.write_text(html, encoding="utf-8")
    print(f"→ {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB)")


HTML = r"""<title>Empleo en las MIP</title>
<meta name="claude:viewport-fit-sides" content="cover">
{{FUENTES}}
{{ESTILO}}
<style>
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 18px }
.kpi { background: var(--panel); border: 1px solid var(--rule); border-radius: 8px; padding: 12px 14px; min-width: 0 }
.kpi .pais { font: 600 15px var(--f-display) }
.kpi .big { font: 500 22px var(--f-data); font-variant-numeric: tabular-nums; margin: 2px 0 }
.kpi dl { display: grid; grid-template-columns: 1fr auto; gap: 1px 10px; margin: 6px 0 0; font-size: 12.5px }
.kpi dt { color: var(--muted) } .kpi dd { margin: 0; font-family: var(--f-data); text-align: right; font-variant-numeric: tabular-nums }
.bar { display: flex; height: 8px; border-radius: 4px; overflow: hidden; gap: 2px; margin-top: 8px }
.bar span { display: block; height: 100% }
.pill.prio { background: var(--accent-soft); color: var(--accent) }
td .occ { color: var(--muted); font-size: 12px }
select { font: 13px var(--f-body); padding: 5px 8px; border: 1px solid var(--rule); border-radius: 6px; background: var(--panel); color: var(--ink) }
</style>

<div class="wrap">
<nav class="toc" aria-label="Índice">
  <ol>
    <li><a href="#panorama">Panorama</a></li>
    <li><a href="#tiempo">Multiplicador en el tiempo</a></li>
    <li><a href="#tipo2">Con el consumo de los hogares</a></li>
    <li><a href="#composicion">Quién trabaja</a></li>
    <li><a href="#explorador">Explorador por actividad</a></li>
    <li><a href="#libros">Qué trae cada libro</a></li>
    <li><a href="#metodo">Método y fuentes</a></li>
  </ol>
</nav>
<main>
<header class="top">
  <div class="eyebrow">MIP con cuenta satélite de empleo · Argentina · Brasil · Colombia · México · Uruguay</div>
  <h1>Empleo en las matrices insumo-producto</h1>
  <p class="lead">Cada MIP lleva debajo del valor agregado las filas de empleo por actividad: total, sexo, asalariados y no asalariados, calificación, con sus coeficientes, multiplicadores y la matriz de ocupaciones. Los totales son de cuentas nacionales (en Uruguay, de la encuesta); las aperturas, de las encuestas de hogares.</p>
</header>

<section id="panorama">
<h2>Panorama del año foco</h2>
<p class="muted small">Año foco de cada país: el de los libros de multiplicadores de empleo. Unidades distintas por país, así que se comparan las composiciones y los multiplicadores, no los niveles.</p>
<div class="kpis" id="kpis"></div>
<div class="legend" style="margin-top:10px"><span><i class="sw" style="background:var(--s1)"></i>calificación alta</span><span><i class="sw" style="background:var(--axis)"></i>media</span><span><i class="sw" style="background:var(--s2)"></i>baja</span></div>
</section>

<section id="tiempo">
<h2>Multiplicador de empleo en el tiempo</h2>
<p>Media del multiplicador tipo I ponderada por el empleo: por cada empleo directo, cuántos hay en toda la economía. Un libro por año con empleo oficial: Brasil 2010–2021, Colombia 2015–2024, Argentina 2018–2023, México 2008, 2012, 2013 y 2018, y Uruguay 2012, 2016 y 2017 (los años con MIP). Aparte, y sin mezclarse con este panel, hay una serie de México 2003–2018 con las MIP que estima el INEGI (estadística experimental); está en la carpeta <code>MIP_con_empleo/Mexico_estimada_INEGI</code>.</p>
<figure><div class="legend" id="leg-t"></div><svg id="g-t" viewBox="0 0 760 300" role="img" aria-label="Multiplicador de empleo por año y país"></svg>
<figcaption>Pase el cursor sobre los puntos para ver el valor. Fuente: hoja «Empleo por actividad» de cada libro.</figcaption></figure>
</section>

<section id="tipo2">
<h2>Con el consumo de los hogares (tipo II)</h2>
<p>El tipo I cuenta el empleo directo y el de los proveedores. El tipo II suma el que genera el gasto de los salarios. Está disponible para un año por país, el que se vincula con la encuesta de gastos de los hogares, que no siempre es el año foco.</p>
<div class="tbl-wrap"><table><thead><tr><th>País</th><th class="num">Año</th><th class="num">Tipo I</th><th class="num">Tipo II</th><th class="num">Efecto inducido</th><th class="num">Remuneración / VAB</th></tr></thead><tbody id="t-tipo2"></tbody></table></div>
<p class="muted small">Medias ponderadas por el empleo. El tipo II es un techo: supone gasto con la propensión media y capacidad ociosa. En Uruguay no se dispone de la encuesta de gastos (ENGIH 2016-17) y los hogares son un solo grupo, lo que tiende a elevar su resultado.</p>
</section>

<section id="composicion">
<h2>Quién trabaja: mujeres y asalariados por año</h2>
<div class="grid2">
<figure><svg id="g-m" viewBox="0 0 380 240" role="img" aria-label="Porcentaje de mujeres en el empleo"></svg><figcaption>% de mujeres en el empleo total.</figcaption></figure>
<figure><svg id="g-s" viewBox="0 0 380 240" role="img" aria-label="Porcentaje de asalariados en el empleo"></svg><figcaption>% de asalariados en el empleo total.</figcaption></figure>
</div>
<p class="muted small">Colombia: sexo y categoría ocupacional ajustados cada año a la Matriz de Trabajo del DANE, que publica ese cruce. En Brasil y México la composición interna de cada actividad es la de una sola encuesta (PNAD-C 2015 y ENIGH 2018), así que sus cambios en el tiempo vienen solo de la mezcla de actividades.</p>
</section>

<section id="explorador">
<h2>Explorador por actividad</h2>
<div class="tabs" id="tabs"></div>
<div class="tools"><input type="search" id="q" placeholder="Buscar actividad o código" aria-label="Buscar actividad">
<div class="chips"><button id="solo" aria-pressed="false">Solo sectores prioritarios</button></div>
<span class="muted small" id="cuenta"></span></div>
<div class="tbl-wrap" style="max-height:620px"><table id="t-act"><thead><tr>
<th class="sort" data-k="c">Código</th><th class="sort" data-k="a">Actividad</th><th class="sort num" data-k="E">Empleo</th>
<th class="sort num" data-k="m">Mujeres</th><th class="sort num" data-k="s">Asalar.</th><th class="sort num" data-k="h">Calif. alta</th>
<th class="sort num" data-k="b">Calif. baja</th><th class="sort num" data-k="e" id="th-e">e</th><th class="sort num" data-k="mu">Mult.</th>
<th>Prioritario y ocupaciones principales</th></tr></thead><tbody></tbody></table></div>
<p class="muted small">e: empleo directo + indirecto por unidad de demanda final (moneda corriente del año). Mult.: e / empleo directo. Encabezados ordenables.</p>
</section>

<section id="libros">
<h2>Qué trae cada libro</h2>
<p><code>empleo/MIP_con_empleo/&lt;País&gt;/MIP_empleo_&lt;País&gt;_&lt;Año&gt;.xlsx</code>, {{N}} libros, ocho hojas:</p>
<div class="tbl-wrap"><table><tbody>
<tr><td><b>Índice y notas</b></td><td>Resultados, fuentes, método y controles del libro.</td></tr>
<tr><td><b>MIP con empleo</b></td><td>MIP doméstica actividad × actividad, demanda final, importado, impuestos, VAB y producción; debajo, las filas de empleo (total, hombres, mujeres, asalariados y no asalariados por sexo, calificación alta, media y baja) e indicadores (l, e, multiplicadores, BL, FL, prioritario).</td></tr>
<tr><td><b>Empleo por actividad</b></td><td>Tabla larga con el empleo, sus aperturas en %, los coeficientes, los prioritarios, los casos de la encuesta y el origen del reparto.</td></tr>
<tr><td><b>Empleo y demanda final</b></td><td>Empleo de cada actividad contenido en el consumo, la inversión y las exportaciones: diag(l)·L·Y.</td></tr>
<tr><td><b>Ocupación × actividad</b></td><td>Matriz satélite de empleo por ocupación (CIUO-08 subgrupo, SINCO división o CNO carácter) y actividad.</td></tr>
<tr><td><b>Prioritarios y ocupaciones</b></td><td>Sectores prioritarios, su perfil laboral y sus tres ocupaciones principales; perfil agregado frente al resto.</td></tr>
<tr><td><b>A coeficientes · L Leontief</b></td><td>Matrices técnicas de la MIP doméstica.</td></tr>
</tbody></table></div>
</section>

<section id="metodo">
<h2>Método y fuentes</h2>
<div class="note">Los totales oficiales son los de cuentas nacionales, salvo en Uruguay, que no los publica. La encuesta solo reparte: cada apertura suma exactamente el empleo de la actividad. El empleo contenido en la demanda final suma el empleo total en los {{N}} libros (error menor que 10⁻¹¹). La MIP cierra por filas a 10⁻¹⁰; algunos años de Brasil y Colombia y el de Uruguay heredan del libro de origen un residuo de columna de hasta 0,2 %.</div>
<h3>Empleo por actividad</h3>
<p>México: fila de puestos de trabajo de la MIP del INEGI (en 2012 solo remunerados y no dependientes; en 2013 y 2018 también el trabajo no remunerado). Brasil: «Fator trabalho (ocupações)» de las TRU del IBGE. Argentina: puestos de la Cuenta de generación del ingreso del INDEC por sección, repartidos con la EPH. Colombia: Matriz de Trabajo del DANE (trabajo equivalente a tiempo completo, 25 agrupaciones), repartida con la GEIH. Uruguay: ocupados de la ECH del mismo año (personas), porque el BCU no publica empleo por actividad.</p>
<h3>De la rama de la encuesta al sector de la MIP</h3>
<p>Cada persona se asigna con el código más detallado que trae la encuesta. Si el código va a un solo sector, la asignación es directa. Si la MIP separa el productor público del privado (educación, salud, I+D), decide la pregunta sobre el empleador. Si el código abarca varios sectores, la persona se reparte por insumo de trabajo: empleo de cuentas nacionales en México y Brasil, puestos por sección y VAB dentro de ella en Argentina, y VAB en Uruguay; en Colombia no hay repartos. La tabla completa está en <code>empleo/Correspondencias_CIIU_sector_MIP.xlsx</code>.</p>
<h3>Aperturas</h3>
<p>ENIGH 2018 (México), PNAD Contínua 2015 (Brasil), EPH del mismo año (Argentina), GEIH 2023 con RAS a la Matriz de Trabajo (Colombia) y ECH del mismo año (Uruguay). Si una actividad tiene menos de 30 casos se usa la estructura de su grupo. Calificación: alta = directivos, profesionales y técnicos; baja = ocupaciones elementales.</p>
<h3>Uruguay</h3>
<p>El vector es de personas ocupadas, no de puestos, y sale entero de la ECH de cada año (2012, 2016 y 2017). La correspondencia CIIU → actividades del BCU se leyó de un anexo escaneado del COU 2016 y se cotejó completa (738 renglones) contra el original. El COU 2012 tiene 107 actividades: once de las de 2016 se dividen según la clase CIIU y el resto solo cambia de número.</p>
<p class="muted small">Documento completo: <code>empleo/metodologia/metodologia_empleo.pdf</code> (y .docx). Scripts: <code>scripts/empleo_mip.py</code>, <code>empleo_resultados.py</code>, <code>empleo_informe.py</code>.</p>
</section>
</main>
</div>
<div id="tip" hidden></div>

<script>
const D = {{DATOS}};
const COL = {"Argentina": "var(--s1)", "Brasil": "var(--s3)", "Colombia": "var(--s4)", "México": "var(--s2)", "Uruguay": "var(--s5)"};
const PAISES = ["Argentina", "Brasil", "Colombia", "México", "Uruguay"];
const fmt = (v, d = 0) => v == null ? "–" : v.toLocaleString("es", {minimumFractionDigits: d, maximumFractionDigits: d});
const pc = v => v == null ? "–" : fmt(100 * v, 1) + " %";
const tip = document.getElementById("tip");
function showTip(ev, html) { tip.innerHTML = html; tip.hidden = false;
  const x = Math.min(ev.clientX + 14, innerWidth - 290); tip.style.left = x + "px"; tip.style.top = (ev.clientY + 14) + "px"; }
const hideTip = () => tip.hidden = true;
const NS = "http://www.w3.org/2000/svg";
function el(tag, at, parent) { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); parent && parent.appendChild(e); return e; }

// KPIs
const kp = document.getElementById("kpis");
for (const p of PAISES) {
  const r = D.panel.find(x => x.pais === p && x.anio === D.foco[p]); if (!r) continue;
  kp.insertAdjacentHTML("beforeend", `<div class="kpi"><div class="pais">${p} ${r.anio}</div>
  <div class="big">${fmt(r.empleo / 1e6, 1)} M</div><div class="muted small">${r.unidad}</div>
  <dl><dt>Mujeres</dt><dd>${pc(r.mujeres)}</dd><dt>Asalariados</dt><dd>${pc(r.asalariados)}</dd>
  <dt>Multiplicador de empleo</dt><dd>${fmt(r.mult_empleo, 2)}</dd><dt>Empleo por exportaciones</dt><dd>${pc(r.empleo_exportaciones)}</dd>
  <dt>Sectores prioritarios</dt><dd>${r.prioritarios}</dd></dl>
  <div class="bar" title="Calificación alta ${pc(r.calif_alta)}, media ${pc(r.calif_media)}, baja ${pc(r.calif_baja)}">
  <span style="width:${100 * r.calif_alta}%;background:var(--s1)"></span><span style="width:${100 * r.calif_media}%;background:var(--axis)"></span>
  <span style="width:${100 * r.calif_baja}%;background:var(--s2)"></span></div>
  <div class="muted small" style="margin-top:4px">Calificación ${pc(r.calif_alta)} · ${pc(r.calif_media)} · ${pc(r.calif_baja)}</div></div>`);
}

document.getElementById("t-tipo2").innerHTML = D.tipo2.map(r => `<tr><td>${r.pais}</td><td class="num">${r.anio}</td><td class="num">${fmt(r.tipo1, 2)}</td><td class="num">${fmt(r.tipo2, 2)}</td><td class="num">+${fmt(r.tipo2 - r.tipo1, 2)}</td><td class="num">${pc(r.d1_va)}</td></tr>`).join("");

// gráfico de líneas
function lineas(id, key, W, H, fmtY, conLeyenda) {
  const svg = document.getElementById(id), m = {l: 44, r: conLeyenda ? 70 : 14, t: 12, b: 26};
  const rows = D.panel; const xs = rows.map(r => r.anio), ys = rows.map(r => r[key]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  let y0 = Math.min(...ys), y1 = Math.max(...ys); const pad = (y1 - y0) * .12; y0 -= pad; y1 += pad;
  const X = v => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r), Y = v => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b);
  const step = (y1 - y0) / 4;
  for (let i = 0; i <= 4; i++) { const v = y0 + i * step, y = Y(v);
    el("line", {x1: m.l, x2: W - m.r, y1: y, y2: y, stroke: "var(--grid)"}, svg);
    el("text", {x: m.l - 6, y: y + 4, "text-anchor": "end"}, svg).textContent = fmtY(v); }
  for (let a = x0; a <= x1; a += 2) el("text", {x: X(a), y: H - 8, "text-anchor": "middle"}, svg).textContent = a;
  for (const p of PAISES) {
    const s = rows.filter(r => r.pais === p).sort((a, b) => a.anio - b.anio); if (!s.length) continue;
    el("path", {d: s.map((r, i) => (i ? "L" : "M") + X(r.anio) + "," + Y(r[key])).join(""), fill: "none", stroke: COL[p], "stroke-width": 2}, svg);
    for (const r of s) { const c = el("circle", {cx: X(r.anio), cy: Y(r[key]), r: 4, fill: COL[p], stroke: "var(--panel)", "stroke-width": 2}, svg);
      const h = el("circle", {cx: X(r.anio), cy: Y(r[key]), r: 10, fill: "transparent"}, svg);
      h.addEventListener("mousemove", ev => showTip(ev, `<b>${p} ${r.anio}</b><br>${fmtY(r[key], true)}`)); h.addEventListener("mouseleave", hideTip); }
    if (conLeyenda) { const l = s[s.length - 1]; el("text", {x: X(l.anio) + (s.length > 1 ? 8 : 0), y: Y(l[key]) + (s.length > 1 ? (p === "Brasil" ? 18 : 4) : -10), "text-anchor": s.length > 1 ? "start" : "middle", class: "lbl"}, svg).textContent = p; }
  }
}
lineas("g-t", "mult_empleo", 760, 300, (v, t) => fmt(v, 2), true);
lineas("g-m", "mujeres", 380, 240, v => fmt(100 * v, 0) + " %", false);
lineas("g-s", "asalariados", 380, 240, v => fmt(100 * v, 0) + " %", false);
document.getElementById("leg-t").innerHTML = PAISES.map(p => `<span><i class="sw" style="background:${COL[p]}"></i>${p}</span>`).join("");
for (const id of ["g-m", "g-s"]) document.getElementById(id).insertAdjacentHTML("beforebegin",
  `<div class="legend">${PAISES.map(p => `<span><i class="sw" style="background:${COL[p]}"></i>${p}</span>`).join("")}</div>`);

// explorador
let actual = Object.keys(D.explorador)[0], orden = {k: "e", d: -1}, solo = false;
const tabs = document.getElementById("tabs");
for (const k of Object.keys(D.explorador)) { const b = document.createElement("button"); b.textContent = k; b.setAttribute("aria-pressed", k === actual);
  b.onclick = () => { actual = k; [...tabs.children].forEach(x => x.setAttribute("aria-pressed", x === b)); pintar(); }; tabs.appendChild(b); }
document.getElementById("q").addEventListener("input", pintar);
document.getElementById("solo").onclick = e => { solo = !solo; e.target.setAttribute("aria-pressed", solo); pintar(); };
document.querySelectorAll("#t-act th.sort").forEach(th => th.onclick = () => { const k = th.dataset.k;
  orden = {k, d: orden.k === k ? -orden.d : (k === "a" || k === "c" ? 1 : -1)}; pintar(); });
function pintar() {
  const X = D.explorador[actual], q = document.getElementById("q").value.toLowerCase();
  document.getElementById("th-e").textContent = "e (por " + X.escala + ")";
  let f = X.filas.filter(r => (!solo || r.p) && (!q || (r.a + " " + r.c).toLowerCase().includes(q)));
  f.sort((a, b) => { const u = a[orden.k], v = b[orden.k]; if (u == null) return 1; if (v == null) return -1;
    return (typeof u === "string" ? u.localeCompare(v) : u - v) * orden.d; });
  document.getElementById("cuenta").textContent = `${f.length} de ${X.filas.length} actividades`;
  document.querySelector("#t-act tbody").innerHTML = f.map(r => `<tr><td>${r.c}</td><td>${r.a}</td><td class="num">${fmt(r.E)}</td>
    <td class="num">${pc(r.m)}</td><td class="num">${pc(r.s)}</td><td class="num">${pc(r.h)}</td><td class="num">${pc(r.b)}</td>
    <td class="num">${fmt(r.e, 2)}</td><td class="num">${fmt(r.mu, 2)}</td>
    <td>${r.p ? `<span class="pill prio">prioritario</span> <span class="small">${r.mo}</span>` : ""}
    ${r.o.length ? `<div class="occ">${r.o.map(o => `${o[0]} (${fmt(100 * o[1], 0)} %)`).join(" · ")}</div>` : ""}</td></tr>`).join("");
}
pintar();
</script>
"""

if __name__ == "__main__":
    main()
