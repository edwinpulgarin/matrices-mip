"""Nota metodológica ambiental: LaTeX -> Word editable.

Convierte reports/metodologia_ambiental/metodologia_ambiental.tex en un .docx con el mismo
contenido y maquetación: ecuaciones como objetos de ecuación de Word (OMML), títulos con
numeración automática, índice como campo TOC, leyendas con campo SEQ y tablas nativas.
El parser cubre sólo el subconjunto de LaTeX que usa esa nota.

    py -3 scripts/build_metodologia_ambiental_docx.py
"""
from __future__ import annotations

import datetime as dt
import sys
import re
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DOCS = {
    "ambiental": dict(
        source=ROOT / "reports" / "metodologia_ambiental" / "metodologia_ambiental.tex",
        header=("Extensión ambiental de las MIP", "Metodología y resultados"),
        titulo=r"Extensión ambiental de las\\ Matrices Insumo-Producto",
        sub=(r"Emisiones de gases de efecto invernadero acopladas a las MIP de\\ "
             r"Argentina, Brasil, Colombia, México y Uruguay"),
        tipo="Metodología y resultados",
        desc=(r"Fuentes, correspondencia inventario $\leftrightarrow$ MIP, fórmulas y verificación;\\ "
              r"intensidades, multiplicadores y huellas de los cinco países"),
        gap=225,
        doc_title="Extensión ambiental de las MIP: emisiones de GEI — metodología y resultados"),
    "estructural": dict(
        source=ROOT / "reports" / "metodologia_estructural" / "metodologia_estructural.tex",
        header=("Análisis estructural y multiplicadores de las MIP", "Metodología y resultados"),
        titulo=r"Análisis estructural y\\ multiplicadores de las MIP",
        sub=(r"Encadenamientos, insumos importados, remuneraciones por sexo y área, hogares por\\ "
             r"grupo de ingreso y modelo tipo II para Argentina, Brasil, Colombia, México y Uruguay"),
        tipo="Metodología y resultados",
        desc=(r"Fuentes, fórmulas, aperturas con encuestas de hogares y balanceo RAS;\\ "
              r"multiplicadores de producción, Ghosh, ingreso y empleo"),
        gap=200,
        doc_title="Análisis estructural y multiplicadores de las MIP — metodología y resultados"),
    "empleo": dict(
        source=ROOT / "reports" / "metodologia_empleo" / "metodologia_empleo.tex",
        header=("MIP con cuenta satélite de empleo", "Metodología y resultados"),
        titulo=r"Matrices insumo-producto con\\ cuenta satélite de empleo",
        sub=(r"Empleo por actividad, sexo, categoría ocupacional, calificación y ocupación;\\ "
             r"multiplicadores y sectores prioritarios para Argentina, Brasil, Colombia, México y Uruguay"),
        tipo="Metodología y resultados",
        desc=(r"Fuentes, aperturas con encuestas de hogares, balanceo RAS,\\ "
              r"fórmulas, controles y principales resultados"),
        gap=200,
        doc_title="MIP con cuenta satélite de empleo — metodología y resultados"),
}
_DOC = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--doc=")), "ambiental")
CFG = DOCS[_DOC]
SOURCE = CFG["source"]
OUTPUT = SOURCE.with_suffix(".docx")

AZUL = "1F3864"
GRIS = "595959"
FONDO = "F2F5FA"
SERIF = "Cambria"
MONO = "Consolas"
BODY_PT = 11
TEXT_W = 9072          # ancho de texto en twips (21 cm - 2 x 2,5 cm)
PARINDENT = 340        # sangría de primera línea (~17 pt, como article 11pt)
LIST_LEFT = 567
LONG_EQ = 150          # caracteres visibles a partir de los cuales una ecuación va en dos líneas

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

LABELS: dict[str, str] = {}


# ════════════════════════════════════════ utilidades de texto ════════════════════════════════════════

def group_at(s: str, i: int) -> tuple[str, int]:
    """Contenido del grupo {…} que empieza en s[i] (saltando espacios) y posición tras él."""
    while i < len(s) and s[i].isspace():
        i += 1
    if i >= len(s) or s[i] != "{":
        return "", i
    depth, j = 1, i + 1
    while j < len(s) and depth:
        if s[j] == "\\":
            j += 2
            continue
        depth += {"{": 1, "}": -1}.get(s[j], 0)
        j += 1
    return s[i + 1:j - 1], j


def split_top(s: str, sep: str) -> list[str]:
    """Divide por `sep` fuera de llaves y de $…$."""
    out, depth, math, start, i = [], 0, False, 0, 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            if depth == 0 and not math and s.startswith(sep, i) and sep.startswith("\\"):
                out.append(s[start:i])
                i += len(sep)
                start = i
                continue
            i += 2
            continue
        if c == "$":
            math = not math
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0 and not math and s.startswith(sep, i):
            out.append(s[start:i])
            i += len(sep)
            start = i
            continue
        i += 1
    out.append(s[start:])
    return out


def strip_comments(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in tex.splitlines())


def expand_macros(s: str) -> str:
    s = re.sub(r"\\diag\{([^{}]*)\}", r"\\hat{\\bm{\1}}", s)
    s = s.replace(r"\vect{", r"\bm{").replace(r"\mat{", r"\mathbf{")
    s = re.sub(r"\\T(?![a-zA-Z])", r"^{\\prime}", s)
    s = re.sub(r"\\Gg(?![a-zA-Z])", r"\\,\\mathrm{Gg\\;CO_2eq}", s)
    return s


def plain_len(s: str) -> int:
    """Longitud aproximada del texto visible (para estimar anchos de columna)."""
    s = re.sub(r"\$([^$]*)\$", lambda m: re.sub(r"\\[a-zA-Z]+|[{}^_]", "", m.group(1)) or "x", s)
    s = re.sub(r"\\[a-zA-Z]+\*?", "", s)
    s = re.sub(r"[{}\\]", "", s)
    return len(s.strip())


# ════════════════════════════════════════ matemáticas → OMML ════════════════════════════════════════

MATH_SYM = {
    "alpha": "α", "varepsilon": "ε", "epsilon": "ϵ", "phi": "ϕ", "pi": "π", "sigma": "σ",
    "ell": "ℓ", "imath": "ı", "prime": "′", "in": "∈", "notin": "∉", "subseteq": "⊆",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "to": "→", "rightarrow": "→",
    "leftarrow": "←", "leftrightarrow": "↔", "times": "×", "cdot": "⋅", "approx": "≈",
    "ldots": "…", "dots": "…", "infty": "∞", "cdots": "⋯", "pm": "±",
    "rho": "ρ", "lambda": "λ", "kappa": "κ", "mu": "μ", "beta": "β", "gamma": "γ", "delta": "δ", "theta": "θ", "eta": "η",
    "tau": "τ", "omega": "ω", "Delta": "Δ", "Sigma": "Σ", "Lambda": "Λ",
}
LETTERS = {"alpha", "varepsilon", "epsilon", "phi", "pi", "sigma", "ell", "imath", "rho", "lambda", "kappa", "mu",
           "beta", "gamma", "delta", "theta", "eta", "tau", "omega"}
CALLIGRAPHIC = {"A": "\U0001D49C", "C": "\U0001D49E", "G": "\U0001D4A2", "J": "\U0001D4A5",
                "N": "\U0001D4A9", "F": "\u2131"}
SPACES = {",": "\u2009", ";": "\u2005", ":": "\u2005", " ": " ", "!": ""}
NARY_STOP = {"=", "+", "−", ",", ".", "≤", "≥", ";", "<", ">"}


