"""
Partes del informe final: toma las cuatro notas metodológicas y las deja listas para un solo libro.

Lo usa scripts/informe_final.py. Para cada nota:
  · extrae el cuerpo (sin portada, índice ni preámbulo) y resuelve los \\input;
  · baja un nivel los títulos de las notas tipo artículo (\\section → \\chapter, …);
  · antepone un prefijo a las etiquetas (amb:, emp:, est:, mip:) para que no choquen entre partes;
  · copia las figuras a reports/informe_final/figuras/<parte>/;
  · separa referencias y anexos, que van al final del libro.
La nota de las MIP, además, recupera las tildes (se escribió sin ellas), deja fuera los capítulos que el trabajo
posterior reemplazó y actualiza las frases que quedaron viejas.
"""
from __future__ import annotations

import collections
import re
import shutil
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "informe_final"

FUENTES = {
    "mip": ROOT / "output" / "metodologia" / "Metodologia_MIP_completa_2026.tex",
    "amb": ROOT / "reports" / "metodologia_ambiental" / "metodologia_ambiental.tex",
    "emp": ROOT / "reports" / "metodologia_empleo" / "metodologia_empleo.tex",
    "est": ROOT / "reports" / "metodologia_estructural" / "metodologia_estructural.tex",
}


# ═══════════════════════════════════════════ utilidades ═══════════════════════════════════════════

