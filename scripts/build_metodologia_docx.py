from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(r"C:\Users\edwin\Documents\MIP_Refactor")
SOURCE = ROOT / "output" / "metodologia" / "Metodologia_MIP_completa_2026.tex"
OUTPUT = ROOT / "output" / "metodologia" / "Metodologia_MIP_completa_2026.docx"
IMAGE_DIR = SOURCE.parent
BLUE = "1F4E79"
GRAY_TEXT = "444444"
GRAY_LIGHT = "F2F5F7"
GREEN = "2F6B4F"
GREEN_TINT = "EEF5F0"
BOX_STYLES = {
    "notabox": {"fill": GRAY_LIGHT, "border": BLUE, "default_title": "Nota"},
    "advertenciabox": {"fill": GREEN_TINT, "border": GREEN, "default_title": "Advertencia"},
}
LABEL_NUMBERS = {}


def clear_paragraph(paragraph):
    """Remove all runs from a paragraph while preserving its paragraph properties."""
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)


def set_paragraph_bottom_border(paragraph, color=BLUE, size="4"):
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    bottom = p_bdr.find(qn("w:bottom"))
    if bottom is None:
        bottom = OxmlElement("w:bottom")
        p_bdr.append(bottom)
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)


def arg_value(line: str) -> str:
    match = re.search(r"\{(.*)\}", line)
    return match.group(1).strip() if match else ""


def unwrap_commands(text: str) -> str:
    wrappers = [
        r"texttt", r"textbf", r"textit", r"textsc", r"emph", r"mathrm",
        r"mathbf", r"mathsf", r"operatorname", r"text", r"footnotesize",
        r"small", r"normalsize", r"large", r"Large", r"Huge",
    ]
    for name in wrappers:
        text = re.sub(r"\\" + name + r"\{([^{}]*)\}", r"\1", text)
    return text


def formula_to_unicode(formula: str) -> str:
    formula = formula.strip()
    formula = re.sub(r"\\label\{[^{}]*\}", "", formula)
    formula = re.sub(r"\\tag\{[^{}]*\}", "", formula)
    formula = re.sub(r"\\(?:widehat|hat)\{([^{}]*)\}", r"\1̂", formula)
    formula = re.sub(r"\\(?:mathrm|mathbf|mathsf|mathcal|boldsymbol)\{([^{}]*)\}", r"\1", formula)
    formula = re.sub(r"\\diag\{([^{}]*)\}", r"diag(\1)", formula)
    formula = re.sub(r"\\norma\{([^{}]*)\}", r"||\1||", formula)
    formula = re.sub(r"\\tr\{([^{}]*)\}", r"tr(\1)", formula)
    formula = re.sub(r"\\begin\{(?:bmatrix|pmatrix|matrix)\}", "[", formula)
    formula = re.sub(r"\\end\{(?:bmatrix|pmatrix|matrix)\}", "]", formula)
    formula = re.sub(r"\\begin\{array\}\{[^{}]*\}", "[", formula)
    formula = re.sub(r"\\end\{array\}", "]", formula)
    formula = formula.replace("\\begin{aligned}", "").replace("\\end{aligned}", "")
    formula = formula.replace("\\left", "").replace("\\right", "")
    formula = formula.replace("\\quad", " ").replace("\\,", " ").replace("\\!", "")
    formula = formula.replace("\\mathbb{1}", "1").replace("\\mathbb{R}", "R")
    formula = formula.replace("\\mathsf{T}", "T")
    formula = formula.replace("\\times", " x ").replace("\\cdot", " · ")
    formula = formula.replace("\\approx", " ≈ ").replace("\\leq", " ≤ ")
    formula = formula.replace("\\le", " ≤ ").replace("\\geq", " ≥ ")
    formula = formula.replace("\\neq", " ≠ ").replace("\\ne", " ≠ ")
    formula = formula.replace("\\ldots", "…").replace("\\cdots", "…")
    formula = formula.replace("\\max", " max ").replace("\\min", " min ")
    formula = formula.replace("\\infty", "∞").replace("\\sum", "Σ")
    formula = formula.replace("\\mathbf", "").replace("\\mathrm", "")
    formula = formula.replace("\\operatorname", "")
    formula = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", formula)
    formula = re.sub(r"\\text\{([^{}]*)\}", r"\1", formula)
    formula = formula.replace("\\mathbb", "").replace("\\mathcal", "")
    formula = formula.replace("\\mathbf", "").replace("\\boldsymbol", "")
    formula = formula.replace("\\mathsf", "").replace("\\operatorname", "")
    formula = formula.replace("\\,", " ").replace("\\;", " ")
    formula = formula.replace("\\\\", " ; ")
    formula = formula.replace("^", "^").replace("_", "_")
    for name in sorted(MATH_SYMBOLS, key=len, reverse=True):
        formula = re.sub(r"\\" + name + r"(?![a-zA-Z])", MATH_SYMBOLS[name], formula)
    formula = formula.replace("{", "").replace("}", "")
    formula = formula.replace("\\", "")
    formula = re.sub(r"\s+", " ", formula).strip()
    return formula


MATH_SYMBOLS = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "varepsilon": "ε", "theta": "θ", "lambda": "λ", "mu": "μ", "nu": "ν",
    "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Lambda": "Λ", "Sigma": "Σ", "Phi": "Φ",
    "Psi": "Ψ", "Omega": "Ω", "sum": "Σ", "infty": "∞", "times": "×",
    "cdot": "·", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥",
    "approx": "≈", "neq": "≠", "ne": "≠", "rightarrow": "→", "in": "∈", "notin": "∉",
    "varepsilon": "ε", "ldots": "…", "cdots": "…",
}


