"""
Informe final en Word, desde la misma fuente que el PDF (reports/informe_final/informe_final_cuerpo.tex).

    py -3 scripts/build_informe_final_docx.py   → reports/informe_final/informe_final.docx

Usa el conversor de las notas (build_metodologia_ambiental_docx: ecuaciones como objetos de Word, tablas nativas,
índice como campo) y le agrega lo que el libro necesita: partes, capítulos, cuatro niveles de títulos, numeración por
capítulo igual a la del PDF (secciones, tablas, figuras y ecuaciones), índices de tablas y de figuras, y las
construcciones de la nota de las MIP (cuadros de nota y advertencia, listas de descripción, columnas P{}).
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_metodologia_ambiental_docx as B  # noqa: E402

DIR = ROOT / "reports" / "informe_final"
SRC = DIR / "informe_final_cuerpo.tex"
OUT = DIR / "informe_final.docx"
FECHA = "28 de diciembre de 2026"

MAR, AZ, CIE, PAL, NAR, GRI = "023E66", "036BAA", "6FB8E0", "E8F1F8", "E08A1E", "5F7080"
SANS = "Calibri"
B.AZUL = MAR
B.CFG = dict(B.CFG, header=("Matrices insumo-producto de cinco países de América Latina", "Informe final"),
             doc_title="Matrices insumo-producto de cinco países de América Latina: informe final")
B.SOURCE = SRC
ROMANOS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]

# ═══════════════════════════════════════════ matemáticas que faltaban ═══════════════════════════════════════════

B.MATH_SYM.update({"top": "T", "lVert": "‖", "rVert": "‖", "ne": "≠", "neq": "≠", "ast": "∗", "partial": "∂",
                   "lvert": "|", "rvert": "|", "sim": "∼", "circ": "∘", "forall": "∀", "exists": "∃"})
B.CALLIGRAPHIC.update({"B": "ℬ", "D": "𝒟", "E": "ℰ", "H": "ℋ", "I": "ℐ", "K": "𝒦", "L": "ℒ", "M": "ℳ", "O": "𝒪",
                       "P": "𝒫", "Q": "𝒬", "R": "ℛ", "S": "𝒮", "T": "𝒯", "U": "𝒰", "V": "𝒱", "W": "𝒲", "X": "𝒳",
                       "Y": "𝒴", "Z": "𝒵"})
BB = {"R": "ℝ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "C": "ℂ", "1": "𝟙", "E": "𝔼"}
DESCONOCIDOS: set[str] = set()
_orig_cmd = B.MathParser.command
CONOCIDOS = (set(B.MATH_SYM) | {"quad", "qquad", "bigl", "bigr", "big", "Bigl", "Bigr", "left", "right", "label", "textstyle",
                                "displaystyle", "scriptstyle", "begin", "mathrm", "mathit", "mathbf", "bm", "mathcal", "text",
                                "textrm", "texttt", "hat", "bar", "frac", "sum", "underbrace", "max", "min", "log", "exp",
                                "end"})


def _cmd(self, sty):
    m = re.match(r"[a-zA-Z]+", self.s[self.i + 1:])
    if m:
        name = m.group(0)
        if name in ("mathbb", "mathsf", "operatorname", "overline", "widehat", "boldsymbol", "textbf"):
            self.i += 1 + len(name)
            a = self.arg()
            if name == "mathbb":
                return ("r", "".join(BB.get(c, c) for c in a), "p")
            if name in ("mathsf", "operatorname"):
                return ("r", "T", "p") if a.strip() == "T" else ("grp", self.sub_parse(a, "p"))
            if name in ("boldsymbol", "textbf"):
                return ("grp", self.sub_parse(a, "bi" if name == "boldsymbol" else "b"))
            return ("acc", "\u0305" if name == "overline" else "\u0302", self.sub_parse(a, sty))
        if name not in CONOCIDOS:
            DESCONOCIDOS.add(name)
    return _orig_cmd(self, sty)


B.MathParser.command = _cmd

# ═══════════════════════════════════════════ fuente → subconjunto del conversor ═══════════════════════════════════════════


def _grupo_reemplazo(t: str, cmd: str, f) -> str:
    """\\cmd{arg} → f(arg), con llaves anidadas."""
    out, i = [], 0
    pat = "\\" + cmd + "{"
    while True:
        k = t.find(pat, i)
        if k < 0:
            out.append(t[i:])
            return "".join(out)
        g, j = B.group_at(t, k + len(pat) - 1)
        out.append(t[i:k] + f(g))
        i = j


def sabor(t: str) -> str:
    t = re.sub(r"\\\((.*?)\\\)", lambda m: "$" + m.group(1) + "$", t, flags=re.S)       # \( \) → $ $
    t = re.sub(r"\\begin\{(notabox|advertenciabox)\}(?:\[([^\]]*)\])?(.*?)\\end\{\1\}",
               lambda m: "\\recuadro{" + (f"\\textbf{{{m.group(2).strip()}.}} " if m.group(2) else "") + m.group(3).strip() + "}",
               t, flags=re.S)
    t = re.sub(r"\\begin\{description\}(.*?)\\end\{description\}",
               lambda m: "\\begin{itemize}" + re.sub(r"\\item\[([^\]]*)\]", r"\\item \\textbf{\1}", m.group(1)) + "\\end{itemize}",
               t, flags=re.S)
    for e in ("landscape", "center"):
        t = t.replace(f"\\begin{{{e}}}", "").replace(f"\\end{{{e}}}", "")
    t = re.sub(r"\\rowcolor\{[^}]*\}", "", t)
    t = re.sub(r"\\textcolor\{[^}]*\}", "", t)
    t = re.sub(r"\\markboth\{[^}]*\}\{[^}]*\}", "", t)
    t = re.sub(r"\\(noindent|clearpage|smallskip|medskip|bigskip)\b", lambda m: "\\newpage" if m.group(1) == "clearpage" else "", t)
    t = re.sub(r"\\[vh]space\*?\{[^}]*\}", "", t)
    t = t.replace("\\textwidth", "\\linewidth").replace("\\allowbreak{}", "")
    t = re.sub(r"\\T(?![a-zA-Z])", r"^{\\mathsf{T}}", t)
    t = re.sub(r"\\[td]frac(?![a-zA-Z])", r"\\frac", t)  # traspuesta: superíndice T en todo el informe, como en el PDF
    t = re.sub(r"\{\\small\s*(\\begin\{longtable\})", r"\1", t)
    t = t.replace("\\end{longtable}}", "\\end{longtable}")

    def spec(m):
        s = m.group(2).replace("P{", "p{")
        s = s.replace("Y", "X")
        return m.group(1) + "{" + s + "}"
    t = re.sub(r"(\\begin\{(?:tabular|longtable)\})\{((?:[^{}]|\{[^{}]*\})*)\}", spec, t)
    t = re.sub(r"(\\begin\{tabularx\}\{[^}]*\})\{((?:[^{}]|\{[^{}]*\})*)\}", spec, t)
    t = _grupo_reemplazo(t, "makecell", lambda g: g.replace("\\\\", " "))
    # nota bajo la tabla («\par\smallskip{\footnotesize\raggedright …\par}») → minipage, que el conversor sí lee
    t = re.sub(r"\\par\\smallskip\{\\footnotesize\\raggedright\s*(.*?)\\par\}", r"\\begin{minipage}{\\linewidth}\1\\end{minipage}", t,
               flags=re.S)
    t = re.sub(r"\\par\{\\footnotesize\s*(.*?)\\par\}", r"\n\n{\\footnotesize \1}\n\n", t, flags=re.S)
    t = t.replace("\\widehat{", "\\hat{")
    t = re.sub(r"\\hline\b", "", t)
    t = _grupo_reemplazo(t, "diagop", lambda g: "\\mathrm{diag}(" + g + ")")
    t = _grupo_reemplazo(t, "norma", lambda g: "\\lVert " + g + "\\rVert ")
    return t

# ═══════════════════════════════════════════ bloques ═══════════════════════════════════════════


RE = re.compile(
    r"\n[ \t]*\n"
    r"|\\begin\{(?P<env>\w+)\}"
    r"|\\(?P<sec>chapter|section|subsection|subsubsection|paragraph)(?P<star>\*?)\{"
    r"|\\(?P<boxed>recuadro|refitem)\{"
    r"|\\(?P<parte>parte)\{"
    r"|\\(?P<skip2>addcontentsline)\{"
    r"|\\setlength\{"
    r"|\\(?P<flag>appendix|tableofcontents|listoftables|listoffigures|newpage|begingroup|endgroup|frontmatter|mainmatter|backmatter)\b"
    r"|\\label\{(?P<label>[^}]*)\}"
)
TITULOS = {"chapter", "section", "subsection", "subsubsection", "part"}


def bloques(s: str) -> list[dict]:
    out: list[dict] = []
    buf: list[str] = []
    st = {"new": True, "buf_new": True, "runin": None}

    def flush():
        text = "".join(buf).strip()
        buf.clear()
        if B.plain_len(text) or st["runin"]:
            out.append({"t": "par", "text": text, "indent": False, "runin": st["runin"]})
            st["runin"] = None

    def add(x):
        if not buf and x.strip():
            st["buf_new"] = st["new"]
        if buf or x.strip():
            buf.append(x)

    i = 0
    while i < len(s):
        m = RE.search(s, i)
        if not m:
            add(s[i:])
            break
        add(s[i:m.start()])
        i = m.end()
        tok = m.group(0)
        if tok.strip() == "":
            flush()
            st["new"] = True
        elif m.group("env"):
            env = m.group("env")
            body, i = B.env_body(s, i, env)
            flush()
            if env in {"itemize", "enumerate"}:
                opts = ""
                if body.lstrip().startswith("["):
                    k = body.index("[")
                    d, j = 0, k
                    while True:
                        d += {"[": 1, "]": -1}.get(body[j], 0)
                        j += 1
                        if d == 0:
                            break
                    opts, body = body[k + 1:j - 1], body[j:]
                items = [bloques(it) for it in re.split(r"\\item\b", body)[1:]]
                out.append({"t": "list", "kind": env, "opts": opts, "items": items})
            elif env == "table":
                out.append(B.parse_table_env(body))
            elif env == "longtable":
                out.append(B.parse_longtable(body))
            elif env == "figure":
                out.append(B.parse_figure(body))
            elif env in {"equation", "align", "verbatim"}:
                out.append({"t": env, "body": body})
            else:                                   # minipage, small… : se desenvuelve
                out.extend(bloques(body))
            st["new"] = False
        elif m.group("sec"):
            title, i = B.group_at(s, i - 1)
            flush()
            if m.group("sec") == "paragraph":
                st["runin"] = title
                st["new"] = False
            else:
                out.append({"t": m.group("sec"), "star": bool(m.group("star")), "title": title})
                st["new"] = True
        elif m.group("parte"):
            lab, i = B.group_at(s, i - 1)
            tit, i = B.group_at(s, i)
            desc, i = B.group_at(s, i)
            flush()
            out.append({"t": "part", "label": lab, "title": re.sub(r"\\mbox\{([^}]*)\}", r"\1", tit), "desc": desc, "star": False})
        elif m.group("boxed"):
            raw, i = B.group_at(s, i - 1)
            flush()
            out.append({"t": m.group("boxed"), "body": raw})
            st["new"] = False
        elif m.group("skip2"):
            i -= 1
            for _ in range(3):
                _, i = B.group_at(s, i)
        elif tok.startswith("\\setlength"):
            _, i = B.group_at(s, i - 1)
            _, i = B.group_at(s, i)
        elif m.group("flag"):
            flush()
            out.append({"t": m.group("flag")})
        elif m.group("label"):
            for b in reversed(out):
                if b["t"] in TITULOS:
                    b.setdefault("label", m.group("label"))
                    break
    flush()
    return out


def numerar(bs: list[dict], st: dict | None = None):
    """Numeración del libro: capítulos corridos (letras en los anexos), secciones c.s, subsecciones c.s.t; tablas,
    figuras y ecuaciones c.n (solo n antes del primer capítulo numerado), igual que LaTeX."""
    st = st if st is not None else {"part": 0, "ch": 0, "sec": 0, "sub": 0, "eq": 0, "tab": 0, "fig": 0, "app": False}

    def ch():
        return (chr(64 + st["ch"]) if st["app"] else str(st["ch"])) if st["ch"] else ""

    def n(k):
        return f"{ch()}.{st[k]}" if st["ch"] else str(st[k])
    for b in bs:
        t = b["t"]
        if t == "appendix":
            st.update(app=True, ch=0)
        elif t == "part":
            st["part"] += 1
            b["num"] = ROMANOS[st["part"] - 1]
        elif t == "chapter" and not b["star"]:
            st["ch"] += 1
            st.update(sec=0, sub=0, eq=0, tab=0, fig=0)
            b["num"] = ch()
        elif t == "section" and not b["star"]:
            st["sec"] += 1
            st["sub"] = 0
            b["num"] = f"{ch()}.{st['sec']}"
        elif t == "subsection" and not b["star"]:
            st["sub"] += 1
            b["num"] = f"{ch()}.{st['sec']}.{st['sub']}"
        elif t == "equation":
            st["eq"] += 1
            b["num"] = n("eq")
            lab = re.search(r"\\label\{([^}]*)\}", b["body"])
            if lab:
                B.LABELS[lab.group(1)] = b["num"]
        elif t == "align":
            b["nums"] = []
            for row in B.split_top(b["body"], "\\\\"):
                if row.strip():
                    st["eq"] += 1
                    b["nums"].append(n("eq"))
                    lab = re.search(r"\\label\{([^}]*)\}", row)
                    if lab:
                        B.LABELS[lab.group(1)] = n("eq")
        elif t == "table":
            st["tab"] += 1
            b["num"] = n("tab")
        elif t == "figure":
            st["fig"] += 1
            b["num"] = n("fig")
        elif t == "list":
            for it in b["items"]:
                numerar(it, st)
        if b.get("label") and "num" in b:
            B.LABELS[b["label"]] = b["num"]

# ═══════════════════════════════════════════ estilos y render ═══════════════════════════════════════════


def estilos(doc: Document):
    B.configure(doc)
    for name in ("Heading 1", "Heading 2"):
        ppr = doc.styles[name].element.get_or_add_pPr()
        for np_ in ppr.findall(qn("w:numPr")):
            ppr.remove(np_)
    B.style_par(doc, "Heading 1", size=20, bold=True, color=MAR, before=0, after=14, keep_next=True,
                align=WD_ALIGN_PARAGRAPH.LEFT, outline=0)
    B.style_par(doc, "Heading 2", size=14, bold=True, color=MAR, before=16, after=6, keep_next=True,
                align=WD_ALIGN_PARAGRAPH.LEFT, outline=1)
    B.style_par(doc, "Heading 3", size=12, bold=True, color=MAR, before=12, after=4, keep_next=True,
                align=WD_ALIGN_PARAGRAPH.LEFT, outline=2)
    B.style_par(doc, "Heading 4", size=11, bold=True, color=GRI, before=10, after=3, keep_next=True,
                align=WD_ALIGN_PARAGRAPH.LEFT, outline=3)
    B.style_par(doc, "Parte", size=30, bold=True, color="FFFFFF", before=0, after=10, align=WD_ALIGN_PARAGRAPH.LEFT, outline=0)
    B.style_par(doc, "Leyenda tabla", size=10, before=8, after=4, keep_next=True, align=WD_ALIGN_PARAGRAPH.LEFT)
    B.style_par(doc, "Leyenda figura", size=10, before=4, after=10, align=WD_ALIGN_PARAGRAPH.LEFT)
    for name in ("Heading 1", "Heading 2", "Heading 3", "Heading 4", "Parte", "Leyenda tabla", "Leyenda figura", "Header",
                 "Footer", "Titulo indice", "Subtitulo sin numero", "toc 1"):
        B.set_rfonts(doc.styles[name].element.get_or_add_rPr(), SANS)
    n = doc.styles["Normal"].paragraph_format
    n.space_after = Pt(5)
    n.line_spacing = 1.08


def run(p, text, size, *, bold=False, color=None, font=None, italic=False):
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    if font:
        r.font.name = font
        r._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), font)
    return r


def borde_inferior(p, color=AZ, sz=8):
    B.bottom_border(p, color, sz, space=4)


class R(B.Renderer):
    def render(self, blocks, indent=0, list_ctx=None):
        prev = None
        for b in blocks:
            f = getattr(self, "r_" + b["t"], None)
            if f is None:
                raise ValueError(f"bloque sin render: {b['t']}")
            f(b, indent, list_ctx, prev)
            if list_ctx is not None and b["t"] == "par":
                list_ctx = None
            prev = b

    def r_par(self, b, indent, list_ctx, prev):
        b = dict(b, indent=False)
        super().r_par(b, indent, list_ctx, prev)

    def _ultimo_es_salto(self) -> bool:
        """True si lo último escrito en el cuerpo es un salto de página (o nada todavía): evita páginas en blanco
        cuando un \\clearpage precede a un capítulo, que también abre página."""
        body = self.doc.element.body
        for el in reversed(list(body)):
            if el.tag == qn("w:sectPr"):
                continue
            if el.tag != qn("w:p"):
                return False
            texto = "".join(t.text or "" for t in el.iter(qn("w:t"))).strip()
            if texto:
                return False
            if any(br.get(qn("w:type")) == "page" for br in el.iter(qn("w:br"))) or el.find(".//" + qn("w:sectPr")) is not None:
                return True
            if el.find(".//" + qn("w:drawing")) is not None or el.find(".//" + qn("m:oMath")) is not None:
                return False
            continue  # párrafo vacío: mirar el anterior
        return True

    def salto(self):
        if self._ultimo_es_salto():
            return
        p = self.par()
        p.add_run().add_break(WD_BREAK.PAGE)

    def quitar_saltos_previos(self):
        """Borra los párrafos vacíos y los saltos de página que quedaron al final: el título siguiente abre página
        con «salto de página anterior», que nunca deja una hoja en blanco aunque la anterior esté llena."""
        body = self.doc.element.body
        for el in reversed(list(body)):
            if el.tag == qn("w:sectPr"):
                continue
            if el.tag != qn("w:p") or el.find(".//" + qn("w:sectPr")) is not None:
                break
            if "".join(t.text or "" for t in el.iter(qn("w:t"))).strip() or el.find(".//" + qn("w:drawing")) is not None \
                    or el.find(".//" + qn("m:oMath")) is not None:
                break
            body.remove(el)

    def par(self, style=None):
        p = super().par(style)
        if getattr(self, "pend_salto", False):
            p.paragraph_format.page_break_before = True
            self.pend_salto = False
        return p

    def r_newpage(self, *_):
        # el siguiente párrafo abre página («salto de página anterior»); un párrafo con salto podía quedar solo
        # en una hoja cuando la anterior venía llena
        self.quitar_saltos_previos()  # un párrafo vacío tras una tabla también podía caer solo en una hoja
        self.pend_salto = True

    def r_part(self, b, *_):
        self.quitar_saltos_previos()
        for i in range(5):
            self.spacer(28)
            if i == 0:
                self.doc.paragraphs[-1].paragraph_format.page_break_before = True
        t = B.fixed_table(self.doc, 1, [B.TEXT_W])
        B.table_margins(t, 400, 300)
        cell = t.rows[0].cells[0]
        B.cell_shading(cell, MAR)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(18)
        run(p, f"Parte {b['num']}", 20, bold=True, color=CIE, font=SANS)
        p2 = cell.add_paragraph(style="Parte")
        B.Inline(p2).write(b["title"], B.base_fmt(30, b=True, color="FFFFFF"))
        p3 = cell.add_paragraph()
        p3.paragraph_format.space_after = Pt(22)
        p3.alignment = WD_ALIGN_PARAGRAPH.LEFT
        B.Inline(p3).write(b["desc"], B.base_fmt(13, color=PAL))
        for r_ in p3.runs:
            r_.font.name = SANS
        self.refs_mode = False

    def _titulo(self, style, b, size, num_color=AZ):
        p = self.par(style)
        if b.get("num") and not b["star"]:
            p._p.append(B.w_run(b["num"] + "\u2003", B.base_fmt(size, b=True, color=num_color)))
        B.Inline(p).write(b["title"], B.base_fmt(size, b=True))
        return p

    def r_chapter(self, b, *_):
        self.quitar_saltos_previos()
        p = self._titulo("Heading 1", b, 20, CIE)
        p.paragraph_format.page_break_before = True
        borde_inferior(p)
        self.refs_mode = b["title"] == "Referencias"

    def r_section(self, b, *_):
        self._titulo("Heading 2" if not b["star"] else "Subtitulo sin numero", b, 14)

    def r_subsection(self, b, *_):
        self._titulo("Heading 3" if not b["star"] else "Heading 4", b, 12)

    def r_subsubsection(self, b, *_):
        self._titulo("Heading 4", b, 11)

    def r_appendix(self, *_):
        self.appendix = True

    def r_frontmatter(self, *_):
        pass

    r_mainmatter = r_backmatter = r_frontmatter

    def _indice(self, titulo, instr, salto=True):
        p = self.par("Titulo indice")
        p.paragraph_format.page_break_before = salto
        p._p.append(B.w_run(titulo, B.base_fmt(20, b=True, color=MAR)))
        borde_inferior(p)
        toc = self.par()
        # Word deja al final del índice un párrafo vacío con el formato de este: se hace mínimo para que no caiga
        # solo en una hoja cuando el índice llena la página justo
        pf = toc.paragraph_format
        pf.space_before = pf.space_after = Pt(0)
        pf.line_spacing = Pt(1)
        from docx.enum.text import WD_LINE_SPACING
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        rpr = toc._p.get_or_add_pPr().makeelement(qn("w:rPr"), {})
        sz = rpr.makeelement(qn("w:sz"), {qn("w:val"): "2"})
        rpr.append(sz)
        toc._p.get_or_add_pPr().append(rpr)
        fld = B.m_el("w:fldSimple", **{"w:instr": instr})
        fld.append(B.w_run("Actualice el índice (clic derecho → Actualizar campo).", B.base_fmt()))
        toc._p.append(fld)

    def r_tableofcontents(self, *_):
        self._indice("Índice general", ' TOC \\o "1-2" \\h \\z \\u ', salto=True)

    def r_listoftables(self, *_):
        self._indice("Índice de tablas", ' TOC \\h \\z \\t "Leyenda tabla,1" ')

    def r_listoffigures(self, *_):
        self._indice("Índice de figuras", ' TOC \\h \\z \\t "Leyenda figura,1" ')

    def r_table(self, b, *_):
        cap = self.par("Leyenda tabla")
        f = B.base_fmt(10, b=True, color=AZ)
        cap._p.append(B.w_run(f"Tabla {b['num']}: ", f))
        B.Inline(cap).write(b["caption"], B.base_fmt(10))
        colsep = 85 if "tabcolsep" in b["raw"] or b["env"] == "longtable" else 113
        long_ = b["env"] == "longtable"
        t = B.render_table(self.doc, B.parse_rows(b["body"]), B.parse_spec(b["spec"]), size=9 if long_ else 9.5, booktabs=True,
                           natural=b["env"] in {"tabular", "longtable"}, colsep=colsep)
        if long_:
            for k, row in enumerate(t.rows):
                trpr = row._tr.get_or_add_trPr()
                if k < b.get("n_head", 1):
                    trpr.append(OxmlElement("w:tblHeader"))
                else:
                    for c_ in row.cells:
                        for p_ in c_.paragraphs:
                            p_.paragraph_format.keep_with_next = False
                trpr.append(OxmlElement("w:cantSplit"))
        if b["note"]:
            p = self.par()
            p.paragraph_format.space_before = Pt(4)
            B.Inline(p).write(b["note"].strip(), B.base_fmt(9))
        self.spacer(6)

    def r_figure(self, b, *_):
        f = DIR / "figuras" / b["file"]
        png = f.with_suffix(".png")
        if not png.exists():
            tmp = Path(tempfile.gettempdir()) / "informe_final_figs"
            tmp.mkdir(exist_ok=True)
            dst = tmp / b["file"].replace("/", "_")
            subprocess.run(["pdftoppm", "-png", "-r", "250", "-singlefile", str(f.with_suffix(".pdf")), str(dst)], check=True)
            png = dst.with_suffix(".png")
        p = self.par()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(png), width=Cm(16.0 * min(b["width"], 1.0)))
        cap = self.par("Leyenda figura")
        fm = B.base_fmt(10, b=True, color=AZ)
        cap._p.append(B.w_run(f"Figura {b['num']}: ", fm))
        B.Inline(cap).write(b["caption"], B.base_fmt(10))


def motivo() -> str:
    """El motivo de matriz de la portada del PDF y de la presentación, como imagen."""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    f = Path(tempfile.gettempdir()) / "informe_final_motivo.png"
    fig, ax = plt.subplots(figsize=(4.4, 4.4))
    ax.add_patch(FancyBboxPatch((0.02, 0.02), 0.96, 0.96, boxstyle="round,pad=0,rounding_size=0.08", fc="#" + AZ, ec="none",
                                transform=ax.transAxes))
    n, s, g = 9, 0.082, 0.098
    for i in range(n):
        for j in range(n):
            x, y = 0.07 + j * g, 0.93 - (i + 1) * g + (g - s)
            if i == j:
                ax.add_patch(FancyBboxPatch((x, y), s, s, boxstyle="round,pad=0,rounding_size=0.012", fc="#" + NAR, ec="none"))
            else:
                o = 0.10 + 0.5 * abs(math.sin(math.radians(53 * i + 97 * j)))
                ax.add_patch(FancyBboxPatch((x, y), s, s, boxstyle="round,pad=0,rounding_size=0.012", fc="white", alpha=o, ec="none"))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.savefig(f, dpi=300, transparent=True, bbox_inches="tight", pad_inches=0)
    plt.close(fig)
    return str(f)


# Textos de la portada y de la ficha: otro documento con el mismo diseño los cambia antes de llamar a build().
TITULO = "Matrices insumo-producto de cinco países de América Latina"
SUBTITULO = ("Construcción, extensiones ambiental y de empleo, y análisis estructural de Argentina, Brasil, Colombia, "
             "México y Uruguay")
LINEA = "Informe final: metodología y resultados"
FICHA = [
    ("Título", "Matrices insumo-producto de cinco países de América Latina. Informe final: metodología y resultados"),
    ("Versión", "Final, FECHA"),
    ("Cobertura", "39 matrices insumo-producto (38 país-año, 1997–2024), 36 matrices ambientales, 35 matrices con empleo, "
                  "5 análisis estructurales y la serie de México estimada por el INEGI (16 matrices, 2003–2018)"),
    ("Contenido", "Método y resultados de la construcción de las matrices, la extensión ambiental, la cuenta de empleo y el "
                  "análisis estructural; el multiplicador de empleo paso a paso, los sectores dominantes y las conclusiones"),
    ("Fuentes", "Cuadros de oferta y utilización y matrices de los institutos de estadística (INDEC, IBGE, DANE, INEGI, BCU), "
                "inventarios nacionales de gases de efecto invernadero y encuestas de hogares de cada país"),
    ("Elaboración", "Equipo del proyecto MIP"),
]


def sin_guiones(p):
    """La portada no parte palabras con guion."""
    ppr = p.paragraph_format.element.get_or_add_pPr()
    ppr.insert_element_before(B.m_el("w:suppressAutoHyphens"), "w:kinsoku", "w:wordWrap", "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange")


def portada(doc: Document):
    t = B.fixed_table(doc, 1, [B.TEXT_W - 5600, 5600])
    c0, c1 = t.rows[0].cells
    c0.paragraphs[0].add_run().add_picture(str(ROOT / "assets" / "cepal_logo.png"), width=Cm(2.3))
    c1.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    c1.paragraphs[0].add_run().add_picture(motivo(), width=Cm(9.0))
    for _ in range(2):
        B.Renderer(doc).spacer(30)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run(p, TITULO, 30, bold=True, color=MAR, font=SANS)
    p.paragraph_format.space_after = Pt(14)
    sin_guiones(p)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run(p, SUBTITULO, 15, color="1B2733", font=SANS)
    sin_guiones(p)
    p.paragraph_format.space_after = Pt(30)
    p = doc.add_paragraph()
    run(p, LINEA, 13, bold=True, color=AZ, font=SANS)
    p = doc.add_paragraph()
    run(p, FECHA, 11, color=GRI, font=SANS)
    p.add_run().add_break(WD_BREAK.PAGE)
    # ficha
    for _ in range(14):
        B.Renderer(doc).spacer(26)
    filas = [(a, v.replace("FECHA", FECHA)) for a, v in FICHA]
    t = B.fixed_table(doc, len(filas), [2100, B.TEXT_W - 2100])
    B.table_margins(t, 60, 40)
    for k, (a, v) in enumerate(filas):
        c0, c1 = t.rows[k].cells
        p0, p1 = c0.paragraphs[0], c1.paragraphs[0]
        for q in (p0, p1):
            q.paragraph_format.space_after = Pt(4)
            q.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run(p0, a, 10, bold=True, color=MAR, font=SANS)
        run(p1, v, 10, font=SANS)


def build():
    tex = B.preprocess(B.strip_comments(SRC.read_text(encoding="utf-8")))
    tex = sabor(tex)
    bs = bloques(tex)
    numerar(bs)
    doc = Document()
    estilos(doc)
    for p in doc.paragraphs:
        doc.element.body.remove(p._p)
    portada(doc)
    sec = doc.sections[0]
    sec.left_margin, sec.right_margin = Cm(2.7), Cm(2.4)
    R(doc).render(bs)
    doc.core_properties.title = B.CFG["doc_title"]
    doc.core_properties.author = "Equipo del proyecto MIP"
    doc.save(OUT)
    print(f"escrito {OUT.relative_to(ROOT)} · comandos matemáticos sin traducir: {sorted(DESCONOCIDOS) or 'ninguno'}")
    sin_ref = sorted(set(re.findall(r"\\(?:ref|eqref)\{([^}]*)\}", tex)) - set(B.LABELS))
    print(f"referencias sin número: {sin_ref[:15] or 'ninguna'}")
    B.word_finish(OUT)


if __name__ == "__main__":
    build()