class MathParser:
    def __init__(self, src: str):
        self.s = expand_macros(src)
        self.i = 0

    def parse(self, sty: str = "i") -> list:
        nodes: list = []
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == "}":
                break
            if c.isspace() or c == "&":
                self.i += 1
            elif c == "{":
                self.i += 1
                inner = self.parse(sty)
                self.i += 1
                nodes.append(("grp", inner))
            elif c in "^_":
                self.i += 1
                script = self.atom(sty)
                base = nodes.pop() if nodes else ("r", "", sty)
                nodes.append(self.attach(base, c, script))
            elif c == "\\":
                node = self.command(sty)
                if node is not None:
                    nodes.append(node)
            elif c.isdigit():
                j = self.i
                while j < len(self.s) and (self.s[j].isdigit() or
                                           (self.s[j] == "." and j + 1 < len(self.s) and self.s[j + 1].isdigit())):
                    j += 1
                nodes.append(("r", self.s[self.i:j], sty))
                self.i = j
            else:
                nodes.append(("r", "−" if c == "-" else c, sty))
                self.i += 1
        return absorb_nary(nodes)

    def atom(self, sty: str):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1
        c = self.s[self.i]
        if c == "{":
            self.i += 1
            inner = self.parse(sty)
            self.i += 1
            return ("grp", inner)
        if c == "\\":
            return self.command(sty) or ("r", "", sty)
        self.i += 1
        return ("r", "−" if c == "-" else c, sty)

    @staticmethod
    def attach(base, kind: str, script):
        if base[0] == "nary":
            _, ch, sub, sup, body = base
            return ("nary", ch, script if kind == "_" else sub, script if kind == "^" else sup, body)
        if base[0] == "ubrace" and kind == "_":
            return ("limlow", base, script)
        if kind == "^":
            return ("subsup", base[1], base[2], script) if base[0] == "sub" else ("sup", base, script)
        return ("subsup", base[1], script, base[2]) if base[0] == "sup" else ("sub", base, script)

    def arg(self) -> str:
        j = self.i
        while j < len(self.s) and self.s[j].isspace():
            j += 1
        if j < len(self.s) and self.s[j] != "{":
            # argumento sin llaves (\bar m, \bar\varepsilon): un comando o un carácter
            m = re.match(r"\\[a-zA-Z]+|\\.|.", self.s[j:])
            self.i = j + m.end()
            return m.group(0)
        raw, self.i = group_at(self.s, self.i)
        return raw

    def sub_parse(self, raw: str, sty: str) -> list:
        p = MathParser(raw)
        p.s = raw  # ya expandido
        return p.parse(sty)

    def command(self, sty: str):
        self.i += 1
        c = self.s[self.i]
        if not c.isalpha():
            self.i += 1
            if c in SPACES:
                return ("sp", SPACES[c]) if SPACES[c] else None
            return ("r", "‖" if c == "|" else c, "p")
        j = self.i
        while j < len(self.s) and self.s[j].isalpha():
            j += 1
        name, self.i = self.s[self.i:j], j
        if name == "quad":
            return ("sp", "\u2003")
        if name == "qquad":
            return ("sp", "\u2003\u2003")
        if name in {"bigl", "bigr", "big", "Bigl", "Bigr", "left", "right"}:
            return None
        if name == "label":
            self.arg()
            return None
        if name in {"textstyle", "displaystyle", "scriptstyle"}:
            return None
        if name == "begin":
            env = self.arg()
            fin = "\\end{" + env + "}"
            k = self.s.index(fin, self.i)
            raw, self.i = self.s[self.i:k], k + len(fin)
            if env in {"bmatrix", "pmatrix", "matrix", "array"}:
                if env == "array":                         # salta la especificación de columnas
                    raw = raw[group_at(raw, 0)[1]:] if raw.lstrip().startswith("{") else raw
                filas = [f for f in re.split(r"\\\\", raw) if f.strip()]
                rows = [[self.sub_parse(c, sty) for c in f.split("&")] for f in filas]
                delim = {"bmatrix": ("[", "]"), "pmatrix": ("(", ")")}.get(env, ("", ""))
                return ("mat", rows, delim)
            return ("grp", self.sub_parse(raw, sty))
        if name == "mathrm":
            return ("grp", self.sub_parse(self.arg(), "p"))
        if name == "mathit":
            return ("grp", self.sub_parse(self.arg(), sty))
        if name == "mathbf":
            return ("grp", self.sub_parse(self.arg(), "b"))
        if name == "bm":
            return ("grp", self.sub_parse(self.arg(), "bi"))
        if name == "mathcal":
            return ("r", "".join(CALLIGRAPHIC.get(ch, ch) for ch in self.arg()), "p")
        if name in {"text", "textrm"}:
            return ("txt", self.arg())
        if name == "texttt":
            return ("tt", self.arg().replace("\\_", "_"))
        if name == "hat":
            return ("acc", "\u0302", self.sub_parse(self.arg(), sty))
        if name == "bar":
            return ("acc", "\u0305", self.sub_parse(self.arg(), sty))
        if name == "frac":
            num = self.sub_parse(self.arg(), sty)
            den = self.sub_parse(self.arg(), sty)
            return ("frac", num, den)
        if name == "sum":
            return ("nary", "∑", None, None, None)
        if name == "underbrace":
            return ("ubrace", self.sub_parse(self.arg(), sty))
        if name in LETTERS:
            return ("r", MATH_SYM[name], sty)
        if name in MATH_SYM:
            return ("r", MATH_SYM[name], "p")
        return ("r", name, "p")


def absorb_nary(nodes: list) -> list:
    """Un \\sum de LaTeX no delimita su sumando: se toma hasta el siguiente =, +, coma… al mismo nivel."""
    out, i = [], 0
    while i < len(nodes):
        n = nodes[i]
        if n[0] == "nary" and n[4] is None:
            j, depth = i + 1, 0
            while j < len(nodes):
                m = nodes[j]
                if m[0] == "r":
                    if m[1] in "([":
                        depth += 1
                    elif m[1] in ")]":
                        if depth == 0:
                            break
                        depth -= 1
                    elif depth == 0 and m[1] in NARY_STOP:
                        break
                if m[0] == "sp" and "\u2003" in m[1] and depth == 0:
                    break
                j += 1
            out.append(("nary", n[1], n[2], n[3], absorb_nary(nodes[i + 1:j])))
            i = j
        else:
            out.append(n)
            i += 1
    return out


ORDER = {
    "pPr": ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
            "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
            "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
            "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
            "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
            "sectPr", "pPrChange"],
    "tcPr": ["cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap", "tcMar",
             "textDirection", "tcFitText", "vAlign", "hideMark"],
    "tblPr": ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize",
              "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook"],
    "sectPr": ["headerReference", "footerReference", "footnotePr", "endnotePr", "type", "pgSz", "pgMar",
               "paperSrc", "pgBorders", "lnNumType", "pgNumType", "cols", "formProt", "vAlign", "noEndnote",
               "titlePg", "textDirection", "bidi", "rtlGutter", "docGrid", "printerSettings", "sectPrChange"],
}


def put(parent, child):
    """Inserta `child` en `parent` respetando el orden del esquema (reemplaza uno del mismo tipo)."""
    order = ORDER[parent.tag.split("}")[1]]
    for old in parent.findall(child.tag):
        parent.remove(old)
    rank = order.index(child.tag.split("}")[1])
    for el in parent:
        name = el.tag.split("}")[1]
        if name in order and order.index(name) > rank:
            el.addprevious(child)
            return child
    parent.append(child)
    return child


def m_el(tag: str, **attrs):
    el = OxmlElement(tag)
    for k, v in attrs.items():
        el.set(qn(k), v)
    return el


