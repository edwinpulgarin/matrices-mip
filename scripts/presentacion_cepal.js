/*
 * Presentación del proyecto para la CEPAL (PowerPoint nativo: gráficos y tablas editables).
 *
 *   node scripts/presentacion_cepal.js   → output/presentacion/Presentacion_MIP_CEPAL.pptx
 *
 * Las cifras salen de output/informes_html/extensiones_datos.json, reports/metodologia_estructural/datos.json y
 * reports/metodologia_empleo/datos.json. Las pocas que se escriben a mano citan su tabla de origen.
 * El azul es el del logotipo institucional (assets/cepal_logo.svg, #036BAA); los demás tonos derivan de él.
 */
const fs = require("fs"), path = require("path"), pptxgen = require("pptxgenjs"), sharp = require("sharp"), JSZip = require("jszip");
const ROOT = path.resolve(__dirname, ".."), J = f => JSON.parse(fs.readFileSync(path.join(ROOT, f), "utf8"));
const EXT = J("output/informes_html/extensiones_datos.json"), EST = J("reports/metodologia_estructural/datos.json"),
  EMP = J("reports/metodologia_empleo/datos.json"), QD = J("output/presentacion/cuadrantes.json"), // QD: scripts/presentacion_cuadrantes.py
  MEJ = J("output/presentacion/multemp_ejemplo.json"), MR = J("output/presentacion/mip_resultados.json"); // ejemplo del capítulo del multiplicador (scripts/informe_final_textos.py)
const OUT = path.join(ROOT, "output/presentacion/Presentacion_MIP_CEPAL.pptx");
const PA = ["Argentina", "Brasil", "Colombia", "México", "Uruguay"];
const KE = { Argentina: "argentina", Brasil: "brasil", Colombia: "colombia", "México": "mexico", Uruguay: "uruguay" };
const es = (v, d = 1) => v.toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
const pc = (v, d = 0) => es(100 * v, d) + " %";
const amb = p => EXT.ambiental[p].find(r => r.anio === EXT.ref[p]);
const foco = { Argentina: 2023, Brasil: 2015, Colombia: 2023, "México": 2018, Uruguay: 2017 };
const emp = p => EMP.panel.find(r => r.pais === p && r.anio === foco[p]);

const COL = { dk1: "1B2733", lt1: "FFFFFF", dk2: "023E66", lt2: "E8F1F8", accent1: "036BAA", accent2: "6FB8E0", accent3: "023E66",
  accent4: "E08A1E", accent5: "5F7080", accent6: "1B8A74", hlink: "036BAA", folHlink: "5F7080" };
const HEXP = { Argentina: "036BAA", Brasil: "1FA187", Colombia: "F0A030", "México": "8E2C5E", Uruguay: "5FB0DC" };