def _group_at(text: str, pos: int) -> Tuple[str, int]:
    """Return the contents of a braced group and the position after it."""
    while pos < len(text) and text[pos].isspace():
        pos += 1
    if pos >= len(text) or text[pos] != "{":
        return "", pos
    depth = 1
    start = pos + 1
    pos += 1
    while pos < len(text) and depth:
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
        pos += 1
    return text[start:pos - 1], pos


class LatexMathParser:
    """Small LaTeX-to-OMML parser for the notation used in this methodology."""

    def __init__(self, text: str):
        self.text = text
        self.pos = 0

    def parse(self, stop: Optional[str] = None, style: str = "i"):
        nodes = []
        text_buf = []

        def flush():
            if text_buf:
                nodes.append(("text", "".join(text_buf), style))
                text_buf.clear()

        while self.pos < len(self.text):
            ch = self.text[self.pos]
            if stop and ch == stop:
                break
            if ch == "}":
                break
            if ch in "^_":
                flush()
                kind = ch
                self.pos += 1
                script = self._atom(style)
                base = nodes.pop() if nodes else ("text", "", style)
                if kind == "^":
                    if base[0] == "sub":
                        nodes.append(("subsup", base[1], base[2], script))
                    else:
                        nodes.append(("sup", base, script))
                else:
                    if base[0] == "sup":
                        nodes.append(("subsup", base[1], script, base[2]))
                    else:
                        nodes.append(("sub", base, script))
                continue
            if ch == "{":
                flush()
                self.pos += 1
                group = self.parse(stop="}", style=style)
                if self.pos < len(self.text) and self.text[self.pos] == "}":
                    self.pos += 1
                nodes.extend(group)
                continue
            if ch == "\\":
                flush()
                nodes.extend(self._command(style))
                continue
            if ch in "&;":
                flush()
                self.pos += 1
                nodes.append(("text", " ", "p"))
                continue
            if ch.isspace():
                text_buf.append(" ")
                self.pos += 1
                continue
            text_buf.append(ch)
            self.pos += 1
        flush()
        return nodes

    def _atom(self, style: str = "i"):
        while self.pos < len(self.text) and self.text[self.pos].isspace():
            self.pos += 1
        if self.pos >= len(self.text):
            return ("text", "", style)
        if self.text[self.pos] == "{":
            self.pos += 1
            group = self.parse(stop="}", style=style)
            if self.pos < len(self.text) and self.text[self.pos] == "}":
                self.pos += 1
            return ("group", group)
        if self.text[self.pos] == "\\":
            parsed = self._command(style)
            return parsed[0] if parsed else ("text", "", style)
        ch = self.text[self.pos]
        self.pos += 1
        return ("text", ch, style)

    def _command(self, style: str = "i"):
        self.pos += 1
        if self.pos >= len(self.text):
            return []
        if not self.text[self.pos].isalpha():
            symbol = self.text[self.pos]
            self.pos += 1
            return [] if symbol in ",;!" else [("text", symbol, "p")]
        start = self.pos
        while self.pos < len(self.text) and self.text[self.pos].isalpha():
            self.pos += 1
        name = self.text[start:self.pos]

        if name in {"quad", "qquad", "thinspace", "hspace"}:
            return [("text", " ", "p")]
        if name in {"left", "right", "label", "tag"}:
            if name in {"label", "tag"}:
                _unused, self.pos = _group_at(self.text, self.pos)
            return []
        if name in {"text", "mathrm", "mathbf", "mathsf", "mathcal", "operatorname", "boldsymbol"}:
            raw, self.pos = _group_at(self.text, self.pos)
            sub = LatexMathParser(raw).parse(style="p" if name != "mathbf" else "p")
            return sub
        if name in {"widehat", "hat", "bar", "overline"}:
            raw, self.pos = _group_at(self.text, self.pos)
            inner = LatexMathParser(raw).parse(style=style)
            accent = "\u0302" if name in {"widehat", "hat"} else "\u00af"
            return [("accent", accent, inner)]
        if name == "frac":
            num, self.pos = _group_at(self.text, self.pos)
            den, self.pos = _group_at(self.text, self.pos)
            return [("frac", LatexMathParser(num).parse(style=style), LatexMathParser(den).parse(style=style))]
        if name in {"diag", "tr", "norma"}:
            raw, self.pos = _group_at(self.text, self.pos)
            inner = LatexMathParser(raw).parse(style=style)
            if name == "norma":
                return [("delim", "‖", inner, "‖")]
            return [("text", name, "p"), ("text", "(", "p"), ("group", inner), ("text", ")", "p")]
        if name == "begin":
            env, self.pos = _group_at(self.text, self.pos)
            end_token = r"\end{" + env + "}"
            end = self.text.find(end_token, self.pos)
            if end >= 0:
                raw = self.text[self.pos:end]
                self.pos = end + len(end_token)
                if env in {"bmatrix", "pmatrix", "matrix", "array"}:
                    if env == "array" and raw.lstrip().startswith("{"):
                        _spec, consumed = _group_at(raw, raw.find("{"))
                        raw = raw[consumed:]
                    return [("matrix", self._matrix_rows(raw), env)]
            return []
        if name in MATH_SYMBOLS:
            return [("text", MATH_SYMBOLS[name], "p")]
        if name == "mathbb":
            raw, self.pos = _group_at(self.text, self.pos)
            return LatexMathParser(raw).parse(style=style)
        return [("text", name, "p")]

    @staticmethod
    def _matrix_rows(raw: str):
        raw = re.sub(r"\\hline", "", raw)
        rows = []
        for row in re.split(r"\\\\", raw):
            if not row.strip():
                continue
            cells = []
            for cell in row.split("&"):
                cells.append(LatexMathParser(cell.strip()).parse())
            if any(cells):
                rows.append(cells)
        return rows


