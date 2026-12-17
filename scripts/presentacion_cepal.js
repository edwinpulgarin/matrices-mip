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
  EMP = J("reports/metodologia_empleo/datos.json");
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
  const LOGO = path.join(ROOT, "assets/cepal_logo.png"), MARCA = path.join(ROOT, "assets/cepal_marca.png");

  // ── diseños ────────────────────────────────────────────────────────────────────────────────────────
  const titulo = (c, w) => ({ placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.62, w, h: 0.98, fontSize: 26, bold: true, color: c, align: "left", valign: "top", margin: 0 }, text: "" } });
  const num = c => ({ x: 12.3, y: 6.91, w: 0.5, h: 0.3, fontSize: 10, color: c, align: "right" });
  const marca = { image: { path: MARCA, x: 11.2, y: 6.88, w: 0.98, h: 0.37 } };
  pres.defineSlideMaster({ title: "Portada", background: { color: BL }, objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 2.45, w: 6.1, h: 1.95, fontSize: 38, bold: true, color: MAR, align: "left", valign: "top", margin: 0 }, text: "" } }] });
  pres.defineSlideMaster({ title: "Agenda", background: { color: AZ }, objects: [
    { placeholder: { options: { name: "title", type: "title", x: 6.4, y: 0.6, w: 6.2, h: 0.95, fontSize: 48, bold: true, color: BL, align: "left", valign: "middle", margin: 0 }, text: "" } }, marca], slideNumber: num(BL) });
  pres.defineSlideMaster({ title: "Contenido", background: { color: BL }, objects: [titulo(MAR, 12.1), marca], slideNumber: num(GRI) });
  pres.defineSlideMaster({ title: "Contraste", background: { color: AZ }, objects: [titulo(BL, 10.4), marca], slideNumber: num(BL) });

  const SEC = ["Panorama", "Las matrices", "Emisiones", "Empleo", "Estructura productiva y hogares", "Validación y cierre"];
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
  const ej = { catAxisLabelColor: TXT, valAxisLabelColor: GRI, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, catAxisLabelFontFace: MN, valAxisLabelFontFace: MN,
    dataLabelFontFace: MN, dataLabelFontSize: 11, legendFontFace: MN, legendFontSize: 12, legendColor: TXT, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisHidden: true, valAxisLineShow: false };
  const tarjeta = (s, x, y, w, h, color, n) => s.addShape(S.roundRect, { x, y, w, h, rectRadius: 0.14, fill: { color }, line: { type: "none" }, objectName: n });

  // ── 1. Portada ─────────────────────────────────────────────────────────────────────────────────────
  {
    const s = pres.addSlide({ masterName: "Portada", sectionTitle: SEC[0] });
    s.addShape(S.roundRect, { x: 7.3, y: 0.45, w: 5.6, h: 6.6, rectRadius: 0.9, fill: { color: AZ }, line: { type: "none" }, objectName: "Fondo" });
    s.addImage({ data: mPortada, x: 7.9, y: 1.55, w: 4.4, h: 4.4, altText: "Motivo de matriz insumo-producto", objectName: "Matriz" });
    s.addImage({ path: LOGO, x: 0.7, y: 0.5, w: 1.2, h: 1.473, altText: "Logotipo de la CEPAL, Naciones Unidas", objectName: "Logo CEPAL" });
    s.addText("Matrices insumo-producto de cinco países de América Latina", { placeholder: "title" });
    T(s, "Emisiones, empleo y estructura productiva de Argentina, Brasil, Colombia, México y Uruguay", { x: 0.7, y: 4.55, w: 5.9, h: 0.9, fontSize: 18 });
    T(s, "Resultados del proyecto · 17 de diciembre de 2026", { x: 0.7, y: 6.45, w: 5.8, h: 0.3, fontSize: 13, color: GRI });
    s.addNotes("Presentación del proyecto completo. Las correspondencias de empleo y algunos criterios ambientales están en validación por el equipo.");
  }
  // ── 2. Agenda ──────────────────────────────────────────────────────────────────────────────────────
  {
    const s = pres.addSlide({ masterName: "Agenda", sectionTitle: SEC[0] });
    s.addImage({ data: mAgenda, x: 0.75, y: 1.35, w: 4.8, h: 4.8, altText: "Motivo de matriz", objectName: "Matriz" });
    s.addText("Agenda", { placeholder: "title" });
    ["Las matrices: qué construimos y cómo", "Emisiones de gases de efecto invernadero", "Empleo y ocupaciones", "Estructura productiva y hogares", "Validación y cierre"].forEach((t, i) => {
      const y = 1.85 + i * 0.94;
      s.addShape(S.roundRect, { x: 6.4, y, w: 6.3, h: 0.74, rectRadius: 0.37, fill: { color: BL }, line: { type: "none" }, objectName: "Fila " + (i + 1) });
      T(s, t, { x: 6.8, y, w: 4.95, h: 0.74, fontSize: 18, color: MAR, valign: "middle" });
      s.addShape(S.ellipse, { x: 12.02, y: y + 0.08, w: 0.58, h: 0.58, fill: { color: AZ }, line: { type: "none" }, objectName: "Círculo" });
      T(s, String(i + 1), { x: 12.02, y: y + 0.08, w: 0.58, h: 0.58, fontSize: 18, bold: true, color: BL, align: "center", valign: "middle" });
    });
  }
  // ── 3. Lo esencial ─────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(0, "Medimos cinco economías con un mismo método: producción, emisiones, empleo e ingresos sobre la misma matriz", { osc: true, nota: "Cobertura: 38 libros MIP (37 país-año; México 2013 tiene versión reconstruida y oficial), 35 libros ambientales, 32 de empleo y 5 de análisis estructural. Multiplicador de producción: promedio simple de las actividades. Multiplicador de empleo: media ponderada por el empleo, año foco." });
    const cs = [["cuadricula", "38", "matrices insumo-producto", "Brasil tiene las cadenas internas más profundas: cada unidad de demanda mueve **1,85** de producción. En México, la economía más abierta, mueve **1,43**."],
      ["hoja", "35", "matrices ambientales", "La **ganadería** es el mayor emisor en cuatro de los cinco países. En México lo es la **electricidad**."],
      ["gente", "32", "matrices con empleo", "Por cada empleo directo hay entre **1,47 y 1,66** en toda la economía, según el país."],
      ["red", "5", "análisis estructurales", "El gasto de los salarios eleva el multiplicador de producción entre **18 %** (México) y **49 %** (Brasil)."]];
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
  // ── 4. Cobertura ───────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(1, "Las matrices cubren de 1997 a 2024 y siguen la clasificación oficial de cada país", { fuente: "libros del proyecto. El número de actividades es el de la matriz de cada instituto.", nota: "Argentina 1997: 124 actividades; 2004: 162; desde 2018: 107. El empleo no cubre los años sin dato oficial por actividad; Colombia 2014 no está en la Matriz de Trabajo del DANE. México 2013 tiene dos libros: reconstruido y oficial." });
    const al = ["left", "left", "center"];
    const r = [[H("País"), H("Instituto"), HC("Actividades"), H("Matrices (MIP)"), H("Con emisiones"), H("Con empleo"), H("Estructural")],
      ...[["Argentina", "INDEC", "107–162", "1997, 2004, 2018–2023", "1997, 2004, 2018–2022", "2018–2023", "2018"], ["Brasil", "IBGE", "67–68", "2010–2021", "2010–2020", "2010–2021", "2018"],
        ["Colombia", "DANE", "61", "2014–2024", "2014–2024", "2015–2024", "2017"], ["México", "INEGI", "262–263", "2008, 2013 (dos), 2018", "2008, 2013, 2018", "2008, 2013, 2018", "2018"],
        ["Uruguay", "BCU", "95–107", "2012, 2016, 2017", "2012, 2016, 2017", "2017", "2017"]].map(f => fila(f, al)),
      ["Total", "", "", "38 libros", "35 libros", "32 libros", "5 libros"].map(t => ({ text: t, options: { bold: true, fill: { color: PAL }, color: MAR } }))];
    tabla(s, r, { x: 0.6, y: 1.75, w: 12.1, colW: [1.35, 1.15, 1.3, 2.6, 2.5, 1.9, 1.3], rowH: 0.54, fontSize: 14 });
    T(s, rico(["Todas son **actividad × actividad**, a precios básicos y **domésticas**: las compras al exterior van aparte. Así, el multiplicador mide lo que ocurre dentro del país."], TXT), { x: 0.6, y: 5.95, w: 12.1, h: 0.65, fontSize: 16 });
  }
  // ── 5. Del COU a la MIP ────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(1, "Del cuadro de oferta y utilización a la matriz: cinco pasos que se pueden auditar hoja por hoja", { osc: true, fuente: "Naciones Unidas (2018), Handbook on Supply and Use Tables and Input-Output Tables, caps. 7, 11, 12 y 20.", nota: "Modelo D del Handbook: industria × industria con estructura fija de ventas de productos. El RAS es el único paso iterativo; el libro muestra el antes, el después y cuánto movió cada fila y columna. México 2008, 2013 y 2018 oficiales son la MIP que publica el INEGI." });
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
    const s = slide(1, "Contrastamos siete matrices con las oficiales: las diferencias que quedan tienen causa conocida", { fuente: "reports/validacion_oficiales.md, uruguay_validacion.md y sesgo_proporcionalidad.md.", nota: "Brasil: matriz A contra la del IBGE (desvío 0,03 % en 2010 y 0,01 % en 2015). México 2013: matriz Z reconstruida desde el COU. Colombia 2019 y 2021: inversa de Leontief doméstica reconstruida solo con el COU (3,9 % y 4,2 %); el libro de 2019 que se entrega usa el origen importado medido por el DANE y reproduce su Cuadro 5. Argentina 1997: las columnas cierran exactas y la diferencia queda en las filas. Uruguay 2016: no hay correlación calculada; se compara a 11 sectores. Origen importado medido: Argentina 1997, Brasil 2010 y 2015, Colombia 2014-2019, Uruguay 2017 y los cuatro libros de México." });
    const al = ["left", "left", "center", "center", "left"];
    const r = [[H("Caso"), H("Qué se compara"), HC("Correlación"), HC("Desvío"), H("Qué explica la diferencia")],
      ...[["Brasil 2010, 2015", "Coeficientes técnicos", "1,0000", "0,03 %", "Redondeo de la publicación"], ["México 2013", "Consumo intermedio", "0,9998", "3,2 %", "Detalle de los productos"],
        ["Colombia 2019, 2021", "Inversa de Leontief", "0,9997", "4 %", "Origen de los insumos importados"], ["Argentina 1997", "Consumo intermedio", "0,9798", "22 %", "Detalle de productos; las columnas cierran exactas"],
        ["Uruguay 2016", "Consumo intermedio", "n. d.", "9,2 %*", "Cruce aproximado de 95 a 11 sectores"]].map(f => fila([f[0], f[1], { text: f[2], options: { bold: true, color: AZ } }, { text: f[3], options: { bold: true, color: AZ } }, f[4]], al))];
    tabla(s, r, { x: 0.6, y: 1.8, w: 8.3, colW: [1.85, 1.95, 1.2, 0.95, 2.35], rowH: [0.45, 0.7, 0.7, 0.7, 0.7, 0.7], fontSize: 14 });
    T(s, "Desvío: suma de las diferencias absolutas sobre el total. * Uruguay: error mediano por celda, a 11 sectores; el valor agregado total coincide en 99,999 %.", { x: 0.6, y: 6.1, w: 8.3, h: 0.5, fontSize: 12, color: GRI });
    panel(s, 9.35, 2.05, 3.35, 4.5, ["**Brasil prueba el cálculo:** el IBGE publica las matrices intermedias y todas coinciden.", "**Importaciones:** usamos el origen medido donde existe. Donde no, se reparten según el uso, y eso sube el multiplicador medio entre 1 % y 6 %."]);
  }
  // ── 7. Panorama de emisiones ───────────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "Uruguay y Brasil tienen un perfil agropecuario; México, uno energético", { fuente: "inventarios nacionales de GEI (INGEI, MCTI, IDEAM, INECC), sin uso de la tierra. CO₂ equivalente con los potenciales del AR5.", nota: "Totales: Argentina 349,5; Brasil 1.159,6; Colombia 201,0; México 764,8; Uruguay 36,6 Mt CO₂e. Emisiones por habitante: tabla de panorama de la nota metodológica ambiental." });
    subt(s, "**Composición del inventario**, % del total", 0.6, 1.5, 7);
    const B = [["Agropecuario", "Agropecuario", TEA], ["Energía", "Energía", AZ], ["IPPU", "Procesos industriales", NAR], ["Residuos", "Residuos", GRI]], o = ["Uruguay", "Brasil", "Argentina", "Colombia", "México"];
    const tot = p => B.reduce((a, [k]) => a + amb(p).bloques[k], 0);
    s.addChart(CH.bar, B.map(([k, n]) => ({ name: n, labels: o.map(p => `${p} ${amb(p).anio}`), values: o.map(p => amb(p).bloques[k] / tot(p)) })), { x: 0.5, y: 1.8, w: 7.9, h: 4.9, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 45, chartColors: B.map(b => b[2]), ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[>=0.04]0%;;", dataLabelColor: BL, altText: "Composición del inventario por sector", objectName: "Gráfico" });
    const pch = { Uruguay: "10,8", Brasil: "5,6", Argentina: "7,7", Colombia: "3,8", "México": "6,1" };
    tabla(s, [[H("País"), HR("Mt CO₂e"), HR("t por hab."), HR("Hogares")], ...o.map(p => fila([p, es(amb(p).total, 0), pch[p], pc(amb(p).hogares / amb(p).total)], ["left", "right", "right", "right"]))], { x: 8.7, y: 1.9, w: 4.0, colW: [1.1, 0.95, 1.0, 0.95], rowH: 0.46, fontSize: 14 });
    T(s, rico(["Uruguay emite poco en total, pero es el que **más emite por habitante**: pesa la ganadería, no la electricidad.", "«Hogares» es lo que las familias emiten al cocinar, calentarse y usar su vehículo."], TXT), { x: 8.7, y: 4.95, w: 4.0, h: 1.75, fontSize: 14, paraSpaceAfter: 8 });
  }
  // ── 8. Asignación ──────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(2, "Cada emisión del inventario llega solo a las actividades donde ocurre el proceso que la genera", { osc: true, fuente: "Homologacion_fuentes_MIP.xlsx; prueba automática tests/test_correspondencia.py.", nota: "Ejemplo del criterio: las fugas de gas tras el medidor en Argentina van a quienes compran gas (entre 70 y 100 actividades según el año), no a la refinería. Se corrigió el 17 de diciembre y no cambia los totales." });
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
    const s = slide(2, "La ganadería es el mayor emisor en cuatro países y la electricidad en México", { fuente: "matrices ambientales del proyecto, último año de cada país. Emisiones directas de las actividades, sin hogares.", nota: "Participación de las cinco mayores: tabla de concentración de la nota ambiental (Argentina 65 %, Brasil 76 %, Colombia 62 %, México 59 %, Uruguay 85 %). En Uruguay, el multiplicador de emisiones de la carne es 21 veces la media, aunque su emisión directa es casi nula." });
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
    const s = slide(2, `Más de la mitad de las emisiones productivas de Uruguay responde a exportaciones; en los demás, entre ${pc(comp(o[4])[2])} y ${pc(comp(o[1])[2])}`, { fuente: "matrices ambientales del proyecto. Emisiones generadas dentro del país; no incluye las que contienen las importaciones.", nota: "Huella por componente: multiplicador de emisiones por la demanda final de cada actividad. Se excluye un residuo de existencias menor que 0,2 %." });
    subt(s, "**Emisiones de las actividades según la demanda que las causa**, % del total", 0.6, 1.75, 8.2);
    s.addChart(CH.bar, ["Consumo final", "Inversión", "Exportaciones"].map((n, k) => ({ name: n, labels: o.map(p => `${p} ${amb(p).anio}`), values: o.map(p => comp(p)[k]) })), { x: 0.5, y: 2.05, w: 8.4, h: 4.65, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 45, chartColors: [AZ, GRI, NAR], ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[>=0.04]0%;;", dataLabelColor: BL, altText: "Emisiones por componente de la demanda final", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.4, ["**El consumo interno explica la mayor parte** en los otros cuatro países.", "**Para qué sirve:** separa las emisiones que dependen de los hogares y el gobierno de las que dependen de los mercados externos."]);
  }
  // ── 11. Método empleo ──────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(3, "La encuesta de hogares dice quién trabaja en cada sector; cuentas nacionales, cuántos son", { osc: true, fuente: "Correspondencias_CIIU_sector_MIP.xlsx; GEIH 2023 y Matriz de Trabajo (DANE).", nota: "Uruguay es la excepción: no publica empleo por actividad y el nivel sale de la ECH 2017 (personas ocupadas). Ejemplo: sector I de Colombia 2023, 30.293 casos, 1.638.979 ocupados expandidos, 1.408.049 trabajos equivalentes a tiempo completo." });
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
    const s = slide(3, "Las mujeres son entre 38 % y 45 % del empleo; los asalariados, entre 57 % en Colombia y 75 % en México", { fuente: "libros MIP_empleo, año foco de cada país. Calificación: grupos de ocupación armonizados con la CIUO-08.", nota: "Unidades: puestos (Argentina, México), ocupaciones (Brasil), trabajo equivalente a tiempo completo (Colombia) y personas (Uruguay). Los niveles no se comparan entre países; las composiciones y los multiplicadores sí. Mujeres en sectores prioritarios frente al resto: México 34/44, Brasil 41/43, Argentina 37/51, Colombia 36/39, Uruguay 38/47 %." });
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
    const s = slide(3, "Cada empleo directo sostiene en total entre 1,42 y 1,66 empleos, y el orden entre países casi no cambia", { fuente: "resumen_panel.csv, 32 país-año. Media ponderada por el empleo, multiplicador tipo I.", nota: "Rango de los 32 país-año. En el año foco de cada país va de 1,47 (México) a 1,66 (Colombia). Uruguay tiene un solo año (2017: 1,48). México: 2008, 2013 y 2018; la línea une esos tres puntos. El eje no empieza en cero: las diferencias se ven ampliadas." });
    subt(s, "**Empleos totales por cada empleo directo** (el eje empieza en 1,35)", 0.6, 1.75, 8.4);
    const ys = Array.from({ length: 17 }, (_, i) => 2008 + i), v = (p, a) => { const r = EMP.panel.find(q => q.pais === p && q.anio === a); return r ? r.mult_empleo : null; };
    s.addChart(CH.line, PA.map(p => ({ name: p, labels: ys.map(String), values: ys.map(a => v(p, a)) })), { x: 0.5, y: 2.05, w: 8.5, h: 4.7, chartColors: PA.map(p => HEXP[p]), ...ej, valAxisHidden: false, valAxisMinVal: 1.35, valAxisMaxVal: 1.7, valAxisMajorUnit: 0.05, valAxisLabelFormatCode: "0.00", valGridLine: { color: "E3EAF0", size: 0.75 }, lineSize: 2.5, lineDataSymbolSize: 8, showLegend: true, legendPos: "b", displayBlanksAs: "span", altText: "Multiplicador de empleo por país y año", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.5, ["**Colombia y Brasil** son las economías donde cada empleo arrastra más empleo.", "**Argentina y México** suben poco a poco.", "**Dentro de un país** hay más diferencia: la industria de la carne de Brasil, México y Uruguay supera 6 empleos por cada uno directo."]);
  }
  // ── 14. Prioritarios ───────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(3, "Los sectores prioritarios combinan industria muy encadenada y actividades intensivas en trabajo", { fuente: "libros MIP_empleo, hoja «Prioritarios y ocupaciones», año foco.", nota: "Criterio: entre las actividades con al menos 0,2 % de la producción, los sectores clave de Rasmussen (BL>1 y FL>1) más las diez de mayor requerimiento total de empleo. Se excluye el servicio doméstico." });
    const pf = { Argentina: ["27", "46 %", "Enseñanza, confección, construcción, cultivos", "37 %", "51 %"], Brasil: ["21", "29 %", "Ganadería, confección, alimentación, transporte", "41 %", "43 %"], Colombia: ["18", "46 %", "Café, muebles, comercio, transporte", "36 %", "39 %"], "México": ["34", "28 %", "Cultivos, bovinos, servicios de empleo, lácteos", "34 %", "44 %"], Uruguay: ["20", "21 %", "Hortalizas, confección, ganado, carne", "38 %", "47 %"] };
    tabla(s, [[H("País y año"), HC("Sectores"), HC("% del empleo"), H("Ejemplos"), HC("Mujeres: prioritarios"), HC("Mujeres: resto")], ...PA.map(p => fila([`${p} ${foco[p]}`, ...pf[p]], ["left", "center", "center", "left", "center", "center"]))], { x: 0.6, y: 1.8, w: 8.4, colW: [1.6, 1.0, 1.05, 2.5, 1.2, 1.05], rowH: [0.65, 0.76, 0.76, 0.76, 0.76, 0.76], fontSize: 14 });
    panel(s, 9.45, 2.05, 3.25, 4.4, ["**Cómo se eligen:** los sectores clave por sus encadenamientos, más los diez que generan más empleo por unidad de demanda.", "**Qué trae cada libro:** sexo, asalariados, calificación y las tres ocupaciones principales de cada sector."]);
  }
  // ── 15. Empleo y emisiones ─────────────────────────────────────────────────────────────────────────
  {
    const s = slide(3, "Más de la mitad del empleo está en actividades que generan mucho trabajo y emiten poco", { fuente: "nota metodológica ambiental, capítulo de emisiones y empleo, tabla de «doble dividendo».", nota: "Actividades con multiplicador de empleo igual o mayor que el medio y multiplicador de emisiones igual o menor que el medio, entre las que pesan al menos 0,2 % de la producción. Incluye el servicio doméstico." });
    subt(s, "**Empleo en esas actividades**, % del total (número de actividades)", 0.6, 1.75, 6.6);
    const dd = [["Uruguay 2017", .69, 26], ["Colombia 2024", .64, 17], ["Argentina 2022", .61, 19], ["Brasil 2020", .58, 18], ["México 2018", .54, 30]];
    s.addChart(CH.bar, [{ name: "% del empleo", labels: dd.map(d => `${d[0]} (${d[2]})`), values: dd.map(d => d[1]) }], { x: 0.5, y: 2.05, w: 6.7, h: 4.6, barDir: "bar", barGapWidthPct: 45, chartColors: [COL.accent1], ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 0.8, showLegend: false, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0%", dataLabelColor: TXT, altText: "Empleo en actividades de alto empleo y bajas emisiones", objectName: "Gráfico" });
    tarjeta(s, 7.6, 1.85, 5.1, 4.75, PAL, "Panel");
    T(s, "Qué actividades son", { x: 7.9, y: 2.1, w: 4.5, h: 0.35, fontSize: 20, bold: true, color: MAR });
    T(s, rico(["**En varios países:** enseñanza, confección, muebles, comercio y reparación de vehículos.", "**Quedan fuera** la ganadería, que da empleo pero emite mucho, y la energía, que emite mucho y emplea poco.", "**Cómo leerlo:** es una foto de la estructura actual, no una recomendación de inversión. No dice nada sobre la calidad de esos empleos."], TXT), { x: 7.9, y: 2.65, w: 4.5, h: 3.8, fontSize: 17, paraSpaceAfter: 12 });
  }
  // ── 16. Multiplicadores de producción I y II ───────────────────────────────────────────────────────
  {
    const s = slide(4, "Brasil tiene las cadenas internas más profundas, y el gasto de los salarios amplía su efecto casi a la mitad", { fuente: "libros de análisis estructural (Argentina, Brasil y México 2018; Colombia y Uruguay 2017). Actividades con al menos 0,2 % de la producción.", nota: "Producción: promedio simple de las actividades relevantes. Empleo: media ponderada por el empleo de todas las actividades. El tipo II endogeniza solo la remuneración de los asalariados y usa propensiones medias: es un techo. Uruguay usa un solo grupo de hogares con propensión 1 porque falta la ENGIH." });
    const G = (tt, a, b, x) => { subt(s, tt, x, 1.75, 4.2);
      s.addChart(CH.bar, [{ name: "Tipo I: proveedores", labels: PA, values: a }, { name: "Tipo II: con gasto de hogares", labels: PA, values: b }], { x: x - 0.1, y: 2.05, w: 4.4, h: 4.65, barDir: "col", barGrouping: "clustered", barGapWidthPct: 40, chartColors: [CIE, AZ], ...ej, catAxisLabelFontSize: 11, valAxisMinVal: 0, showLegend: true, legendPos: "b", legendFontSize: 11, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", dataLabelColor: TXT, altText: tt.replace(/\*/g, ""), objectName: "Gráfico" }); };
    const t2 = p => EMP.tipo2.find(t => t.pais === p);
    G("**Producción**, por unidad de demanda final", PA.map(p => EST[KE[p]].mult1), PA.map(p => EST[KE[p]].mult2), 0.6);
    G("**Empleo**, por empleo directo", PA.map(p => t2(p).tipo1), PA.map(p => t2(p).tipo2), 4.95);
    panel(s, 9.5, 2.05, 3.2, 4.4, ["**Por qué crece:** el salario pesa más en el valor agregado. En Brasil es el 51 %; en México, el 26 %.", "**El tipo II es un techo:** supone que el ingreso adicional se gasta como el promedio."]);
  }
  // ── 17. Encadenamientos ────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(4, "Los sectores clave pesan entre 7 % y 13 % del PIB, pero son los que más conectan a los demás", { fuente: "libros de análisis estructural. Encadenamientos de Rasmussen (hacia atrás) y de Ghosh (hacia adelante).", nota: "Clave: encadenamiento hacia atrás y hacia adelante mayor o igual que 1. Entre una cuarta y una tercera parte de las actividades cambia de cuadrante si el encadenamiento hacia adelante se mide con Leontief en vez de Ghosh; los libros traen los dos." });
    subt(s, "**Peso en el PIB por tipo de sector**, %", 0.6, 1.75, 6);
    const tp = ["Clave", "Impulsor (atrás)", "Base (adelante)", "Independiente"], nm = ["Clave", "Impulsor: compra más", "Base: vende a otros", "Independiente"];
    s.addChart(CH.bar, tp.map((t, k) => ({ name: nm[k], labels: PA, values: PA.map(p => EST[KE[p]].tipos[t].pib) })), { x: 0.5, y: 2.05, w: 6.7, h: 4.7, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 45, chartColors: [NAR, AZ, MAR, GRI], ...ej, legendFontSize: 11, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "0%", dataLabelColor: BL, altText: "Peso en el PIB por tipología", objectName: "Gráfico" });
    const kl = { Argentina: "Cultivos, electricidad, cría de animales", Brasil: "Transporte terrestre, energía, refinación", Colombia: "Petróleo y gas, electricidad, ganadería", "México": "Derivados del petróleo, corporativos, bovinos", Uruguay: "Ganado, leche, silvicultura" };
    tabla(s, [[H("País"), HC("N.º"), H("Sectores clave de mayor peso")], ...PA.map(p => fila([p, EST[KE[p]].tipos.Clave.n, kl[p]], ["left", "center", "left"]))], { x: 7.6, y: 1.8, w: 5.1, colW: [1.15, 0.6, 3.35], rowH: [0.45, 0.62, 0.62, 0.62, 0.62, 0.62], fontSize: 14 });
    T(s, "Comercio, actividades inmobiliarias y administración pública pesan mucho en el PIB, pero en general no son sectores clave: están menos encadenados con el resto.", { x: 7.6, y: 5.6, w: 5.1, h: 1.0, fontSize: 15 });
  }
  // ── 18. Importado ──────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(4, "Las exportaciones de México llevan 41 % de contenido importado, cerca del triple que las de los demás países", { fuente: "libros de análisis estructural (Argentina, Brasil y México 2018; Colombia y Uruguay 2017).", nota: "Contenido importado directo e indirecto. Los insumos importados son el 38 % del consumo intermedio de México, frente a 11 %–16 % en los demás." });
    subt(s, "**Contenido importado por unidad de demanda final**, directo e indirecto, %", 0.6, 1.75, 8.2);
    const ks = Object.keys(EST.mexico.comp);
    s.addChart(CH.bar, ["Consumo final", "Inversión", "Exportaciones"].map((n, k) => ({ name: n, labels: PA, values: PA.map(p => EST[KE[p]].comp[ks[k]].m) })), { x: 0.5, y: 2.05, w: 8.5, h: 4.65, barDir: "col", barGrouping: "clustered", barGapWidthPct: 55, chartColors: [AZ, CIE, NAR], ...ej, valAxisMinVal: 0, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0%", dataLabelColor: TXT, altText: "Contenido importado por componente", objectName: "Gráfico" });
    panel(s, 9.45, 2.05, 3.25, 4.4, ["**México exporta mucho y retiene menos** por unidad: 58 % queda como valor agregado interno.", "**En los cinco países,** invertir y exportar requiere más insumos importados que consumir."]);
  }
  // ── 19. Salarios y deciles ─────────────────────────────────────────────────────────────────────────
  {
    const s = slide(4, "El ingreso laboral se concentra arriba, y el gasto de los hogares pobres mueve más producción interna", { fuente: "EPH y ENGHo (Argentina 2018), GEIH y ENPH (Colombia 2017), ENIGH (México 2018). Deciles de hogares por ingreso.", nota: "Brasil no se muestra porque la POF publica siete clases de ingreso, no deciles; Uruguay no tiene encuesta de gastos disponible. El 4,3 del primer decil de Colombia refleja que los hogares declaran gastar más de lo que ingresan: no conviene sobreinterpretarlo. Remuneración de mujeres: Argentina 37 %, Brasil 40 %, Colombia 45 %, México 37 %, Uruguay 41 %." });
    const D3 = ["Argentina", "Colombia", "México"], dl = Array.from({ length: 10 }, (_, i) => "D" + (i + 1)), g = (p, k) => EST[KE[p]].grupos.map(r => r[k]);
    subt(s, "**Producción interna por unidad de ingreso**, por decil", 0.6, 1.75, 6);
    s.addChart(CH.line, D3.map(p => ({ name: p, labels: dl, values: g(p, "mult") })), { x: 0.5, y: 2.05, w: 6.2, h: 3.95, chartColors: D3.map(p => HEXP[p]), ...ej, valAxisHidden: false, valAxisMinVal: 0, valAxisMaxVal: 5, valAxisMajorUnit: 1, valAxisLabelFormatCode: "0", valGridLine: { color: "E3EAF0", size: 0.75 }, lineSize: 2.5, lineDataSymbolSize: 7, showLegend: true, legendPos: "b", altText: "Producción por unidad de ingreso y decil", objectName: "Gráfico" });
    subt(s, "**Ingreso laboral asalariado** que recibe cada grupo, %", 7.0, 1.75, 5.7);
    const sum = (p, a, b) => g(p, "lab").slice(a, b).reduce((x, y) => x + y, 0);
    s.addChart(CH.bar, [["Deciles 1 a 5", 0, 5], ["Deciles 6 a 9", 5, 9], ["Decil 10", 9, 10]].map(([n, a, b]) => ({ name: n, labels: D3, values: D3.map(p => sum(p, a, b)) })), { x: 6.9, y: 2.05, w: 5.9, h: 3.95, barDir: "bar", barGrouping: "stacked", barGapWidthPct: 50, chartColors: [GRI, AZ, MAR], ...ej, catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 1, showLegend: true, legendPos: "b", showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "0%", dataLabelColor: BL, altText: "Ingreso laboral por grupo", objectName: "Gráfico" });
    T(s, rico(["**Por sexo:** las mujeres reciben entre 37 % (Argentina y México) y 45 % (Colombia) de la remuneración de los asalariados.", "**Cautela:** en el primer decil de Colombia los hogares declaran gastar más de lo que ingresan, y eso infla su valor."], TXT), { x: 0.6, y: 6.08, w: 12.1, h: 0.68, fontSize: 14, paraSpaceAfter: 3 });
  }
  // ── 20. Qué sí / cuidado ───────────────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Qué se puede afirmar con estas matrices y dónde hay que tener cuidado", { fuente: "notas metodológicas del proyecto, secciones de limitaciones.", nota: "Las limitaciones completas están en las cuatro notas metodológicas." });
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
    const s = slide(5, "Para cerrar, necesitamos que el equipo valide cinco criterios", { nota: "El libro de correspondencias tiene columnas «Validación» y «Comentario» para registrar la revisión. Detalle ambiental: México 5622 (rellenos) y 2A4 (caliza); Argentina 1A2gviii (industria no especificada) y diésel de hogares." });
    const q = [["Correspondencias de empleo de Argentina y México", "Son propias: no hay una tabla oficial entre la encuesta y la matriz."], ["Reparto por insumo de trabajo", "Es el ponderador que usamos cuando un código de la encuesta abarca varios sectores."], ["Emisiones con evidencia indirecta", "Rellenos y caliza en México; «industria no especificada» y diésel de hogares en Argentina."], ["Gasto de los hogares en Colombia", "Se apartan las cotizaciones a seguridad social y los créditos, porque no son consumo."], ["Sectores prioritarios", "Los sectores clave más los diez que generan más empleo por unidad de demanda."]];
    s.addShape(S.roundRect, { x: 0.85, y: 1.6, w: 0.34, h: 5.0, rectRadius: 0.17, fill: { color: "C5E1F2" }, line: { type: "none" }, objectName: "Riel" });
    q.forEach(([a, b], i) => { const y = 1.55 + i * 1.03;
      s.addShape(S.roundRect, { x: 0.6, y: y + 0.06, w: 0.84, h: 0.8, rectRadius: 0.14, fill: { color: AZ }, line: { type: "none" }, objectName: "Número " + (i + 1) });
      T(s, String(i + 1), { x: 0.6, y: y + 0.06, w: 0.84, h: 0.8, fontSize: 26, bold: true, color: BL, align: "center", valign: "middle" });
      T(s, [{ text: a, options: { bold: true, fontSize: 18, color: MAR, breakLine: true } }, { text: b, options: { fontSize: 16, color: TXT } }], { x: 1.75, y, w: 10.9, h: 0.92, valign: "middle" }); });
  }
  // ── 22. Entregables ────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Los entregables conservan la estructura de carpetas que ya usa el equipo", { fuente: "carpeta de entrega del 17 de diciembre de 2026.", nota: "La carpeta 02_Matrices_ambientales de octubre usaba datos de la OCDE, que el equipo descartó; la vigente es 06_Matrices_Ambientales." });
    const r = [[H("Carpeta"), H("Qué contiene"), H("Para qué sirve")], ...[["01_Matrices_MIP", "38 libros por país y año", "Matriz, coeficientes, inversa de Leontief y auditoría contra la fuente"], ["03_Metodologia", "Cuatro notas, en Word y PDF", "Método, fuentes y limitaciones de cada componente"], ["04_Informes_HTML", "Informes interactivos", "Explorar los resultados en el navegador"], ["05_Libros_auxiliares", "Auditorías y contrastes", "Revisar el balanceo y las comparaciones"], ["06_Matrices_Ambientales", "35 libros y la homologación", "Emisiones por actividad, huella y trazabilidad"], ["07_Analisis_estructural", "5 libros", "Encadenamientos, tipo II, sexo, área y grupos de ingreso"], ["08_Presentacion", "Esta presentación", "Exponer el proyecto"], ["empleo", "32 libros, correspondencias y ocupaciones", "Empleo por sexo, calificación y ocupación; hojas de validación"]].map(f => fila([{ text: f[0], options: { color: AZ } }, f[1], f[2]]))];
    tabla(s, r, { x: 0.6, y: 1.5, w: 12.1, colW: [2.9, 3.8, 5.4], rowH: 0.56, fontSize: 15 });
  }
  // ── 23. Cierre ─────────────────────────────────────────────────────────────────────────────────────
  {
    const s = slide(5, "Reflexiones finales", { osc: true, motivo: false, nota: "Próximos pasos: (1) validación del equipo; (2) encuesta de gastos de Uruguay (ENGIH 2016-17), que exige registro en el INE; (3) encuestas de otros años para Colombia." });
    s.addImage({ data: mAgenda, x: 0.6, y: 1.6, w: 3.1, h: 3.1, altText: "Motivo de matriz", objectName: "Matriz" });
    T(s, rico(["**Siguiente paso:** la validación del equipo.", "La encuesta de gastos de Uruguay queda como mejora posterior."], BL), { x: 0.6, y: 5.0, w: 3.2, h: 1.6, fontSize: 16, paraSpaceAfter: 6 });
    [["Una base común y auditable", "Las mismas reglas para cinco países, con cada cifra trazada hasta su fuente."], ["Las emisiones y el empleo se entienden mejor en cadena", "La demanda de un sector tiene efectos en otros: la carne y la ganadería son el ejemplo más claro."], ["Los países parten de estructuras distintas", "Brasil y Argentina, con cadenas internas largas; México, con cadenas importadas; Uruguay, con base agropecuaria."], ["Importa quién recibe el ingreso", "El reparto de los salarios entre grupos de hogares cambia el efecto de una misma demanda."]].forEach(([a, b], i) => {
      const y = 1.45 + i * 1.33;
      tarjeta(s, 4.2, y, 8.5, 1.17, MAR, "Mensaje " + (i + 1)); tarjeta(s, 4.2, y, 0.95, 1.17, BL, "Número");
      T(s, String(i + 1), { x: 4.2, y, w: 0.95, h: 1.17, fontSize: 30, bold: true, color: AZ, align: "center", valign: "middle" });
      T(s, [{ text: a, options: { bold: true, fontSize: 18, color: BL, breakLine: true } }, { text: b, options: { fontSize: 15, color: BL } }], { x: 5.4, y, w: 7.1, h: 1.17, valign: "middle" }); });
  }
  await pres.writeFile({ fileName: OUT });
  await tema(OUT);
  console.log("→ " + path.relative(ROOT, OUT));
})().catch(e => { console.error(e); process.exit(1); });