// ── imágenes propias: motivo de matriz e iconos ─────────────────────────────────────────────────────
const png = async (svg, w) => "image/png;base64," + (await sharp(Buffer.from(svg), { density: 300 }).resize(w).png().toBuffer()).toString("base64");
function matriz(n, f) { // cuadrícula n×n con la diagonal destacada; f(i,j) → [color, opacidad]
  let s = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${n * 12 - 2} ${n * 12 - 2}">`;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const [c, o] = f(i, j); s += `<rect x="${j * 12}" y="${i * 12}" width="10" height="10" rx="2.2" fill="#${c}" fill-opacity="${o}"/>`; }
  return s + "</svg>";
}
const rnd = (i, j) => { const x = Math.sin(i * 12.9898 + j * 78.233) * 43758.5453; return x - Math.floor(x); };
const IC = {
  red: `<circle cx="5" cy="5" r="2.5"/><circle cx="19" cy="6" r="2.5"/><circle cx="12" cy="19" r="2.5"/><path d="M7.3 5.4 16.5 5.8M6.3 7.2 10.8 16.8M17.8 8.2 13.2 16.8"/>`,
  hoja: `<path d="M5 19C4 9 11 4 20 4c0 9-5 16-15 15zM5 19c3-5 6-8 10-10"/>`,
  gente: `<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-4 2.6-6.5 6-6.5s6 2.5 6 6.5"/><circle cx="17" cy="9" r="2.4"/><path d="M17 13.5c2.4 0 4 1.8 4 4.8"/>`,
  cuadricula: `<rect x="3.5" y="3.5" width="7" height="7" rx="1.2"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.2"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.2"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.2"/>`,
  idea: `<path d="M9 17.5h6M10 20.5h4M12 3a6.3 6.3 0 0 0-3.6 11.4c.5.4.8 1 .8 1.6h5.6c0-.6.3-1.2.8-1.6A6.3 6.3 0 0 0 12 3z"/>`,
  ok: `<path d="M4.5 12.5 10 18 19.5 7"/>`,
  ojo: `<path d="M12 5v9M12 18.2v.6"/>`,
};
const icono = (k, g = 1.8) => png(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="${g}" stroke-linecap="round" stroke-linejoin="round">${IC[k]}</svg>`, 256);

// pptxgenjs no escribe los colores del tema: se reemplazan en theme1.xml
async function tema(f) {
  const z = await JSZip.loadAsync(fs.readFileSync(f));
  for (const n of Object.keys(z.files).filter(n => /^ppt\/theme\/theme\d+\.xml$/.test(n))) {
    let x = await z.file(n).async("string");
    for (const [k, v] of Object.entries(COL)) x = x.replace(new RegExp(`<a:${k}>.*?</a:${k}>`, "s"), `<a:${k}><a:srgbClr val="${v}"/></a:${k}>`);
    z.file(n, x.replace(/<a:clrScheme name="[^"]*"/, '<a:clrScheme name="CEPAL MIP"'));
  }
  // dispersión: pptxgenjs escribe los puntos vacíos como <c:v></c:v>; sin ellos PowerPoint los trata como ausentes
  for (const n of Object.keys(z.files).filter(n => /^ppt\/charts\/chart\d+\.xml$/.test(n))) {
    const x = await z.file(n).async("string");
    if (x.includes("<c:scatterChart>")) z.file(n, x.replace(/<c:pt idx="\d+"><c:v><\/c:v><\/c:pt>/g, ""));
  }
  // número de lámina nativo: pptxgenjs deja el marcador sin enlazar (idx 4294967295) y el patrón con sldNum="0",
  // así que «Insertar › Número de diapositiva» no lo reconocía. Se enlaza con idx 12, como hace PowerPoint.
  for (const n of Object.keys(z.files).filter(n => /^ppt\/(slides\/slide|slideLayouts\/slideLayout|slideMasters\/slideMaster)\d+\.xml$/.test(n))) {
    const x = await z.file(n).async("string");
    z.file(n, x.replace(/<p:ph type="sldNum" sz="quarter" idx="4294967295"\/>/g, '<p:ph type="sldNum" sz="quarter" idx="12"/>').replace(/<p:hf sldNum="0" /, "<p:hf "));
  }
  const o = new JSZip(); // sin entradas de carpeta: algunos servicios en la nube rechazan el archivo
  for (const [n, e] of Object.entries(z.files)) if (!e.dir) o.file(n, await e.async("nodebuffer"), { createFolders: false });
  fs.writeFileSync(f, await o.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

(async () => {
  const pres = new pptxgen(); pres.layout = "LAYOUT_WIDE"; pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };
  pres.title = "Matrices insumo-producto de cinco países de América Latina"; pres.author = "Equipo del proyecto MIP"; pres.company = "CEPAL"; pres.subject = "Emisiones, empleo y estructura productiva";
  const C = pres.SchemeColor, S = pres.ShapeType, CH = pres.ChartType;
  const AZ = C.accent1, MAR = C.accent3, CIE = C.accent2, NAR = C.accent4, GRI = C.accent5, TEA = C.accent6, TXT = C.text1, PAL = C.background2, BL = C.background1;
  const I = {}; for (const k of Object.keys(IC)) I[k] = await icono(k, k === "ok" || k === "ojo" ? 3.2 : 1.8);
  const mPortada = await png(matriz(9, (i, j) => i === j ? ["E08A1E", 1] : ["FFFFFF", (0.1 + 0.55 * rnd(i, j)).toFixed(2)]), 1100);
  const mAgenda = await png(matriz(8, (i, j) => i === j ? ["FFFFFF", 1] : ["6FB8E0", (0.12 + 0.6 * rnd(i + 3, j)).toFixed(2)]), 900);
  const mEsq = await png(matriz(4, (i, j) => i === j ? ["FFFFFF", 0.55] : ["FFFFFF", (0.06 + 0.2 * rnd(i, j + 5)).toFixed(2)]), 500);
  const LOGO = path.join(ROOT, "assets/cepal_logo.png"), LOGO_B = path.join(ROOT, "assets/cepal_logo_blanco.png");

  // ── diseños ────────────────────────────────────────────────────────────────────────────────────────
  const titulo = (c, w) => ({ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.62, w, h: 0.98, fontSize: 26, bold: true, color: c, align: "left", valign: "top", margin: 0 }, text: "" } });
  const num = c => ({ x: 12.25, y: 6.96, w: 0.55, h: 0.3, fontSize: 11, color: c, align: "right" });
  // logotipo completo (emblema, «Naciones Unidas» y CEPAL), sin recortes: 544 × 668 px
  const marca = { image: { path: LOGO, x: 11.66, y: 6.78, w: 0.513, h: 0.63 } }, marcaB = { image: { path: LOGO_B, x: 11.66, y: 6.78, w: 0.513, h: 0.63 } };
  pres.defineSlideMaster({ title: "Portada", background: { color: BL }, objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 2.45, w: 6.1, h: 1.95, fontSize: 38, bold: true, color: MAR, align: "left", valign: "top", margin: 0 }, text: "" } }] });
  pres.defineSlideMaster({ title: "Agenda", background: { color: AZ }, objects: [
    { placeholder: { options: { name: "title", type: "title", x: 6.4, y: 0.6, w: 6.2, h: 0.95, fontSize: 48, bold: true, color: BL, align: "left", valign: "middle", margin: 0 }, text: "" } }, marcaB], slideNumber: num(BL) });
  pres.defineSlideMaster({ title: "Contenido", background: { color: BL }, objects: [titulo(MAR, 12.1), marca], slideNumber: num(GRI) });
  pres.defineSlideMaster({ title: "Contraste", background: { color: AZ }, objects: [titulo(BL, 10.4), marcaB], slideNumber: num(BL) });
  pres.defineSlideMaster({ title: "Divisor", background: { color: AZ }, objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 3.0, w: 6.6, h: 1.5, fontSize: 40, bold: true, color: BL, align: "left", valign: "top", margin: 0 }, text: "" } }, marcaB], slideNumber: num(BL) });

  const SEC = ["Panorama", "Las matrices", "Método y fórmulas", "Resultados de la MIP", "Emisiones", "Empleo", "Estructura productiva y hogares", "Sectores dominantes", "Alcance y cierre", "Anexo"];
  SEC.forEach(t => pres.addSection({ title: t }));
  const nb = t => typeof t === "string" ? t.replace(/(\d) (%|M\b|Mt)/g, "$1\u00A0$2") : Array.isArray(t) ? t.map(q => ({ ...q, text: nb(q.text) })) : t;
  const T = (s, t, o) => s.addText(nb(t), { isTextBox: true, margin: 0, color: TXT, fontSize: 14, valign: "top", align: "left", ...o });
  function slide(sec, tit, { osc = false, fuente = "", nota = "", motivo = osc } = {}) {
    const s = pres.addSlide({ masterName: osc ? "Contraste" : "Contenido", sectionTitle: SEC[sec] });
    if (motivo) s.addImage({ data: mEsq, x: 11.5, y: 0.3, w: 1.2, h: 1.2, altText: "Motivo de matriz", objectName: "Motivo" });
    T(s, SEC[sec], { x: 0.6, y: 0.3, w: 8, h: 0.25, fontSize: 12, bold: true, color: osc ? PAL : AZ, objectName: "Sección" });
    s.addText(nb(tit), { placeholder: "title" });
    if (fuente) T(s, "Fuente: " + fuente, { x: 0.6, y: 6.86, w: 10.2, h: 0.4, fontSize: 10, color: osc ? PAL : GRI, valign: "middle", objectName: "Fuente" });
    if (nota) s.addNotes(nota);
    return s;
  }
  // «texto con **negrita**» → párrafos
  function rico(ps, color) {
    const out = [];
    ps.forEach((p, k) => {
      const tr = p.split("**").map((t, i) => [t, i % 2 === 1]).filter(([t]) => t !== "");
      tr.forEach(([t, b], i) => out.push({ text: t, options: { bold: b, color, ...(i === tr.length - 1 && k < ps.length - 1 ? { breakLine: true } : {}) } }));
    });
    return out;
  }
  // panel lateral con insignia
  function panel(s, x, y, w, h, parrafos, ic = "idea") {
    s.addShape(S.roundRect, { x, y, w, h, rectRadius: 0.16, fill: { color: AZ }, line: { type: "none" }, objectName: "Panel" });
    s.addShape(S.ellipse, { x: x - 0.28, y: y - 0.28, w: 0.66, h: 0.66, fill: { color: NAR }, line: { type: "none" }, objectName: "Insignia" });
    s.addImage({ data: I[ic], x: x - 0.14, y: y - 0.14, w: 0.38, h: 0.38, altText: "Idea principal", objectName: "Icono" });
    T(s, rico(parrafos, BL), { x: x + 0.3, y: y + 0.55, w: w - 0.55, h: h - 0.75, fontSize: 17, color: BL, paraSpaceAfter: 12, objectName: "Mensaje" });
  }
  const subt = (s, t, x, y, w) => T(s, rico([t], MAR), { x, y, w, h: 0.3, fontSize: 14, objectName: "Subtítulo" });
  const H = (t, o = {}) => ({ text: t, options: { bold: true, color: BL, fill: { color: AZ }, valign: "middle", ...o } });
  const HC = t => H(t, { align: "center" }), HR = t => H(t, { align: "right" });
  const tabla = (s, rows, o) => s.addTable(rows.map(f => f.map(c => ({ ...c, text: nb(c.text) }))), { color: TXT, border: { type: "none" }, margin: [0.04, 0.09, 0.04, 0.09], valign: "middle", objectName: "Tabla", ...o });
  const NO = { type: "none" }, LIN = { type: "solid", pt: 0.75, color: "D3DEE7" };
  const fila = (cs, al = []) => cs.map((c, i) => { const o = typeof c === "object" ? c : { text: String(c) };
    return { text: o.text, options: { align: al[i] || "left", bold: i === 0, border: [NO, NO, LIN, NO], ...(o.options || {}) } }; });
  const MN = "+mn-lt";
  const FQ = "matrices de análisis estructural y ambientales del proyecto. Argentina, Brasil y México 2018; Colombia y Uruguay 2017.";
  const LOG = "Escala logarítmica en base 2; el cruce de las líneas es el promedio (= 1). Los valores extremos se dibujan en el borde.";
  const ej = { catAxisLabelColor: TXT, valAxisLabelColor: GRI, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, catAxisLabelFontFace: MN, valAxisLabelFontFace: MN,
    dataLabelFontFace: MN, dataLabelFontSize: 11, legendFontFace: MN, legendFontSize: 12, legendColor: TXT, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisHidden: true, valAxisLineShow: false };
  const tarjeta = (s, x, y, w, h, color, n) => s.addShape(S.roundRect, { x, y, w, h, rectRadius: 0.14, fill: { color }, line: { type: "none" }, objectName: n });

  // portada de sección
  function divisor(sec, tit, txt, nota) {
    const s = pres.addSlide({ masterName: "Divisor", sectionTitle: SEC[sec] });
    s.addShape(S.roundRect, { x: 7.9, y: 0.75, w: 4.8, h: 6.0, rectRadius: 0.6, fill: { color: MAR }, line: { type: "none" }, objectName: "Fondo" });
    s.addImage({ data: mAgenda, x: 8.4, y: 1.85, w: 3.8, h: 3.8, altText: "Motivo de matriz", objectName: "Matriz" });
    T(s, String(sec).padStart(2, "0"), { x: 0.7, y: 1.35, w: 3, h: 1.4, fontSize: 80, bold: true, color: CIE, valign: "bottom", objectName: "Número" });
    s.addText(tit, { placeholder: "title" });
    T(s, txt, { x: 0.7, y: 4.65, w: 6.6, h: 1.3, fontSize: 18, color: PAL, objectName: "Descripción" });
    if (nota) s.addNotes(nota);
    return s;
  }
  // fórmula editable: **negrita** para matrices y vectores, ^{…} superíndice, _{…} subíndice, \n salto de línea
  const FM = "Cambria Math";
  function fx(src) {
    const out = [];
    src.split("\n").forEach((ln, k, all) => {
      let b = false, i = 0, buf = ""; const ini = out.length;
      // escalares en cursiva, matrices y vectores en negrita recta (convención del manual)
      const push = (t, ex = {}) => { if (t) out.push({ text: t, options: { fontFace: FM, bold: b, italic: !b && /[a-zα-ωA-Z]/.test(t) && !/[A-Za-zá-ú]{2,}/.test(t), ...ex } }); };
      while (i < ln.length) {
        if (ln.startsWith("**", i)) { push(buf); buf = ""; b = !b; i += 2; continue; }
        if ((ln[i] === "^" || ln[i] === "_") && ln[i + 1] === "{") { push(buf); buf = ""; const j = ln.indexOf("}", i); push(ln.slice(i + 2, j), ln[i] === "^" ? { superscript: true } : { subscript: true }); i = j + 1; continue; }
        buf += ln[i++];
      }
      push(buf);
      if (k < all.length - 1 && out.length > ini) out[out.length - 1].options.breakLine = true;
    });
    return out;
  }
  // tarjeta con etiqueta, fórmula y lectura en palabras
  function fcard(s, x, y, w, h, et, f, txt, { fs = 22, fh = 0.7, fondo = PAL } = {}) {
    tarjeta(s, x, y, w, h, fondo, "Fórmula: " + et);
    T(s, et, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.28, fontSize: 12, bold: true, color: AZ, objectName: "Etiqueta" });
    T(s, fx(f), { x: x + 0.25, y: y + 0.5, w: w - 0.5, h: fh, fontSize: fs, color: MAR, valign: "middle", lineSpacingMultiple: 1.3, objectName: "Fórmula" });
    if (txt) T(s, rico([txt], TXT), { x: x + 0.25, y: y + 0.6 + fh, w: w - 0.5, h: h - 0.75 - fh, fontSize: 14, objectName: "Lectura" });
  }
  // diagrama 2×2; celdas en orden [arriba izq., arriba der., abajo izq., abajo der.] = [relleno, texto, título, línea 2, línea 3]
  function diagrama(s, x, y, w, h, celdas, ex, ey) {
    const g = 0.1, cw = (w - g) / 2, ch = (h - g) / 2;
    celdas.forEach(([f, c, t1, t2, t3], k) => {
      const cx = x + (k % 2) * (cw + g), cy = y + Math.floor(k / 2) * (ch + g);
      s.addShape(S.roundRect, { x: cx, y: cy, w: cw, h: ch, rectRadius: 0.12, fill: { color: f }, line: { type: "none" }, objectName: "Cuadrante " + t1 });
      T(s, [{ text: t1, options: { bold: true, fontSize: 18, color: c, breakLine: true } }, { text: t2, options: { fontSize: 14, color: c, bold: true, breakLine: !!t3 } }, ...(t3 ? [{ text: t3, options: { fontSize: 13, color: c } }] : [])],
        { x: cx + 0.2, y: cy + 0.18, w: cw - 0.4, h: ch - 0.3, paraSpaceAfter: 4, objectName: "Texto " + t1 });
    });
    T(s, ex, { x, y: y + h + 0.08, w, h: 0.3, fontSize: 12, bold: true, color: GRI, align: "center", objectName: "Eje horizontal" });
    T(s, ey, { x: x - 0.27 - h / 2, y: y + h / 2 - 0.15, w: h, h: 0.3, fontSize: 12, bold: true, color: GRI, align: "center", rotate: 270, objectName: "Eje vertical" });
  }

  // ── cuadrantes ───────────────────────────────────────────────────────────────────────────────────
  // índices relativos al promedio (=1), dibujados en log₂ para que el cruce (promedio) quede en 0; lo que sale del rango va al borde
  const QC = [NAR, AZ, MAR, GRI], QT = ["FBE6CC", "DCEAF5", "DCEAF5", "EEF2F6"], OSC = "A85C0A";
  const RG = { mip: [[-1, 1], [-1, 1]], amb: [[-6, 5.5], [-4, 4.75]], emp: [[-5, 3.75], [-3, 3]] };
  const qn = d => Object.keys(QD.Argentina[d].resumen);
  const dom = (p, d, q = 0) => QD[p][d].puntos.filter(t => t.q === qn(d)[q]).sort((a, b) => b.w - a.w);
  const anio = p => QD[p].anio, rango = (f, k = 0) => { const v = PA.map(f); return [Math.min(...v), Math.max(...v)]; };
  function cuadro(s, d, p, x, y, w, h, marcar) {
    const [[x0, x1], [y0, y1]] = RG[d], N = qn(d), P = QD[p][d].puntos;
    const lg = (t, a, b) => { const m = 0.035 * (b - a); return Math.min(b - m, Math.max(a + m, t > 0 ? Math.log2(t) : a)); };
    const X = t => x + w * (lg(t.x, x0, x1) - x0) / (x1 - x0), Y = t => y + h * (y1 - lg(t.y, y0, y1)) / (y1 - y0);
    const cx = x + w * -x0 / (x1 - x0), cy = y + h * y1 / (y1 - y0);
    [[x, y, cx - x, cy - y, 2], [cx, y, x + w - cx, cy - y, 0], [x, cy, cx - x, y + h - cy, 3], [cx, cy, x + w - cx, y + h - cy, 1]].forEach(([a, b, c, e, q]) =>
      s.addShape(S.rect, { x: a, y: b, w: c, h: e, fill: { color: QT[q] }, line: { type: "none" }, objectName: "Fondo " + N[q] }));
    s.addShape(S.line, { x: cx, y, w: 0, h, line: { color: "8FA1B0", width: 0.75 }, objectName: "Promedio horizontal" });
    s.addShape(S.line, { x, y: cy, w, h: 0, line: { color: "8FA1B0", width: 0.75 }, objectName: "Promedio vertical" });
    s.addChart(CH.scatter, [{ name: "Eje horizontal (log2)", values: P.map(t => +lg(t.x, x0, x1).toFixed(4)) }, ...N.map(q => ({ name: q, values: P.map(t => t.q === q ? +lg(t.y, y0, y1).toFixed(4) : null) }))], {
      x, y, w, h, layout: { x: 0, y: 0, w: 1, h: 1 }, chartColors: QC, lineSize: 0, lineDataSymbol: "circle", lineDataSymbolSize: 6, lineDataSymbolLineColor: "FFFFFF", lineDataSymbolLineSize: 0.5,
      catAxisMinVal: x0, catAxisMaxVal: x1, valAxisMinVal: y0, valAxisMaxVal: y1, catAxisHidden: true, valAxisHidden: true, catAxisLineShow: false, valAxisLineShow: false,
      valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, altText: `Cuadrantes de ${p}: ${N.map(q => q + " " + QD[p][d].resumen[q].n).join(", ")}`, objectName: "Cuadrantes " + p });
    const hechas = [];
    marcar.forEach(t => {
      const px = X(t), py = Y(t), lw = 0.06 * t.n.length + 0.12, der = px + 0.1 + lw < x + w;
      let ly = Math.min(Math.max(py - 0.11, y + 0.02), y + h - 0.24);
      for (const o of hechas) if (Math.abs(o.ly - ly) < 0.23 && (der ? px + 0.09 : px - 0.09 - lw) < o.x1 && (der ? px + 0.09 + lw : px - 0.09) > o.x0) ly = o.ly + (ly >= o.ly ? 0.23 : -0.23);
      const lx = der ? px + 0.09 : px - 0.09 - lw;
      hechas.push({ ly, x0: lx, x1: lx + lw });
      T(s, t.n, { x: lx, y: ly, w: lw, h: 0.22, fontSize: 10, bold: true, color: TXT, align: "center", valign: "middle", fill: { color: "FFFFFF", transparency: 30 }, objectName: "Etiqueta " + t.n });
    });
  }
  function multiples(s, d, cifra, ley, marcar) {
    PA.forEach((p, i) => {
      const x = 0.6 + (i % 3) * 4.1, y = i < 3 ? 1.62 : 4.27;
      T(s, `${p} ${anio(p)}`, { x, y, w: 2.0, h: 0.28, fontSize: 14, bold: true, color: MAR, valign: "middle", objectName: "País" });
      T(s, cifra(QD[p][d]), { x: x + 1.9, y, w: 2.0, h: 0.28, fontSize: 12, bold: true, color: OSC, align: "right", valign: "middle", objectName: "Cifra" });
      cuadro(s, d, p, x, y + 0.33, 3.9, 2.02, marcar(p));
    });
    const x = 8.8, y = 4.27;
    tarjeta(s, x, y, 3.9, 2.35, PAL, "Leyenda");
    ley.n.forEach((q, k) => {
      s.addShape(S.ellipse, { x: x + 0.25, y: y + 0.27 + k * 0.29, w: 0.15, h: 0.15, fill: { color: QC[k] }, line: { type: "none" }, objectName: "Color " + q });
      T(s, q, { x: x + 0.5, y: y + 0.2 + k * 0.29, w: 3.2, h: 0.28, fontSize: 12, bold: k === 0, valign: "middle", objectName: "Leyenda " + q });
    });
    T(s, ley.t, { x: x + 0.25, y: y + 1.42, w: 3.45, h: 0.85, fontSize: 11, color: GRI, objectName: "Ejes" });
  }

  // ── 1. Portada ─────────────────────────────────────────────────────────────────────────────────────
  {
    const s = pres.addSlide({ masterName: "Portada", sectionTitle: SEC[0] });
    s.addShape(S.roundRect, { x: 7.3, y: 0.45, w: 5.6, h: 6.6, rectRadius: 0.9, fill: { color: AZ }, line: { type: "none" }, objectName: "Fondo" });
    s.addImage({ data: mPortada, x: 7.9, y: 1.55, w: 4.4, h: 4.4, altText: "Motivo de matriz insumo-producto", objectName: "Matriz" });
    s.addImage({ path: LOGO, x: 0.7, y: 0.5, w: 1.2, h: 1.473, altText: "Logotipo de la CEPAL, Naciones Unidas", objectName: "Logo CEPAL" });
    s.addText("Matrices insumo-producto de cinco países de América Latina", { placeholder: "title" });
    T(s, "Emisiones, empleo y estructura productiva de Argentina, Brasil, Colombia, México y Uruguay", { x: 0.7, y: 4.55, w: 5.9, h: 0.9, fontSize: 18 });
    T(s, "Informe de cierre del proyecto · diciembre de 2026", { x: 0.7, y: 6.45, w: 5.8, h: 0.3, fontSize: 13, color: GRI });
    s.addNotes("Presentación de cierre del proyecto: método y resultados de las matrices insumo-producto, la extensión ambiental, el empleo y el análisis estructural de cinco países.");
  }
  // ── 2. Agenda ──────────────────────────────────────────────────────────────────────────────────────
  {
    const s = pres.addSlide({ masterName: "Agenda", sectionTitle: SEC[0] });
    s.addImage({ data: mAgenda, x: 0.75, y: 1.35, w: 4.8, h: 4.8, altText: "Motivo de matriz", objectName: "Matriz" });
    s.addText("Agenda", { placeholder: "title" });
    ["Las matrices: qué construimos y cómo", "Método y fórmulas", "Resultados de la MIP", "Emisiones de gases de efecto invernadero", "Empleo y ocupaciones", "Estructura productiva y hogares", "Sectores dominantes: los cuadrantes", "Alcance y cierre"].forEach((t, i) => {
      const y = 1.72 + i * 0.62;
      s.addShape(S.roundRect, { x: 6.4, y, w: 6.3, h: 0.52, rectRadius: 0.26, fill: { color: BL }, line: { type: "none" }, objectName: "Fila " + (i + 1) });
      T(s, t, { x: 6.8, y, w: 4.95, h: 0.52, fontSize: 17, color: MAR, valign: "middle" });
      s.addShape(S.ellipse, { x: 12.12, y: y + 0.05, w: 0.42, h: 0.42, fill: { color: AZ }, line: { type: "none" }, objectName: "Círculo" });
      T(s, String(i + 1), { x: 12.12, y: y + 0.05, w: 0.42, h: 0.42, fontSize: 15, bold: true, color: BL, align: "center", valign: "middle" });
    });
  }
  // ── 3. Lo esencial ─────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(0, "Medimos cinco economías con un mismo método: producción, emisiones, empleo e ingresos sobre la misma matriz", { osc: true, nota: "Cobertura: 39 libros MIP (38 país-año; México 2013 tiene versión reconstruida y oficial), 36 libros ambientales, 35 de empleo y 5 de análisis estructural. Multiplicador de producción: promedio simple de las actividades. Multiplicador de empleo: media ponderada por el empleo, año foco." });
    const cs = [["cuadricula", "39", "matrices insumo-producto", `Brasil tiene las cadenas internas más profundas: cada unidad de demanda mueve **${es(EST.brasil.mult1, 2)}** de producción. En México, la economía más abierta, mueve **${es(EST.mexico.mult1, 2)}**.`],
      ["hoja", "36", "matrices ambientales", "La **ganadería** es el mayor emisor en cuatro de los cinco países. En México lo es la **electricidad**."],
      ["gente", "35", "matrices con empleo", "Por cada empleo directo hay entre **1,47 y 1,66** en toda la economía, según el país."],
      ["red", "5", "análisis estructurales", (() => { const r = PA.map(p => [p, EST[KE[p]].mult2 / EST[KE[p]].mult1 - 1]).sort((a, b) => a[1] - b[1]);
        return `El gasto de los salarios eleva el multiplicador de producción entre **${pc(r[0][1])}** (${r[0][0]}) y **${pc(r[4][1])}** (${r[4][0]}).`; })()]];
    cs.forEach(([ic, n, t, d], i) => {
      const x = 0.6 + i * 3.08;
      tarjeta(s, x, 2.1, 2.88, 4.3, MAR, "Tarjeta " + (i + 1));
      s.addShape(S.ellipse, { x: x + 2.03, y: 2.4, w: 0.6, h: 0.6, fill: { color: AZ }, line: { type: "none" }, objectName: "Círculo" });
      s.addImage({ data: I[ic], x: x + 2.15, y: 2.52, w: 0.36, h: 0.36, altText: t, objectName: "Icono" });
      T(s, n, { x: x + 0.25, y: 2.3, w: 1.7, h: 0.8, fontSize: 48, bold: true, color: BL, valign: "middle" });
      T(s, t, { x: x + 0.25, y: 3.2, w: 2.45, h: 0.6, fontSize: 16, bold: true, color: CIE });
      T(s, rico([d], BL), { x: x + 0.25, y: 3.85, w: 2.45, h: 2.4, fontSize: 17 });
    });
  }
  divisor(1, "Las matrices", "Qué construimos, con qué fuentes y cómo se comprueba cada cifra contra la publicación oficial.");
  // ── 4. Cobertura ───────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(1, "Las matrices cubren de 1997 a 2024 y siguen la clasificación oficial de cada país", { fuente: "libros del proyecto. El número de actividades es el de la matriz de cada instituto.", nota: "Argentina 1997: 124 actividades; 2004: 162; desde 2018: 107. El empleo no cubre los años sin dato oficial por actividad; Colombia 2014 no está en la Matriz de Trabajo del DANE. México 2013 tiene dos libros: reconstruido y oficial. México 2012 es la actualización del INEGI sobre el año base 2008. Aparte, sin contarse en esta tabla, hay 16 libros de México 2003–2018 con las MIP que estima el INEGI (estadística experimental, SUT-RAS)." });
    const al = ["left", "left", "center"];
    const r = [[H("País"), H("Instituto"), HC("Actividades"), H("Matrices (MIP)"), H("Con emisiones"), H("Con empleo"), H("Estructural")],
      ...[["Argentina", "INDEC", "107–162", "1997, 2004, 2018–2023", "1997, 2004, 2018–2022", "2018–2023", "2018"], ["Brasil", "IBGE", "67–68", "2010–2021", "2010–2020", "2010–2021", "2018"],
        ["Colombia", "DANE", "61", "2014–2024", "2014–2024", "2015–2024", "2017"], ["México", "INEGI", "259–263", "2008, 2012, 2013 (dos), 2018", "2008, 2012, 2013, 2018", "2008, 2012, 2013, 2018", "2018"],
        ["Uruguay", "BCU", "95–107", "2012, 2016, 2017", "2012, 2016, 2017", "2012, 2016, 2017", "2017"]].map(f => fila(f, al)),
      ["Total", "", "", "39 libros", "36 libros", "35 libros", "5 libros"].map(t => ({ text: t, options: { bold: true, fill: { color: PAL }, color: MAR } }))];
    tabla(s, r, { x: 0.6, y: 1.75, w: 12.1, colW: [1.35, 1.15, 1.3, 2.6, 2.5, 1.9, 1.3], rowH: 0.54, fontSize: 14 });
    T(s, rico(["Todas son **actividad × actividad**, a precios básicos y **domésticas**: las compras al exterior van aparte. Así, el multiplicador mide lo que ocurre dentro del país."], TXT), { x: 0.6, y: 5.95, w: 12.1, h: 0.65, fontSize: 16 });
  }
  // ── 5. Del COU a la MIP ────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(1, "Del cuadro de oferta y utilización a la matriz: cinco pasos que se pueden auditar hoja por hoja", { osc: true, fuente: "Naciones Unidas (2018), Handbook on Supply and Use Tables and Input-Output Tables, caps. 7, 11, 12 y 20.", nota: "Modelo D del Handbook: industria × industria con estructura fija de ventas de productos. El RAS es el único paso iterativo; el libro muestra el antes, el después y cuánto movió cada fila y columna. México 2008, 2012, 2013 y 2018 oficiales son la MIP que publica el INEGI." });
    [["Cuadro oficial", "Se copia la hoja del instituto con sus mismas celdas. De ahí salen la oferta y la utilización."], ["Valoración", "Se pasa de precios de comprador a precios básicos. Se separan impuestos, márgenes e importaciones."], ["Balanceo", "El método RAS ajusta la oferta y el uso de cada producto, sin crear negativos."], ["Matriz", "Cada producto se lleva a las actividades que lo producen: Z = D · U."], ["Análisis", "Coeficientes técnicos, inversa de Leontief y multiplicadores."]].forEach(([t, d], i) => {
      const x = 0.6 + i * 2.43;
      s.addShape(i ? S.chevron : S.homePlate, { x, y: 1.95, w: 2.5, h: 0.95, fill: { color: i === 4 ? NAR : MAR }, line: { type: "none" }, objectName: "Paso " + (i + 1) });
      T(s, `${i + 1}. ${t}`, { x: x + (i ? 0.55 : 0.2), y: 1.95, w: i ? 1.55 : 1.8, h: 0.95, fontSize: 16, bold: true, color: i === 4 ? TXT : BL, valign: "middle" });
      T(s, d, { x: x + 0.1, y: 3.15, w: 2.1, h: 1.85, fontSize: 15, color: BL });
    });
    tarjeta(s, 0.6, 5.25, 12.1, 1.35, BL, "Cierre");
    T(s, rico(["**En cada matriz se comprueban dos identidades:** lo que una actividad produce es igual a lo que vende (por filas) y a lo que le cuesta producirlo (por columnas). Las excepciones, como la producción negativa que publica Uruguay en 2017, están declaradas en las notas."], TXT), { x: 0.9, y: 5.35, w: 11.5, h: 1.15, fontSize: 15, valign: "middle" });
  }
  // ── 6. Contraste con oficiales ─────────────────────────────────────────────────────────────────────
  {
    const s = slide(1, "Contrastamos siete matrices con las oficiales: las diferencias que quedan tienen causa conocida", { fuente: "contraste con las matrices publicadas por INDEC, IBGE, DANE, INEGI y BCU.", nota: "Brasil: matriz A contra la del IBGE (desvío 0,03 % en 2010 y 0,01 % en 2015). México 2013: matriz Z reconstruida desde el COU. Colombia 2019 y 2021: inversa de Leontief doméstica reconstruida solo con el COU (3,9 % y 4,2 %); el libro de 2019 que se entrega usa el origen importado medido por el DANE y reproduce su Cuadro 5. Argentina 1997: las columnas cierran exactas y la diferencia queda en las filas. Uruguay 2016: no hay correlación calculada; se compara a 11 sectores. Origen importado medido: Argentina 1997, Brasil 2010 y 2015, Colombia 2014–2023, Uruguay 2017 y los cinco libros de México: 19 de los 39." });
    const al = ["left", "left", "center", "center", "left"];
    const r = [[H("Caso"), H("Qué se compara"), HC("Correlación"), HC("Desvío"), H("Qué explica la diferencia")],
      ...[["Brasil 2010, 2015", "Coeficientes técnicos", "1,0000", "0,03 %", "Redondeo de la publicación"], ["México 2013", "Consumo intermedio", "0,9998", "3,2 %", "Detalle de los productos"],
        ["Colombia 2019, 2021", "Inversa de Leontief", "0,9997", "4 %", "Origen de los insumos importados"], ["Argentina 1997", "Consumo intermedio", "0,9798", "22 %", "Detalle de productos; las columnas cierran exactas"],
        ["Uruguay 2016", "Consumo intermedio", "n. d.", "9,2 %*", "Cruce aproximado de 95 a 11 sectores"]].map(f => fila([f[0], f[1], { text: f[2], options: { bold: true, color: AZ } }, { text: f[3], options: { bold: true, color: AZ } }, f[4]], al))];
    tabla(s, r, { x: 0.6, y: 1.8, w: 8.3, colW: [1.85, 1.95, 1.2, 0.95, 2.35], rowH: [0.45, 0.7, 0.7, 0.7, 0.7, 0.7], fontSize: 14 });
    T(s, "Desvío: suma de las diferencias absolutas sobre el total. * Uruguay: error mediano por celda, a 11 sectores; el valor agregado total coincide en 99,999 %.", { x: 0.6, y: 6.1, w: 8.3, h: 0.5, fontSize: 12, color: GRI });
    panel(s, 9.35, 2.05, 3.35, 4.5, ["**Brasil prueba el cálculo:** el IBGE publica las matrices intermedias y todas coinciden.", "**Importaciones:** usamos el origen medido donde existe. Donde no, se reparten según el uso, y eso sube el multiplicador medio entre 1 % y 6 %."]);
  }
  // ══ MÉTODO Y FÓRMULAS ══════════════════════════════════════════════════════════════════════════════
  divisor(2, "Método y fórmulas", "Del cuadro de oferta y utilización a los multiplicadores y los cuadrantes, en la notación del manual de Naciones Unidas.",
    "Notación: negrita para matrices y vectores; el acento circunflejo es la matriz diagonal; el superíndice ⊤ es la transpuesta; 1 es un vector de unos. Todas las fórmulas son las que aplican los scripts del proyecto y están desarrolladas en las cuatro notas metodológicas.");
  // ── F1. Identidades y modelo D ─────────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "Dos identidades contables y un supuesto de tecnología bastan para pasar del cuadro a la matriz", { fuente: "Naciones Unidas (2018), Handbook on Supply and Use Tables and Input-Output Tables with Extensions and Applications.", nota: "U es la matriz de utilización intermedia (productos × actividades) y V la de producción (actividades × productos). En la cuarta tarjeta, U^d y Y^d son la utilización doméstica a precios básicos, después de la valoración y del corte de origen. El modelo D supone estructura fija de ventas por producto: cada producto se vende con la misma mezcla de actividades que lo fabrican. Es el modelo que recomienda el manual para matrices actividad × actividad y no genera coeficientes negativos." });
    fcard(s, 0.6, 1.75, 5.95, 2.35, "Equilibrio por producto", "**q** + **q**^{imp} = **U1** + **y**", "Lo que se produce y se importa de cada producto se usa como insumo (**U**) o en la demanda final (**y**).", { fs: 24 });
    fcard(s, 6.75, 1.75, 5.95, 2.35, "Equilibrio por actividad", "**x** = **V1**,     **x**^{⊤} = **1**^{⊤}**U** + **v**^{⊤}", "Lo que produce cada actividad es igual a lo que gasta en insumos más su valor agregado (**v**).", { fs: 24 });
    fcard(s, 0.6, 4.3, 5.95, 2.35, "Estructura fija de ventas (modelo D)", "**D** = **V** **q̂**^{−1}", "Parte de cada producto que fabrica cada actividad. Es el único supuesto de tecnología del paso.", { fs: 24 });
    fcard(s, 6.75, 4.3, 5.95, 2.35, "Matriz actividad × actividad", "**Z** = **D** **U**^{d},     **f** = **D** **Y**^{d}", "Las compras de productos pasan a ser compras a las actividades que los producen. **Z** es la matriz doméstica que se publica.", { fs: 24 });
  }
  // ── F2. Valoración, origen y RAS ───────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "La valoración y el origen siguen los repartos que prescribe el manual, y el RAS interviene solo en dos matrices", { fuente: "Handbook §7.76 y §8.33; src/valoracion.py; reports/sesgo_proporcionalidad.md; scripts/estado_ras.py.", nota: "Impuestos netos y márgenes: cuando la fuente los publica solo por producto, se reparten dentro de la fila en proporción al uso, que es el ajuste que admite el §7.76. Origen: donde el instituto no mide el uso importado por celda se aplica la proporción doméstica de la oferta del producto (§8.33). El origen medido existe en 19 de los 39 libros: Argentina 1997, Brasil 2010 y 2015, Colombia 2014–2023, Uruguay 2017 y los cinco de México. RAS: iteración biproporcional sobre filas y columnas hasta cerrar los totales; solo interviene en Argentina 1997 y Colombia 2023, y en Colombia 2023 mueve el multiplicador medio −0,022 %." });
    fcard(s, 0.6, 1.75, 3.9, 3.05, "Precios básicos", "**U**^{b} = **U**^{c} − **T** − **Mg**\nt_{pj} = t_{p} u_{pj} ⁄ Σ_{k} u_{pk}", "Al precio de comprador se le restan impuestos netos (**T**) y márgenes (**Mg**). Si la fuente los da solo por producto, se reparten en proporción al uso.", { fs: 19, fh: 1.1 });
    fcard(s, 4.7, 1.75, 3.9, 3.05, "Origen doméstico", "u^{d}_{pj} = s_{p} u_{pj}\ns_{p} = q_{p} ⁄ (q_{p} + q^{imp}_{p})", "Supuesto de proporcionalidad de las importaciones. Se usa solo donde falta el dato medido: el origen medido existe en 19 de los 39 libros.", { fs: 19, fh: 1.1 });
    fcard(s, 8.8, 1.75, 3.9, 3.05, "Balanceo RAS", "**X** ← **r̂X**,   r_{i} = ū_{i} ⁄ Σ_{j} x_{ij}\n**X** ← **Xĉ**,   c_{j} = v̄_{j} ⁄ Σ_{i} x_{ij}", "Se alternan filas y columnas hasta que sumen sus totales, sin crear negativos. Solo en Argentina 1997 y Colombia 2023.", { fs: 19, fh: 1.1 });
    tarjeta(s, 0.6, 5.0, 12.1, 1.5, MAR, "Medición");
    [["0,990", "correlación celda a celda del reparto proporcional de márgenes e impuestos frente al dato medido por el INEGI en 2013"], ["5,65 %", "cuánto infla el multiplicador medio suponer importaciones proporcionales, frente al origen medido del INEGI 2013"]].forEach(([n, t], i) => {
      T(s, n, { x: 0.9 + i * 6.05, y: 5.0, w: 1.75, h: 1.5, fontSize: 32, bold: true, color: BL, valign: "middle" });
      T(s, t, { x: 2.7 + i * 6.05, y: 5.0, w: 3.95, h: 1.5, fontSize: 14, color: BL, valign: "middle" });
    });
  }
  // ── F3. Leontief ───────────────────────────────────────────────────────────────────────────────────
  {
    const m1 = PA.map(p => [p, EST[KE[p]].mult1]).sort((a, b) => a[1] - b[1]);
    const s = slide(2, "La inversa de Leontief suma todas las rondas de compras que desata una unidad de demanda final", { fuente: "Miller y Blair (2009), Input-Output Analysis, cap. 2; libros MIP del proyecto, hoja de la inversa.", nota: `El multiplicador de producción es la suma por columna de la inversa: 1 (la unidad inicial) + Σ_i a_ij (efecto directo) + el resto (indirecto). El promedio simple de las actividades con al menos 0,2 % de la producción va de ${es(m1[0][1], 2)} en ${m1[0][0]} a ${es(m1[4][1], 2)} en ${m1[4][0]}. Las matrices son domésticas: las compras al exterior salen del circuito y no multiplican.` });
    tarjeta(s, 0.6, 1.75, 12.1, 1.35, MAR, "Cadena");
    T(s, fx("**A** = **Z** **x̂**^{−1}     →     **x** = **Ax** + **f**     →     **x** = (**I** − **A**)^{−1}**f** = **Lf**"), { x: 0.9, y: 1.75, w: 11.5, h: 1.35, fontSize: 28, color: BL, align: "center", valign: "middle", objectName: "Fórmula" });
    fcard(s, 0.6, 3.3, 3.9, 2.6, "Coeficiente técnico", "a_{ij} = z_{ij} ⁄ x_{j}", "Lo que la actividad j compra a la actividad i por cada unidad que produce.", { fs: 24 });
    fcard(s, 4.7, 3.3, 3.9, 2.6, "Inversa de Leontief", "**L** = **I** + **A** + **A**^{2} + …", "Cada elemento es la producción de i que hace falta, directa e indirectamente, para entregar una unidad de j a la demanda final.", { fs: 24 });
    fcard(s, 8.8, 3.3, 3.9, 2.6, "Multiplicador de producción", "μ_{j} = Σ_{i} l_{ij}", `Producción de toda la economía por cada unidad de demanda final de j. En promedio, de **${es(m1[0][1], 2)}** en ${m1[0][0]} a **${es(m1[4][1], 2)}** en ${m1[4][0]}.`, { fs: 24 });
    T(s, rico([`**Las matrices son domésticas:** lo que se compra al exterior sale del circuito y no multiplica. Por eso ${m1[0][0]}, la economía más abierta, tiene el multiplicador más bajo.`], TXT), { x: 0.6, y: 6.08, w: 12.1, h: 0.6, fontSize: 15, valign: "middle" });
  }
  // ── F4. Encadenamientos ────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "Los encadenamientos comparan cada actividad con el promedio: hacia atrás con Leontief y hacia adelante con Ghosh", { fuente: "Rasmussen (1956); Ghosh (1958); Miller y Blair (2009), §12.2; scripts/estructural.py.", nota: "Los dos índices se normalizan con el promedio de todas las actividades de la matriz (n), de modo que el promedio vale 1. Hacia adelante se usa Ghosh y no la fila de Leontief, como recomiendan Miller y Blair; entre una cuarta y una tercera parte de las actividades cambia de cuadrante si se usa Leontief, y los libros traen las dos versiones. Ghosh es una lectura de oferta, no un modelo causal de precios fijos (Oosterhaven 1988)." });
    fcard(s, 0.6, 1.75, 6.4, 2.35, "Hacia atrás (Rasmussen)", "BL_{j} = (1⁄n) Σ_{i} l_{ij}  ⁄  (1⁄n^{2}) Σ_{i,j} l_{ij}", "Cuánto compra j, directa e indirectamente, frente al promedio. Mayor que 1: arrastra a sus proveedores más que la media.", { fs: 22 });
    fcard(s, 0.6, 4.3, 6.4, 2.35, "Hacia adelante (Ghosh)", "**B** = **x̂**^{−1}**Z**,   **G** = (**I** − **B**)^{−1}\nFL_{i} = (1⁄n) Σ_{j} g_{ij}  ⁄  (1⁄n^{2}) Σ_{i,j} g_{ij}", "Cuánto se apoya el resto de la economía en lo que vende i.", { fs: 20, fh: 1.0 });
    diagrama(s, 7.9, 1.75, 4.8, 4.5, [[MAR, BL, "Base", "BL < 1 · FL ≥ 1", "Vende insumos a muchos"], [NAR, TXT, "Clave", "BL ≥ 1 · FL ≥ 1", "Compra y vende por encima del promedio"], ["D3DCE4", TXT, "Independiente", "BL < 1 · FL < 1", "Poco conectada"], [AZ, BL, "Impulsor", "BL ≥ 1 · FL < 1", "Compra a muchos"]], "Hacia atrás (BL) →", "Hacia adelante (FL) →");
  }
  // ── F5. Tipo II ────────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "En el modelo tipo II los hogares entran a la matriz: reciben salarios y los gastan en la producción interna", { fuente: "Miyazawa (1976); nota metodológica de análisis estructural, sección de multiplicadores.", nota: "La matriz c reparte el consumo de cada grupo de hogares entre actividades (RAS entre cuentas nacionales y la encuesta de gastos) y lo divide por el ingreso del grupo, que sale de la propensión media a consumir de la encuesta. R (elementos r_gj) es el ingreso laboral asalariado de cada grupo por unidad producida, con la encuesta de empleo: P_gk es la parte del ingreso laboral del grupo de trabajadores k que va a hogares del grupo g, y W_kj la remuneración del grupo k en la actividad j. Grupos: deciles en Argentina, Colombia y México; clases de ingreso en Brasil; un solo hogar con propensión 1 en Uruguay, porque falta la encuesta de gastos. El radio espectral de A* va de 0,46 (México) a 0,68 (Brasil): el modelo ampliado está bien definido." });
    const bx = 1.75, by = 2.05;
    T(s, fx("**A**^{*} ="), { x: 0.6, y: by + 1.2, w: 1.1, h: 0.6, fontSize: 26, color: MAR, valign: "middle", objectName: "Fórmula" });
    [[bx, by, 2.9, 2.9, AZ, BL, "**A**", 40], [bx + 3.0, by, 0.9, 2.9, CIE, MAR, "**c**", 28], [bx, by + 3.0, 2.9, 0.9, CIE, MAR, "**R**", 28], [bx + 3.0, by + 3.0, 0.9, 0.9, PAL, MAR, "**0**", 24]].forEach(([x, y, w, h, f, c, t, z]) => {
      s.addShape(S.roundRect, { x, y, w, h, rectRadius: 0.1, fill: { color: f }, line: { type: "none" }, objectName: "Bloque" });
      T(s, fx(t), { x, y, w, h, fontSize: z, color: c, align: "center", valign: "middle", objectName: "Bloque " + t.replace(/\*/g, "") });
    });
    T(s, "n actividades", { x: bx, y: by - 0.32, w: 2.9, h: 0.28, fontSize: 12, color: GRI, align: "center" });
    T(s, "grupos", { x: bx + 3.0, y: by - 0.32, w: 0.9, h: 0.28, fontSize: 12, color: GRI, align: "center" });
    [[1.75, "Inversa ampliada", "**L**^{*} = (**I** − **A**^{*})^{−1}", "Su bloque de actividades suma el efecto de los proveedores y el del gasto de los salarios."],
     [3.45, "Consumo e ingreso de los hogares", "c_{jg} = C_{jg} ⁄ Y_{g}\nr_{gj} = Σ_{k} P_{gk} W_{kj} ⁄ x_{j}", "Consumo en j por unidad de ingreso del grupo g; ingreso laboral de g por unidad producida en j."],
     [5.15, "Multiplicador tipo II", "μ^{*}_{j} = Σ_{i} (**L**^{*}_{11})_{ij}", "Es un techo: solo los salarios son endógenos y se gastan con la propensión media."]].forEach(([y, et, f, d]) => {
      tarjeta(s, 5.95, y, 6.75, 1.55, PAL, "Fórmula: " + et);
      T(s, et, { x: 6.2, y: y + 0.15, w: 6.2, h: 0.28, fontSize: 12, bold: true, color: AZ, objectName: "Etiqueta" });
      T(s, fx(f), { x: 6.2, y: y + 0.45, w: 3.3, h: 1.0, fontSize: 19, color: MAR, valign: "middle", lineSpacingMultiple: 1.3, objectName: "Fórmula" });
      T(s, d, { x: 9.65, y: y + 0.45, w: 2.85, h: 1.0, fontSize: 14, valign: "middle", objectName: "Lectura" });
    });
  }
  // ── F6. Extensiones ────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "Las extensiones usan la misma inversa: emisiones y empleo se calculan y se leen igual", { fuente: "notas metodológicas ambiental y de empleo; libros AMB y MIP_empleo.", nota: "Emisiones: e_j son las emisiones directas de la actividad j según el inventario, sin hogares; x_j en millones de dólares internacionales de 2021 (PPA) para comparar países. La huella cierra con el inventario porque ε'Lf = ε'x = Σe; se excluye un residuo de existencias menor que 0,2 %. Empleo: E_j en la unidad de cada país (puestos, ocupaciones, tiempo completo o personas). El multiplicador del país es la media ponderada por el empleo." });
    [[0.6, "Emisiones", TEA, "hoja", [["ε_{j} = e_{j} ⁄ x_{j}", "Intensidad directa: emisiones por unidad producida."], ["**m**^{⊤} = **ε**^{⊤}**L**", "Emisiones de toda la cadena por unidad de demanda final."], ["h_{j} = m_{j} f_{j},   Σ_{j} h_{j} = Σ_{j} e_{j}", "Huella de la demanda final: suma lo mismo que lo emitido por las actividades."]]],
     [6.75, "Empleo", AZ, "gente", [["l_{j} = E_{j} ⁄ x_{j}", "Empleo directo por unidad producida."], ["**λ**^{⊤} = **l**^{⊤}**L**", "Empleo de toda la cadena por unidad de demanda final."], ["λ_{j} ⁄ l_{j}", "Multiplicador tipo I: empleos totales por cada empleo directo."]]]].forEach(([x, t, c, ic, fs]) => {
      s.addShape(S.roundRect, { x, y: 1.75, w: 5.95, h: 0.55, rectRadius: 0.27, fill: { color: c }, line: { type: "none" }, objectName: "Encabezado " + t });
      s.addImage({ data: I[ic], x: x + 0.2, y: 1.83, w: 0.38, h: 0.38, altText: t, objectName: "Icono" });
      T(s, t, { x: x + 0.75, y: 1.75, w: 4.5, h: 0.55, fontSize: 18, bold: true, color: BL, valign: "middle" });
      fs.forEach(([f, d], k) => { const y = 2.5 + k * 1.4;
        tarjeta(s, x, y, 5.95, 1.25, PAL, "Fórmula " + t);
        T(s, fx(f), { x: x + 0.25, y, w: 3.0, h: 1.25, fontSize: 20, color: MAR, valign: "middle", objectName: "Fórmula" });
        T(s, d, { x: x + 3.35, y, w: 2.4, h: 1.25, fontSize: 14, valign: "middle", objectName: "Lectura" }); });
    });
  }
  // ── F7. Cuadrantes ─────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "Los cuadrantes cruzan lo que un sector genera por sí mismo con lo que genera a través de su cadena", { fuente: FQ, nota: "Los sectores son los relevantes de cada país: al menos 0,2 % de la producción. Cada índice se divide por su promedio simple entre esos sectores, así que el promedio vale 1 y el cruce de los ejes es el promedio. En producción se usan BL y FL tal como están en los libros (normalizados con todas las actividades). Del empleo se excluye el servicio doméstico, que no compra insumos y cuyo empleo es todo directo. Dentro de cada cuadrante los sectores se ordenan por su peso: PIB, emisión directa o empleo. Años: Argentina, Brasil y México 2018; Colombia y Uruguay 2017." });
    diagrama(s, 1.0, 1.75, 5.1, 4.5, [[MAR, BL, "Por la cadena", "Base, en producción", "Poco por sí mismo, mucho a través de sus proveedores o clientes"], [NAR, TXT, "Dominante", "Clave, en producción", "Mucho por sí mismo y por su cadena"], ["D3DCE4", TXT, "Bajo", "Independiente, en producción", "Poco en las dos dimensiones"], [AZ, BL, "Directo", "Impulsor, en producción", "Mucho por sí mismo, poco por la cadena"]], "Por sí mismo · en producción, hacia atrás (BL) →", "Por la cadena · en producción, hacia adelante (FL) →");
    const c = t => ({ text: fx(t), options: { color: MAR, fontSize: 15 } });
    tabla(s, [[H("Dominio"), H("Horizontal"), H("Vertical"), H("Peso")],
      fila(["Producción", c("BL_{j}"), c("FL_{j}"), "PIB"]),
      fila(["Emisiones", c("ε_{j} ⁄ ε̄"), c("(m_{j} − ε_{j}) ⁄ promedio"), "Emisión directa"]),
      fila(["Empleo", c("l_{j} ⁄ l̄"), c("(λ_{j} − l_{j}) ⁄ promedio"), "Empleo"])], { x: 6.75, y: 1.75, w: 5.95, colW: [1.3, 1.25, 2.2, 1.2], rowH: [0.45, 0.62, 0.62, 0.62], fontSize: 14 });
    T(s, rico(["**El promedio vale 1** y es el cruce de los ejes: se toma entre los sectores con al menos 0,2 % de la producción.", "**«Dominante»** es el cuadrante alto en las dos dimensiones. Dentro de cada cuadrante, los sectores se ordenan por su peso.", "**Un año por país,** el del análisis estructural: Argentina, Brasil y México 2018; Colombia y Uruguay 2017."], TXT), { x: 6.75, y: 4.3, w: 5.95, h: 2.4, fontSize: 15, paraSpaceAfter: 10 });
  }
  // ══ RESULTADOS DE LA MIP ═══════════════════════════════════════════════════════════════════════════
  // datos: output/presentacion/mip_resultados.json (Parte I del informe final)
  const GR = ["Clave", "Impulsor", "Base", "Independiente"], GRN = ["Clave", "Impulsor: compra más", "Base: vende más", "Independiente"];
  const ult = p => MR.serie[p][MR.serie[p].length - 1], PF = (p, q, k) => MR.perfil[p][q][k];
  const rgo = f => { const v = PA.map(f); return [Math.min(...v), Math.max(...v)]; };
  divisor(3, "Resultados de la MIP", "Cuánto arrastra cada economía, cuánto de ese arrastre se va en importaciones y cómo se reparten sus sectores entre clave, impulsores, base e independientes.",
    "Esta sección resume la Parte I del informe final. Los mapas y la tipología usan el año del análisis estructural (Argentina, Brasil y México 2018; Colombia y Uruguay 2017) y los sectores con al menos 0,2 % de la producción.");
  // ── M1. Multiplicadores en el tiempo ───────────────────────────────────────────────────────────────
  {
    const br = MR.serie.Brasil.map(r => r.dom), mx = MR.serie["México"];
    const s = slide(3, "Brasil y Argentina tienen las cadenas internas más largas; México, la más corta y en descenso", { fuente: "39 matrices insumo-producto del proyecto, versión doméstica. Promedio simple de las actividades de cada matriz.", nota: `Multiplicador medio de producción: cuánta producción nacional genera, en promedio, una unidad de demanda final. Brasil va de ${es(Math.min(...br), 2)} a ${es(Math.max(...br), 2)}. México baja de ${es(mx[0].dom, 2)} en 2008 a ${es(mx[mx.length - 1].dom, 2)} en 2018, mientras el insumo importado sube de ${pc(mx[0].imp)} a ${pc(mx[mx.length - 1].imp)} del consumo intermedio. Los años sin matriz no se dibujan; las líneas unen los años que sí la tienen.` });
    subt(s, "**Multiplicador medio de producción**, versión doméstica", 0.6, 1.75, 8.3);
    const xs = PA.flatMap(p => MR.serie[p].map(r => r.anio));
    s.addChart(CH.scatter, [{ name: "Año", values: xs }, ...PA.map(p => ({ name: p, values: PA.flatMap(q => MR.serie[q].map(r => q === p ? Math.round(1000 * r.dom) / 10 : null)) }))], {
      x: 0.5, y: 2.05, w: 8.5, h: 4.65, chartColors: PA.map(p => HEXP[p]), lineSize: 2.25, lineDataSymbol: "circle", lineDataSymbolSize: 7, lineDataSymbolLineColor: "FFFFFF", lineDataSymbolLineSize: 0.75, displayBlanksAs: "span",
      ...ej, valAxisHidden: false, valAxisMinVal: 140, valAxisMaxVal: 195, valAxisMajorUnit: 10, valAxisLabelFormatCode: "0\\,00", valGridLine: { color: "E3EAF0", size: 0.75 },
      catAxisMinVal: 1996, catAxisMaxVal: 2025, catAxisMajorUnit: 4, catAxisLabelFormatCode: "0", showLegend: true, legendPos: "b", altText: "Multiplicador medio de producción por país y año", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.4, [`**El orden casi no cambia.** Brasil, de ${es(Math.min(...br), 2)} a ${es(Math.max(...br), 2)}; Argentina, estable alrededor de ${es(ult("Argentina").dom, 2)}.`, `**México se acorta:** de ${es(mx[0].dom, 2)} a ${es(mx[mx.length - 1].dom, 2)}, mientras sus insumos importados pasan de ${pc(mx[0].imp)} a ${pc(mx[mx.length - 1].imp)}.`]);
  }
  // ── M2. Doméstica frente a total ───────────────────────────────────────────────────────────────────
  {
    const [a, b] = rgo(p => ult(p).dif);
    const s = slide(3, `Si los insumos importados quedaran dentro de la matriz, el arrastre parecería entre ${pc(a)} y ${pc(b)} mayor`, { fuente: "matrices del proyecto, último año de cada país (Argentina 2023, Brasil 2021, Colombia 2024, México 2018, Uruguay 2017).", nota: `Versión total: los insumos importados quedan dentro de la matriz, como si se produjeran en el país. Versión doméstica: van en una fila aparte, junto al valor agregado. La diferencia entre los dos multiplicadores mide cuánto del arrastre de la demanda se filtra en importaciones. Por eso todos los resultados usan la versión doméstica. Insumo importado: parte importada del consumo intermedio de toda la economía.` });
    subt(s, "**Multiplicador medio**, versión doméstica y total", 0.6, 1.75, 4.6);
    s.addChart(CH.bar, [{ name: "Doméstica", labels: PA, values: PA.map(p => Math.round(100 * ult(p).dom)) }, { name: "Total", labels: PA, values: PA.map(p => Math.round(100 * ult(p).tot)) }], { x: 0.5, y: 2.05, w: 4.6, h: 4.65, barDir: "col", barGrouping: "clustered", barGapWidthPct: 40, chartColors: [AZ, CIE], ...ej, catAxisLabelFontSize: 11, valAxisMinVal: 0, showLegend: true, legendPos: "b", legendFontSize: 11, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\\,00", dataLabelColor: TXT, altText: "Multiplicador doméstico y total", objectName: "Gráfico" });
    subt(s, "**Insumo importado**, % del consumo intermedio", 5.1, 1.75, 4.1);
    s.addChart(CH.bar, [{ name: "Insumo importado", labels: PA, values: PA.map(p => ult(p).imp) }], { x: 5.0, y: 2.05, w: 4.1, h: 4.65, barDir: "col", barGapWidthPct: 55, chartColors: [NAR], ...ej, catAxisLabelFontSize: 11, valAxisMinVal: 0, showLegend: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\\ %", dataLabelColor: TXT, altText: "Insumo importado", objectName: "Gráfico" });
    panel(s, 9.6, 2.05, 3.1, 4.4, [`**México retiene menos:** ${pc(ult("México").imp)} de sus insumos intermedios es importado, y su versión total exagera el arrastre en ${pc(ult("México").dif)}.`, "**Por eso medimos la versión doméstica:** cuenta solo lo que se produce dentro del país."]);
  }
  // ── Q1. Producción: mapa ───────────────────────────────────────────────────────────────────────────
  {
    const [a, b] = rango(p => QD[p].mip.resumen.Clave.n);
    const s = slide(3, `Entre ${a} y ${b} sectores por país son clave: compran y venden por encima del promedio`, { fuente: FQ, nota: "Cada punto es una actividad con al menos 0,2 % de la producción. Horizontal: encadenamiento hacia atrás de Rasmussen (BL). Vertical: hacia adelante con Ghosh (FL). Los dos están normalizados con el promedio de todas las actividades de la matriz, como en los libros. Las etiquetas marcan los dos sectores clave de mayor peso en el PIB. México tiene más actividades (100 relevantes) y por eso más sectores clave, pero pesan menos: 7 % del PIB de las relevantes." });
    multiples(s, "mip", v => `${v.resumen.Clave.n} clave de ${v.n}`, { n: ["Clave", "Impulsor: compra más", "Base: vende más", "Independiente"], t: "Horizontal: hacia atrás (BL). Vertical: hacia adelante (FL, Ghosh). " + LOG }, p => dom(p, "mip").slice(0, 2));
  }
  // ── Q2. Producción: ranking ────────────────────────────────────────────────────────────────────────
  {
    const s = slide(3, "La energía está entre los sectores clave de mayor peso en cuatro países; en Uruguay, el agro", { fuente: FQ, nota: "Sectores clave ordenados por su peso en el PIB de las actividades relevantes. Entre paréntesis, BL y FL. Las dos últimas columnas muestran la actividad con el mayor encadenamiento de cada tipo, sea o no clave. Comercio, inmobiliarias y administración pública pesan mucho en el PIB pero no son clave." });
    const top = (p, k) => QD[p].mip.puntos.reduce((m, t) => t[k] > m[k] ? t : m);
    const r = [[H("País y año"), HC("Clave"), H("Sectores clave de mayor peso (BL; FL)"), H("Mayor hacia atrás"), H("Mayor hacia adelante")],
      ...PA.map(p => { const v = QD[p].mip, bl = top(p, "x"), fl = top(p, "y");
        return fila([`${p} ${anio(p)}`, { text: `${v.resumen.Clave.n} · ${pc(v.resumen.Clave.peso)}`, options: { bold: true, color: OSC } }, dom(p, "mip").slice(0, 2).map(t => `${t.n} (${es(t.x, 2)}; ${es(t.y, 2)})`).join("\n"), `${bl.n} (${es(bl.x, 2)})`, `${fl.n} (${es(fl.y, 2)})`], ["left", "center", "left", "left", "left"]); })];
    tabla(s, r, { x: 0.6, y: 1.75, w: 12.1, colW: [1.75, 1.3, 4.05, 2.5, 2.5], rowH: [0.45, 0.8, 0.8, 0.8, 0.8, 0.8], fontSize: 14 });
    T(s, "Clave: número de sectores clave y su peso en el PIB de las actividades relevantes. Entre paréntesis, el índice correspondiente (promedio = 1).", { x: 0.6, y: 6.35, w: 12.1, h: 0.35, fontSize: 12, color: GRI });
  }
  // ── M3. Tipología: cuánto pesa cada grupo ──────────────────────────────────────────────────────────
  {
    const [a, b] = rgo(p => PF(p, "Independiente", "pib")), [c, e] = rgo(p => PF(p, "Clave", "pib"));
    const s = slide(3, `Los independientes son entre ${pc(a)} y ${pc(b)} del PIB; los clave, entre ${pc(c)} y ${pc(e)}, pero son los que más arrastran`, { fuente: FQ, nota: `Participaciones sobre los sectores relevantes (al menos 0,2 % de la producción). Exportaciones: Colombia concentra ${pc(PF("Colombia", "Clave", "exp"))} de sus exportaciones en sectores clave (petróleo y refinación); Argentina y Uruguay, ${pc(PF("Argentina", "Impulsor", "exp"))} y ${pc(PF("Uruguay", "Impulsor", "exp"))} en impulsores (agroindustria); México, ${pc(PF("México", "Independiente", "exp"))} en independientes (autopartes, comercio, transporte de carga), cuyos insumos son importados.` });
    GRN.forEach((q, k) => { const x = 0.75 + k * 2.6;
      s.addShape(S.ellipse, { x, y: 1.83, w: 0.17, h: 0.17, fill: { color: QC[k] }, line: { type: "none" }, objectName: "Color " + q });
      T(s, q, { x: x + 0.25, y: 1.74, w: 2.3, h: 0.34, fontSize: 13, bold: k === 0, valign: "middle", objectName: "Leyenda " + q }); });
    [["PIB", "pib"], ["Exportaciones", "exp"], ["Empleo", "emp"]].forEach(([tt, k], i) => { const x = 0.5 + i * 4.1;
      subt(s, `**${tt}**, %`, x + 0.1, 2.25, 3.8);
      s.addChart(CH.bar, GR.map((q, j) => ({ name: GRN[j], labels: PA, values: PA.map(p => PF(p, q, k)) })), { x, y: 2.5, w: 4.0, h: 4.2, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 40, chartColors: QC, ...ej, catAxisLabelFontSize: 12, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: false, showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[>=0.12]0\\ %;;", dataLabelColor: BL, dataLabelFontSize: 11, altText: `Peso de cada grupo en ${tt.toLowerCase()}`, objectName: "Gráfico " + tt }); });
  }
  // ── M4. Tipología: perfil ──────────────────────────────────────────────────────────────────────────
  {
    const [a, b] = rgo(p => PF(p, "Clave", "vax")), [c, e] = rgo(p => PF(p, "Independiente", "vax"));
    const s = slide(3, "Cuanto más arrastra un grupo, menos valor agrega por cada peso producido y más insumos importa", { fuente: FQ, nota: `Multiplicador de producción: promedio de cada grupo ponderado por la producción. Valor agregado: entre ${pc(a)} y ${pc(b)} de la producción en los sectores clave, y entre ${pc(c)} y ${pc(e)} en los independientes. Contenido importado: directo e indirecto, por unidad de demanda final. México tiene los multiplicadores más bajos y el contenido importado más alto en los cuatro grupos.` });
    const cel = (v, f, hi) => ({ text: f(v), options: { align: "center", ...(hi ? { bold: true, color: AZ } : {}) } });
    const hdr = (t, k) => ({ text: t, options: { bold: true, color: k === 3 ? TXT : BL, fill: { color: [NAR, AZ, MAR, "C9D3DC"][k] }, align: "center", valign: "middle" } });
    const r = [[H("País"), { text: "Multiplicador de producción", options: { bold: true, color: BL, fill: { color: MAR }, align: "center", colspan: 4 } }, { text: "Contenido importado", options: { bold: true, color: BL, fill: { color: MAR }, align: "center", colspan: 2 } }],
      [H(""), ...GR.map(hdr), hdr("Clave", 0), hdr("Independiente", 3)],
      ...PA.map(p => fila([p, ...GR.map((q, k) => cel(PF(p, q, "mult"), v => es(v, 2), k === 0)), cel(PF(p, "Clave", "imp"), pc, true), cel(PF(p, "Independiente", "imp"), pc)]))];
    tabla(s, r, { x: 0.6, y: 1.8, w: 8.5, colW: [1.25, 1.1, 1.1, 1.0, 1.5, 0.95, 1.6], rowH: [0.42, 0.42, 0.66, 0.66, 0.66, 0.66, 0.66], fontSize: 14 });
    T(s, "Promedios ponderados por la producción de cada sector. Contenido importado: directo e indirecto, por unidad de demanda final.", { x: 0.6, y: 6.2, w: 8.5, h: 0.45, fontSize: 12, color: GRI });
    panel(s, 9.5, 2.05, 3.2, 4.4, [`**Los clave compran mucho:** su valor agregado es apenas ${pc(a)} a ${pc(b)} de lo que producen, y el resto se reparte por la cadena.`, `**Los independientes agregan valor:** ${pc(c)} a ${pc(e)}. Su efecto llega por los salarios que pagan.`], "red");
  }
  // ── M5. Tipología: quiénes son ─────────────────────────────────────────────────────────────────────
  {
    const s = slide(3, "La energía es clave casi en todas partes, la carne es impulsora en los cinco países y el comercio y el Estado son independientes", { fuente: FQ, nota: "Los dos sectores de mayor peso en el PIB de cada grupo. La refinación del petróleo es clave en Argentina, Brasil, Colombia y México; la electricidad, en Argentina, Brasil y Colombia. La industria de la carne es impulsora en los cinco países. Petróleo y gas son base en Argentina, Brasil y México. En Uruguay los sectores clave son agropecuarios y la generación eléctrica, casi toda renovable en 2017, es base." });
    const hdr = (t, k) => ({ text: t, options: { bold: true, color: k === 3 ? TXT : BL, fill: { color: [NAR, AZ, MAR, "C9D3DC"][k] }, valign: "middle" } });
    const r = [[H("País"), ...GRN.map(hdr)], ...PA.map(p => fila([p, ...GR.map(q => MR.top[p][q].slice(0, 2).map(t => t.n).join("\n"))]))];
    tabla(s, r, { x: 0.6, y: 1.75, w: 12.1, colW: [1.5, 2.65, 2.65, 2.65, 2.65], rowH: [0.45, 0.82, 0.82, 0.82, 0.82, 0.82], fontSize: 14 });
    T(s, "Los dos sectores de mayor peso en el PIB de cada grupo, entre las actividades con al menos 0,2 % de la producción.", { x: 0.6, y: 6.35, w: 12.1, h: 0.35, fontSize: 12, color: GRI });
  }
  divisor(4, "Emisiones", "Cada tonelada del inventario oficial, asignada a la actividad donde ocurre y seguida a lo largo de la cadena.");
  // ── 7. Panorama de emisiones ───────────────────────────────────────────────────────────────────────
  {
    const s = slide(4, "Uruguay y Brasil tienen un perfil agropecuario; México, uno energético", { fuente: "inventarios nacionales de GEI (INGEI, MCTI, IDEAM, INECC), sin uso de la tierra. CO₂ equivalente con los potenciales del AR5.", nota: "Totales: Argentina 349,5; Brasil 1.159,6; Colombia 201,0; México 764,8; Uruguay 36,6 Mt CO₂e. Emisiones por habitante: tabla de panorama de la nota metodológica ambiental." });
    subt(s, "**Composición del inventario**, % del total", 0.6, 1.5, 7);
    const B = [["Agropecuario", "Agropecuario", TEA], ["Energía", "Energía", AZ], ["IPPU", "Procesos industriales", NAR], ["Residuos", "Residuos", GRI]], o = ["Uruguay", "Brasil", "Argentina", "Colombia", "México"];
    const tot = p => B.reduce((a, [k]) => a + amb(p).bloques[k], 0);
    s.addChart(CH.bar, B.map(([k, n]) => ({ name: n, labels: o.map(p => `${p} ${amb(p).anio}`), values: o.map(p => amb(p).bloques[k] / tot(p)) })), { x: 0.5, y: 1.8, w: 7.9, h: 4.9, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 45, chartColors: B.map(b => b[2]), ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[>=0.04]0\\ %;;", dataLabelColor: BL, altText: "Composición del inventario por sector", objectName: "Gráfico" });
    const pch = { Uruguay: "10,8", Brasil: "5,6", Argentina: "7,7", Colombia: "3,8", "México": "6,1" };
    tabla(s, [[H("País"), HR("Mt CO₂e"), HR("t por hab."), HR("Hogares")], ...o.map(p => fila([p, es(amb(p).total, 0), pch[p], pc(amb(p).hogares / amb(p).total)], ["left", "right", "right", "right"]))], { x: 8.7, y: 1.9, w: 4.0, colW: [1.1, 0.95, 1.0, 0.95], rowH: 0.46, fontSize: 14 });
    T(s, rico(["Uruguay emite poco en total, pero es el que **más emite por habitante**: pesa la ganadería, no la electricidad.", "«Hogares» es lo que las familias emiten al cocinar, calentarse y usar su vehículo."], TXT), { x: 8.7, y: 4.95, w: 4.0, h: 1.75, fontSize: 14, paraSpaceAfter: 8 });
  }
  // ── 8. Asignación ──────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(4, "Cada emisión del inventario llega solo a las actividades donde ocurre el proceso que la genera", { osc: true, fuente: "Homologacion_fuentes_MIP.xlsx; prueba automática tests/test_correspondencia.py.", nota: "Ejemplo del criterio: las fugas de gas tras el medidor en Argentina van a quienes compran gas (entre 70 y 100 actividades según el año), no a la refinería. Se corrigió el 17 de diciembre y no cambia los totales." });
    tarjeta(s, 0.6, 1.9, 7.75, 4.65, MAR, "Panel");
    [["Una lista cerrada por categoría.", "Define qué actividades pueden recibir cada emisión, según la definición del IPCC. Es la misma para los cinco países."], ["Un reparto con la mejor evidencia.", "Balance energético, compras de combustible, carga orgánica del agua residual. Cada pareja lleva un grado de confianza: A, B o C."], ["Los hogares, aparte.", "Cocina, calefacción y vehículos particulares no pertenecen a ninguna actividad productiva."]].forEach(([t, d], i) => {
      T(s, String(i + 1), { x: 0.95, y: 2.15 + i * 1.5, w: 0.6, h: 0.7, fontSize: 36, bold: true, color: CIE, valign: "middle" });
      T(s, rico([`**${t}** ${d}`], BL), { x: 1.65, y: 2.25 + i * 1.5, w: 6.4, h: 1.15, fontSize: 16 });
    });
    [["12.574", "parejas categoría → actividad comprobadas contra su lista cerrada"], ["35", "matrices país-año que conservan el total del inventario oficial"], ["0", "emisiones sin asignar"]].forEach(([n, d], i) => {
      T(s, n, { x: 8.8, y: 1.9 + i * 1.6, w: 3.9, h: 0.72, fontSize: 44, bold: true, color: BL, valign: "middle" });
      T(s, d, { x: 8.8, y: 2.65 + i * 1.6, w: 3.9, h: 0.6, fontSize: 15, color: BL });
    });
  }
  // ── 9. Quién emite ─────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(4, "La ganadería es el mayor emisor en cuatro países y la electricidad en México", { fuente: "matrices ambientales del proyecto, último año de cada país. Emisiones directas de las actividades, sin hogares.", nota: "Participación de las cinco mayores: tabla de concentración de la nota ambiental (Argentina 65 %, Brasil 76 %, Colombia 62 %, México 59 %, Uruguay 85 %). En Uruguay, el multiplicador de emisiones de la carne es 21 veces la media, aunque su emisión directa es casi nula." });
    subt(s, "**Las tres actividades que más emiten**, % de las emisiones de las actividades", 0.6, 1.5, 8.3);
    const et = { Argentina: ["Cría de animales", "Electricidad", "Petróleo y gas"], Brasil: ["Ganadería", "Agricultura", "Transporte terrestre"], Colombia: ["Ganadería", "Electricidad", "Agua residual y residuos"], "México": ["Electricidad", "Bovinos", "Petróleo y gas"], Uruguay: ["Ganadería", "Agua residual y residuos", "Producción de leche"] };
    PA.forEach((p, i) => {
      const y = 1.88 + i * 0.97, a = amb(p), top = Object.values(a.acts).sort((u, v) => v[1] - u[1]).slice(0, 3);
      if (i % 2 === 0) s.addShape(S.roundRect, { x: 0.6, y, w: 8.3, h: 0.95, rectRadius: 0.08, fill: { color: PAL }, line: { type: "none" }, objectName: "Banda " + p });
      T(s, p, { x: 0.8, y: y + 0.1, w: 1.3, h: 0.4, fontSize: 16, bold: true, color: MAR, valign: "bottom" });
      T(s, String(a.anio), { x: 0.8, y: y + 0.5, w: 1.3, h: 0.28, fontSize: 12, color: GRI });
      top.forEach(([, v], k) => { const sh = v / a.sectores, yy = y + 0.09 + k * 0.262, w = 3.7 * sh / 0.75;
        T(s, et[p][k], { x: 2.1, y: yy, w: 2.25, h: 0.25, fontSize: 13, valign: "middle" });
        s.addShape(S.rect, { x: 4.4, y: yy + 0.035, w, h: 0.18, fill: { color: k ? CIE : AZ }, line: { type: "none" }, objectName: `Barra ${p} ${k + 1}` });
        T(s, pc(sh), { x: 4.4 + w + 0.07, y: yy, w: 0.6, h: 0.25, fontSize: 13, bold: !k, valign: "middle" }); });
    });
    panel(s, 9.45, 2.05, 3.25, 4.5, ["**Pocas actividades concentran casi todo.** Las cinco mayores suman entre 59 % (México) y 85 % (Uruguay).", "**La cadena cambia la lectura.** La industria de la carne emite poco, pero arrastra a la ganadería: en Uruguay es el segundo multiplicador más alto."]);
  }
  // ── 10. Huella ─────────────────────────────────────────────────────────────────────────────────────
  {
    const K3 = ["Consumo final", "Inversión (FBK)", "Exportaciones"], comp = p => { const c = amb(p).comp, t = K3.reduce((a, q) => a + c[q], 0); return K3.map(q => c[q] / t); };
    const o = [...PA].sort((a, b) => comp(b)[2] - comp(a)[2]);
    const s = slide(4, `Más de la mitad de las emisiones productivas de Uruguay responde a exportaciones; en los demás, entre ${pc(comp(o[4])[2])} y ${pc(comp(o[1])[2])}`, { fuente: "matrices ambientales del proyecto. Emisiones generadas dentro del país; no incluye las que contienen las importaciones.", nota: "Huella por componente: multiplicador de emisiones por la demanda final de cada actividad. Se excluye un residuo de existencias menor que 0,2 %." });
    subt(s, "**Emisiones de las actividades según la demanda que las causa**, % del total", 0.6, 1.75, 8.2);
    s.addChart(CH.bar, ["Consumo final", "Inversión", "Exportaciones"].map((n, k) => ({ name: n, labels: o.map(p => `${p} ${amb(p).anio}`), values: o.map(p => comp(p)[k]) })), { x: 0.5, y: 2.05, w: 8.4, h: 4.65, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 45, chartColors: [AZ, GRI, NAR], ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[>=0.04]0\\ %;;", dataLabelColor: BL, altText: "Emisiones por componente de la demanda final", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.4, ["**El consumo interno explica la mayor parte** en los otros cuatro países.", "**Para qué sirve:** separa las emisiones que dependen de los hogares y el gobierno de las que dependen de los mercados externos."]);
  }
  divisor(5, "Empleo", "Quién trabaja en cada sector y cuánto empleo arrastra la demanda de cada uno.");
  // ── 11. Método empleo ──────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "La encuesta de hogares dice quién trabaja en cada sector; cuentas nacionales, cuántos son", { osc: true, fuente: "Correspondencias_CIIU_sector_MIP.xlsx; GEIH 2023 y Matriz de Trabajo (DANE).", nota: "Uruguay es la excepción: no publica empleo por actividad y el nivel sale de la ECH de cada año, 2012, 2016 y 2017 (personas ocupadas). Ejemplo: sector I de Colombia 2023, 30.293 casos, 1.638.979 ocupados expandidos, 1.408.049 trabajos equivalentes a tiempo completo." });
    [["Cada persona", "La encuesta trae su rama de actividad, su ocupación y su factor de expansión."], ["Un solo código", "Se usa el más detallado. Nadie se cuenta dos veces, en la clase y en la división."], ["Su participación", "Qué parte del empleo del sector es cada ocupación, sexo o calificación."], ["Nivel oficial", "Ese porcentaje se aplica al empleo de cuentas nacionales."]].forEach(([t, d], i) => {
      const x = 0.6 + i * 3.08;
      tarjeta(s, x, 1.85, 2.88, 2.4, MAR, "Paso " + (i + 1));
      s.addShape(S.ellipse, { x: x + 0.22, y: 2.05, w: 0.5, h: 0.5, fill: { color: CIE }, line: { type: "none" }, objectName: "Círculo" });
      T(s, String(i + 1), { x: x + 0.22, y: 2.05, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: MAR, align: "center", valign: "middle" });
      T(s, t, { x: x + 0.85, y: 2.05, w: 1.95, h: 0.5, fontSize: 17, bold: true, color: BL, valign: "middle" });
      T(s, d, { x: x + 0.22, y: 2.78, w: 2.5, h: 1.35, fontSize: 15, color: BL });
    });
    tarjeta(s, 0.6, 4.5, 5.96, 2.15, BL, "Ejemplo");
    T(s, rico(["**Ejemplo: alojamiento y comida, Colombia 2023**", "El 35,1 % de sus ocupados presta servicios personales (meseros, cocineros y similares).", "35,1 % de 1.408.049 trabajos oficiales = **494.289**"], TXT), { x: 0.9, y: 4.65, w: 5.4, h: 1.85, fontSize: 15, paraSpaceAfter: 6, valign: "middle" });
    tarjeta(s, 6.74, 4.5, 5.96, 2.15, BL, "Reglas");
    T(s, rico(["**Cuando un código toca varios sectores**", "¿Público o privado? Lo decide la pregunta sobre el empleador.", "¿Varias actividades? Se reparte **por trabajo, no por producción**. Pesa sobre todo en México: 58,5 % de los ocupados."], TXT), { x: 7.04, y: 4.65, w: 5.4, h: 1.85, fontSize: 15, paraSpaceAfter: 6, valign: "middle" });
  }
  // ── 12. Panorama empleo ────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Las mujeres son entre 38 % y 45 % del empleo; los asalariados, entre 57 % en Colombia y 75 % en México", { fuente: "libros MIP_empleo, año foco de cada país. Calificación: grupos de ocupación armonizados con la CIUO-08.", nota: "Unidades: puestos (Argentina, México), ocupaciones (Brasil), trabajo equivalente a tiempo completo (Colombia) y personas (Uruguay). Los niveles no se comparan entre países; las composiciones y los multiplicadores sí. Mujeres en sectores prioritarios frente al resto: México 34/44, Brasil 41/43, Argentina 37/51, Colombia 36/39, Uruguay 38/47 %." });
    const al = ["left", "right", "left", "center", "center", "center", "center", "center"];
    const r = [[H("País y año"), HR("Empleo"), H("Unidad"), HC("Mujeres"), HC("Asalariados"), HC("Calificación alta"), HC("Calificación baja"), HC("Ligado a exportaciones")],
      ...PA.map(p => { const e = emp(p); return fila([`${p} ${e.anio}`, es(e.empleo / 1e6) + " M", { Argentina: "puestos", Brasil: "ocupaciones", Colombia: "tiempo completo", "México": "puestos", Uruguay: "personas" }[p], pc(e.mujeres), pc(e.asalariados), pc(e.calif_alta), pc(e.calif_baja), pc(e.empleo_exportaciones)], al); })];
    for (let c = 3; c <= 7; c++) { const v = r.slice(1).map(f => parseFloat(f[c].text)), a = Math.min(...v), b = Math.max(...v); // tono por columna: más oscuro = mayor
      r.slice(1).forEach((f, i) => { const t = (v[i] - a) / (b - a || 1); f[c].options.fill = { color: t > 0.66 ? CIE : t > 0.33 ? "C5E1F2" : PAL }; f[c].options.bold = t > 0.99; }); }
    tabla(s, r, { x: 0.6, y: 1.75, w: 12.1, colW: [1.8, 1.15, 1.75, 1.25, 1.45, 1.45, 1.45, 1.8], rowH: [0.65, 0.56, 0.56, 0.56, 0.56, 0.56], fontSize: 15 });
    [["Mujeres", "Participan menos en los sectores prioritarios que en el resto, en los cinco países. La brecha mayor es la de Argentina: 37 % frente a 51 %."], ["Asalariados", "Colombia tiene más trabajo por cuenta propia. Por eso el salario pesa menos en su valor agregado."], ["Exportaciones", "Sostienen cerca de uno de cada cinco empleos en México y Uruguay, y uno de cada trece en Argentina."]].forEach(([t, d], i) =>
      T(s, rico([`**${t}.** ${d}`], TXT), { x: 0.6 + i * 4.13, y: 5.5, w: 3.8, h: 1.25, fontSize: 15 }));
  }
  // ── 13. Multiplicador en el tiempo ─────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Cada empleo directo sostiene en total entre 1,42 y 1,66 empleos, y el orden entre países casi no cambia", { fuente: "resumen_panel.csv, 35 país-año. Media ponderada por el empleo, multiplicador tipo I.", nota: "Rango de los 35 país-año. En el año foco de cada país va de 1,47 (México) a 1,66 (Colombia). Uruguay: 2012 (1,46), 2016 (1,49) y 2017 (1,48), con la ECH de cada año. México: 2008, 2012 (1,43; puestos solo remunerados), 2013 y 2018. La serie aparte con MIP estimadas por el INEGI (2003–2018) no se grafica. En ambos la línea une los años con MIP. El eje no empieza en cero: las diferencias se ven ampliadas." });
    subt(s, "**Empleos totales por cada empleo directo** (el eje empieza en 1,35)", 0.6, 1.75, 8.4);
    const ys = Array.from({ length: 17 }, (_, i) => 2008 + i), v = (p, a) => { const r = EMP.panel.find(q => q.pais === p && q.anio === a); return r ? Math.round(100 * r.mult_empleo) : null; }; // ×100 con coma fija en el formato: la coma decimal no depende de la configuración regional
    s.addChart(CH.line, PA.map(p => ({ name: p, labels: ys.map(String), values: ys.map(a => v(p, a)) })), { x: 0.5, y: 2.05, w: 8.5, h: 4.7, chartColors: PA.map(p => HEXP[p]), ...ej, valAxisHidden: false, valAxisMinVal: 135, valAxisMaxVal: 170, valAxisMajorUnit: 5, valAxisLabelFormatCode: "0\\,00", valGridLine: { color: "E3EAF0", size: 0.75 }, lineSize: 2.5, lineDataSymbolSize: 8, showLegend: true, legendPos: "b", displayBlanksAs: "span", altText: "Multiplicador de empleo por país y año", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.5, ["**Colombia y Brasil** son las economías donde cada empleo arrastra más empleo.", "**Argentina y México** suben poco a poco.", "**Dentro de un país** hay más diferencia: la industria de la carne de Brasil, México y Uruguay supera 6 empleos por cada uno directo."]);
  }
  // ── 13b. El multiplicador, paso a paso ─────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Cuando decimos 1,66 hablamos de un cociente: todo el empleo que mueve un sector sobre su empleo directo", { fuente: "Multiplicadores_empleo_cinco_paises.xlsx (empleo/); informe final, capítulo «El multiplicador de empleo, paso a paso».", nota: `Sector: l = E / x es el empleo directo por unidad producida (denominador) y λ = Σ l_i L_ij el empleo de toda la economía por unidad de demanda final (numerador); el multiplicador es λ / l. País: M = Σ E·(λ / l) / Σ E, el promedio de los sectores ponderado por su empleo directo. En el informe final y en el libro de Excel λ se escribe e_j y el multiplicador m_j; aquí se usa λ para no confundirlo con las emisiones. El numerador del país no es un conteo de personas: el empleo indirecto de un sector es directo en otro y se cuenta más de una vez. Ejemplo: ${MEJ.actividad.toLowerCase()} de ${MEJ.pais} ${MEJ.anio}, ${es(MEJ.E, 0)} trabajos equivalentes a tiempo completo y ${es(MEJ.x, 0)} millones de pesos de producción. El libro de Excel trae el numerador y el denominador de cada sector, con fórmulas.` });
    fcard(s, 0.6, 1.75, 5.95, 2.3, "Un sector", "λ_{j} ⁄ l_{j}", `Numerador: empleo de toda la economía por unidad de demanda final. Denominador: empleo directo por unidad producida.`, { fs: 26 });
    fcard(s, 0.6, 4.25, 5.95, 2.4, "El país", "M = Σ_{j} E_{j} (λ_{j} ⁄ l_{j}) ⁄ Σ_{j} E_{j}", "Promedio de los sectores ponderado por su empleo directo. Así, los sectores que casi no emplean no inflan el número.", { fs: 24 });
    tarjeta(s, 6.75, 1.75, 5.95, 1.95, MAR, "Ejemplo");
    T(s, `${MEJ.actividad}, ${MEJ.pais} ${MEJ.anio}`, { x: 7.0, y: 1.88, w: 5.5, h: 0.3, fontSize: 12, bold: true, color: CIE });
    [[es(MEJ.e, 2), "empleos en toda la economía por cada 1.000 millones de demanda"], [es(MEJ.l, 2), "empleos directos por cada 1.000 millones producidos"], [es(MEJ.m, 2), "por cada empleo directo, " + es(MEJ.m - 1, 2) + " en sus proveedores"]].forEach(([n, d], i) => {
      T(s, n, { x: 7.0 + i * 1.88, y: 2.25, w: 1.75, h: 0.55, fontSize: 26, bold: true, color: BL });
      T(s, d, { x: 7.0 + i * 1.88, y: 2.82, w: 1.75, h: 0.8, fontSize: 11, color: BL });
    });
    const r = [[H("País y año"), HR("Denominador"), HR("Numerador"), HR("Multiplicador")], ...PA.map(p => { const e = emp(p);
      return fila([`${p} ${e.anio}`, es(e.empleo / 1e6, 2) + " M", es(e.empleo * e.mult_empleo / 1e6, 2) + " M", { text: es(e.mult_empleo, 2), options: { bold: true, color: AZ } }], ["left", "right", "right", "right"]); })];
    tabla(s, r, { x: 6.75, y: 3.9, w: 5.95, colW: [1.75, 1.45, 1.5, 1.25], rowH: 0.42, fontSize: 13 });
  }
  // ── 13c. Qué quiere decir 1,66 ─────────────────────────────────────────────────────────────────────
  {
    const pa = emp("Colombia");
    if (Math.abs(pa.mult_empleo - MEJ.M) > 1e-9 || Math.abs(MEJ.aportes.reduce((a, q) => a + q.ap, 0) - MEJ.M) > 1e-6) throw new Error("multemp_ejemplo.json no cuadra con el panel");
    const s = slide(5, `${es(MEJ.M, 2)} quiere decir: por cada empleo directo, ${es(MEJ.M - 1, 2)} más en la cadena de proveedores`, { fuente: "Multiplicadores_empleo_cinco_paises.xlsx, hoja Colombia 2023; informe final, sección «Del sector al país, con números».", nota: `Cada sector aporta al promedio del país su participación en el empleo por su multiplicador; los aportes de los ${MEJ.sectores} sectores suman ${es(MEJ.M, 3)}. Comercio: ${es(MEJ.aportes[0].sh, 3)} × ${es(MEJ.aportes[0].m, 2)} = ${es(MEJ.aportes[0].ap, 3)}. Es lo mismo que el numerador del país (${es(MEJ.numerador / 1e6, 2)} millones) sobre su empleo directo (${es(MEJ.empleo / 1e6, 2)} millones de trabajos equivalentes a tiempo completo). El tipo I no incluye el gasto de los salarios; con él (tipo II), Colombia ${EMP.tipo2.find(t => t.pais === "Colombia").anio} pasa de ${es(EMP.tipo2.find(t => t.pais === "Colombia").tipo1, 2)} a ${es(EMP.tipo2.find(t => t.pais === "Colombia").tipo2, 2)}.` });
    subt(s, `**Colombia ${MEJ.anio}: de dónde sale el ${es(MEJ.M, 2)}** (participación × multiplicador)`, 0.6, 1.75, 6.6);
    const ap = MEJ.aportes;
    s.addChart(CH.bar, [{ name: "Aporte", labels: ap.map(q => `${q.sector} · ${pc(q.sh, 1)} × ${es(q.m, 2)}`), values: ap.map(q => Math.round(1000 * q.ap)) }], { x: 0.5, y: 2.1, w: 6.7, h: 3.75, barDir: "bar", barGapWidthPct: 40, chartColors: [COL.accent1], ...ej, catAxisLabelFontSize: 12, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1100, showLegend: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\\,000", dataLabelColor: TXT, altText: "Aporte de cada sector al multiplicador de empleo de Colombia 2023", objectName: "Gráfico" });
    T(s, rico([`**Los aportes suman ${es(MEJ.M, 2)}.** Es lo mismo que ${es(MEJ.numerador / 1e6, 2)} M ⁄ ${es(MEJ.empleo / 1e6, 2)} M: el numerador del país sobre su empleo directo.`], TXT), { x: 0.6, y: 5.95, w: 6.6, h: 0.75, fontSize: 14 });
    [["¿Son " + es(MEJ.M, 2) + " empleos nuevos?", `No. El número incluye el empleo directo: lo adicional es ${es(MEJ.M - 1, 2)} por cada empleo directo.`, "ojo"],
     ["¿El numerador cuenta personas?", "No. El empleo indirecto de un sector es directo en otro, así que se cuenta más de una vez.", "ojo"],
     ["¿Por qué ponderar por el empleo?", `Sin ponderar, la mediana de los sectores es ${es(MEJ.mediana, 2)}: pesarían igual los que casi no emplean.`, "idea"],
     ["¿Se compara entre países?", "El multiplicador sí, porque no tiene unidades. Los niveles de empleo no: cada país usa la suya.", "ok"]].forEach(([q, a, ic], i) => {
      const y = 1.75 + i * 1.24;
      tarjeta(s, 7.6, y, 5.1, 1.1, PAL, "Pregunta " + (i + 1));
      s.addShape(S.ellipse, { x: 7.8, y: y + 0.2, w: 0.46, h: 0.46, fill: { color: ic === "ok" ? TEA : ic === "ojo" ? NAR : AZ }, line: { type: "none" }, objectName: "Insignia" });
      s.addImage({ data: I[ic], x: 7.89, y: y + 0.29, w: 0.28, h: 0.28, altText: q, objectName: "Icono" });
      T(s, [{ text: q, options: { bold: true, fontSize: 15, color: MAR, breakLine: true } }, { text: a, options: { fontSize: 13, color: TXT } }], { x: 8.45, y: y + 0.1, w: 4.1, h: 0.92, valign: "middle", paraSpaceAfter: 2 });
    });
  }
  // ── 14. Prioritarios ───────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Los sectores prioritarios combinan industria muy encadenada y actividades intensivas en trabajo", { fuente: "libros MIP_empleo, hoja «Prioritarios y ocupaciones», año foco.", nota: "Criterio: entre las actividades con al menos 0,2 % de la producción, los sectores clave de Rasmussen (BL>1 y FL>1) más las diez de mayor requerimiento total de empleo. Se excluye el servicio doméstico." });
    const pf = { Argentina: ["27", "46 %", "Enseñanza, confección, construcción, cultivos", "37 %", "51 %"], Brasil: ["21", "29 %", "Ganadería, confección, alimentación, transporte", "41 %", "43 %"], Colombia: ["18", "46 %", "Café, muebles, comercio, transporte", "36 %", "39 %"], "México": ["34", "28 %", "Cultivos, bovinos, servicios de empleo, lácteos", "34 %", "44 %"], Uruguay: ["20", "21 %", "Hortalizas, confección, ganado, carne", "38 %", "47 %"] };
    tabla(s, [[H("País y año"), HC("Sectores"), HC("% del empleo"), H("Ejemplos"), HC("Mujeres: prioritarios"), HC("Mujeres: resto")], ...PA.map(p => fila([`${p} ${foco[p]}`, ...pf[p]], ["left", "center", "center", "left", "center", "center"]))], { x: 0.6, y: 1.8, w: 8.4, colW: [1.6, 1.0, 1.05, 2.5, 1.2, 1.05], rowH: [0.65, 0.76, 0.76, 0.76, 0.76, 0.76], fontSize: 14 });
    panel(s, 9.45, 2.05, 3.25, 4.4, ["**Cómo se eligen:** los sectores clave por sus encadenamientos, más los diez que generan más empleo por unidad de demanda.", "**Qué trae cada libro:** sexo, asalariados, calificación y las tres ocupaciones principales de cada sector."]);
  }
  // ── 15. Empleo y emisiones ─────────────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Más de la mitad del empleo está en actividades que generan mucho trabajo y emiten poco", { fuente: "nota metodológica ambiental, capítulo de emisiones y empleo, tabla de «doble dividendo».", nota: "Actividades con multiplicador de empleo igual o mayor que el medio y multiplicador de emisiones igual o menor que el medio, entre las que pesan al menos 0,2 % de la producción. Incluye el servicio doméstico." });
    subt(s, "**Empleo en esas actividades**, % del total (número de actividades)", 0.6, 1.75, 6.6);
    const dd = [["Uruguay 2017", .69, 26], ["Colombia 2024", .64, 17], ["Argentina 2022", .61, 19], ["Brasil 2020", .58, 18], ["México 2018", .54, 30]];
    s.addChart(CH.bar, [{ name: "% del empleo", labels: dd.map(d => `${d[0]} (${d[2]})`), values: dd.map(d => d[1]) }], { x: 0.5, y: 2.05, w: 6.7, h: 4.6, barDir: "bar", barGapWidthPct: 45, chartColors: [COL.accent1], ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 0.8, showLegend: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\\ %", dataLabelColor: TXT, altText: "Empleo en actividades de alto empleo y bajas emisiones", objectName: "Gráfico" });
    tarjeta(s, 7.6, 1.85, 5.1, 4.75, PAL, "Panel");
    T(s, "Qué actividades son", { x: 7.9, y: 2.1, w: 4.5, h: 0.35, fontSize: 20, bold: true, color: MAR });
    T(s, rico(["**En varios países:** enseñanza, confección, muebles, comercio y reparación de vehículos.", "**Quedan fuera** la ganadería, que da empleo pero emite mucho, y la energía, que emite mucho y emplea poco.", "**Cómo leerlo:** es una foto de la estructura actual, no una recomendación de inversión. No dice nada sobre la calidad de esos empleos."], TXT), { x: 7.9, y: 2.65, w: 4.5, h: 3.8, fontSize: 17, paraSpaceAfter: 12 });
  }
  divisor(6, "Estructura productiva y hogares", "Encadenamientos, contenido importado y el efecto del gasto de los salarios según quién los recibe.");
  // ── 16. Multiplicadores de producción I y II ───────────────────────────────────────────────────────
  {
    const s = slide(6, "Brasil tiene las cadenas internas más profundas, y el gasto de los salarios amplía su efecto casi a la mitad", { fuente: "libros de análisis estructural (Argentina, Brasil y México 2018; Colombia y Uruguay 2017). Actividades con al menos 0,2 % de la producción.", nota: "Producción: promedio simple de las actividades relevantes. Empleo: media ponderada por el empleo de todas las actividades. El tipo II endogeniza solo la remuneración de los asalariados y usa propensiones medias: es un techo. Uruguay usa un solo grupo de hogares con propensión 1 porque falta la ENGIH." });
    const G = (tt, a, b, x) => { subt(s, tt, x, 1.75, 4.2);
      s.addChart(CH.bar, [{ name: "Tipo I: proveedores", labels: PA, values: a.map(v => Math.round(100 * v)) }, { name: "Tipo II: con gasto de hogares", labels: PA, values: b.map(v => Math.round(100 * v)) }], { x: x - 0.1, y: 2.05, w: 4.4, h: 4.65, barDir: "col", barGrouping: "clustered", barGapWidthPct: 40, chartColors: [CIE, AZ], ...ej, catAxisLabelFontSize: 11, valAxisMinVal: 0, showLegend: true, legendPos: "b", legendFontSize: 11, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\\,00", dataLabelColor: TXT, altText: tt.replace(/\*/g, ""), objectName: "Gráfico" }); };
    const t2 = p => EMP.tipo2.find(t => t.pais === p);
    G("**Producción**, por unidad de demanda final", PA.map(p => EST[KE[p]].mult1), PA.map(p => EST[KE[p]].mult2), 0.6);
    G("**Empleo**, por empleo directo", PA.map(p => t2(p).tipo1), PA.map(p => t2(p).tipo2), 4.95);
    panel(s, 9.5, 2.05, 3.2, 4.4, ["**Por qué crece:** el salario pesa más en el valor agregado. En Brasil es el 51 %; en México, el 26 %.", "**El tipo II es un techo:** supone que el ingreso adicional se gasta como el promedio."]);
  }
  // ── 18. Importado ──────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(6, "Las exportaciones de México llevan 41 % de contenido importado, cerca del triple que las de los demás países", { fuente: "libros de análisis estructural (Argentina, Brasil y México 2018; Colombia y Uruguay 2017).", nota: "Contenido importado directo e indirecto. Los insumos importados son el 38 % del consumo intermedio de México, frente a 11 %–16 % en los demás." });
    subt(s, "**Contenido importado por unidad de demanda final**, directo e indirecto, %", 0.6, 1.75, 8.2);
    const ks = Object.keys(EST.mexico.comp);
    s.addChart(CH.bar, ["Consumo final", "Inversión", "Exportaciones"].map((n, k) => ({ name: n, labels: PA, values: PA.map(p => EST[KE[p]].comp[ks[k]].m) })), { x: 0.5, y: 2.05, w: 8.5, h: 4.65, barDir: "col", barGrouping: "clustered", barGapWidthPct: 55, chartColors: [AZ, CIE, NAR], ...ej, valAxisMinVal: 0, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\\ %", dataLabelColor: TXT, altText: "Contenido importado por componente", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.4, ["**México exporta mucho y retiene menos** por unidad: 58 % queda como valor agregado interno.", "**En los cinco países,** invertir y exportar requiere más insumos importados que consumir."]);
  }
  // ── 19. Salarios y deciles ─────────────────────────────────────────────────────────────────────────
  {
    const s = slide(6, "El ingreso laboral se concentra arriba, y el gasto de los hogares pobres mueve más producción interna", { fuente: "EPH y ENGHo (Argentina 2018), GEIH y ENPH (Colombia 2017), ENIGH (México 2018). Deciles de hogares por ingreso.", nota: "Brasil no se muestra porque la POF publica siete clases de ingreso, no deciles; Uruguay no tiene encuesta de gastos disponible. El 4,3 del primer decil de Colombia refleja que los hogares declaran gastar más de lo que ingresan: no conviene sobreinterpretarlo. Remuneración de mujeres: Argentina 37 %, Brasil 40 %, Colombia 45 %, México 37 %, Uruguay 41 %." });
    const D3 = ["Argentina", "Colombia", "México"], dl = Array.from({ length: 10 }, (_, i) => "D" + (i + 1)), g = (p, k) => EST[KE[p]].grupos.map(r => r[k]);
    subt(s, "**Producción interna por unidad de ingreso**, por decil", 0.6, 1.75, 6);
    s.addChart(CH.line, D3.map(p => ({ name: p, labels: dl, values: g(p, "mult") })), { x: 0.5, y: 2.05, w: 6.2, h: 3.95, chartColors: D3.map(p => HEXP[p]), ...ej, valAxisHidden: false, valAxisMinVal: 0, valAxisMaxVal: 5, valAxisMajorUnit: 1, valAxisLabelFormatCode: "0", valGridLine: { color: "E3EAF0", size: 0.75 }, lineSize: 2.5, lineDataSymbolSize: 7, showLegend: true, legendPos: "b", altText: "Producción por unidad de ingreso y decil", objectName: "Gráfico" });
    subt(s, "**Ingreso laboral asalariado** que recibe cada grupo, %", 7.0, 1.75, 5.7);
    const sum = (p, a, b) => g(p, "lab").slice(a, b).reduce((x, y) => x + y, 0);
    s.addChart(CH.bar, [["Deciles 1 a 5", 0, 5], ["Deciles 6 a 9", 5, 9], ["Decil 10", 9, 10]].map(([n, a, b]) => ({ name: n, labels: D3, values: D3.map(p => sum(p, a, b)) })), { x: 6.9, y: 2.05, w: 5.9, h: 3.95, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 50, chartColors: [GRI, AZ, MAR], ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "0\\ %", dataLabelColor: BL, altText: "Ingreso laboral por grupo", objectName: "Gráfico" });
    T(s, rico(["**Por sexo:** las mujeres reciben entre 37 % (Argentina y México) y 45 % (Colombia) de la remuneración de los asalariados.", "**Cautela:** en el primer decil de Colombia los hogares declaran gastar más de lo que ingresan, y eso infla su valor."], TXT), { x: 0.6, y: 6.08, w: 12.1, h: 0.68, fontSize: 14, paraSpaceAfter: 3 });
  }
  // ══ SECTORES DOMINANTES ════════════════════════════════════════════════════════════════════════════
      divisor(7, "Sectores dominantes", "Emisiones y empleo en cuatro cuadrantes, cruzados con los sectores clave de la sección 03: qué sectores pesan más por sí mismos y a través de su cadena.",
    "Los tres análisis usan la misma MIP y el mismo año por país (el del análisis estructural), así que los cuadrantes se pueden cruzar. Método en la lámina «Los cuadrantes cruzan…» de la sección de fórmulas.");
  // ── Q3. Emisiones: mapa ────────────────────────────────────────────────────────────────────────────
  {
    const arr = p => dom(p, "amb", 2).sort((a, b) => b.y - a.y)[0];
    const s = slide(7, "La industria de la carne y los lácteos emite poco por sí misma, pero es la que más arrastra por la cadena en los cinco países", { fuente: FQ, nota: `Horizontal: intensidad directa (emisiones por unidad producida) sobre su promedio. Vertical: emisiones indirectas por unidad de demanda final (multiplicador menos intensidad directa) sobre su promedio. Las etiquetas marcan los dos dominantes de mayor emisión directa y el sector con mayor índice vertical. Mayor arrastre: ${PA.map(p => `${p}, ${arr(p).n} (${es(arr(p).y, 1)} veces el promedio)`).join("; ")}. Las actividades sin emisiones directas se dibujan en el borde izquierdo.` });
    multiples(s, "amb", v => `${pc(v.resumen.Dominante.peso)} en ${v.resumen.Dominante.n} sectores`, { n: ["Dominante", "Emisor directo", "Arrastre por la cadena", "Bajo impacto"], t: "Naranja: parte de la emisión directa en el cuadrante dominante. " + LOG }, p => [...dom(p, "amb").slice(0, 2), arr(p)]);
  }
  // ── Q4. Emisiones: directa frente a huella ─────────────────────────────────────────────────────────
  {
    const N = qn("amb"), d = p => QD[p].amb.resumen[N[0]].peso + QD[p].amb.resumen[N[1]].peso, [a, b] = rango(d), [c, e] = rango(p => QD[p].amb.peso_huella[N[2]]);
    const s = slide(7, `Entre ${pc(a)} y ${pc(b)} de lo emitido sale de quienes emiten por sí mismos; la mayor porción de la huella, de quienes arrastran`, { fuente: FQ, nota: `Emisión directa: lo que cada sector emite según el inventario. Huella: emisiones de toda la cadena que causa la demanda final de cada sector (h = m · f). Las dos suman lo mismo. En los cinco países, «arrastre por la cadena» es el cuadrante con más huella: entre ${pc(c)} y ${pc(e)}. Es la carne, los lácteos, la comida y otros sectores que compran a la ganadería, la energía o la industria pesada.` });
    const G = (tt, f, x) => { subt(s, tt, x, 1.75, 4.1);
      s.addChart(CH.bar, N.map((q, k) => ({ name: q, labels: PA, values: PA.map(p => f(p, q)) })), { x: x - 0.1, y: 2.05, w: 4.3, h: 4.65, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 45, chartColors: QC, ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", legendFontSize: 11, showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[>=0.095]0\\ %;;", dataLabelColor: BL, altText: tt.replace(/\*/g, ""), objectName: "Gráfico" }); };
    G("**Emisión directa** por cuadrante, %", (p, q) => QD[p].amb.resumen[q].peso, 0.6);
    G("**Huella de la demanda final**, %", (p, q) => QD[p].amb.peso_huella[q], 4.95);
    panel(s, 9.5, 2.05, 3.2, 4.4, ["**Quién emite** no es lo mismo que **quién causa** la emisión.", "La ganadería emite; la carne y los lácteos la demandan. Una política sobre la demanda actúa por la cadena."]);
  }
  // ── Q5. Emisiones: ranking ─────────────────────────────────────────────────────────────────────────
  {
    const arr = p => dom(p, "amb", 2).sort((a, b) => b.y - a.y)[0];
    const s = slide(7, "La ganadería encabeza los sectores dominantes en emisiones de los cinco países, también en México", { fuente: FQ, nota: "En México la electricidad es el mayor emisor directo (lámina «Quién emite»), pero cae en «emisor directo»: sus emisiones indirectas por unidad de demanda están bajo el promedio. Los bovinos, en cambio, superan el promedio en las dos dimensiones. Porcentajes: participación en la emisión directa de las actividades del país." });
    const r = [[H("País y año"), HC("Dominante"), H("Dominantes de mayor emisión (% de la emisión directa)"), H("Mayor arrastre por la cadena")],
      ...PA.map(p => { const v = QD[p].amb, t = arr(p);
        return fila([`${p} ${anio(p)}`, { text: `${pc(v.resumen.Dominante.peso)} · ${v.resumen.Dominante.n}`, options: { bold: true, color: OSC } }, dom(p, "amb").slice(0, 3).map(t => `${t.n} ${pc(t.w)}`).join("   ·   "), `${t.n}: ${es(t.y, 1)} veces el promedio`], ["left", "center", "left", "left"]); })];
    tabla(s, r, { x: 0.6, y: 1.75, w: 12.1, colW: [1.75, 1.35, 5.6, 3.4], rowH: [0.45, 0.8, 0.8, 0.8, 0.8, 0.8], fontSize: 14 });
    T(s, "Dominante: parte de la emisión directa de las actividades relevantes en ese cuadrante y número de sectores.", { x: 0.6, y: 6.35, w: 12.1, h: 0.35, fontSize: 12, color: GRI });
  }
  // ── Q6. Empleo: mapa ───────────────────────────────────────────────────────────────────────────────
  {
    const [a, b] = rango(p => QD[p].emp.resumen.Dominante.n);
    const s = slide(7, `Entre ${a} y ${b} sectores por país son dominantes en empleo: emplean mucho y sus proveedores también`, { fuente: FQ, nota: "Horizontal: empleo directo por unidad producida sobre su promedio. Vertical: empleo indirecto por unidad de demanda final (requerimiento total menos directo) sobre su promedio. Se excluye el servicio doméstico. Las etiquetas marcan los dos dominantes de más empleo. Unidades: puestos (Argentina, México), ocupaciones (Brasil), tiempo completo (Colombia) y personas (Uruguay); los índices son relativos, así que se comparan entre países." });
    multiples(s, "emp", v => `${pc(v.resumen.Dominante.peso)} en ${v.resumen.Dominante.n} sectores`, { n: ["Dominante", "Empleo directo", "Empleo en la cadena", "Bajo empleo"], t: "Naranja: parte del empleo en el cuadrante dominante. " + LOG }, p => dom(p, "emp").slice(0, 2));
  }
  // ── Q7. Empleo: pesos ──────────────────────────────────────────────────────────────────────────────
  {
    const N = qn("emp"), [a, b] = rango(p => QD[p].emp.resumen[N[1]].peso), [c, e] = rango(p => QD[p].emp.resumen[N[0]].peso);
    const s = slide(7, `El empleo directo reúne entre ${pc(a)} y ${pc(b)} del empleo; los sectores dominantes, entre ${pc(c)} y ${pc(e)}`, { fuente: FQ, nota: `«Empleo directo»: sectores que emplean mucho por unidad producida, pero cuyos proveedores emplean menos que el promedio. Los dos de más peso: ${PA.map(p => `${p}, ${dom(p, "emp", 1).slice(0, 2).map(t => t.n).join(" y ")}`).join("; ")}. «Dominante»: además de su empleo propio, sus proveedores emplean por encima del promedio. Peso: participación en el empleo de las actividades relevantes, sin el servicio doméstico.` });
    subt(s, "**Empleo por cuadrante**, % del empleo de las actividades relevantes", 0.6, 1.75, 8.3);
    s.addChart(CH.bar, N.map(q => ({ name: q, labels: PA.map(p => `${p} ${anio(p)}`), values: PA.map(p => QD[p].emp.resumen[q].peso) })), { x: 0.5, y: 2.05, w: 8.5, h: 4.65, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 45, chartColors: QC, ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[>=0.04]0\\ %;;", dataLabelColor: BL, altText: "Empleo por cuadrante", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.4, ["**El empleo directo es el grupo más grande:** el comercio y los servicios emplean mucho, pero sus proveedores emplean poco.", "**Los dominantes multiplican:** una unidad de su demanda mueve empleo propio y en la cadena."], "gente");
  }
  // ── Q8. Empleo: ranking ────────────────────────────────────────────────────────────────────────────
  {
    const cad = p => dom(p, "emp", 2).sort((a, b) => b.y - a.y)[0];
    const s = slide(7, "La comida fuera del hogar y el agro son dominantes en empleo en los cinco países", { fuente: FQ, nota: "Restaurantes o alimentación fuera del hogar y una actividad agropecuaria aparecen entre los dominantes de los cinco países. La construcción lo es en Brasil y Uruguay. La última columna es el sector con mayor empleo indirecto entre los que tienen poco empleo propio." });
    const r = [[H("País y año"), HC("Dominante"), H("Dominantes de más empleo (% del empleo)"), H("Mayor empleo en la cadena")],
      ...PA.map(p => { const v = QD[p].emp, t = cad(p);
        return fila([`${p} ${anio(p)}`, { text: `${pc(v.resumen.Dominante.peso)} · ${v.resumen.Dominante.n}`, options: { bold: true, color: OSC } }, dom(p, "emp").slice(0, 3).map(t => `${t.n} ${pc(t.w)}`).join("   ·   "), `${t.n}: ${es(t.y, 1)} veces el promedio`], ["left", "center", "left", "left"]); })];
    tabla(s, r, { x: 0.6, y: 1.75, w: 12.1, colW: [1.75, 1.35, 5.6, 3.4], rowH: [0.45, 0.8, 0.8, 0.8, 0.8, 0.8], fontSize: 14 });
    T(s, "Dominante: parte del empleo de las actividades relevantes en ese cuadrante y número de sectores. Sin el servicio doméstico.", { x: 0.6, y: 6.35, w: 12.1, h: 0.35, fontSize: 12, color: GRI });
  }
  // ── Q9. Síntesis ───────────────────────────────────────────────────────────────────────────────────
  {
    const ds = (p, d) => new Set(dom(p, d).map(t => t.c));
    const pares = (p, a, b, sin) => dom(p, a).filter(t => ds(p, b).has(t.c) && !ds(p, sin).has(t.c)).slice(0, 3).map(t => t.n).join(", ") || "—";
    const tres = p => QD[p].sintesis.tres.map(t => t.n).join(", ") || "—";
    const s = slide(7, "Solo la ganadería es dominante a la vez en producción, emisiones y empleo, y lo es en Colombia, México y Uruguay", { fuente: FQ, nota: "Dominante en producción = sector clave. Cada columna de pares excluye a los que son dominantes en los tres. Orden: por peso en el PIB (producción y emisiones, producción y empleo) o en la emisión directa (emisiones y empleo). En Argentina la cría de animales es clave y dominante en emisiones, pero no en empleo; en Brasil la ganadería es dominante en emisiones y empleo, pero no es clave." });
    const r = [[H("País y año"), H("En los tres"), H("Producción y emisiones"), H("Producción y empleo"), H("Emisiones y empleo")],
      ...PA.map(p => fila([`${p} ${anio(p)}`, { text: tres(p), options: { bold: true, color: OSC } }, pares(p, "mip", "amb", "emp"), pares(p, "mip", "emp", "amb"), pares(p, "amb", "emp", "mip")]))];
    tabla(s, r, { x: 0.6, y: 1.75, w: 8.5, colW: [1.45, 1.6, 2.35, 1.55, 1.55], rowH: [0.6, 0.85, 0.85, 0.85, 0.85, 0.85], fontSize: 13 });
    panel(s, 9.5, 2.05, 3.2, 4.4, ["**Energía e industria pesada** son clave y dominantes en emisiones, pero no en empleo. En Uruguay ese lugar lo ocupan la soja y los cereales.", "**Ningún sector** combina los tres en Argentina ni en Brasil."], "red");
  }
  divisor(8, "Alcance y cierre", "Qué se puede afirmar con estas matrices, qué decisiones de método conviene conocer y qué se entrega.");
  // ── 20. Qué sí / cuidado ───────────────────────────────────────────────────────────────────────────
  {
    const s = slide(8, "Qué se puede afirmar con estas matrices y dónde hay que tener cuidado", { fuente: "notas metodológicas del proyecto, secciones de limitaciones.", nota: "Las limitaciones completas están en las cuatro notas metodológicas." });
    const bloque = (y, h, fill, col, ic, icf, tt, its) => { tarjeta(s, 0.6, y, 12.1, h, fill, "Bloque " + tt);
      T(s, tt, { x: 0.9, y: y + 0.18, w: 11, h: 0.4, fontSize: 20, bold: true, color: col });
      its.forEach(([a, b], i) => { const x = 0.9 + i * 3.95;
        s.addShape(S.ellipse, { x, y: y + 0.75, w: 0.4, h: 0.4, fill: { color: icf }, line: { type: "none" }, objectName: "Círculo" });
        s.addImage({ data: I[ic], x: x + 0.09, y: y + 0.84, w: 0.22, h: 0.22, altText: ic === "ok" ? "Sí" : "Con cuidado", objectName: "Icono" });
        T(s, a, { x: x + 0.52, y: y + 0.75, w: 3.1, h: 0.4, fontSize: 16, bold: true, color: col, valign: "middle" });
        T(s, b, { x: x + 0.52, y: y + 1.2, w: 3.1, h: 1.1, fontSize: 15, color: col === BL ? BL : TXT }); }); };
    bloque(1.5, 2.5, PAL, MAR, "ok", TEA, "Sí", [["Comparar países", "Sirven los multiplicadores y las composiciones, sin olvidar que el año y el detalle de actividades difieren."], ["Seguir la cadena", "Cuánta producción, empleo y emisiones hay detrás de la demanda de cada sector."], ["Auditar cada cifra", "Cada libro trae la fuente, la regla y el control de cierre."]]);
    bloque(4.2, 2.5, AZ, BL, "ojo", NAR, "Con cuidado", [["Comparar niveles", "El empleo mezcla puestos, personas y tiempo completo; los montos son corrientes."], ["Proyectar impactos", "Los precios y la tecnología son fijos. El tipo II es un techo del efecto ingreso."], ["Hablar de huella total", "Solo se mide lo emitido en el país, no lo que contienen las importaciones."]]);
  }
  // ── 21. Validación ─────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(8, "Cinco decisiones de método que conviene conocer al usar los resultados", { nota: "Cada una está documentada en el informe final, con su efecto sobre los resultados. Detalle ambiental: México 5622 (rellenos) y 2A4 (caliza); Argentina 1A2gviii (industria no especificada) y diésel de hogares." });
    const q = [["Correspondencias de empleo de Argentina y México", "Son propias: no hay una tabla oficial entre la encuesta y la matriz."], ["Reparto por insumo de trabajo", "Es el ponderador que usamos cuando un código de la encuesta abarca varios sectores."], ["Emisiones con evidencia indirecta", "Rellenos y caliza en México; «industria no especificada» y diésel de hogares en Argentina."], ["Gasto de los hogares en Colombia", "Se apartan las cotizaciones a seguridad social y los créditos, porque no son consumo."], ["Sectores prioritarios", "Los sectores clave más los diez que generan más empleo por unidad de demanda."]];
    s.addShape(S.roundRect, { x: 0.85, y: 1.6, w: 0.34, h: 5.0, rectRadius: 0.17, fill: { color: "C5E1F2" }, line: { type: "none" }, objectName: "Riel" });
    q.forEach(([a, b], i) => { const y = 1.55 + i * 1.03;
      s.addShape(S.roundRect, { x: 0.6, y: y + 0.06, w: 0.84, h: 0.8, rectRadius: 0.14, fill: { color: AZ }, line: { type: "none" }, objectName: "Número " + (i + 1) });
      T(s, String(i + 1), { x: 0.6, y: y + 0.06, w: 0.84, h: 0.8, fontSize: 26, bold: true, color: BL, align: "center", valign: "middle" });
      T(s, [{ text: a, options: { bold: true, fontSize: 18, color: MAR, breakLine: true } }, { text: b, options: { fontSize: 16, color: TXT } }], { x: 1.75, y, w: 10.9, h: 0.92, valign: "middle" }); });
  }
  // ── 22. Entregables ────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(8, "La entrega está ordenada por tema, con un índice de cada archivo", { fuente: "carpeta de entrega final del 28 de diciembre de 2026.", nota: "En la raíz, LEEME.txt dice por dónde empezar e INDICE_de_archivos.xlsx describe cada archivo con su país, año y contenido; cada carpeta trae su propio _LEEME.txt. Esta entrega reemplaza a las anteriores: ya no van 02_Matrices_ambientales (datos de la OCDE, que el equipo descartó) ni los informes HTML que quedaron desactualizados. El informe final reúne las cuatro notas metodológicas, con resultados, preguntas frecuentes y un anexo de notación." });
    const r = [[H("Carpeta"), H("Qué contiene"), H("Para qué sirve")], ...[["01_Informe_final_y_presentacion", "Informe final y esta presentación, en Word, PowerPoint y PDF", "Empezar aquí"], ["02_Matrices_MIP", "39 libros por país, más la serie estimada de México", "Matriz, coeficientes, Leontief y auditoría contra la fuente"], ["03_Emisiones_GEI", "36 libros por país y la homologación", "Emisiones por actividad, huella y trazabilidad"], ["04_Empleo", "Multiplicadores, 35 MIP con empleo y correspondencias", "Empleo directo; numerador y denominador del multiplicador"], ["05_Analisis_estructural", "5 libros, uno por país", "Encadenamientos, tipo II, sexo, área y grupos de ingreso"], ["06_Notas_metodologicas", "Cuatro notas, en Word y PDF", "Detalle técnico de cada componente"], ["07_Informes_interactivos", "Informes HTML", "Explorar los resultados en el navegador"], ["08_Auditorias_y_contrastes", "Libros de control", "Revisar el balanceo y las comparaciones"], ["09_Actividad_2", "Informe de la Actividad 2 y su explorador HTML", "Resultados de la Actividad 2, con filtros"]].map(f => fila([{ text: f[0], options: { color: AZ } }, f[1], f[2]]))];
    tabla(s, r, { x: 0.6, y: 1.5, w: 12.1, colW: [4.0, 4.3, 3.8], rowH: 0.5, fontSize: 15 });
  }
  // ── 23. Cierre ─────────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(8, "Reflexiones finales", { osc: true, motivo: false, nota: "Cuatro mensajes para cerrar. El informe final desarrolla cada uno con sus cifras: Parte I (estructuras), Partes II y III (cadena de emisiones y empleo) y Parte IV (hogares)." });
    s.addImage({ data: mAgenda, x: 0.6, y: 1.6, w: 3.1, h: 3.1, altText: "Motivo de matriz", objectName: "Matriz" });
    T(s, rico(["**39 matrices, 5 países.**", "Un mismo método para producción, emisiones, empleo e ingresos."], BL), { x: 0.6, y: 5.0, w: 3.2, h: 1.6, fontSize: 16, paraSpaceAfter: 6 });
    [["Una base común y auditable", "Las mismas reglas para cinco países, con cada cifra trazada hasta su fuente."], ["Las emisiones y el empleo se entienden mejor en cadena", "La demanda de un sector tiene efectos en otros: la carne y la ganadería son el ejemplo más claro."], ["Los países parten de estructuras distintas", "Brasil y Argentina, con cadenas internas largas; México, con cadenas importadas; Uruguay, con base agropecuaria."], ["Importa quién recibe el ingreso", "El reparto de los salarios entre grupos de hogares cambia el efecto de una misma demanda."]].forEach(([a, b], i) => {
      const y = 1.45 + i * 1.33;
      tarjeta(s, 4.2, y, 8.5, 1.17, MAR, "Mensaje " + (i + 1)); tarjeta(s, 4.2, y, 0.95, 1.17, BL, "Número");
      T(s, String(i + 1), { x: 4.2, y, w: 0.95, h: 1.17, fontSize: 30, bold: true, color: AZ, align: "center", valign: "middle" });
      T(s, [{ text: a, options: { bold: true, fontSize: 18, color: BL, breakLine: true } }, { text: b, options: { fontSize: 15, color: BL } }], { x: 5.4, y, w: 7.1, h: 1.17, valign: "middle" }); });
  }
  // ── Anexo. Notación ────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(9, "Anexo: notación", { fuente: "Naciones Unidas (2018); Miller y Blair (2009); notas metodológicas del proyecto.", nota: "Vectores en minúscula negrita, matrices en mayúscula negrita; el acento circunflejo indica la matriz diagonal; ⊤ es la transpuesta; 1 es un vector de unos; n es el número de actividades. En el informe final y en el libro de Excel, λ_j se escribe e_j y el multiplicador de empleo, m_j; aquí se usa λ para no confundirlo con las emisiones. M es la media de λ_j ⁄ l_j ponderada por el empleo E_j. Las matrices que se publican son actividad × actividad, domésticas y a precios básicos." });
    const g = (rows, x, tt) => tabla(s, [[H(tt[0]), H(tt[1])], ...rows.map(([a, b]) => fila([{ text: fx(a), options: { color: MAR, bold: false } }, b]))], { x, y: 1.6, w: 5.95, colW: [1.35, 4.6], rowH: 0.33, fontSize: 13 });
    g([["**q**, **q**^{imp}", "Producción e importaciones por producto"], ["**x**", "Producción por actividad"], ["**U**, **V**", "Utilización y producción del cuadro de oferta y utilización"], ["**D**", "Cuotas de mercado: V q̂⁻¹"], ["**Z**", "Transacciones intermedias actividad × actividad"], ["**y**, **f**", "Demanda final por producto y por actividad"], ["**v**", "Valor agregado por actividad"], ["**A**", "Coeficientes técnicos"], ["**L**", "Inversa de Leontief"], ["**B**, **G**", "Coeficientes de distribución e inversa de Ghosh"], ["**T**, **Mg**", "Impuestos netos y márgenes (valoración)"], ["s_{p}", "Parte doméstica de la oferta del producto p"], ["**r̂**, **ĉ**", "Factores de fila y de columna del RAS"]], 0.6, ["Símbolo", "Matrices y cuentas"]);
    g([["μ_{j}", "Multiplicador de producción"], ["BL_{j}, FL_{j}", "Encadenamientos hacia atrás y hacia adelante"], ["**A**^{*}, **L**^{*}", "Matriz e inversa con los hogares endógenos"], ["**c**, **R**", "Coeficientes de consumo e ingreso laboral de los hogares"], ["μ^{*}_{j}", "Multiplicador tipo II"], ["e_{j}", "Emisiones directas de la actividad"], ["ε_{j}", "Intensidad directa de emisiones"], ["m_{j}", "Multiplicador de emisiones"], ["h_{j}", "Huella de la demanda final"], ["E_{j}", "Empleo de la actividad"], ["l_{j}", "Empleo directo por unidad producida"], ["λ_{j}", "Empleo total por unidad de demanda final"], ["λ_{j} ⁄ l_{j}", "Multiplicador de empleo tipo I"], ["M", "Multiplicador de empleo del país"]], 6.75, ["Símbolo", "Indicadores"]);
  }
  await pres.writeFile({ fileName: OUT });
  await tema(OUT);
  console.log("→ " + path.relative(ROOT, OUT));
})().catch(e => { console.error(e); process.exit(1); });