def append_math_nodes(parent, nodes):
    for node in nodes:
        kind = node[0]
        if kind == "text":
            r = OxmlElement("m:r")
            rpr = OxmlElement("m:rPr")
            sty = OxmlElement("m:sty")
            sty.set(qn("m:val"), node[2])
            rpr.append(sty)
            r.append(rpr)
            t = OxmlElement("m:t")
            if node[1].startswith(" ") or node[1].endswith(" "):
                t.set(qn("xml:space"), "preserve")
            t.text = node[1]
            r.append(t)
            parent.append(r)
        elif kind == "group":
            append_math_nodes(parent, node[1])
        elif kind in {"sup", "sub", "subsup"}:
            tag = {"sup": "m:sSup", "sub": "m:sSub", "subsup": "m:sSubSup"}[kind]
            obj = OxmlElement(tag)
            e = OxmlElement("m:e")
            append_math_nodes(e, [node[1]])
            obj.append(e)
            if kind in {"sub", "subsup"}:
                sub = OxmlElement("m:sub")
                append_math_nodes(sub, [node[2]])
                obj.append(sub)
            if kind in {"sup", "subsup"}:
                sup = OxmlElement("m:sup")
                append_math_nodes(sup, [node[2] if kind == "sup" else node[3]])
                obj.append(sup)
            parent.append(obj)
        elif kind == "frac":
            obj = OxmlElement("m:f")
            num = OxmlElement("m:num")
            den = OxmlElement("m:den")
            append_math_nodes(num, node[1])
            append_math_nodes(den, node[2])
            obj.extend([num, den])
            parent.append(obj)
        elif kind == "accent":
            obj = OxmlElement("m:acc")
            props = OxmlElement("m:accPr")
            chr_node = OxmlElement("m:chr")
            chr_node.set(qn("m:val"), node[1])
            props.append(chr_node)
            obj.append(props)
            e = OxmlElement("m:e")
            append_math_nodes(e, node[2])
            obj.append(e)
            parent.append(obj)
        elif kind == "delim":
            obj = OxmlElement("m:d")
            props = OxmlElement("m:dPr")
            beg = OxmlElement("m:begChr")
            beg.set(qn("m:val"), node[1])
            end = OxmlElement("m:endChr")
            end.set(qn("m:val"), node[3])
            props.extend([beg, end])
            obj.append(props)
            e = OxmlElement("m:e")
            append_math_nodes(e, node[2])
            obj.append(e)
            parent.append(obj)
        elif kind == "matrix":
            matrix = OxmlElement("m:m")
            for row in node[1]:
                mr = OxmlElement("m:mr")
                for cell in row:
                    e = OxmlElement("m:e")
                    append_math_nodes(e, cell)
                    mr.append(e)
                matrix.append(mr)
            env = node[2] if len(node) > 2 else "bmatrix"
            delims = {"bmatrix": ("[", "]"), "pmatrix": ("(", ")")}.get(env)
            if delims is None:
                parent.append(matrix)
            else:
                obj = OxmlElement("m:d")
                props = OxmlElement("m:dPr")
                beg = OxmlElement("m:begChr")
                beg.set(qn("m:val"), delims[0])
                end = OxmlElement("m:endChr")
                end.set(qn("m:val"), delims[1])
                props.extend([beg, end])
                obj.append(props)
                e = OxmlElement("m:e")
                e.append(matrix)
                obj.append(e)
                parent.append(obj)


def clean_text(text: str) -> str:
    text = re.sub(r"(?<!\\)%.*", "", text)
    text = re.sub(r"\\label\{[^{}]*\}", "", text)
    text = re.sub(r"\\(?:ref|eqref)\{([^{}]*)\}", lambda m: LABEL_NUMBERS.get(m.group(1), m.group(1)), text)
    text = unwrap_commands(text)

    def inline_math(match: re.Match[str]) -> str:
        return formula_to_unicode(match.group(1))

    text = re.sub(r"\\\((.*?)\\\)", inline_math, text)
    text = re.sub(r"\$(.*?)\$", inline_math, text)
    text = text.replace("``", '"').replace("''", '"')
    text = text.replace("---", "—").replace("--", "–")
    text = text.replace("~", " ").replace("\\&", "&")
    text = text.replace("\\%", "%").replace("\\_", "_").replace("\\#", "#")
    text = text.replace("\\textbackslash", "\\")
    text = re.sub(r"\\[a-zA-Z]+", "", text)
    text = text.replace("{", "").replace("}", "")
    text = text.replace("\\\\", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_label_numbers():
    global LABEL_NUMBERS
    aux_path = SOURCE.with_suffix(".aux")
    if not aux_path.exists():
        return
    for match in re.finditer(r"\\newlabel\{([^{}]*)\}\{\{([^{}]*)\}", aux_path.read_text(encoding="utf-8")):
        LABEL_NUMBERS[match.group(1)] = match.group(2)


def set_font(run, name: str = "Liberation Serif", size: Optional[float] = None, bold: Optional[bool] = None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold


def set_cell_shading(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)
    shd.set(qn("w:val"), "clear")


def set_cell_margins(cell, top=90, start=100, bottom=90, end=100):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table, color="D9D9D9", size="6"):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)