def m_run(text: str, sty: str | None = None, normal: bool = False, font: str | None = None, size: float | None = None):
    r = m_el("m:r")
    rpr = m_el("m:rPr")
    if normal:
        rpr.append(m_el("m:nor"))
    if sty and sty != "i":
        rpr.append(m_el("m:sty", **{"m:val": sty}))
    if len(rpr):
        r.append(rpr)
    if font or size:
        wpr = m_el("w:rPr")
        if font:
            wpr.append(m_el("w:rFonts", **{"w:ascii": font, "w:hAnsi": font, "w:cs": font}))
        if size:
            wpr.append(m_el("w:sz", **{"w:val": str(int(round(size * 2)))}))
        r.append(wpr)
    t = m_el("m:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    return r


def omml(parent, nodes: list, display: bool, size: float):
    for n in nodes:
        k = n[0]
        if k == "r":
            if n[1]:
                parent.append(m_run(n[1], n[2]))
        elif k == "sp":
            parent.append(m_run(n[1], "p"))
        elif k == "txt":
            parent.append(m_run(n[1], normal=True, font=SERIF))
        elif k == "tt":
            parent.append(m_run(n[1], normal=True, font=MONO, size=size * 0.9))
        elif k == "grp":
            omml(parent, n[1], display, size)
        elif k in {"sub", "sup", "subsup"}:
            tag = {"sub": "m:sSub", "sup": "m:sSup", "subsup": "m:sSubSup"}[k]
            obj = m_el(tag)
            e = m_el("m:e")
            omml(e, [n[1]], display, size)
            obj.append(e)
            if k in {"sub", "subsup"}:
                sb = m_el("m:sub")
                omml(sb, [n[2]], display, size)
                obj.append(sb)
            if k in {"sup", "subsup"}:
                sp = m_el("m:sup")
                omml(sp, [n[2] if k == "sup" else n[3]], display, size)
                obj.append(sp)
            parent.append(obj)
        elif k == "mat":
            mm = m_el("m:m")
            for fila in n[1]:
                mr = m_el("m:mr")
                for celda in fila:
                    e = m_el("m:e")
                    omml(e, celda, display, size)
                    mr.append(e)
                mm.append(mr)
            if n[2][0]:
                d = m_el("m:d")
                dpr = m_el("m:dPr")
                dpr.append(m_el("m:begChr", **{"m:val": n[2][0]}))
                dpr.append(m_el("m:endChr", **{"m:val": n[2][1]}))
                d.append(dpr)
                e = m_el("m:e")
                e.append(mm)
                d.append(e)
                parent.append(d)
            else:
                parent.append(mm)
        elif k == "frac":
            f = m_el("m:f")
            num, den = m_el("m:num"), m_el("m:den")
            omml(num, n[1], display, size)
            omml(den, n[2], display, size)
            f.extend([num, den])
            parent.append(f)
        elif k == "acc":
            a = m_el("m:acc")
            pr = m_el("m:accPr")
            pr.append(m_el("m:chr", **{"m:val": n[1]}))
            a.append(pr)
            e = m_el("m:e")
            omml(e, n[2], display, size)
            a.append(e)
            parent.append(a)
        elif k == "nary":
            _, ch, sub, sup, body = n
            na = m_el("m:nary")
            pr = m_el("m:naryPr")
            pr.append(m_el("m:chr", **{"m:val": ch}))
            pr.append(m_el("m:limLoc", **{"m:val": "undOvr" if display else "subSup"}))
            if sub is None:
                pr.append(m_el("m:subHide", **{"m:val": "1"}))
            if sup is None:
                pr.append(m_el("m:supHide", **{"m:val": "1"}))
            na.append(pr)
            for tag, part in (("m:sub", sub), ("m:sup", sup)):
                el = m_el(tag)
                if part is not None:
                    omml(el, [part], display, size)
                na.append(el)
            e = m_el("m:e")
            omml(e, body or [], display, size)
            na.append(e)
            parent.append(na)
        elif k in {"ubrace", "limlow"}:
            brace = n if k == "ubrace" else n[1]
            g = m_el("m:groupChr")
            pr = m_el("m:groupChrPr")
            pr.append(m_el("m:chr", **{"m:val": "⏟"}))
            pr.append(m_el("m:pos", **{"m:val": "bot"}))
            pr.append(m_el("m:vertJc", **{"m:val": "top"}))
            g.append(pr)
            e = m_el("m:e")
            omml(e, brace[1], display, size)
            g.append(e)
            if k == "ubrace":
                parent.append(g)
            else:
                ll = m_el("m:limLow")
                e2 = m_el("m:e")
                e2.append(g)
                lim = m_el("m:lim")
                omml(lim, [n[2]], display, size)
                ll.extend([e2, lim])
                parent.append(ll)


def math_element(src: str, display: bool, size: float, jc: str = "center"):
    o = m_el("m:oMath")
    omml(o, MathParser(src).parse(), display, size)
    if not display:
        return o
    para = m_el("m:oMathPara")
    ppr = m_el("m:oMathParaPr")
    ppr.append(m_el("m:jc", **{"m:val": jc}))
    para.extend([ppr, o])
    return para


# ════════════════════════════════════════ texto en línea → runs ════════════════════════════════════════

def w_run(text: str, f: dict):
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    if f.get("mono"):
        rpr.append(m_el("w:rFonts", **{"w:ascii": MONO, "w:hAnsi": MONO, "w:cs": MONO}))
    if f.get("b"):
        rpr.append(OxmlElement("w:b"))
    if f.get("i"):
        rpr.append(OxmlElement("w:i"))
    if f.get("color"):
        rpr.append(m_el("w:color", **{"w:val": f["color"]}))
    size = f["size"] * (0.9 if f.get("mono") else 1)
    rpr.append(m_el("w:sz", **{"w:val": str(int(round(size * 2)))}))
    rpr.append(m_el("w:szCs", **{"w:val": str(int(round(size * 2)))}))
    if f.get("vert"):
        rpr.append(m_el("w:vertAlign", **{"w:val": f["vert"]}))
    r.append(rpr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    return r


class Inline:
    """Escribe texto LaTeX en línea (con $…$, \\textbf, \\url, …) dentro de un párrafo."""

    def __init__(self, paragraph):
        self.p = paragraph
        self.target = paragraph._p

    def write(self, s: str, f: dict):
        buf: list[str] = []

        def flush():
            if buf:
                txt = re.sub(r"[ \t\r\n\f\v]+", " ", "".join(buf))     # \s se tragaría los espacios no separables
                if txt:
                    self.target.append(w_run(txt, f))
                buf.clear()

        i = 0
        while i < len(s):
            c = s[i]
            if c == "$":
                j = s.index("$", i + 1)
                flush()
                self.target.append(math_element(s[i + 1:j], display=False, size=f["size"]))
                i = j + 1
            elif c == "{":
                flush()
                raw, i = group_at(s, i)
                self.write(raw, dict(f))
            elif c == "~":
                buf.append("\u00a0")
                i += 1
            elif c == "-" and s.startswith("---", i):
                buf.append("—")
                i += 3
            elif c == "-" and s.startswith("--", i):
                buf.append("–")
                i += 2
            elif c == "\\":
                nxt = s[i + 1]
                if not nxt.isalpha():
                    i += 2
                    if nxt == ",":
                        buf.append("\u00a0")       # Word corta en U+202F; U+00A0 s\u00ed impide el corte \u00ab13 / %\u00bb
                    elif nxt == "\\":
                        flush()
                        self.target.append(_br())
                        if i < len(s) and s[i] == "[":
                            i = s.index("]", i) + 1
                        while i < len(s) and s[i].isspace():
                            i += 1
                    else:
                        buf.append(" " if nxt == " " else nxt)
                    continue
                m = re.match(r"[a-zA-Z]+", s[i + 1:])
                name = m.group(0)
                i += 1 + len(name)
                flush()
                i = self.command(name, s, i, f)
            elif c.isspace():
                buf.append(" ")
                i += 1
            else:
                buf.append(c)
                i += 1
        flush()

    def command(self, name: str, s: str, i: int, f: dict) -> int:
        styles = {"textbf": {"b": True}, "bfseries": {"b": True}, "texttt": {"mono": True},
                  "textsubscript": {"vert": "subscript"}, "textsuperscript": {"vert": "superscript"}}
        sizes = {"small": 10, "footnotesize": 9, "normalsize": BODY_PT, "large": 12, "Large": 14.4, "Huge": 24.88}
        if name in styles:
            raw, i = group_at(s, i)
            self.write(raw, {**f, **styles[name]})
        elif name in {"emph", "textit"}:
            raw, i = group_at(s, i)
            self.write(raw, {**f, "i": not f.get("i")})
        elif name in sizes:
            f["size"] = sizes[name]
        elif name == "color":
            _, i = group_at(s, i)
        elif name in {"ref", "eqref"}:
            raw, i = group_at(s, i)
            num = LABELS.get(raw, "??")
            self.target.append(w_run(f"({num})" if name == "eqref" else num, f))
        elif name == "url":
            raw, i = group_at(s, i)
            self.hyperlink(raw, f)
        elif name == "texorpdfstring":
            raw, i = group_at(s, i)
            _, i = group_at(s, i)
            self.write(raw, dict(f))
        elif name == "label":
            _, i = group_at(s, i)
        elif name == "today":
            d = dt.date.today()
            self.target.append(w_run(f"{d.day} de {MESES[d.month - 1]} de {d.year}", f))
        elif name in {"ldots", "dots"}:
            self.target.append(w_run("…", f))
        return i

    def hyperlink(self, url: str, f: dict):
        rid = self.p.part.relate_to(url, RT.HYPERLINK, is_external=True)
        h = m_el("w:hyperlink", **{"r:id": rid})
        shown = re.sub(r"([/?=&_.-])", "\\1\u200b", url)  # permite cortar la URL al final de línea
        h.append(w_run(shown, {**f, "mono": True}))
        self.target.append(h)


def math_only_to_display(paragraph, jc: str = "left"):
    p = paragraph._p
    has_text = any((r.text or "").strip() for r in p.iter(qn("w:t")))
    maths = [el for el in p if el.tag == qn("m:oMath")]
    if has_text or not maths:
        return
    for o in maths:
        para = m_el("m:oMathPara")
        ppr = m_el("m:oMathParaPr")
        ppr.append(m_el("m:jc", **{"m:val": jc}))
        o.addprevious(para)
        para.extend([ppr, o])


def _br():
    r = OxmlElement("w:r")
    r.append(OxmlElement("w:br"))
    return r


def base_fmt(size: float = BODY_PT, **kw) -> dict:
    return {"size": size, **kw}


# ════════════════════════════════════════ análisis por bloques ════════════════════════════════════════

BLOCK_RE = re.compile(
    r"\n[ \t]*\n"
    r"|\\begin\{(?P<env>\w+)\}"
    r"|\\(?P<sec>section|subsection|paragraph)(?P<star>\*?)\{"
    r"|\\(?P<boxed>recuadro|refitem)\{"
    r"|\\(?P<skip2>addcontentsline)\{"
    r"|\\setlength\{"
    r"|\\newcommand\{\\refitem\}\[1\]\{"
    r"|\\(?P<flag>appendix|tableofcontents|newpage|begingroup|endgroup)\b"
    r"|\\label\{(?P<label>[^}]*)\}"
)


def env_body(s: str, start: int, env: str) -> tuple[str, int]:
    """Cuerpo de \\begin{env}…\\end{env}; `start` apunta justo tras \\begin{env}."""
    depth, i = 1, start
    pat = re.compile(r"\\(begin|end)\{" + re.escape(env) + r"\}")
    while True:
        m = pat.search(s, i)
        depth += 1 if m.group(1) == "begin" else -1
        if depth == 0:
            return s[start:m.start()], m.end()
        i = m.end()


def parse_blocks(s: str) -> list[dict]:
    blocks: list[dict] = []
    buf: list[str] = []
    state = {"new": True, "buf_new": True, "runin": None}

    def flush():
        text = "".join(buf).strip()
        buf.clear()
        if plain_len(text) or state["runin"]:
            blocks.append({"t": "par", "text": text, "indent": state["buf_new"], "runin": state["runin"]})
            state["runin"] = None

    def add_text(t: str):
        if not buf and t.strip():
            state["buf_new"] = state["new"]
        if buf or t.strip():
            buf.append(t)

    i = 0
    while i < len(s):
        m = BLOCK_RE.search(s, i)
        if not m:
            add_text(s[i:])
            break
        add_text(s[i:m.start()])
        i = m.end()
        tok = m.group(0)
        if tok.strip() == "":
            flush()
            state["new"] = True
        elif m.group("env"):
            env = m.group("env")
            body, i = env_body(s, i, env)
            flush()
            if env in {"itemize", "enumerate"}:
                opts = ""
                if body.lstrip().startswith("["):
                    k = body.index("[")
                    depth, j = 0, k
                    while True:
                        depth += {"[": 1, "]": -1}.get(body[j], 0)
                        j += 1
                        if depth == 0:
                            break
                    opts, body = body[k + 1:j - 1], body[j:]
                items = [parse_blocks(it) for it in re.split(r"\\item\b", body)[1:]]
                blocks.append({"t": "list", "kind": env, "opts": opts, "items": items})
            elif env == "table":
                blocks.append(parse_table_env(body))
            elif env == "longtable":
                blocks.append(parse_longtable(body))
            elif env == "figure":
                blocks.append(parse_figure(body))
            else:
                blocks.append({"t": env, "body": body})
            state["new"] = False
        elif m.group("sec"):
            title, i = group_at(s, i - 1)
            flush()
            if m.group("sec") == "paragraph":
                state["runin"] = title
                state["new"] = False
            else:
                blocks.append({"t": m.group("sec"), "star": bool(m.group("star")), "title": title})
                state["new"] = True
        elif m.group("boxed"):
            raw, i = group_at(s, i - 1)
            flush()
            blocks.append({"t": m.group("boxed"), "body": raw})
            state["new"] = False
        elif m.group("skip2"):
            i -= 1
            for _k in range(3):
                _raw, i = group_at(s, i)
        elif tok.startswith("\\setlength"):
            _, i = group_at(s, i - 1)
            _, i = group_at(s, i)
        elif tok.startswith("\\newcommand"):
            _, i = group_at(s, i - 1)
        elif m.group("flag"):
            flush()
            blocks.append({"t": m.group("flag")})
        elif m.group("label"):
            for b in reversed(blocks):
                if b["t"] in {"section", "subsection"}:
                    b["label"] = m.group("label")
                    break
    flush()
    return blocks


def parse_table_env(body: str) -> dict:
    cap_i = body.index("\\caption{")
    caption, _ = group_at(body, cap_i + len("\\caption"))
    label = re.search(r"\\label\{([^}]*)\}", body)
    m = re.search(r"\\begin\{(tabularx|tabular)\}", body)
    env = m.group(1)
    j = m.end()
    if env == "tabularx":
        _, j = group_at(body, j)
    spec, j = group_at(body, j)
    tab_body, after = env_body(body, j, env)
    note = re.search(r"\\begin\{minipage\}\{[^}]*\}(.*?)\\end\{minipage\}", body[after:], re.S)
    return {"t": "table", "raw": body, "caption": caption, "label": label.group(1) if label else None,
            "env": env, "spec": spec, "body": tab_body, "note": note.group(1) if note else None}


def parse_longtable(body: str) -> dict:
    """longtable: {spec} \\caption{…}\\label{…}\\\\ cabecera \\endfirsthead (cabecera repetida) \\endhead … \\endfoot filas."""
    spec, j = group_at(body, 0)
    rest = body[j:]
    caption, label = None, None
    k = rest.find("\\caption{")
    if k >= 0:
        caption, k2 = group_at(rest, k + len("\\caption"))
        lab = re.match(r"\s*\\label\{([^}]*)\}", rest[k2:])
        if lab:
            label = lab.group(1)
            k2 += lab.end()
        k2 = rest.index("\\\\", k2) + 2
        rest = rest[:k] + rest[k2:]
    head, _, rest = rest.partition("\\endfirsthead")
    if "\\endhead" in rest:
        rest = rest.split("\\endhead", 1)[1]
    rest = re.sub(r"\\bottomrule\s*\\endfoot", "", rest)
    n_head = len(parse_rows(head))
    return {"t": "table", "raw": body, "caption": caption, "label": label, "env": "longtable", "spec": spec,
            "body": head + rest + "\\\\ \\bottomrule", "note": None, "n_head": n_head}


def parse_figure(body: str) -> dict:
    img = re.search(r"\\includegraphics(?:\[width=([0-9.]*)\\linewidth\])?\{([^}]*)\}", body)
    caption, _ = group_at(body, body.index("\\caption{") + len("\\caption"))
    label = re.search(r"\\label\{([^}]*)\}", body)
    return {"t": "figure", "file": img.group(2), "width": float(img.group(1) or 1.0), "caption": caption,
            "label": label.group(1) if label else None}


def inline_inputs(tex: str, base: Path) -> str:
    """Resuelve \\input{…} recursivamente (como LaTeX, relativo a la carpeta del documento)."""
    def rep(m):
        f = base / (m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex")
        return inline_inputs(strip_comments(f.read_text(encoding="utf-8")), base)
    return re.sub(r"\\input\{([^}]*)\}", rep, tex)


def preprocess(tex: str) -> str:
    """Construcciones de las tablas generadas que el resto del parser no necesita conocer."""
    tex = re.sub(r"\{\\small(?:\\setlength\{\\tabcolsep\}\{[^}]*\})?\s*\n(\\begin\{longtable\})", r"\1", tex)
    tex = re.sub(r"(\\end\{longtable\})\s*\n\}", r"\1", tex)
    tex = re.sub(r"\\begin\{tabular\}\[b\]\{@\{\}r@\{\}\}(.*?)\\end\{tabular\}",
                 lambda m: m.group(1).replace("\\\\", " "), tex)
    tex = tex.replace("\\nopagebreak", "")
    tex = re.sub(r"\\addlinespace(?:\[[^\]]*\])?", "", tex)
    tex = re.sub(r"\\allowbreak\s*", "", tex)
    return tex


# ════════════════════════════════════════ numeración (pre-pase) ════════════════════════════════════════

def number_blocks(blocks: list[dict], st: dict | None = None):
    st = st if st is not None else {"sec": 0, "sub": 0, "eq": 0, "tab": 0, "app": False}
    for b in blocks:
        t = b["t"]
        if t == "appendix":
            st.update(app=True, sec=0)
        elif t == "section" and not b["star"]:
            st["sec"] += 1
            st["sub"] = 0
            b["num"] = chr(64 + st["sec"]) if st["app"] else str(st["sec"])
        elif t == "subsection" and not b["star"]:
            st["sub"] += 1
            sec = chr(64 + st["sec"]) if st["app"] else str(st["sec"])
            b["num"] = f"{sec}.{st['sub']}"
        elif t == "equation":
            st["eq"] += 1
            b["num"] = str(st["eq"])
            lab = re.search(r"\\label\{([^}]*)\}", b["body"])
            if lab:
                LABELS[lab.group(1)] = b["num"]
        elif t == "align":
            b["nums"] = []
            for row in split_top(b["body"], "\\\\"):
                if not row.strip():
                    continue
                st["eq"] += 1
                b["nums"].append(str(st["eq"]))
                lab = re.search(r"\\label\{([^}]*)\}", row)
                if lab:
                    LABELS[lab.group(1)] = str(st["eq"])
        elif t == "table":
            st["tab"] += 1
            b["num"] = str(st["tab"])
        elif t == "figure":
            st["fig"] = st.get("fig", 0) + 1
            b["num"] = str(st["fig"])
        elif t == "list":
            for item in b["items"]:
                number_blocks(item, st)
        if b.get("label") and "num" in b:
            LABELS[b["label"]] = b["num"]


# ════════════════════════════════════════ documento y estilos ════════════════════════════════════════

def set_rfonts(rpr, font: str):
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for att in list(rf.attrib):
        del rf.attrib[att]
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), font)


def style_par(doc, name, *, size=BODY_PT, bold=False, italic=False, color=None, before=0, after=0,
              align=None, keep_next=False, base="Normal", outline=None):
    try:
        st = doc.styles[name]
    except KeyError:
        st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = doc.styles[base]
    st.font.size = Pt(size)
    st.font.bold = bold
    st.font.italic = italic
    st.font.color.rgb = RGBColor.from_string(color or "000000")
    set_rfonts(st.element.get_or_add_rPr(), SERIF)
    pf = st.paragraph_format
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    pf.keep_with_next = keep_next
    pf.first_line_indent = Cm(0)
    if align is not None:
        pf.alignment = align
    ppr = st.element.get_or_add_pPr()
    for old in ppr.findall(qn("w:outlineLvl")):
        ppr.remove(old)
    if outline is not None:
        put(ppr, m_el("w:outlineLvl", **{"w:val": str(outline)}))
    return st


def configure(doc: Document):
    # fuentes por defecto (fuera las fuentes de tema) e idioma español para la división en sílabas
    rpr_default = doc.styles.element.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
    set_rfonts(rpr_default, SERIF)
    lang = rpr_default.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        rpr_default.append(lang)
    lang.set(qn("w:val"), "es-CO")
    lang.set(qn("w:eastAsia"), "es-CO")
    settings = doc.settings.element
    settings.find(qn("w:defaultTabStop")).addnext(OxmlElement("w:autoHyphenation"))

    normal = style_par(doc, "Normal", align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    normal.paragraph_format.line_spacing = 1.0
    normal.paragraph_format.widow_control = True

    style_par(doc, "Heading 1", size=14.4, bold=True, color=AZUL, before=18, after=8, keep_next=True,
              align=WD_ALIGN_PARAGRAPH.LEFT, outline=0)
    style_par(doc, "Heading 2", size=12, bold=True, color=AZUL, before=12, after=6, keep_next=True,
              align=WD_ALIGN_PARAGRAPH.LEFT, outline=1)
    style_par(doc, "Subtitulo sin numero", size=12, bold=True, color=AZUL, before=12, after=6,
              keep_next=True, align=WD_ALIGN_PARAGRAPH.LEFT)
    style_par(doc, "Titulo indice", size=14.4, bold=True, color=AZUL, before=0, after=18,
              align=WD_ALIGN_PARAGRAPH.LEFT)
    style_par(doc, "Caption", size=10, before=6, after=6, keep_next=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    style_par(doc, "Codigo", size=9.5, before=0, after=0, align=WD_ALIGN_PARAGRAPH.LEFT)
    set_rfonts(doc.styles["Codigo"].element.get_or_add_rPr(), MONO)
    style_par(doc, "Referencia", size=10, before=0, after=4, align=WD_ALIGN_PARAGRAPH.LEFT)
    ref = doc.styles["Referencia"].paragraph_format
    ref.left_indent, ref.first_line_indent = Pt(15), Pt(-15)
    toc1 = style_par(doc, "toc 1", bold=True, before=8, after=0, align=WD_ALIGN_PARAGRAPH.LEFT)
    toc2 = style_par(doc, "toc 2", before=0, after=0, align=WD_ALIGN_PARAGRAPH.LEFT)
    toc2.paragraph_format.left_indent = Cm(0.4)
    toc1.element.set(qn("w:styleId"), "TOC1")
    toc2.element.set(qn("w:styleId"), "TOC2")
    for st in (toc1, toc2):
        st.paragraph_format.tab_stops.add_tab_stop(
            Cm(16), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS if st is toc2 else WD_TAB_LEADER.SPACES)
    for name in ("Header", "Footer"):
        st = style_par(doc, name, size=10, align=WD_ALIGN_PARAGRAPH.LEFT)
        tabs = st.element.get_or_add_pPr().find(qn("w:tabs"))
        if tabs is not None:
            tabs.getparent().remove(tabs)

    # numeración automática de títulos: 1. / 1.1 y apéndice A.
    numbering = doc.part.numbering_part.element
    abstracts = f"""
    <w:abstractNum {nsdecls('w')} w:abstractNumId="90">
      <w:multiLevelType w:val="multilevel"/>
      <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:pStyle w:val="Heading1"/>
        <w:suff w:val="space"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>
        <w:pPr><w:ind w:left="0" w:firstLine="0"/></w:pPr></w:lvl>
      <w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:pStyle w:val="Heading2"/>
        <w:suff w:val="space"/><w:lvlText w:val="%1.%2"/><w:lvlJc w:val="left"/>
        <w:pPr><w:ind w:left="0" w:firstLine="0"/></w:pPr></w:lvl>
    </w:abstractNum>"""
    appendix = f"""
    <w:abstractNum {nsdecls('w')} w:abstractNumId="91">
      <w:multiLevelType w:val="multilevel"/>
      <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="upperLetter"/>
        <w:suff w:val="space"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>
        <w:pPr><w:ind w:left="0" w:firstLine="0"/></w:pPr></w:lvl>
    </w:abstractNum>"""
    first_num = numbering.find(qn("w:num"))
    for xml in (abstracts, appendix):
        el = parse_xml(xml)
        if first_num is not None:
            first_num.addprevious(el)
        else:
            numbering.append(el)
    numbering.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="90"><w:abstractNumId w:val="90"/></w:num>'))
    numbering.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="91"><w:abstractNumId w:val="91"/></w:num>'))
    for name, lvl in (("Heading 1", 0), ("Heading 2", 1)):
        ppr = doc.styles[name].element.get_or_add_pPr()
        put(ppr, parse_xml(f'<w:numPr {nsdecls("w")}><w:ilvl w:val="{lvl}"/><w:numId w:val="90"/></w:numPr>'))

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2.5)
    sec.header_distance, sec.footer_distance = Cm(1.4), Cm(1.3)
    sec.different_first_page_header_footer = True
    put(sec._sectPr, m_el("w:pgNumType", **{"w:start": "0"}))  # la portada es la 0: el índice queda en la 1

    hp = sec.header.paragraphs[0]
    hp.paragraph_format.tab_stops.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
    hp._p.append(w_run(CFG["header"][0], base_fmt(10, color=GRIS)))
    tab = OxmlElement("w:r")
    tab.append(OxmlElement("w:tab"))
    hp._p.append(tab)
    hp._p.append(w_run(CFG["header"][1], base_fmt(10, color=GRIS)))
    bottom_border(hp, "000000", 3, space=3)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(fp, "PAGE", "1", base_fmt(10))


_num_counter = [100]


def new_list_num(doc, kind: str) -> int:
    """Crea una lista (viñeta, número o «P1.») que empieza en 1."""
    _num_counter[0] += 1
    nid = _num_counter[0]
    if kind == "itemize":
        lvl = ('<w:numFmt w:val="bullet"/><w:lvlText w:val="\u25aa"/>'
               '<w:rPr><w:rFonts w:ascii="Cambria" w:hAnsi="Cambria"/></w:rPr>')
    elif kind == "P":
        lvl = '<w:numFmt w:val="decimal"/><w:lvlText w:val="P%1."/><w:rPr><w:b/></w:rPr>'
    else:
        lvl = '<w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/>'
    left, hang = (624, 624) if kind == "P" else (LIST_LEFT, 340 if kind == "enumerate" else 283)
    numbering = doc.part.numbering_part.element
    absx = parse_xml(
        f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{nid}"><w:multiLevelType w:val="singleLevel"/>'
        f'<w:lvl w:ilvl="0"><w:start w:val="1"/>{lvl.split("<w:rPr>")[0]}<w:lvlJc w:val="left"/>'
        f'<w:pPr><w:ind w:left="{left}" w:hanging="{hang}"/></w:pPr>'
        f'{"<w:rPr>" + lvl.split("<w:rPr>")[1] if "<w:rPr>" in lvl else ""}</w:lvl></w:abstractNum>')
    numbering.find(qn("w:num")).addprevious(absx)
    numbering.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="{nid}"><w:abstractNumId w:val="{nid}"/></w:num>'))
    return nid, left


def set_numpr(paragraph, num_id: int, ilvl: int = 0):
    ppr = paragraph._p.get_or_add_pPr()
    put(ppr, parse_xml(f'<w:numPr {nsdecls("w")}><w:ilvl w:val="{ilvl}"/><w:numId w:val="{num_id}"/></w:numPr>'))


def bottom_border(paragraph, color: str, size: int, space: int = 1):
    ppr = paragraph._p.get_or_add_pPr()
    put(ppr, parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="{size}" '
                         f'w:space="{space}" w:color="{color}"/></w:pBdr>'))


def add_field(paragraph, instr: str, cached: str, f: dict):
    fld = m_el("w:fldSimple", **{"w:instr": f" {instr} "})
    fld.append(w_run(cached, f))
    paragraph._p.append(fld)


# ════════════════════════════════════════ tablas ════════════════════════════════════════

def parse_spec(spec: str) -> list[dict]:
    cols = []
    for m in re.finditer(r"@\{\}|>\{[^{}]*\}|p\{([^}]*)\}|S\[[^\]]*\]|[lcrLX]", spec):
        tok = m.group(0)
        if tok.startswith("@") or tok.startswith(">"):
            continue
        if tok.startswith("p"):
            cols.append({"k": "p", "cm": float(m.group(1).replace("cm", ""))})
        elif tok.startswith("S"):
            cols.append({"k": "S"})
        else:
            cols.append({"k": "L" if tok in "LX" else tok})
    return cols


def parse_rows(body: str) -> list[dict]:
    rows: list[dict] = []
    pending_top = False
    for chunk in split_top(body, "\\\\"):
        chunk = re.sub(r"^\*?\s*\[[^\]]*\]", "", chunk.lstrip()) if chunk.lstrip().startswith(("*", "[")) else chunk
        chunk = chunk[1:] if chunk.startswith("*") else chunk
        while True:
            chunk = chunk.lstrip()
            m = re.match(r"\\(toprule|midrule|bottomrule)|\\cmidrule(?:\([a-z]*\))?\{(\d+)-(\d+)\}", chunk)
            if not m:
                break
            if m.group(1) == "toprule":
                pending_top = True
            elif m.group(1) in {"midrule", "bottomrule"}:
                rows[-1]["rule"] = m.group(1)
            else:
                rows[-1].setdefault("cmid", []).append((int(m.group(2)), int(m.group(3))))
            chunk = chunk[m.end():]
        if not chunk.strip():
            continue
        cells = []
        for raw in split_top(chunk, "&"):
            mc = re.match(r"\s*\\multicolumn\{(\d+)\}\{((?:[^{}]|\{\})*)\}\{(.*)\}\s*$", raw, re.S)
            if mc:
                al = re.sub(r"@\{\}", "", mc.group(2)).strip()[-1:] or "l"
                cells.append({"text": mc.group(3), "span": int(mc.group(1)), "align": al})
            else:
                cells.append({"text": raw.strip(), "span": 1, "align": None})
        rows.append({"cells": cells, "top": pending_top})
        pending_top = False
    return rows


def siunitx(text: str) -> str | None:
    """Número de una columna S: coma decimal y espacio fino de millares (≥ 4 cifras)."""
    m = re.fullmatch(r"\s*(-?)(\d+)(?:\.(\d+))?\s*", text)
    if not m:
        return None
    ent = m.group(2)
    if len(ent) >= 4:
        ent = re.sub(r"(?<=\d)(?=(\d{3})+$)", "\u2009", ent)
    return m.group(1) + ent + ("," + m.group(3) if m.group(3) else "")


def cell_borders(cell, **edges):
    tcpr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for edge, sz in edges.items():
        b.append(m_el(f"w:{edge}", **{"w:val": "single", "w:sz": str(sz), "w:space": "0", "w:color": "000000"}))
    put(tcpr, b)


def cell_shading(cell, fill: str):
    put(cell._tc.get_or_add_tcPr(), m_el("w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": fill}))