def sin_tilde(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def quitar_comentarios(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*", "", ln) for ln in tex.splitlines())


def grupo(s: str, i: int) -> tuple[str, int]:
    """Contenido de {…} que empieza en s[i] (saltando espacios) y posición tras él."""
    while i < len(s) and s[i].isspace():
        i += 1
    if i >= len(s) or s[i] != "{":
        return "", i
    d, j = 1, i + 1
    while j < len(s) and d:
        if s[j] == "\\":
            j += 2
            continue
        d += {"{": 1, "}": -1}.get(s[j], 0)
        j += 1
    return s[i + 1:j - 1], j


def incluir(tex: str, base: Path) -> str:
    def rep(m):
        f = base / (m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex")
        return incluir(quitar_comentarios(f.read_text(encoding="utf-8")), base)
    return re.sub(r"\\input\{([^}]*)\}", rep, tex)


def cuerpo(tex: str) -> str:
    b = tex.split("\\begin{document}", 1)[1].split("\\end{document}", 1)[0]
    b = re.sub(r"\\begin\{titlepage\}.*?\\end\{titlepage\}", "", b, flags=re.S)
    for c in ("tableofcontents", "listoftables", "listoffigures", "frontmatter", "mainmatter", "backmatter"):
        b = re.sub(r"\\" + c + r"\b", "", b)
    return b


def a_capitulos(b: str) -> str:
    """\\section (antes de bajar) → \\chapter, \\subsection → \\section, \\subsubsection → \\subsection."""
    b = re.sub(r"\\subsubsection(\*?)\{", r"\\subsubsectionZ\1{", b)
    b = re.sub(r"\\subsection(\*?)\{", r"\\sectionZ\1{", b)
    b = re.sub(r"\\section(\*?)\{", r"\\chapter\1{", b)
    b = b.replace("\\sectionZ", "\\section").replace("\\subsubsectionZ", "\\subsection")
    return b


def prefijar(b: str, p: str) -> str:
    b = re.sub(r"\\label\{([^}]*)\}", lambda m: "\\label{" + p + ":" + m.group(1) + "}", b)
    b = re.sub(r"\\(ref|eqref|pageref|autoref)\{([^}]*)\}", lambda m: "\\" + m.group(1) + "{" + p + ":" + m.group(2) + "}", b)
    return b


def figuras(b: str, p: str, carpeta: Path) -> str:
    dst = OUT / "figuras" / p
    dst.mkdir(parents=True, exist_ok=True)

    def rep(m):
        opt, nombre = m.group(1) or "", m.group(2)
        src = None
        for cand in (carpeta / nombre, carpeta / (nombre + ".pdf"), carpeta / (nombre + ".png")):
            if cand.exists():
                src = cand
                break
        if src is None:
            raise FileNotFoundError(f"{p}: figura {nombre} no está en {carpeta}")
        shutil.copy2(src, dst / src.name)
        png = src.with_suffix(".png")
        if src.suffix == ".pdf" and png.exists():
            shutil.copy2(png, dst / png.name)
        return f"\\includegraphics{opt}{{{p}/{src.stem}}}"
    return re.sub(r"\\includegraphics(\[[^\]]*\])?\{([^}]*)\}", rep, b)


def cortar(b: str, patron: str) -> tuple[str, str]:
    m = re.search(patron, b)
    return (b[:m.start()], b[m.start():]) if m else (b, "")


# ═══════════════════════════════════════════ tildes de la nota de las MIP ═══════════════════════════════════════════

# Formas que la comparación automática acentuaría mal (o que van sin tilde según la RAE).
NO_TOCAR = {"cambiaria", "meta", "pos", "amplia", "cuales", "el", "que", "como", "si", "u", "esta", "solo", "nivel", "paso",
            "comercio", "este", "uso", "donde", "publica", "cambio", "fabrica", "residuos", "gas", "metal", "bajo", "agua",
            "continua", "quien", "cual", "guion", "algebraico", "algebraicas", "algebraica", "termina"}
# Palabras de la nota que no aparecen en las otras tres y sí llevan tilde.
MANUAL = {
    "ano": "año", "anos": "años", "pais": "país", "paises": "países", "mexico": "méxico", "metodologia": "metodología",
    "fabricacion": "fabricación", "auditoria": "auditoría", "valoracion": "valoración", "evolucion": "evolución",
    "comparacion": "comparación", "energia": "energía", "validacion": "validación", "codigo": "código",
    "tecnologia": "tecnología", "concentracion": "concentración", "notacion": "notación", "analisis": "análisis",
    "homologacion": "homologación", "presentacion": "presentación", "metodo": "método", "coquerias": "coquerías",
    "conservacion": "conservación", "composicion": "composición", "util": "útil", "sintetico": "sintético",
    "revision": "revisión", "calculo": "cálculo", "calculos": "cálculos",
    "interpretacion": "interpretación", "diseno": "diseño", "numerica": "numérica", "ecuacion": "ecuación",
    "capitulos": "capítulos", "numerico": "numérico", "automaticamente": "automáticamente", "conversion": "conversión",
    "analitico": "analítico", "implementacion": "implementación", "simbolos": "símbolos", "periodos": "períodos",
    "economicos": "económicos", "integracion": "integración", "canonica": "canónica", "canonico": "canónico",
    "contabilizacion": "contabilización", "denominacion": "denominación", "navegacion": "navegación",
    "solucion": "solución", "unicamente": "únicamente", "afiliacion": "afiliación", "organizacion": "organización",
    "separacion": "separación", "empiricos": "empíricos", "normalizacion": "normalización", "especificos": "específicos",
    "analiticos": "analíticos", "analiticas": "analíticas", "preservacion": "preservación", "instruccion": "instrucción",
    "ubicacion": "ubicación", "transposicion": "transposición", "estadisticos": "estadísticos", "tecnologica": "tecnológica",
    "recuperacion": "recuperación", "mascara": "máscara", "aceptacion": "aceptación", "genericos": "genéricos",
    "imputacion": "imputación", "reversion": "reversión", "comprobacion": "comprobación", "codificacion": "codificación",
    "tipografia": "tipografía", "pagina": "página", "matematicas": "matemáticas", "angulos": "ángulos",
    "heterogeneos": "heterogéneos", "metodologicamente": "metodológicamente", "encontro": "encontró",
    "combinacion": "combinación", "compactacion": "compactación", "comoda": "cómoda", "mecanicos": "mecánicos",
    "vision": "visión", "esquematica": "esquemática", "creacion": "creación", "teorica": "teórica",
    "especificacion": "especificación", "teorico": "teórico", "transaccion": "transacción",
    "esquematicamente": "esquemáticamente", "diagnosticos": "diagnósticos", "reconciliacion": "reconciliación",
    "minimos": "mínimos", "superindices": "superíndices", "reduccion": "reducción", "hibridas": "híbridas",
    "seleccion": "selección", "valida": "válida", "semanticamente": "semánticamente", "practica": "práctica",
    "conexion": "conexión", "analoga": "análoga", "carrocerias": "carrocerías", "fusion": "fusión", "limite": "límite",
    "unicos": "únicos", "macroeconomica": "macroeconómica", "decada": "década", "maiz": "maíz", "pequenas": "pequeñas",
    "critico": "crítico", "medico": "médico", "computo": "cómputo", "fotografia": "fotografía",
    "informaticos": "informáticos", "opticos": "ópticos", "homogenea": "homogénea", "brasilena": "brasileña",
    "macroeconomicos": "macroeconómicos", "homogeneos": "homogéneos", "duplicacion": "duplicación",
    "modifico": "modificó", "prohibe": "prohíbe", "hipervinculos": "hipervínculos", "congelacion": "congelación",
    "numericos": "numéricos", "semantico": "semántico", "visualizacion": "visualización", "region": "región",
    "interpolacion": "interpolación", "afecto": "afectó", "guardo": "guardó", "permitiran": "permitirán",
    "presion": "presión", "multiplicacion": "multiplicación", "validas": "válidas", "mecanicas": "mecánicas",
    "coleccion": "colección", "heterogenea": "heterogénea", "propagacion": "propagación", "garantia": "garantía",
    "bibliografia": "bibliografía", "cooperacion": "cooperación", "estrategico": "estratégico",
    "estrategicos": "estratégicos", "estrategica": "estratégica", "quienes": "quiénes", "proveeduria": "proveeduría",
    "economicamente": "económicamente", "metodologicos": "metodológicos", "basicamente": "básicamente",
}
# Lista revisada a mano (palabras de la nota que en el resto del proyecto siempre aparecen con tilde): no depende de
# qué archivos haya en reports/ al momento de compilar.
for _w in ("producción utilización distribución más índice participación clasificación versión economía códigos petróleo "
           "construcción extensión márgenes capítulo doméstica transformación fórmulas gráficos agregación vehículos "
           "actualización orientación según fórmula dimensión patrón excepción desagregación explícita información simétrica "
           "categoría número pequeño agrícolas extracción además índices están definición convención económica período "
           "técnicos categorías precisión variación atrás descomposición administración carbón generación común última "
           "también función razón único después metodológicas términos básico importación condición relación tamaño "
           "elaboración electrónicos máximo refinación eléctrica comisión remuneración catálogo formación exportación básicos "
           "explotación básica posición conciliación única asignación hipótesis reconstrucción último comunicación reparación "
           "domésticos plásticos básicas transmisión recesión demás plástico periférico números símbolo movió agregó físicas "
           "domésticas económicas acompaña véase metodológico estadísticas verificación compilación metodológica mayúsculas "
           "unión físicos centésimas exógeno división vacío elección técnico través aquí inversión sección eslabón línea "
           "válvulas televisión tensión lácteos científicas técnicas cárnicos así logarítmica intermediación raíces edificación "
           "automóviles electrónico electrónica atención coquización metalúrgicos eléctrico químicas farmacéuticos "
           "comercialización allí conclusión iteración cuánto justificación leídos mínimo estimación física automática mínima "
           "dirección").split():
    MANUAL.setdefault(sin_tilde(_w), _w)

# Frases que necesitan contexto: verbos «está/esté», interrogativas y signos de apertura.
FRASES = [
    (r"\besta apenas\b", "está apenas"), (r"\besta en una\b", "está en una"), (r"\besta completa\b", "está completa"),
    (r"\besta normalizado\b", "está normalizado"), (r"\besta expresado\b", "está expresado"),
    (r"\besta disponible\b", "está disponible"), (r"\besta definido\b", "está definido"), (r"\besta incluido\b", "está incluido"),
    (r"\beste definido\b", "esté definido"), (r"\bentre si\b", "entre sí"),
    (r"las cuales", "las cuales"), (r"cada país, cuales", "cada país, cuáles"),
    (r"que cambió, por que cambió, que hojas afectó", "qué cambió, por qué cambió, qué hojas afectó"),
    (r"\\item como se", r"\\item cómo se"), (r"\\item que ", r"\\item qué "),
    (r"Como leer", "Cómo leer"), (r"«Como auditar»", "«Cómo auditar»"),
    (r"\\section\{Por que existe", r"\\section{Por qué existe"), (r"\\section\{Cuando se requiere", r"\\section{Cuándo se requiere"),
]


def vocabulario() -> tuple[dict, set]:
    corp = ""
    for p in ("amb", "emp", "est"):
        corp += FUENTES[p].read_text(encoding="utf-8")
    for f in (ROOT / "reports").rglob("*.tex"):
        if "informe_final" not in f.parts:
            corp += f.read_text(encoding="utf-8")
    pal = collections.Counter(w.lower() for w in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", corp))
    acent: dict[str, collections.Counter] = {}
    planas = set()
    for w, n in pal.items():
        if sin_tilde(w) != w:
            acent.setdefault(sin_tilde(w), collections.Counter())[w] += n
        else:
            planas.add(w)
    mapa = {}
    for w, c in acent.items():
        if w in NO_TOCAR or w in planas:
            continue
        mapa[w] = c.most_common(1)[0][0]
    mapa.update(MANUAL)
    for w in NO_TOCAR:
        mapa.pop(w, None)
    return mapa, planas


def con_caso(orig: str, nueva: str) -> str:
    if orig.isupper() and len(orig) > 1:
        return nueva.upper()
    if orig[0].isupper():
        return nueva[0].upper() + nueva[1:]
    return nueva


# Zonas que no se tocan: matemáticas, código, rutas, etiquetas y nombres de entornos o colores.
PROTEGER = re.compile(
    r"\\\(.*?\\\)|\\\[.*?\\\]|\$[^$]*\$"
    r"|\\begin\{(equation|align|aligned|bmatrix)\*?\}.*?\\end\{\1\*?\}"
    r"|\\(?:texttt|url|label|ref|eqref|pageref|includegraphics|begin|end|rowcolor|cellcolor|color|textcolor|graphicspath"
    r"|newcolumntype|definecolor)(?:\[[^\]]*\])?\{[^{}]*\}"
    r"|\\[a-zA-Z]+",
    re.S)


def tildes(b: str) -> str:
    mapa, _ = vocabulario()
    zonas: list[str] = []

    def guarda(m):
        zonas.append(m.group(0))
        return f"\x00{len(zonas) - 1}\x01"
    t = PROTEGER.sub(guarda, b)

    def rep(m):
        w = m.group(0)
        n = mapa.get(w.lower())
        return con_caso(w, n) if n else w
    t = re.sub(r"(?<![A-Za-z\x00-\x01\d])[A-Za-z]+(?![A-Za-z])", rep, t)
    t = re.sub(r"\x00(\d+)\x01", lambda m: zonas[int(m.group(1))], t)
    t = t.replace("``", "«").replace("''", "»")
    for a, n in FRASES:
        t = re.sub(a, n, t)
    t = mates(t, mapa)
    return abrir_preguntas(t)


MATES = re.compile(r"\\\(.*?\\\)|\\\[.*?\\\]|\$[^$]*\$|\\begin\{(equation|align|aligned|bmatrix)\*?\}.*?\\end\{\1\*?\}", re.S)


def mates(t: str, mapa: dict) -> str:
    """Dentro de las fórmulas: coma decimal y tildes en los textos (\\text{Precio basico} → \\text{Precio básico})."""
    def fix(m):
        s = re.sub(r"(?<=\d)\.(?=\d)", "{,}", m.group(0))
        return re.sub(r"\\text\{([^{}]*)\}", lambda k: "\\text{" + re.sub(
            r"[A-Za-z]+", lambda w: con_caso(w.group(0), mapa[w.group(0).lower()]) if w.group(0).lower() in mapa else w.group(0),
            k.group(1)) + "}", s)
    return MATES.sub(fix, t)


ACENTO_INT = {"que": "qué", "como": "cómo", "cual": "cuál", "cuales": "cuáles", "donde": "dónde", "cuanto": "cuánto",
              "quien": "quién", "cuando": "cuándo"}
INT_RE = re.compile(r"\b(?:(por|de|a|en|para|con)\s+)?(que|qué|como|cómo|cual|cuál|cuales|cuáles|donde|dónde|cuanto|cuánto|"
                    r"quien|quién|cuando|cuándo)\b", re.I)


def abrir_preguntas(t: str) -> str:
    """Cada «…?» sin «¿»: busca la palabra interrogativa de la cláusula, la acentúa y abre la pregunta delante."""
    out, ult = [], 0
    for m in re.finditer(r"\?", t):
        pos = m.start()
        ini = max(t.rfind(c, 0, pos) for c in (".", ":", ";", "\n", "{", "&", "!", "?", "¿"))
        if ini >= 0 and t[ini] == "¿":
            continue
        ini += 1
        seg = t[ini:pos]
        q = INT_RE.search(seg)
        if q:
            k = ini + q.start()
            prep, pal = q.group(1), q.group(2)
            nueva = con_caso(pal, ACENTO_INT.get(pal.lower(), pal.lower()))
            frase = (con_caso(prep, prep.lower()) + " " + nueva.lower()) if prep else nueva
            resto = t[ini + q.end():pos]
            resto = re.sub(r"(\sy\s)(que|como|cual|cuales|donde)\b", lambda r: r.group(1) + ACENTO_INT[r.group(2)], resto)
            out.append(t[ult:k] + "¿" + frase + resto)
        else:
            k = ini + len(seg) - len(seg.lstrip())
            out.append(t[ult:k] + "¿" + t[k:pos])
        ult = pos
    out.append(t[ult:])
    return "".join(out)


# ═══════════════════════════════════════════ nota de las MIP ═══════════════════════════════════════════

ACTUALIZAR_MIP = [
    # validación: 39 libros (México 2012 se agregó en diciembre)
    (r"Hallazgo --- Validación de los 38 libros", "Hallazgo --- Validación de los 39 libros"),
    (r"La validación ejecutada sobre los 38 libros no encontró", "La validación ejecutada sobre los 39 libros no encontró"),
    (r"La validación ejecutada sobre los 38 libros finales", "La validación ejecutada sobre los 39 libros finales"),
    # objetivos y alcance: la extensión ambiental ya está construida
    (r"\\item dejar listo el marco de integración para cuentas ambientales y huella de carbono sin inventar coeficientes no observados\.",
     r"\\item integrar la cuenta de emisiones de gases de efecto invernadero (Parte~\\ref{parte:amb}) sin inventar coeficientes que no estén en los inventarios oficiales."),
    # el multiplicador de empleo se define en la Parte III como cociente; aquí se aclara
    (r"Si se dispone de un vector de empleo por industria \\\(e\\\), el multiplicador de empleo asociado es",
     r"Con un vector de empleo directo por unidad producida \\(l\\), el requerimiento total de empleo de la industria \\(j\\) es"),
    (r"donde \\\(\\mathbf\{e\}_j\\\) es el vector canónico\. La misma estructura",
     r"donde \\(\\mathbf{e}_j\\) es el vector canónico; su cociente con el requerimiento directo \\(l_j\\) es el multiplicador de empleo que se usa en la Parte~\\ref{parte:emp} (capítulo~\\ref{cap:multemp}). La misma estructura"),
    (r"\\mu_j\^\{e\}=e\^\{\\mathsf\{T\}\}L\\mathbf\{e\}_j", r"\\mu_j^{e}=l^{\\mathsf{T}}L\\mathbf{e}_j"),
    # el capítulo de resultados de septiembre se reemplaza por la Parte IV
    (r"Los resultados empíricos de este cálculo para los cinco países del proyecto, con su clasificación en sectores estratégicos, distribuidores, demandantes e impulsores, se presentan en el capítulo \\ref\{chap:resultados-encadenamientos\}\.",
     r"Los resultados de este cálculo para los cinco países, con la tipología de sectores clave, impulsores, base e independientes, están en la Parte~\\ref{parte:est}, y su cruce con las emisiones y el empleo, en el capítulo~\\ref{cap:cuadrantes}."),
    (r"Sobre esa base se construye, además, un panel interactivo de encadenamientos productivos que compara los cinco países mediante multiplicadores, índices de Rasmussen y participación del insumo importado \(capítulo \\ref\{chap:resultados-encadenamientos\}\)\.",
     r"Los encadenamientos, multiplicadores e insumos importados de los cinco países se analizan en la Parte~\\ref{parte:est}."),
    # conclusiones: la extensión ambiental ya se integró
    (r"La extensión ambiental queda preparada para ser integrada de forma transparente\..*?(?=\n\n)",
     r"La extensión ambiental ya se integró con la misma disciplina: los inventarios oficiales de gases de efecto invernadero se asignaron a las actividades de cada libro con una correspondencia documentada categoría por categoría, sin emisiones sin asignar (Parte~\\ref{parte:amb}). El empleo y el análisis estructural siguieron el mismo camino (Partes~\\ref{parte:emp} y~\\ref{parte:est})."),
    (r"\\item Ambiental & \\emph\{", r"\\item Ambiental & \\emph{"),
]


def nota_mip() -> dict:
    src = FUENTES["mip"]
    tex = quitar_comentarios(src.read_text(encoding="utf-8"))
    b = cuerpo(tex)
    # fuera: resumen y guía de lectura propios (el libro tiene los suyos), capítulo de resultados de septiembre (lo
    # reemplazan la Parte IV y los cuadrantes), capítulo ambiental provisional (lo reemplaza la Parte II),
    # catálogo de símbolos (va unificado), mapa de entregables (va actualizado) y nota final de versión.
    b = re.sub(r"\\chapter\*\{Resumen ejecutivo\}.*?(?=\\chapter\{Alcance)", "", b, flags=re.S)
    b = re.sub(r"\\chapter\{Resultados de encadenamientos productivos.*?(?=\\chapter\{Balanceo)", "", b, flags=re.S)
    b = re.sub(r"\\chapter\{Extension ambiental y huella de carbono\}.*?(?=\\chapter\{Reproducibilidad)", "", b, flags=re.S)
    b = re.sub(r"\\chapter\{Catalogo de simbolos y objetos\}.*?(?=\\chapter\{Formulario)", "", b, flags=re.S)
    b = re.sub(r"\\chapter\{Mapa de entregables y ubicacion\}.*?(?=\\chapter\{Referencias)", "", b, flags=re.S)
    b = re.sub(r"\\chapter\*\{Nota final de version\}.*$", "", b, flags=re.S)
    b = re.sub(r"\\clearpage\s*", "", b)
    principal, resto = cortar(b, r"\\appendix")
    anexos, refs = cortar(resto.replace("\\appendix", ""), r"\\chapter\{Referencias metodologicas\}")
    refs = refs.split("\\begin{thebibliography}{99}", 1)[1].split("\\end{thebibliography}", 1)[0]
    refs = "\n".join("\\refitem{" + it.strip() + "}" for it in re.split(r"\\bibitem\{[^}]*\}", refs) if it.strip())
    out = {}
    for k, t in (("cuerpo", principal), ("anexos", anexos), ("refs", refs)):
        t = tildes(t)
        t = re.sub(r"\\diag\{", r"\\diagop{", t)
        for a, n in ACTUALIZAR_MIP:
            t = re.sub(a, n, t, flags=re.S)
        t = prefijar(t, "mip")
        # las referencias a partes y capítulos del libro no llevan el prefijo de la parte
        t = re.sub(r"\\ref\{mip:(parte:[a-z]+|cap:[a-z]+)\}", r"\\ref{\1}", t)
        t = figuras(t, "mip", src.parent)
        out[k] = t.strip()
    falta = re.findall(r"chap:resultados-encadenamientos", out["cuerpo"] + out["anexos"])
    assert not falta, "quedan referencias al capítulo de resultados que se quitó"
    return out


def nota_articulo(p: str) -> dict:
    src = FUENTES[p]
    tex = incluir(quitar_comentarios(src.read_text(encoding="utf-8")), src.parent)
    b = cuerpo(tex)
    b = re.sub(r"^\s*\\newpage", "", b)
    principal, resto = cortar(b, r"\\section\*\{Referencias\}")
    refs, anexos = cortar(resto, r"\\appendix")
    anexos = anexos.replace("\\appendix", "")
    out = {}
    for k, t in (("cuerpo", principal), ("anexos", anexos), ("refs", refs)):
        t = a_capitulos(t)
        t = prefijar(t, p)
        t = re.sub(r"\\ref\{" + p + r":(parte:[a-z]+|cap:[a-z]+)\}", r"\\ref{\1}", t)
        t = figuras(t, p, src.parent / "figuras")
        out[k] = t.strip()
    # el título de la sección de referencias ya no hace falta: el anexo de referencias pone el suyo
    out["refs"] = re.sub(r"^\\chapter\*\{Referencias\}\s*", "", out["refs"])
    return out


def todas() -> dict:
    return {"mip": nota_mip(), **{p: nota_articulo(p) for p in ("amb", "emp", "est")}}