def add_toc_field(paragraph):
    run = paragraph.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), 'TOC \\o "1-3" \\h \\z \\u')
    run._r.append(fld)


def add_omml_equation(document: Document, formula: str):
    formula = re.sub(r"\\label\{[^{}]*\}", "", formula)
    formula = re.sub(r"\\tag\{[^{}]*\}", "", formula)
    formula = formula.replace("\\begin{aligned}", "").replace("\\end{aligned}", "")
    has_matrix_env = re.search(r"\\begin\{(?:bmatrix|pmatrix|matrix|array)\}", formula) is not None
    if has_matrix_env:
        raw_lines = [formula.strip()]
    else:
        raw_lines = [part.strip() for part in re.split(r"\\\\", formula) if part.strip()]
    for line in raw_lines or [""]:
        if not has_matrix_env:
            line = line.replace("&", "")
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_before = Pt(2)
        paragraph.paragraph_format.space_after = Pt(5)
        omath_para = OxmlElement("m:oMathPara")
        omath = OxmlElement("m:oMath")
        append_math_nodes(omath, LatexMathParser(line).parse())
        omath_para.append(omath)
        paragraph._p.append(omath_para)


def add_inline_runs(paragraph, text: str):
    # Preserve a small amount of emphasis while keeping all content editable.
    tokens = re.split(r"(\$.*?\$|\\\(.*?\\\))", text)
    for token in tokens:
        if not token:
            continue
        if token.startswith("$") or token.startswith("\\("):
            formula = token[1:-1] if token.startswith("$") else token[2:-2]
            run = paragraph.add_run(" " + formula_to_unicode(formula) + " ")
            set_font(run, size=11)
            run.italic = True
        else:
            run = paragraph.add_run(clean_text(token))
            set_font(run, size=11)


def parse_table(block: List[str]) -> Tuple[str, List[List[str]]]:
    joined = "\n".join(block)
    caption_match = re.search(r"\\caption\{([^{}]*)\}", joined)
    caption = clean_text(caption_match.group(1)) if caption_match else ""
    rows: List[List[str]] = []
    for raw in block:
        line = raw.strip()
        if not line or line.startswith("\\") and not ("&" in line):
            continue
        if line.startswith(("\\caption", "\\label", "\\begin", "\\end", "\\toprule", "\\midrule", "\\bottomrule", "\\endfirsthead", "\\endhead")):
            continue
        if "&" not in line:
            continue
        line = re.sub(r"\\\\\s*$", "", line).strip()
        cells = [clean_text(cell.strip()) for cell in line.split("&")]
        if any(cells):
            rows.append(cells)
    return caption, rows


def add_table(document: Document, caption: str, rows: List[List[str]]):
    if caption:
        p = document.add_paragraph(style="Caption")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(caption)
    if not rows:
        return
    ncols = max(len(row) for row in rows)
    table = document.add_table(rows=0, cols=ncols)
    table.autofit = True
    set_table_borders(table)
    for idx, row_data in enumerate(rows):
        row = table.add_row()
        if idx == 0:
            set_repeat_table_header(row)
        for j in range(ncols):
            cell = row.cells[j]
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            text = row_data[j] if j < len(row_data) else ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(text)
            set_font(r, name="Liberation Serif", size=9.8, bold=(idx == 0))
            if idx == 0:
                set_cell_shading(cell, BLUE)
                r.font.color.rgb = RGBColor(255, 255, 255)
            elif idx % 2 == 0:
                set_cell_shading(cell, "F2F5F7")
    document.add_paragraph().paragraph_format.space_after = Pt(1)


def set_cell_all_borders(cell, color: str, size: str = "12"):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def add_highlight_box(document: Document, kind: str, title: str, body: str):
    style = BOX_STYLES.get(kind, BOX_STYLES["notabox"])
    table = document.add_table(rows=1, cols=1)
    table.autofit = False
    table.columns[0].width = Inches(6.1)
    cell = table.cell(0, 0)
    cell.width = Inches(6.1)
    set_cell_shading(cell, style["fill"])
    set_cell_all_borders(cell, style["border"])
    set_cell_margins(cell, top=140, start=160, bottom=140, end=160)
    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_after = Pt(3)
    title_text = clean_text(title) if title else style["default_title"]
    r = p0.add_run(title_text)
    set_font(r, name="Liberation Serif", size=11, bold=True)
    r.font.color.rgb = RGBColor.from_string(style["border"])
    p1 = cell.add_paragraph()
    p1.paragraph_format.space_after = Pt(0)
    add_inline_runs(p1, body)
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def add_figure_image(document: Document, image_name: str, caption: str):
    image_path = IMAGE_DIR / image_name
    if not image_path.exists():  # el panel se movio a output/informes_html/ el 2026-10-05
        image_path = ROOT / "output" / "informes_html" / image_name
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if image_path.exists():
        run = p.add_run()
        try:
            run.add_picture(str(image_path), width=Inches(3.4))
        except Exception:
            run.add_text(f"[Imagen no disponible: {image_name}]")
    else:
        run = p.add_run(f"[Imagen no encontrada: {image_name}]")
        set_font(run, size=10)
    if caption:
        cap = document.add_paragraph(style="Caption")
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.add_run(clean_text(caption))