def no_table_borders(table):
    tblpr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b.append(m_el(f"w:{edge}", **{"w:val": "nil"}))
    put(tblpr, b)


def table_margins(table, lr: int = 85, tb: int = 0):
    tblpr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for edge, v in (("top", tb), ("left", lr), ("bottom", tb), ("right", lr)):
        mar.append(m_el(f"w:{edge}", **{"w:w": str(v), "w:type": "dxa"}))
    put(tblpr, mar)


def fixed_table(doc_or_cell, n_rows: int, widths: list, indent: int = 0, center: bool = False):
    t = doc_or_cell.add_table(rows=n_rows, cols=len(widths))
    t.autofit = False
    t.alignment = WD_TABLE_ALIGNMENT.CENTER if center else WD_TABLE_ALIGNMENT.LEFT
    tblpr = t._tbl.tblPr
    auto = any(w is None for w in widths)
    if auto:
        put(tblpr, m_el("w:tblW", **{"w:w": "0", "w:type": "auto"}))
        put(tblpr, m_el("w:tblLayout", **{"w:type": "autofit"}))
    else:
        put(tblpr, m_el("w:tblW", **{"w:w": str(sum(widths)), "w:type": "dxa"}))
        put(tblpr, m_el("w:tblLayout", **{"w:type": "fixed"}))
    if indent:
        put(tblpr, m_el("w:tblInd", **{"w:w": str(indent), "w:type": "dxa"}))
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(w or 1000))
    for row in t.rows:
        for c, w in zip(row.cells, widths):
            if w is None:
                put(c._tc.get_or_add_tcPr(), m_el("w:tcW", **{"w:w": "0", "w:type": "auto"}))
            else:
                c.width = w * 635  # twips → EMU
    no_table_borders(t)
    return t