def add_list(document: Document, content: str, kind: str):
    item_pattern = re.compile(r"\\item(?:\[([^\]]*)\])?\s*")
    matches = list(item_pattern.finditer(content))
    for idx, match in enumerate(matches):
        label = match.group(1) or ""
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
        part = content[start:end].strip()
        if not part:
            continue
        p = document.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.28)
        p.paragraph_format.first_line_indent = Inches(-0.18)
        marker = f"{idx + 1}. " if kind == "enumerate" else "• "
        marker_run = p.add_run(marker)
        set_font(marker_run, name="Liberation Serif", size=11, bold=(kind == "description"))
        label = clean_text(label)
        if label:
            rr = p.add_run(label + " ")
            set_font(rr, name="Liberation Serif", size=11, bold=True)
        add_inline_runs(p, part)


def configure_section(section, first_page=False):
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(0.98)
    section.bottom_margin = Inches(0.98)
    section.left_margin = Inches(1.18)
    section.right_margin = Inches(0.98)
    section.header_distance = Inches(0.45)
    section.footer_distance = Inches(0.45)
    section.different_first_page_header_footer = first_page
    section.first_page_header.is_linked_to_previous = False
    section.first_page_footer.is_linked_to_previous = False

    header = section.header.paragraphs[0]
    clear_paragraph(header)
    header.alignment = WD_ALIGN_PARAGRAPH.LEFT
    header.paragraph_format.space_after = Pt(1)
    header.paragraph_format.tab_stops.add_tab_stop(Inches(6.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.SPACES)
    hr = header.add_run("Metodologia MIP y extension ambiental")
    set_font(hr, name="Liberation Serif", size=9.5)
    hr.italic = True
    header.add_run("\t")
    page_run = header.add_run()
    set_font(page_run, name="Liberation Serif", size=9.5)
    add_page_number(header)
    set_paragraph_bottom_border(header, color="808080", size="3")

    footer = section.footer.paragraphs[0]
    clear_paragraph(footer)
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.paragraph_format.space_before = Pt(0)
    footer_run = footer.add_run()
    set_font(footer_run, name="Liberation Serif", size=9.5)
    add_page_number(footer)

    if first_page:
        first_header = section.first_page_header.paragraphs[0]
        clear_paragraph(first_header)
        first_footer = section.first_page_footer.paragraphs[0]
        clear_paragraph(first_footer)
        first_footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        first_footer_run = first_footer.add_run()
        set_font(first_footer_run, name="Liberation Serif", size=9.5)
        add_page_number(first_footer)


def set_page_number_format(section, fmt="decimal", start=None):
    sect_pr = section._sectPr
    pg_num = sect_pr.find(qn("w:pgNumType"))
    if pg_num is None:
        pg_num = OxmlElement("w:pgNumType")
        sect_pr.append(pg_num)
    pg_num.set(qn("w:fmt"), fmt)
    if start is not None:
        pg_num.set(qn("w:start"), str(start))


def start_content_section(document, page_format="decimal", start=None):
    section = document.add_section(WD_SECTION_START.NEW_PAGE)
    configure_section(section, first_page=True)
    set_page_number_format(section, page_format, start)
    return section


def configure_document(document: Document):
    section = document.sections[0]
    configure_section(section, first_page=True)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Liberation Serif"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Liberation Serif")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Liberation Serif")
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.0

    for name, size in (("Title", 25), ("Heading 1", 23), ("Heading 2", 16), ("Heading 3", 13)):
        style = styles[name]
        style.font.name = "Liberation Serif"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Liberation Serif")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Liberation Serif")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(31, 78, 121)
        style.paragraph_format.space_before = Pt(14 if name != "Heading 3" else 10)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.keep_with_next = True

    styles["Caption"].font.name = "Liberation Serif"
    styles["Caption"].font.size = Pt(10)
    styles["Caption"].font.italic = True
    styles["Caption"].font.color.rgb = RGBColor(68, 68, 68)

    settings = document.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def add_cover(document: Document):
    bar = document.add_paragraph()
    bar.alignment = WD_ALIGN_PARAGRAPH.CENTER
    bar.paragraph_format.space_before = Pt(30)
    bar.paragraph_format.space_after = Pt(14)
    bar_run = bar.add_run(" ")
    set_font(bar_run, size=1)
    set_paragraph_bottom_border(bar, color="1F4E79", size="18")
    bar.paragraph_format.left_indent = Inches(2.85)
    bar.paragraph_format.right_indent = Inches(2.85)

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    r = p.add_run("Proyecto de matrices insumo producto")
    set_font(r, name="Liberation Serif", size=14, bold=False)
    r.font.small_caps = True
    r.font.color.rgb = RGBColor(31, 78, 121)
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(30)
    title_run = p.add_run("Metodologia para la construccion,\nauditoria y uso analitico de matrices\ninsumo producto")
    set_font(title_run, name="Liberation Serif", size=25, bold=True)
    title_run.font.color.rgb = RGBColor(31, 78, 121)
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(18)
    r = p.add_run("Version completa en LaTeX y documento editable")
    set_font(r, name="Liberation Serif", size=13)
    r.italic = True
    r.font.color.rgb = RGBColor(68, 68, 68)
    rule = document.add_paragraph()
    rule.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rule.paragraph_format.space_before = Pt(15)
    rule.paragraph_format.space_after = Pt(15)
    rule_run = rule.add_run(" ")
    set_font(rule_run, size=1)
    set_paragraph_bottom_border(rule, color="333333", size="5")

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.left_indent = Inches(0.35)
    p.paragraph_format.right_indent = Inches(0.35)
    p.paragraph_format.space_after = Pt(0)
    intro = p.add_run("Esta metodologia documenta el flujo reproducible desde los cuadros de oferta y utilizacion hasta las matrices Z, A, Leontief, distribucion B y Ghosh. Incluye las reglas de valoracion, la organizacion de los libros de calculo, los controles de consistencia, las excepciones por pais y el marco para la extension ambiental y de huella de carbono.")
    set_font(intro, name="Liberation Serif", size=11)

    spacer = document.add_paragraph()
    spacer.paragraph_format.space_before = Pt(45)
    meta = document.add_table(rows=3, cols=2)
    meta.autofit = False
    meta.columns[0].width = Inches(1.55)
    meta.columns[1].width = Inches(4.15)
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    metadata = [
        ("Alcance temporal:", "Argentina, Brasil, Colombia, Mexico y Uruguay"),
        ("Producto asociado:", "39 libros de matrices finales"),
        ("Fecha de version:", "Septiembre de 2026"),
    ]
    for row, (label, value) in zip(meta.rows, metadata):
        for cell in row.cells:
            set_cell_margins(cell, top=20, start=40, bottom=20, end=40)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tc_pr = cell._tc.get_or_add_tcPr()
            borders = tc_pr.first_child_found_in("w:tcBorders")
            if borders is None:
                borders = OxmlElement("w:tcBorders")
                tc_pr.append(borders)
            for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
                element = borders.find(qn(f"w:{edge}"))
                if element is None:
                    element = OxmlElement(f"w:{edge}")
                    borders.append(element)
                element.set(qn("w:val"), "nil")
        p0 = row.cells[0].paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r0 = p0.add_run(label)
        set_font(r0, name="Liberation Serif", size=11, bold=True)
        r0.font.color.rgb = RGBColor(31, 78, 121)
        p1 = row.cells[1].paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r1 = p1.add_run(value)
        set_font(r1, name="Liberation Serif", size=11)


def parse_latex_toc() -> List[Tuple[int, str, str]]:
    toc_path = SOURCE.with_suffix(".toc")
    if not toc_path.exists():
        return []
    entries: List[Tuple[int, str, str]] = []
    roman_pattern = re.compile(r"\\es@scroman\s*\{([^{}]+)\}")
    for line in toc_path.read_text(encoding="utf-8").splitlines():
        if "\\contentsline" not in line:
            continue
        match = re.search(r"\\contentsline\s*\{(chapter|section|subsection)\}\{(.*?)\}\{(.*?)\}\{([^{}]*)\}", line)
        if not match:
            continue
        kind, title_raw, page, _anchor = match.groups()
        title_raw = re.sub(r"\\numberline\s*\{([^{}]*)\}", r"\1 ", title_raw)
        title = clean_text(title_raw).strip()
        roman = roman_pattern.search(page)
        page_value = roman.group(1) if roman else clean_text(page)
        level = {"chapter": 1, "section": 2, "subsection": 3}[kind]
        entries.append((level, title, page_value))
    return entries


def parse_latex_lot() -> List[Tuple[str, str]]:
    lot_path = SOURCE.with_suffix(".lot")
    if not lot_path.exists():
        return []
    entries: List[Tuple[str, str]] = []
    for line in lot_path.read_text(encoding="utf-8").splitlines():
        match = re.search(r"\\contentsline\s*\{table\}\{\\numberline\s*\{([^{}]*)\}\{(.*?)\}\}\{([^{}]*)\}", line)
        if match:
            number, title_raw, page = match.groups()
            entries.append((f"Tabla {number} {clean_text(title_raw)}", clean_text(page)))
    return entries