def render_table(doc, rows: list[dict], cols: list[dict], *, size: float, booktabs: bool,
                 natural: bool, colsep: int = 113, total: int = TEXT_W, center: bool = True):
    char_w = size * 10.5  # twips por carácter, promedio en Cambria
    widths = []
    for k, col in enumerate(cols):
        if natural and col["k"] != "p":
            widths.append(None)
        elif col["k"] == "p":
            widths.append(int(col["cm"] * 567) + 2 * colsep)
        elif col["k"] == "L":
            widths.append(None)
        else:
            texts = []
            for r in rows:
                pos = 0
                for c in r["cells"]:
                    if pos == k and c["span"] == 1:
                        texts.append(c["text"])
                    pos += c["span"]
            widths.append(int(max([plain_len(t) for t in texts] or [4]) * char_w) + 2 * colsep + 30)
    if not natural:
        fixed = sum(w for w in widths if w)
        n_flex = widths.count(None)
        widths = [w or (total - fixed) // max(n_flex, 1) for w in widths]
        if not n_flex:
            widths = [int(w * total / fixed) for w in widths]
    t = fixed_table(doc, len(rows), widths, center=center and natural)
    table_margins(t, colsep)
    first_body = next((i + 1 for i, r in enumerate(rows) if r.get("rule") == "midrule"), 0)
    for ri, r in enumerate(rows):
        tr = t.rows[ri]
        tr._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if ri < first_body:
            tr._tr.get_or_add_trPr().append(m_el("w:tblHeader", **{"w:val": "true"}))
        pos = 0
        for c in r["cells"]:
            cell = tr.cells[pos]
            if c["span"] > 1:
                cell = cell.merge(tr.cells[pos + c["span"] - 1])
            col = cols[pos]
            txt = c["text"]
            a = c["align"] or col["k"]
            align = {"c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT}.get(a, WD_ALIGN_PARAGRAPH.LEFT)
            if col["k"] == "S" and c["span"] == 1:
                num = siunitx(txt)
                if num is not None:
                    txt, align = num, WD_ALIGN_PARAGRAPH.RIGHT
                else:
                    align = WD_ALIGN_PARAGRAPH.CENTER
            p = cell.paragraphs[0]
            p.alignment = align
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(1.5)
            p.paragraph_format.first_line_indent = 0
            if ri < len(rows) - 1:
                p.paragraph_format.keep_with_next = True
            Inline(p).write(txt, base_fmt(size))
            math_only_to_display(p, {WD_ALIGN_PARAGRAPH.CENTER: "center",
                                     WD_ALIGN_PARAGRAPH.RIGHT: "right"}.get(align, "left"))
            put(p._p.get_or_add_pPr(), OxmlElement("w:suppressAutoHyphens"))
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            if booktabs:
                edges = {}
                if r.get("top"):
                    edges["top"] = 8
                if r.get("rule") == "midrule":
                    edges["bottom"] = 5
                if r.get("rule") == "bottomrule":
                    edges["bottom"] = 8
                for a, b in r.get("cmid", []):
                    if a <= pos + 1 <= b:
                        edges["bottom"] = 4
                if edges:
                    cell_borders(cell, **edges)
            pos += c["span"]
    return t


# ════════════════════════════════════════ renderizado de bloques ════════════════════════════════════════

class Renderer:
    def __init__(self, doc: Document):
        self.doc = doc
        self.refs_mode = False
        self.appendix = False

    def par(self, style: str | None = None):
        p = self.doc.add_paragraph(style=style)
        return p

    def render(self, blocks: list[dict], indent: int = 0, list_ctx=None):
        prev = None
        for b in blocks:
            getattr(self, "r_" + b["t"])(b, indent, list_ctx, prev)
            if list_ctx is not None and b["t"] == "par":
                list_ctx = None  # sólo el primer párrafo del ítem lleva viñeta
            prev = b

    # ── párrafos ──
    def r_par(self, b, indent, list_ctx, prev):
        p = self.par()
        pf = p.paragraph_format
        size = 10 if self.refs_mode else BODY_PT
        if list_ctx is not None:
            set_numpr(p, list_ctx[0])
            pf.space_before = Pt(list_ctx[2])
            pf.space_after = Pt(2)
        elif indent:
            pf.left_indent = indent * 635
            pf.space_after = Pt(2)
        elif b["runin"]:
            pf.space_before = Pt(9)
        elif b["indent"]:
            pf.first_line_indent = PARINDENT * 635
        ins = Inline(p)
        if b["runin"]:
            ins.write(b["runin"], base_fmt(size, b=True))
            p._p.append(w_run("\u2003", base_fmt(size)))
        ins.write(b["text"], base_fmt(size))

    def r_section(self, b, *_):
        if b["star"]:
            p = self.par("Heading 1")
            set_numpr(p, 0)
            self.refs_mode = b["title"] == "Referencias"
        else:
            p = self.par("Heading 1")
            if self.appendix:
                set_numpr(p, 91)
            self.refs_mode = False
        Inline(p).write(b["title"], base_fmt(14.4))

    def r_subsection(self, b, *_):
        p = self.par("Subtitulo sin numero" if b["star"] else "Heading 2")
        Inline(p).write(b["title"], base_fmt(12))

    def r_refitem(self, b, *_):
        p = self.par("Referencia")
        Inline(p).write(b["body"], base_fmt(10))

    def r_recuadro(self, b, *_):
        t = fixed_table(self.doc, 1, [TEXT_W])
        table_margins(t, 113, 85)
        cell = t.rows[0].cells[0]
        cell_shading(cell, FONDO)
        p = cell.paragraphs[0]
        p.paragraph_format.first_line_indent = 0
        if "\\\\" in b["body"]:          # con saltos de línea manuales, justificar estira las líneas cortas
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        Inline(p).write(b["body"], base_fmt(BODY_PT))
        self.spacer(4)

    def spacer(self, pt: float):
        p = self.par()
        pf = p.paragraph_format
        pf.space_before = pf.space_after = 0
        pf.line_spacing = Pt(pt)

    # ── ecuaciones ──
    def eq_table(self, rows: list[list], widths: list[int], indent: int):
        t = fixed_table(self.doc, len(rows), widths, indent=indent)
        table_margins(t, 40)
        for ri, row in enumerate(rows):
            t.rows[ri]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for ci, (kind, content, jc) in enumerate(row):
                cell = t.rows[ri].cells[ci]
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                p.paragraph_format.first_line_indent = 0
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(3)
                if kind == "math":
                    for k, line in enumerate(content if isinstance(content, list) else [content]):
                        if k:
                            p = cell.add_paragraph()
                            p.paragraph_format.first_line_indent = 0
                            p.paragraph_format.space_after = Pt(3)
                        p._p.append(math_element(line, display=True, size=BODY_PT, jc=jc))
                elif kind == "num":
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    p._p.append(w_run(f"({content})", base_fmt()))
                elif kind == "text":
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    Inline(p).write(content, base_fmt())

    def r_equation(self, b, indent, *_):
        w = TEXT_W - indent
        side = 800
        body = re.sub(r"\\label\{[^}]*\}", "", b["body"])
        parts = split_top(body, "\\qquad")
        if plain_len(body) > LONG_EQ and len(parts) > 1:
            body = ["\\qquad".join(parts[:-1]), parts[-1]]
        self.eq_table([[("text", "", None), ("math", body, "center"), ("num", b["num"], None)]],
                      [side, w - 2 * side, side], indent)

    def r_align(self, b, indent, *_):
        rows = []
        for row, num in zip([r for r in split_top(b["body"], "\\\\") if r.strip()], b["nums"]):
            row = re.sub(r"^\s*\[[^\]]*\]", "", re.sub(r"\\label\{[^}]*\}", "", row))
            parts = split_top(row, "&")
            lhs, rhs = parts[0], parts[1]
            desc = parts[3] if len(parts) > 3 else ""
            desc = re.sub(r"^\s*\\text\{(.*)\}\s*$", r"\1", desc.strip(), flags=re.S)
            rows.append([("math", lhs, "right"), ("math", rhs, "left"), ("text", desc, None), ("num", num, None)])
        self.eq_table(rows, [1000, 3300, 4172, 600], indent)

    # ── listas, tablas, otros ──
    def r_list(self, b, indent, *_):
        kind = "P" if "P\\arabic" in b["opts"] else b["kind"]
        nid, left = new_list_num(self.doc, kind)
        for k, item in enumerate(b["items"]):
            self.render(item, indent=left, list_ctx=(nid, left, 4 if k == 0 else 2))
        self.spacer(3)

    def r_table(self, b, *_):
        cap = self.par("Caption")
        f = base_fmt(10, b=True, color=AZUL)
        cap._p.append(w_run("Tabla ", f))
        add_field(cap, "SEQ Tabla \\* ARABIC", b["num"], f)
        cap._p.append(w_run(": ", f))
        Inline(cap).write(b["caption"], base_fmt(10))
        colsep = 85 if "tabcolsep" in b["raw"] or b["env"] == "longtable" else 113
        long_ = b["env"] == "longtable"
        t = render_table(self.doc, parse_rows(b["body"]), parse_spec(b["spec"]), size=9.5 if long_ else 10, booktabs=True,
                         natural=b["env"] in {"tabular", "longtable"}, colsep=colsep)
        if long_:
            # la cabecera se repite en cada página, como en el PDF; las filas no se parten entre páginas
            for k, row in enumerate(t.rows):
                trpr = row._tr.get_or_add_trPr()
                if k < b.get("n_head", 1):
                    trpr.append(OxmlElement("w:tblHeader"))
                else:
                    # una tabla larga sí puede cortarse entre filas (salvo tras el título de cada país)
                    head_pais = row.cells[0]._tc.grid_span > 1
                    for c_ in row.cells:
                        for p_ in c_.paragraphs:
                            p_.paragraph_format.keep_with_next = bool(head_pais)
                trpr.append(OxmlElement("w:cantSplit"))
        if b["note"]:
            p = self.par()
            p.paragraph_format.space_before = Pt(4)
            Inline(p).write(b["note"].strip(), base_fmt(9))
        self.spacer(6)

    def r_figure(self, b, *_):
        """Figura: el PDF vectorial de matplotlib se rasteriza a 300 ppp (Word no inserta PDF); leyenda debajo."""
        import subprocess
        import tempfile
        src = SOURCE.parent / "figuras" / (b["file"] + ".pdf")
        tmp = Path(tempfile.gettempdir()) / "mip_docx_figs"
        tmp.mkdir(exist_ok=True)
        png = tmp / b["file"]
        subprocess.run(["pdftoppm", "-png", "-r", "300", "-singlefile", str(src), str(png)], check=True)
        p = self.par()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = 0
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(png) + ".png", width=Cm(16.0 * b["width"]))
        cap = self.par("Caption")
        cap.paragraph_format.space_after = Pt(10)
        f = base_fmt(10, b=True, color=AZUL)
        cap._p.append(w_run("Figura ", f))
        add_field(cap, "SEQ Figura \\* ARABIC", b["num"], f)
        cap._p.append(w_run(": ", f))
        Inline(cap).write(b["caption"], base_fmt(10))

    def r_verbatim(self, b, *_):
        lines = b["body"].strip("\n").splitlines()
        for k, line in enumerate(lines):
            p = self.par("Codigo")
            if k == 0:
                p.paragraph_format.space_before = Pt(4)
            if k == len(lines) - 1:
                p.paragraph_format.space_after = Pt(4)
            p._p.append(w_run(line, base_fmt(9.5)))

    def r_appendix(self, *_):
        self.appendix = True

    def r_tableofcontents(self, *_):
        p = self.par("Titulo indice")
        p.paragraph_format.page_break_before = True
        p._p.append(w_run("Índice", base_fmt(14.4, b=True, color=AZUL)))
        toc = self.par()
        fld = m_el("w:fldSimple", **{"w:instr": ' TOC \\o "1-2" \\h \\z \\u '})
        fld.append(w_run("Actualice el índice (clic derecho → Actualizar campo).", base_fmt()))
        toc._p.append(fld)

    def r_newpage(self, *_):
        p = self.par()
        p.add_run().add_break(WD_BREAK.PAGE)

    def r_begingroup(self, *_):
        pass

    def r_endgroup(self, *_):
        self.refs_mode = False


def render_cover(doc: Document, titlepage: str):
    def line(text, size, *, bold=False, color=None, before=0, after=0):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(before), Pt(after)
        Inline(p).write(text, base_fmt(size, b=bold, color=color))
        return p

    rule = line("", BODY_PT, before=85, after=17)
    bottom_border(rule, AZUL, 10)
    t = line(CFG["titulo"], 24.88, bold=True, color=AZUL, after=14)
    t.paragraph_format.line_spacing = 1.0
    line(CFG["sub"], 14.4, after=0)
    rule = line("", BODY_PT, after=34)
    bottom_border(rule, AZUL, 10)
    line(CFG["tipo"], 12, bold=True, after=8)
    line(CFG["desc"], 12)
    gap = line("", BODY_PT, before=0)
    gap.paragraph_format.space_before = Pt(CFG["gap"])  # \vfill: lleva la ficha al pie de la portada
    m = re.search(r"\\begin\{tabular\}\{(.*?)\}\n(.*?)\\end\{tabular\}", titlepage, re.S)
    render_table(doc, parse_rows(m.group(2)), parse_spec(m.group(1)), size=BODY_PT,
                 booktabs=False, natural=True, colsep=85, center=False)


def build():
    tex = preprocess(inline_inputs(strip_comments(SOURCE.read_text(encoding="utf-8")), SOURCE.parent))
    body = tex.split("\\begin{document}", 1)[1].split("\\end{document}", 1)[0]
    titlepage, body = re.split(r"\\end\{titlepage\}", body.split("\\begin{titlepage}", 1)[1], maxsplit=1)
    blocks = parse_blocks(body)
    number_blocks(blocks)

    doc = Document()
    configure(doc)
    # el documento nuevo trae un párrafo vacío: se usa para la portada
    for p in doc.paragraphs:
        doc.element.body.remove(p._p)
    render_cover(doc, titlepage)
    Renderer(doc).render(blocks)
    doc.core_properties.title = CFG["doc_title"]
    doc.core_properties.author = "Equipo del proyecto MIP"
    doc.save(OUTPUT)
    print(f"escrito {OUTPUT.relative_to(ROOT)}")
    word_finish(OUTPUT)


WORD_PS = r"""
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open('%s')
    $t1 = $doc.Styles.Item(-20); $t1.Font.Bold = $true; $t1.ParagraphFormat.SpaceBefore = 8
    $t2 = $doc.Styles.Item(-21); $t2.Font.Bold = $false; $t2.ParagraphFormat.LeftIndent = 11
    try { $tf = $doc.Styles.Item(-51); $tf.Font.Bold = $false } catch {}
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    foreach ($tof in $doc.TablesOfFigures) { $tof.Update() }
    foreach ($f in $doc.Fields) { if ($f.Type -eq 13 -and $f.Code.Text -match 'Leyenda') { $f.Result.Font.Bold = $false; $f.Result.ParagraphFormat.SpaceBefore = 2 } }
    foreach ($k in -2,-3,-4,-5) { try { $doc.Styles.Item($k).ParagraphFormat.Hyphenation = $false } catch {} }
    $doc.Save()
    $doc.Close()
} finally { $word.Quit() }
"""


def word_finish(path: Path):
    """Con Word instalado (Windows): rellena el índice con sus números de página y da formato a TDC 1/2.
    Word en español reemplaza los estilos «toc» propios por los suyos, por eso se ajustan desde Word."""
    import subprocess
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", WORD_PS % str(path)],
                       check=True, capture_output=True, timeout=180)
        print("índice actualizado con Word")
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"sin Word: abra el documento y actualice el índice (F9). ({exc})")


if __name__ == "__main__":
    build()