def add_word_toc(document: Document):
    start_content_section(document, "lowerRoman", start=3)
    p = document.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(8)
    p.add_run("Indice general")
    for level, title, page in parse_latex_toc():
        q = document.add_paragraph()
        q.paragraph_format.left_indent = Inches(0.16 * max(0, level - 1))
        q.paragraph_format.first_line_indent = Inches(0)
        q.paragraph_format.space_after = Pt(1)
        q.paragraph_format.tab_stops.add_tab_stop(Inches(6.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        r = q.add_run(title)
        set_font(r, name="Liberation Serif", size=10.5 if level == 1 else 10, bold=(level == 1))
        r.font.color.rgb = RGBColor(31, 78, 121)
        q.add_run("\t")
        pr = q.add_run(page)
        set_font(pr, name="Liberation Serif", size=10)


def add_word_lot(document: Document):
    start_content_section(document, "lowerRoman", start=6)
    p = document.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(8)
    p.add_run("Indice de tablas")
    for title, page in parse_latex_lot():
        q = document.add_paragraph()
        q.paragraph_format.left_indent = Inches(0.15)
        q.paragraph_format.space_after = Pt(2)
        q.paragraph_format.tab_stops.add_tab_stop(Inches(6.0), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        r = q.add_run(title)
        set_font(r, name="Liberation Serif", size=10)
        r.font.color.rgb = RGBColor(31, 78, 121)
        q.add_run("\t")
        pr = q.add_run(page)
        set_font(pr, name="Liberation Serif", size=10)


def extract_headings(body: str) -> List[Tuple[int, str]]:
    headings: List[Tuple[int, str]] = []
    appendix_mode = False
    chapter = 0
    section = 0
    subsection = 0
    appendix = 0
    for line in body.splitlines():
        if line.strip() == r"\appendix":
            appendix_mode = True
            appendix = 0
            continue
        match = re.match(r"\\(chapter|section|subsection|subsubsection)(\*)?\{(.*)\}", line.strip())
        if not match:
            continue
        kind, star, raw = match.groups()
        title = clean_text(raw)
        if kind == "chapter":
            if star:
                if title != "Nota final de version":
                    headings.append((1, title))
            else:
                if appendix_mode:
                    appendix += 1
                    prefix = chr(64 + appendix)
                else:
                    chapter += 1
                    prefix = str(chapter)
                section = 0
                subsection = 0
                headings.append((1, f"{prefix}. {title}"))
        elif kind == "section":
            section += 1
            subsection = 0
            prefix = f"{chapter}.{section}" if not appendix_mode else f"{chr(64 + appendix)}.{section}"
            headings.append((2, f"{prefix} {title}"))
        elif kind == "subsection":
            subsection += 1
            prefix = f"{chapter}.{section}.{subsection}" if not appendix_mode else f"{chr(64 + appendix)}.{section}.{subsection}"
            headings.append((3, f"{prefix} {title}"))
    return headings


def add_chapter_heading(document: Document, title: str, chapter_number: int, appendix_mode: bool, appendix_number: int, starred: bool, frontmatter: bool, front_start: Optional[int] = None):
    if frontmatter:
        start_content_section(document, "lowerRoman", start=front_start or 1)
    else:
        page_start = None
        for level, toc_title, page in parse_latex_toc():
            normalized_toc = re.sub(r"^[A-Z0-9.]+\s+", "", clean_text(toc_title).strip())
            if level == 1 and normalized_toc == clean_text(title).strip() and page.isdigit():
                page_start = int(page)
                break
        start_content_section(document, "decimal", start=page_start)
    if not starred:
        label = f"Apendice {chr(64 + appendix_number)}" if appendix_mode else f"Capitulo {chapter_number}"
        label_p = document.add_paragraph()
        label_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        label_p.paragraph_format.space_before = Pt(2)
        label_p.paragraph_format.space_after = Pt(3)
        lr = label_p.add_run(label)
        set_font(lr, name="Liberation Serif", size=15, bold=False)
        lr.font.color.rgb = RGBColor(31, 78, 121)
    p = document.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(2 if not starred else 10)
    p.paragraph_format.space_after = Pt(18 if not starred else 10)
    r = p.add_run(title)
    set_font(r, name="Liberation Serif", size=24 if not starred else 20, bold=True)
    r.font.color.rgb = RGBColor(31, 78, 121)


def build():
    load_label_numbers()
    source_text = SOURCE.read_text(encoding="utf-8")
    body = source_text.split(r"\begin{document}", 1)[1].split(r"\end{document}", 1)[0]
    lines = body.splitlines()

    document = Document()
    configure_document(document)
    document.core_properties.title = "Metodologia para la construccion y auditoria de matrices insumo producto"
    document.core_properties.subject = "COU, MIP, Leontief, Ghosh y extension ambiental"
    document.core_properties.author = "Proyecto MIP Refactor"
    add_cover(document)
    clear_paragraph(document.sections[0].first_page_header.paragraphs[0])
    clear_paragraph(document.sections[0].first_page_footer.paragraphs[0])
    clear_paragraph(document.sections[0].header.paragraphs[0])
    clear_paragraph(document.sections[0].footer.paragraphs[0])

    in_content = False
    frontmatter = False
    mainmatter_started = False
    appendix_mode = False
    chapter_number = 0
    appendix_number = 0
    section_number = 0
    subsection_number = 0
    front_page_start = 1
    i = 0
    paragraph_buffer: List[str] = []

    def flush_paragraph():
        nonlocal paragraph_buffer
        if not paragraph_buffer:
            return
        text = " ".join(x.strip() for x in paragraph_buffer if x.strip())
        paragraph_buffer = []
        if not text:
            return
        p = document.add_paragraph()
        add_inline_runs(p, text)

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped == r"\frontmatter":
            in_content = True
            frontmatter = True
            i += 1
            continue
        if not in_content:
            i += 1
            continue
        if stripped == r"\mainmatter":
            flush_paragraph()
            frontmatter = False
            mainmatter_started = True
            i += 1
            continue
        if stripped in {r"\backmatter", r"\clearpage", r"\newpage", r"\appendix"}:
            flush_paragraph()
            if stripped == r"\appendix":
                appendix_mode = True
                appendix_number = 0
            i += 1
            continue
        if stripped == r"\tableofcontents":
            flush_paragraph()
            add_word_toc(document)
            i += 1
            continue
        if stripped == r"\listoftables":
            flush_paragraph()
            add_word_lot(document)
            i += 1
            continue
        if stripped.startswith(r"\addcontentsline") or stripped.startswith(r"\setcounter"):
            i += 1
            continue

        heading_match = re.match(r"\\(chapter|section|subsection|subsubsection)(\*)?\{(.*)\}", stripped)
        if heading_match:
            flush_paragraph()
            kind, star, raw_title = heading_match.groups()
            title = clean_text(raw_title)
            if kind == "chapter":
                if not star:
                    if appendix_mode:
                        appendix_number += 1
                        prefix = chr(64 + appendix_number)
                    else:
                        chapter_number += 1
                        prefix = str(chapter_number)
                    section_number = 0
                    subsection_number = 0
                add_chapter_heading(document, title, chapter_number, appendix_mode, appendix_number, star == "*", frontmatter, front_page_start)
                if star == "*" and frontmatter:
                    front_page_start += 1
            elif kind == "section":
                section_number += 1
                subsection_number = 0
                prefix = f"{chapter_number}.{section_number}" if not appendix_mode else f"{chr(64 + appendix_number)}.{section_number}"
                p = document.add_paragraph(style="Heading 2")
                r = p.add_run(f"{prefix} {title}")
                set_font(r, name="Liberation Serif", size=16, bold=True)
                r.font.color.rgb = RGBColor(31, 78, 121)
            elif kind == "subsection":
                subsection_number += 1
                prefix = f"{chapter_number}.{section_number}.{subsection_number}" if not appendix_mode else f"{chr(64 + appendix_number)}.{section_number}.{subsection_number}"
                p = document.add_paragraph(style="Heading 3")
                r = p.add_run(f"{prefix} {title}")
                set_font(r, name="Liberation Serif", size=13, bold=True)
                r.font.color.rgb = RGBColor(31, 78, 121)
            else:
                p = document.add_paragraph(style="Heading 3")
                r = p.add_run(title)
                set_font(r, name="Liberation Serif", size=13, bold=True)
                r.font.color.rgb = RGBColor(68, 68, 68)
            i += 1
            continue

        if stripped.startswith(r"\begin{equation}"):
            flush_paragraph()
            eq: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{equation}"):
                eq.append(lines[i])
                i += 1
            add_omml_equation(document, " ".join(eq))
            i += 1
            continue

        if stripped.startswith(r"\begin{thebibliography}"):
            flush_paragraph()
            bib_lines: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{thebibliography}"):
                bib_lines.append(lines[i])
                i += 1
            bib_text = "\n".join(bib_lines)
            refs = re.findall(r"\\bibitem\{[^{}]*\}\s*(.*?)(?=\\bibitem\{|\Z)", bib_text, flags=re.S)
            for ref in refs:
                p = document.add_paragraph(style="List Bullet")
                add_inline_runs(p, " ".join(ref.split()))
            i += 1
            continue

        if stripped.startswith(r"\begin{align}"):
            flush_paragraph()
            eq = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{align}"):
                eq.append(lines[i])
                i += 1
            add_omml_equation(document, " ".join(eq))
            i += 1
            continue

        box_match = re.match(r"\\begin\{(notabox|advertenciabox)\}(?:\[(.*?)\])?\s*$", stripped)
        if box_match:
            flush_paragraph()
            kind, title = box_match.groups()
            end_token = r"\end{" + kind + "}"
            body_lines: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(end_token):
                if lines[i].strip():
                    body_lines.append(lines[i].strip())
                i += 1
            add_highlight_box(document, kind, title or "", " ".join(body_lines))
            i += 1
            continue

        if stripped.startswith(r"\begin{figure}"):
            flush_paragraph()
            fig_lines: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(r"\end{figure}"):
                fig_lines.append(lines[i])
                i += 1
            fig_text = "\n".join(fig_lines)
            img_match = re.search(r"\\includegraphics(?:\[[^\]]*\])?\{([^{}]*)\}", fig_text)
            cap_match = re.search(r"\\caption\{([^{}]*)\}", fig_text)
            if img_match:
                add_figure_image(document, img_match.group(1).strip(), cap_match.group(1) if cap_match else "")
            i += 1
            continue

        if stripped.startswith(r"\begin{table}") or stripped.startswith(r"\begin{longtable}") or stripped.startswith(r"\begin{tabular"):
            flush_paragraph()
            if stripped.startswith(r"\begin{table}"):
                end_token = r"\end{table}"
            elif stripped.startswith(r"\begin{longtable}"):
                end_token = r"\end{longtable}"
            else:
                end_token = r"\end{tabular}"
            block: List[str] = []
            if stripped.startswith(r"\begin{tabular"):
                block.append(line)
            i += 1
            depth = 1
            while i < len(lines):
                current = lines[i]
                if current.strip().startswith(end_token):
                    depth -= 1
                    if depth == 0:
                        break
                block.append(current)
                i += 1
            caption, rows = parse_table(block)
            add_table(document, caption, rows)
            i += 1
            continue

        if stripped.startswith(r"\begin{itemize}") or stripped.startswith(r"\begin{enumerate}") or stripped.startswith(r"\begin{description}"):
            flush_paragraph()
            kind = "itemize" if "itemize" in stripped else "enumerate" if "enumerate" in stripped else "description"
            end_token = r"\end{" + kind + "}"
            items: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(end_token):
                items.append(lines[i])
                i += 1
            add_list(document, " ".join(items), kind)
            i += 1
            continue

        if stripped.startswith(r"\begin{center}") or stripped.startswith(r"\end{center}"):
            i += 1
            continue
        if stripped.startswith((r"\centering", r"\vspace", r"\rule", r"\begin{titlepage}", r"\end{titlepage}")):
            i += 1
            continue
        if not stripped:
            flush_paragraph()
            i += 1
            continue

        paragraph_buffer.append(stripped)
        i += 1

    flush_paragraph()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document.save(OUTPUT)
    print(f"created {OUTPUT}")


if __name__ == "__main__":
    build()
