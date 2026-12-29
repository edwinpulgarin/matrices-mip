"""
Arma el informe final: preámbulo, portada, partes, anexos y referencias; compila el PDF.

    py -3 scripts/informe_final_armar.py            → reports/informe_final/informe_final.pdf
    py -3 scripts/informe_final_armar.py --sin-pdf  → solo las fuentes (informe_final.tex e informe_final_cuerpo.tex)

informe_final_cuerpo.tex lleva todo el contenido en un solo archivo (sin preámbulo ni portada): es la fuente común
del PDF y del Word (scripts/build_informe_final_docx.py).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import informe_final as IF  # noqa: E402
import informe_final_mip as MIP  # noqa: E402
import informe_final_partes as IP  # noqa: E402
import informe_final_textos as TX  # noqa: E402

OUT = IF.OUT

# ═══════════════════════════════════════════ ajustes de títulos ═══════════════════════════════════════════

RENOMBRAR = {
    "amb": {"Resultados": "Resultados de la extensión ambiental", "Fichas por país": "Fichas ambientales por país"},
    "emp": {"Alcance": "Alcance de la cuenta de empleo", "Fuentes": "Fuentes del empleo",
            "Método": "Método: del empleo de cuentas nacionales a la MIP", "Resultados": "Resultados del empleo",
            "Limitaciones": "Limitaciones de la cuenta de empleo", "Reproducción": "Reproducción de los libros de empleo"},
    "est": {"Alcance": "Alcance del análisis estructural", "Datos": "Datos del análisis estructural",
            "Resultados": "Resultados del análisis estructural"},
    "mip": {"Conclusiones metodológicas": "Conclusiones de la construcción de las matrices"},
    "anx_amb": {"Reproducibilidad": "Reproducibilidad de la extensión ambiental",
                "Anexo estadístico": "Anexo estadístico de la extensión ambiental"},
}


def renombrar(t: str, mapa: dict) -> str:
    for a, n in mapa.items():
        t = re.sub(r"\\chapter\{" + re.escape(a) + r"\}", lambda m: "\\chapter{" + n + "}", t)
    return t


def bajar(t: str) -> str:
    """Un nivel abajo, para llevar un capítulo al registro de cambios."""
    t = re.sub(r"\\subsection(\*?)\{", r"\\subsubsection\1{", t)
    t = re.sub(r"\\section(\*?)\{", r"\\subsection\1{", t)
    t = re.sub(r"\\chapter(\*?)\{", r"\\section\1{", t)
    return t


def extraer(t: str, patron: str, fin: str) -> tuple[str, str]:
    m = re.search(patron, t)
    if not m:
        raise ValueError(f"no se encontró {patron}")
    f = re.search(fin, t[m.end():])
    j = m.end() + (f.start() if f else len(t) - m.end())
    return t[:m.start()] + t[j:], t[m.start():j]


# ═══════════════════════════════════════════ referencias ═══════════════════════════════════════════

REF_MIP = [
    "Naciones Unidas, Comisión Europea, Fondo Monetario Internacional, Organización para la Cooperación y el Desarrollo Económicos y Banco Mundial (2009). \\emph{Sistema de Cuentas Nacionales 2008}. Nueva York: Naciones Unidas.",
    "Naciones Unidas (2018). \\emph{Handbook on Supply and Use Tables and Input-Output Tables with Extensions and Applications}. Studies in Methods, Series F, No.~74, Rev.~1. Nueva York: Naciones Unidas.",
    "Leontief, W. (1941). \\emph{The Structure of American Economy, 1919--1929}. Cambridge (Mass.): Harvard University Press.",
    "Leontief, W. (1986). \\emph{Input-Output Economics}, 2.ª ed. Nueva York: Oxford University Press.",
    "Ghosh, A. (1958). Input-Output Approach in an Allocation System. \\emph{Economica}, 25(97), 58--64.",
    "Miller, R. E. y Blair, P. D. (2009). \\emph{Input-Output Analysis: Foundations and Extensions}, 2.ª ed. Cambridge: Cambridge University Press.",
    "Eurostat (2008). \\emph{Eurostat Manual of Supply, Use and Input-Output Tables}. Luxemburgo: Comisión Europea.",
    "Lenzen, M. (2001). Errors in Conventional and Input-Output-Based Life-Cycle Inventories. \\emph{Journal of Industrial Ecology}, 4(4), 127--148.",
    "Rasmussen, P. N. (1956). \\emph{Studies in Inter-Sectoral Relations}. Amsterdam: North-Holland.",
    "Peters, G. P. (2008). From Production-Based to Consumption-Based National Emission Inventories. \\emph{Ecological Economics}, 65(1), 13--23.",
]


def _items(t: str) -> list[str]:
    out = []
    i = 0
    while True:
        k = t.find("\\refitem{", i)
        if k < 0:
            break
        g, i = IP.grupo(t, k + len("\\refitem"))
        out.append(re.sub(r"\s+", " ", g).strip())
    if not out:
        for it in re.split(r"\\item\b", t)[1:]:
            it = re.sub(r"\\end\{itemize\}.*$", "", it, flags=re.S)
            out.append(re.sub(r"\s+", " ", it).strip())
    return out


def _clave(s: str) -> tuple[str, str]:
    a = IP.sin_tilde(re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ ]", " ", s)).lower().split()
    y = re.search(r"(19|20)\d\d", s)
    return (a[0] if a else "", y.group(0) if y else "")


def referencias(P: dict) -> str:
    amb = P["amb"]["refs"]
    amb = re.sub(r"\\(begingroup|endgroup|small)\b", "", amb)
    amb = re.sub(r"\\setlength\{[^}]*\}\{[^}]*\}", "", amb)
    amb = re.sub(r"\\newcommand\{\\refitem\}\[1\]\{[^\n]*\}", "", amb)
    amb = re.sub(r"\\addcontentsline\{[^}]*\}\{[^}]*\}\{[^}]*\}", "", amb)
    grupos = []
    for m in re.finditer(r"\\section\*\{([^}]*)\}(.*?)(?=\\section\*\{|$)", amb, re.S):
        grupos.append((m.group(1), _items(m.group(2))))
    biblio = list(REF_MIP)
    oficiales = []
    for t, its in grupos:
        if t.startswith("Marco"):
            biblio += its
    for p in ("emp", "est"):
        for it in _items(P[p]["refs"]):
            (oficiales if re.match(r"(DANE|Fuentes estad)", it) else biblio).append(it)
    unicos: dict[tuple, str] = {}
    preferidas = {_clave(s) for s in REF_MIP}          # la versión normalizada manda sobre las variantes de las notas
    for it in biblio:
        k = _clave(it)
        if k not in unicos or (k not in preferidas and len(it) > len(unicos[k])):
            unicos[k] = it
    biblio = sorted(unicos.values(), key=lambda s: IP.sin_tilde(s).lower())
    partes = ["\\section*{Bibliografía metodológica}", *[f"\\refitem{{{s}}}" for s in biblio]]
    for t, its in grupos:
        if t.startswith("Marco"):
            continue
        partes += [f"\\section*{{{t}}}", *[f"\\refitem{{{s}}}" for s in its]]
    partes += ["\\section*{Fuentes estadísticas del empleo y del análisis estructural}", *[f"\\refitem{{{s}}}" for s in oficiales]]
    return ("\\chapter*{Referencias}\n\\addcontentsline{toc}{chapter}{Referencias}\n\\markboth{Referencias}{}\n\n"
            + "\n\n".join(partes))


# ═══════════════════════════════════════════ preámbulo y portada ═══════════════════════════════════════════

PREAMBULO = r"""\documentclass[11pt,a4paper,oneside,openany]{book}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[spanish,es-noshorthands,es-tabla,es-nodecimaldot]{babel}
\spanishplainpercent
\usepackage{amsmath,mathtools}
\usepackage{XCharter}
\usepackage[charter,vvarbb]{newtxmath}
\usepackage[defaultsans,lining,scale=0.94]{lato}
\usepackage{bm}
\renewcommand{\ttdefault}{lmtt}
\usepackage[final]{microtype}
\usepackage[a4paper,top=2.7cm,bottom=2.6cm,left=2.7cm,right=2.4cm,headheight=15pt,headsep=0.75cm,footskip=1.1cm]{geometry}
\usepackage{booktabs,tabularx,longtable,multirow,array,makecell}
\usepackage{siunitx}
\usepackage{enumitem}
\usepackage[table]{xcolor}
\usepackage{graphicx}
\usepackage{float}
\usepackage{caption}
\usepackage{pdflscape}
\usepackage[skins,breakable]{tcolorbox}
\usepackage{tikz}
\usepackage{titlesec,titletoc}
\usepackage{fancyhdr}
\usepackage{xurl}
\usepackage[hidelinks,unicode,bookmarksnumbered]{hyperref}
\usepackage{bookmark}
\graphicspath{{figuras/}}

% ── paleta (la de la presentación: azul institucional y derivados) ──
\definecolor{az}{HTML}{036BAA}
\definecolor{mar}{HTML}{023E66}
\definecolor{cie}{HTML}{6FB8E0}
\definecolor{pal}{HTML}{E8F1F8}
\definecolor{nar}{HTML}{E08A1E}
\definecolor{gri}{HTML}{5F7080}
\definecolor{tea}{HTML}{1B8A74}
\definecolor{txt}{HTML}{1B2733}
% nombres que usan las notas originales
\colorlet{azul}{mar}\colorlet{gris}{gri}\colorlet{fondo}{pal}
\colorlet{azulmetodo}{mar}\definecolor{grisclaro}{HTML}{F3F7FA}\colorlet{gristexto}{gri}\colorlet{verdecontrol}{tea}

\hypersetup{colorlinks=true,linkcolor=mar,urlcolor=az,citecolor=az,
  pdftitle={Matrices insumo-producto de cinco países de América Latina: informe final},
  pdfauthor={Equipo del proyecto MIP},pdfsubject={Construcción de las MIP, extensiones ambiental y de empleo, análisis estructural}}

\sisetup{output-decimal-marker={,}, group-separator={\,}, group-minimum-digits=4}
\captionsetup{font={small},labelfont={bf,sf,color=az},textfont={sf},format=hang,justification=raggedright,singlelinecheck=false,skip=6pt}
\captionsetup[table]{position=top}
\setlist{itemsep=2pt,topsep=4pt}
\setlist[itemize]{label=\textcolor{az}{\small$\blacksquare$}}
\renewcommand{\arraystretch}{1.18}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.55em plus 0.1em}
\setcounter{tocdepth}{1}
\setcounter{secnumdepth}{2}
\raggedbottom

% ── títulos ──
\titleformat{\chapter}[display]{\sffamily\color{mar}}
  {\fontsize{46}{46}\selectfont\bfseries\color{cie}\thechapter}{4pt}
  {\LARGE\bfseries\raggedright}[\vspace{4pt}{\color{az}\titlerule[1pt]}]
\titleformat{name=\chapter,numberless}[display]{\sffamily\color{mar}}{}{0pt}
  {\LARGE\bfseries\raggedright}[\vspace{4pt}{\color{az}\titlerule[1pt]}]
\titlespacing*{\chapter}{0pt}{-6pt}{22pt}
\titleformat{\section}{\sffamily\Large\bfseries\color{mar}}{\textcolor{az}{\thesection}}{0.7em}{}
\titleformat{\subsection}{\sffamily\large\bfseries\color{mar}}{\textcolor{az}{\thesubsection}}{0.7em}{}
\titleformat{\subsubsection}{\sffamily\normalsize\bfseries\color{gri}}{\thesubsubsection}{0.6em}{}
\titleformat{\paragraph}[runin]{\sffamily\normalsize\bfseries\color{mar}}{}{0pt}{}
\titlespacing*{\section}{0pt}{16pt}{6pt}
\titlespacing*{\subsection}{0pt}{12pt}{4pt}
\titlespacing*{\paragraph}{0pt}{8pt}{0.6em}

% ── índice ──
\titlecontents{part}[0pt]{\addvspace{14pt}\sffamily\bfseries\large\color{az}}{Parte \thecontentslabel\quad}{}{\hfill\contentspage}[\addvspace{4pt}]
\titlecontents{chapter}[2.2em]{\addvspace{5pt}\sffamily\bfseries\color{mar}}{\contentslabel{2.2em}}{\hspace*{-2.2em}}{\hfill\contentspage}
\titlecontents{section}[5em]{\sffamily\small}{\contentslabel{2.8em}}{\hspace*{-2.8em}}{\titlerule*[0.6pc]{.}\contentspage}
\titlecontents{table}[3.2em]{\small}{\contentslabel{3.2em}}{\hspace*{-3.2em}}{\titlerule*[0.6pc]{.}\contentspage}
\titlecontents{figure}[3.2em]{\small}{\contentslabel{3.2em}}{\hspace*{-3.2em}}{\titlerule*[0.6pc]{.}\contentspage}

% ── encabezados y pies ──
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\chaptermark}[1]{\markboth{\ifnum\value{chapter}>0 \thechapter.\ \fi#1}{}}
\fancyhead[L]{\sffamily\footnotesize\color{gri}\nouppercase{\leftmark}}
\fancyhead[R]{\sffamily\footnotesize\color{gri}Informe final · MIP de cinco países}
\fancyfoot[R]{\sffamily\footnotesize\bfseries\color{mar}\thepage}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\headrule}{{\color{pal}\hrule height\headrulewidth width\headwidth}}
\fancypagestyle{plain}{\fancyhf{}\fancyfoot[R]{\sffamily\footnotesize\bfseries\color{mar}\thepage}\renewcommand{\headrulewidth}{0pt}}

% ── notación y macros de las notas ──
\newcommand{\vect}[1]{\bm{#1}}
\newcommand{\mat}[1]{\mathbf{#1}}
\newcommand{\diag}[1]{\hat{\vect{#1}}}
\newcommand{\T}{^{\mathsf{T}}}
\newcommand{\Gg}{\,\mathrm{Gg\;CO_2eq}}
\newcommand{\R}{\mathbb{R}}
\newcommand{\diagop}[1]{\operatorname{diag}\!\left(#1\right)}
\newcommand{\tr}[1]{\operatorname{tr}\!\left(#1\right)}
\newcommand{\norma}[1]{\left\lVert #1\right\rVert}
\newcommand{\titulo}[1]{\textbf{#1}}
\newcommand{\nota}[1]{\emph{#1}}
\newcolumntype{L}{>{\raggedright\arraybackslash}X}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}
\newcolumntype{P}[1]{>{\raggedright\arraybackslash}p{#1}}
\newcommand{\refitem}[1]{\par\noindent\hangindent=1.5em\hangafter=1 {\small #1}\par\smallskip}
\newcommand{\recuadro}[1]{\begin{tcolorbox}[enhanced,breakable,colback=pal,colframe=pal,boxrule=0pt,arc=1.6mm,
  left=8pt,right=8pt,top=6pt,bottom=6pt,before skip=8pt,after skip=8pt]#1\end{tcolorbox}}
\newtcolorbox{notabox}[1][Nota]{enhanced,breakable,colback=pal,colframe=mar,coltitle=white,colbacktitle=mar,
  fonttitle=\sffamily\bfseries\small,boxrule=0.5pt,arc=1.6mm,left=8pt,right=8pt,top=5pt,bottom=5pt,title={#1}}
\newtcolorbox{advertenciabox}[1][Advertencia]{enhanced,breakable,colback=tea!7!white,colframe=tea,coltitle=white,
  colbacktitle=tea,fonttitle=\sffamily\bfseries\small,boxrule=0.5pt,arc=1.6mm,left=8pt,right=8pt,top=5pt,bottom=5pt,title={#1}}

% ── página de cada parte ──
\newcommand{\parte}[3]{%
  \clearpage\thispagestyle{empty}%
  \refstepcounter{part}\label{#1}%
  \phantomsection\addcontentsline{toc}{part}{\protect\numberline{\thepart}#2}%
  \markboth{#2}{}%
  \begin{tikzpicture}[remember picture,overlay]
    \fill[mar] (current page.north west) rectangle (current page.south east);
    \foreach \i in {0,...,7}{\foreach \j in {0,...,7}{
      \pgfmathsetmacro{\o}{\i==\j ? 0.85 : 0.08+0.18*abs(sin(37*\i+71*\j))}
      \fill[white,opacity=\o,rounded corners=1.2pt] ([xshift=-6.2cm+\j*0.62cm,yshift=-3.2cm-\i*0.62cm]current page.north east) rectangle ++(0.5cm,0.5cm);}}
    \node[anchor=north west,text width=13.5cm,align=left,text=cie,font=\sffamily\bfseries\fontsize{20}{24}\selectfont]
      at ([xshift=2.7cm,yshift=-10.6cm]current page.north west) {Parte \thepart};
    \node[anchor=north west,text width=13.5cm,align=left,text=white,font=\sffamily\bfseries\fontsize{34}{40}\selectfont]
      at ([xshift=2.7cm,yshift=-11.8cm]current page.north west) {#2};
    \node[anchor=north west,text width=12.5cm,align=left,text=pal,font=\sffamily\large]
      at ([xshift=2.7cm,yshift=-16.4cm]current page.north west) {#3};
  \end{tikzpicture}%
  \clearpage}
"""

PORTADA = r"""
\begin{titlepage}
\begin{tikzpicture}[remember picture,overlay]
  \fill[white] (current page.north west) rectangle (current page.south east);
  \fill[az,rounded corners=26pt] ([xshift=-8.6cm,yshift=-1.2cm]current page.north east) rectangle ([xshift=-1.1cm,yshift=-15.4cm]current page.north east);
  \foreach \i in {0,...,8}{\foreach \j in {0,...,8}{
    \pgfmathsetmacro{\o}{\i==\j ? 1 : 0.10+0.5*abs(sin(53*\i+97*\j))}
    \ifnum\i=\j \fill[nar,rounded corners=1.6pt] ([xshift=-7.75cm+\j*0.68cm,yshift=-3.0cm-\i*0.68cm]current page.north east) rectangle ++(0.56cm,0.56cm);
    \else \fill[white,opacity=\o,rounded corners=1.6pt] ([xshift=-7.75cm+\j*0.68cm,yshift=-3.0cm-\i*0.68cm]current page.north east) rectangle ++(0.56cm,0.56cm);\fi}}
  \node[anchor=north west] at ([xshift=2.2cm,yshift=-1.6cm]current page.north west) {\includegraphics[width=2.3cm]{../../assets/cepal_logo.png}};
  \node[anchor=north west,text width=15.2cm,align=left,inner sep=0pt] at ([xshift=2.2cm,yshift=-17.2cm]current page.north west) {%
    {\sffamily\bfseries\color{mar}\fontsize{30}{35}\selectfont\spaceskip=0.27em plus 0.08em\hyphenpenalty=10000 Matrices insumo-producto de\\cinco países de América Latina\par}
    \vspace{14pt}
    {\sffamily\Large\color{txt}\hyphenpenalty=10000 Construcción, extensiones ambiental y de empleo, y análisis estructural\\de Argentina, Brasil, Colombia, México y Uruguay\par}
    \vspace{30pt}
    {\sffamily\bfseries\large\color{az} Informe final: metodología y resultados\par}
    \vspace{6pt}
    {\sffamily\color{gri} FECHA\par}};
\end{tikzpicture}
\end{titlepage}
"""


def ficha() -> str:
    return rf"""
\thispagestyle{{empty}}
\vspace*{{\fill}}
{{\sffamily\small
\begin{{tabular}}{{@{{}}>{{\bfseries}}p{{3.6cm}}p{{11.4cm}}@{{}}}}
\textcolor{{mar}}{{Título}} & Matrices insumo-producto de cinco países de América Latina. Informe final: metodología y resultados \\[4pt]
\textcolor{{mar}}{{Versión}} & Final, {IF.FECHA} \\[4pt]
\textcolor{{mar}}{{Cobertura}} & 39 matrices insumo-producto (38 país-año, 1997--2024), 36 matrices ambientales, 35 matrices con empleo, 5 análisis estructurales y la serie de México estimada por el INEGI (16 matrices, 2003--2018) \\[4pt]
\textcolor{{mar}}{{Contenido}} & Método y resultados de la construcción de las matrices, la extensión ambiental, la cuenta de empleo y el análisis estructural; el multiplicador de empleo paso a paso, los sectores dominantes y las conclusiones \\[4pt]
\textcolor{{mar}}{{Fuentes}} & Cuadros de oferta y utilización y matrices de los institutos de estadística (INDEC, IBGE, DANE, INEGI, BCU), inventarios nacionales de gases de efecto invernadero y encuestas de hogares de cada país \\[4pt]
\textcolor{{mar}}{{Elaboración}} & Equipo del proyecto MIP \\
\end{{tabular}}}}
\clearpage
"""


# ═══════════════════════════════════════════ armado ═══════════════════════════════════════════

DESC = {
    "mip": "Cómo se construyen 39 matrices insumo-producto desde los cuadros oficiales de oferta y utilización, cómo se comprobaron y qué muestran: multiplicadores, contenido importado y sectores clave.",
    "amb": "Cómo el inventario oficial de gases de efecto invernadero de cada país llega a las actividades de la matriz, y qué dicen las intensidades, los multiplicadores y las huellas.",
    "emp": "El empleo por actividad, sexo, calificación y ocupación; los multiplicadores de empleo, con su numerador y su denominador, y los sectores prioritarios.",
    "est": "Encadenamientos, insumos importados, remuneraciones por sexo y área, hogares por grupo de ingreso y el modelo tipo II.",
    "sin": "Producción, emisiones y empleo en cuatro cuadrantes: qué sectores dominan por sí mismos y a través de su cadena. Conclusiones del proyecto.",
}


CAP = lambda t: r"\\chapter\{" + re.escape(t) + r"\}"  # noqa: E731
# Capítulos de las notas que hablan del repositorio, de los libros de Excel o de versiones anteriores: el informe final
# se limita al método y a los resultados.
FUERA = {
    "amb": [CAP("Cambios frente a la entrega del 23 de octubre de 2026"), CAP("El libro de cada matriz ambiental")],
    "emp": [r"\\section\{Cambios frente a la versión del 3 de diciembre de 2026\}", CAP("Reproducción de los libros de empleo")],
    "est": [CAP("Archivos y reproducción")],
    "anx_amb": [CAP("Reproducibilidad de la extensión ambiental")],
}

# Frases que suponían trabajo por hacer o remitían a archivos y versiones anteriores. Cada una debe aparecer: si la
# nota de origen cambia, el armado se detiene en vez de dejar pasar el texto viejo.
LIMPIEZA = {
    "amb": [
        ("Esta nota documenta cómo se construyeron las \\textbf{matrices ambientales} que acompañan a las Matrices\n"
         "Insumo-Producto (MIP) del proyecto: un vector de emisiones de gases de efecto invernadero (GEI) por actividad\n"
         "económica, \\emph{exactamente a la misma resolución que la MIP publicada}, y los indicadores que resultan de\n"
         "acoplarlo a la inversa de Leontief: intensidades directas, multiplicadores ambientales y huella de la demanda\n"
         "final.\n\nCuatro principios guían la construcción:",
         "La matriz insumo-producto dice cuánto compra cada actividad a las demás; esta parte le agrega cuánto emite. Para\n"
         "cada matriz de la Parte~\\ref{parte:mip} se arma un vector de emisiones de gases de efecto invernadero (GEI) con\n"
         "\\emph{exactamente las mismas actividades}, y al cruzarlo con la inversa de Leontief se obtienen tres medidas: lo\n"
         "que emite cada actividad por unidad producida, lo que arrastra su demanda a lo largo de la cadena y la huella de\n"
         "cada compra final.\n\nEl vector se construyó con cuatro reglas:"),
        ("País & Entrega del 23 de octubre & Vigente & Sin flotas \\\\", "País & Vigente & Sin flotas \\\\"),
        ("\\begin{tabular}{@{}lccc@{}}\n\\toprule\nPaís & Vigente", "\\begin{tabular}{@{}lcc@{}}\n\\toprule\nPaís & Vigente"),
        ("Argentina 2018 & 40{,}4\\,\\% & ", "Argentina 2018 & "), ("Brasil 2018 & 35{,}2\\,\\% & ", "Brasil 2018 & "),
        ("Colombia 2018 & 46{,}1\\,\\% & ", "Colombia 2018 & "), ("México 2018 & 43{,}3\\,\\% & ", "México 2018 & "),
        ("Uruguay 2017 & 39{,}6\\,\\% & ", "Uruguay 2017 & "),
        (" Conviene preguntar a INEGI dónde\n        registra el servicio público.", ""),
        ("Se aplicó sólo a las emisiones directas; conviene confirmarlo con DINACEA.", "Se aplicó sólo a las emisiones directas."),
        ("\\item \\textbf{Trazabilidad.} Cada cifra del libro se puede seguir, con fórmulas vivas de Excel, desde la celda\n"
         "        de la fuente oficial hasta el multiplicador. La hoja «Correspondencia fuente $\\leftrightarrow$ MIP» resume el\n"
         "        emparejamiento entre la clasificación del inventario y la de la MIP.",
         "\\item \\textbf{Trazabilidad.} Cada cifra se puede seguir desde la categoría del inventario oficial hasta el\n"
         "        multiplicador, pasando por el emparejamiento entre la clasificación del inventario y la de la MIP."),
        ("tabla~\\ref{amb:tab:tipos}, que es la columna «Tipo de correspondencia» de la hoja de correspondencia.",
         "tabla~\\ref{amb:tab:tipos}."),
        ("Ninguna desde el 27 de noviembre de 2026 (sección~\\ref{amb:sec:cierre}). La columna se conserva en los libros como control y vale cero",
         "Ninguna: toda la emisión tiene dueño (sección~\\ref{amb:sec:cierre})"),
        ("La fuente la reporta en cero. Queda en la hoja~5 y no genera ninguna asociación con actividades",
         "La fuente la reporta en cero y no genera ninguna asociación con actividades"),
        ("La hoja de correspondencia indica, para cada categoría con emisión, su grado de confianza",
         "Cada categoría con emisión tiene un grado de confianza"),
        ("Es el principal control de\nla hoja «4. Huella demanda final» y se cumple en los 36 libros con un error menor",
         "Es el principal control de\nla huella y se cumple en las 36 matrices con un error menor"),
        ("(y lo no asignado, que desde el cierre de la sección~\\ref{amb:sec:cierre} es cero)", "(lo no asignado es cero; sección~\\ref{amb:sec:cierre})"),
        ("\\item \\textbf{Territorial, no de consumo.} Ver sección~5.",
         "\\item \\textbf{Territorial, no de consumo.} La huella cuenta solo lo emitido dentro de cada país; las emisiones "
         "contenidas en los insumos importados quedan fuera."),
    ],
    "emp": [
        ("El equipo pidió analizar el empleo de los sectores prioritarios con las encuestas de hogares: el vector de requerimientos directos de empleo, el multiplicador y las ocupaciones de esos sectores. Ese trabajo se entregó para un año por país (libros \\texttt{Multiplicadores\\_empleo\\_<País>\\_<Año>.xlsx}). Este documento describe el paso siguiente: \\textbf{llevar todo el empleo a las propias MIP}",
         "Detrás de cada compra final hay trabajo: el de la actividad que vende y el de todos sus proveedores. Esta parte lo mide. Para eso \\textbf{lleva el empleo oficial de cada país a las propias MIP}, lo abre por sexo, calificación y ocupación con las encuestas de hogares, y con eso calcula el empleo directo, el multiplicador y los sectores prioritarios"),
        (" (carpeta \\path{empleo/}), que se circuló al equipo para su validación.", "."),
        ("Nosotros no estimamos nada: las matrices", "Las matrices"),
        (" Por eso van en una serie aparte (\\texttt{empleo/MIP\\_con\\_empleo/Mexico\\_estimada\\_INEGI/}, panel \\texttt{resumen\\_panel\\_mexico\\_estimada\\_INEGI.csv}), que no entra",
         " Por eso van en una serie aparte, que no entra"),
        ("\\item \\textbf{Correspondencias propias}: las de Argentina y México no tienen respaldo en una correlativa oficial y están en validación por el equipo.",
         "\\item \\textbf{Correspondencias propias}: las de Argentina y México no tienen respaldo en una correlativa oficial; se construyeron con las reglas comunes de la sección~\\ref{emp:sec:puente}."),
        (" (que no se pudo descargar por script)", ""),
        ("Cada libro \\texttt{MIP\\_empleo\\_<País>\\_<Año>.xlsx} contiene:", "Cada matriz con empleo reúne:"),
        ("\\caption{Libros generados: años, actividades, unidad del empleo y encuesta de las aperturas}",
         "\\caption{Matrices con empleo: años, actividades, unidad del empleo y encuesta de las aperturas}"),
        ("De cada libro publicado (carpeta \\texttt{matrices/}) se toma", "De cada MIP de la Parte~\\ref{parte:mip} se toma"),
        ("\nLa tabla completa, código por código, está en el libro \\path{Correspondencias_CIIU_sector_MIP.xlsx}.\n", "\n"),
        ("se compararon rama por rama (\\texttt{reports/mexico\\_mip\\_estimada\\_inegi.md}).", "se compararon rama por rama."),
        ("(criterio acordado con el equipo)", ""),
    ],
    "est": [
        ("Este documento responde al plan de trabajo del equipo para el análisis estructural",
         "Esta parte presenta el análisis estructural"),
        ("Esta parte presenta el análisis estructural de las matrices insumo-producto (MIP) de Argentina, Brasil, Colombia, México y Uruguay:",
         "Las partes anteriores miden cuánto arrastra cada actividad. Esta mira cómo está hecha cada economía: qué "
         "actividades pesan en el PIB y en las exportaciones, cuáles están más encadenadas, cuánto de sus insumos viene de "
         "afuera, quién recibe los salarios y cómo gastan los hogares según su ingreso. El análisis tiene cinco piezas:"),
        ("\\textbf{Decisiones.} Se analizan \\emph{todas} las actividades (no una lista de sectores); los rankings",
         "Se analizan \\emph{todas} las actividades, no una lista elegida de antemano; los rankings"),
        ("El vector de empleo es el de \\texttt{scripts/empleo\\_multiplicadores.py}: puestos", "El vector de empleo es el de la Parte~\\ref{parte:emp}: puestos"),
        (" Es el mismo vector de los libros \\texttt{MIP\\_empleo\\_<País>\\_<Año>.xlsx}.", ""),
        ("con la correspondencia común del proyecto (\\texttt{scripts/empleo\\_puente.py}, libro \\texttt{Correspondencias\\_\\allowbreak CIIU\\_\\allowbreak sector\\_\\allowbreak MIP.xlsx}), la misma del empleo:",
         "con la misma correspondencia del empleo (sección~\\ref{emp:sec:puente}):"),
        ("\\textbf{Entregables.} Un libro Excel por país (carpeta \\texttt{reports/estructural/}, 14 hojas, sólo valores), este documento (PDF y Word) y un informe HTML. Todas las cifras salen de los scripts listados en la sección~\\ref{est:sec:repro}; ninguna se escribió a mano.", ""),
        ("de origen doméstico de cada libro publicado (\\texttt{matrices/<País>/}):", "de origen doméstico de la Parte~\\ref{parte:mip}:"),
        ("; la hoja «Consumo hogares por grupo» del libro muestra el ajuste por columna.", "."),
        ("\\chapter{Limitaciones y pendientes}", "\\chapter{Limitaciones del análisis estructural}"),
        ("\\item \\textbf{Uruguay}: falta la ENGIH 2016-17 (se descarga con registro en el portal del INE). Sin ella no hay apertura del consumo por grupo de ingreso: se cierra",
         "\\item \\textbf{Uruguay}: no hay apertura del consumo por grupo de ingreso, porque la encuesta de gastos (ENGIH 2016-17) no se incorporó; se cierra"),
    ],
}


def limpiar(t: str, cambios: list) -> str:
    for viejo, nuevo in cambios:
        if viejo not in t:
            raise ValueError(f"no se encontró: {viejo[:90]}")
        t = t.replace(viejo, nuevo)
    for viejo, nuevo in [("En total son 36 libros. No se genera libro para", "En total son 36 matrices. No se genera matriz para"),
                         ("no se genera libro; no se extrapola", "no se genera matriz; no se extrapola"),
                         ("Años (libros)", "Años"), ("en los 35 libros", "en las 35 matrices"), ("los 35 libros", "las 35 matrices"),
                         ("de un mismo libro", "de una misma matriz"), ("en los libros de nivel 67", "en las matrices de nivel 67"),
                         ("En los\nlibros, ", "En las\nmatrices, "), ("En los libros, ", "En las matrices, "),
                         (", como en los libros (", " ("),
                         ("Las tres columnas «Combustión CO2», «Combustión CH4+N2O» y «No combustión» del libro son esta\ndescomposición.",
                          "Los resultados de emisiones se presentan con esta descomposición.")]:
        t = t.replace(viejo, nuevo)
    t = re.sub(r"(\\item \\textbf\{[^}]*?) --- ", r"\1, ", t)              # «\textbf{México --- ENIGH}» → «México, ENIGH»
    t = re.sub(r"(\\textbf\{[^}]*\}) --- ", r"\1: ", t)                   # «\textbf{Argentina} --- texto» → «Argentina: texto»
    return t


GENERAL = [  # remisiones a libros y hojas de Excel que quedan en todo el documento
    (r"87\\,201 hogares, \\texttt\{scripts/aperturas\\_enph\.py\}\)", r"87\\,201 hogares)"),
    (r" Las tres ocupaciones principales de cada uno están en la hoja «Prioritarios y ocupaciones» de cada libro\.", ""),
    (r" El detalle por actividad está en la hoja «Multiplicadores tipo II» de los libros \\texttt\{[^}]*\}\.", ""),
    (r" El detalle por actividad, con el vector de requerimientos directos, el total tipo I y tipo II, está en las hojas «Sectores» y «Multiplicadores tipo II» de cada libro\.", ""),
    (r", que se calculan igual y figuran en los libros\.", r", aunque se calculan igual."),
    (r"no hay libro de ese año", "no hay matriz con empleo de ese año"),
    (r"\$\\mat\{D\}\$ del libro", r"$\\mat{D}$ de la matriz"),
    (r"; el libro indica qué nivel se usó en cada fila\.", "."),
    (r"En\s+los libros, ", "En las matrices, "),
    (r", como en los libros \(", " ("),
    (r" El libro de Excel de multiplicadores de empleo, que acompaña este informe, reproduce el\s+cálculo con fórmulas para los 35 país-año\.", ""),
]


def general(t: str) -> str:
    for pat, rep in GENERAL:
        t, n = re.subn(pat, rep, t)
        if n == 0:
            raise ValueError(f"no se encontró: {pat[:80]}")
    return t


def cuerpo() -> str:
    P = IP.todas()
    for p in ("amb", "emp", "est"):
        P[p]["cuerpo"] = renombrar(P[p]["cuerpo"], RENOMBRAR[p])
    P["amb"]["anexos"] = renombrar(P["amb"]["anexos"], RENOMBRAR["anx_amb"])
    for p, pats in FUERA.items():
        k, campo = ("amb", "anexos") if p == "anx_amb" else (p, "cuerpo")
        for pat in pats:
            P[k][campo] = extraer(P[k][campo], pat, r"\\(chapter|section)\{" if pat.startswith(r"\\section") else r"\\chapter\{")[0]
    for p in ("amb", "emp", "est"):
        P[p]["cuerpo"] = limpiar(P[p]["cuerpo"], LIMPIEZA[p])
    IF.figuras_nuevas()
    partes = [
        "\\frontmatter",
        "\\tableofcontents\n\\listoftables\n\\listoffigures",
        TX.resumen(), TX.guia(),
        "\\mainmatter",
        f"\\parte{{parte:mip}}{{Las matrices \\mbox{{insumo-producto}}}}{{{DESC['mip']}}}", MIP.parte_mip(),
        f"\\parte{{parte:amb}}{{Extensión ambiental}}{{{DESC['amb']}}}", P["amb"]["cuerpo"],
        f"\\parte{{parte:emp}}{{Empleo}}{{{DESC['emp']}}}", P["emp"]["cuerpo"], TX.cap_multemp(),
        f"\\parte{{parte:est}}{{Estructura productiva y hogares}}{{{DESC['est']}}}", P["est"]["cuerpo"],
        f"\\parte{{parte:sin}}{{Síntesis}}{{{DESC['sin']}}}", TX.cap_cuadrantes(), TX.cap_conclusiones(),
        "\\appendix",
        TX.anexo_notacion(), P["amb"]["anexos"],
        "\\backmatter", referencias(P),
    ]
    return general("\n\n".join(partes)) + "\n"


def escribir() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    c = cuerpo()
    (OUT / "informe_final_cuerpo.tex").write_text(c, encoding="utf-8")
    master = (PREAMBULO + "\n\\begin{document}\n" + PORTADA.replace("FECHA", IF.FECHA) + ficha()
              + "\\input{informe_final_cuerpo}\n\\end{document}\n")
    f = OUT / "informe_final.tex"
    f.write_text(master, encoding="utf-8")
    return f


def compilar(f: Path):
    for k in range(3):
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f.name], cwd=f.parent,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            log = (f.parent / "informe_final.log").read_text(encoding="utf-8", errors="replace")
            i = log.find("\n!")
            print(log[i:i + 1500] if i >= 0 else r.stdout[-2000:])
            raise SystemExit("pdflatex falló")
    log = (f.parent / "informe_final.log").read_text(encoding="utf-8", errors="replace")
    und = sorted(set(re.findall(r"Reference `([^']+)' on page", log)))
    pags = re.search(r"Output written on .*?\((\d+) pages", log)
    print(f"PDF: {pags.group(1) if pags else '?'} páginas · referencias sin resolver: {und[:20] or 'ninguna'}")
    over = re.findall(r"Overfull \\hbox \((\d+\.\d+)pt too wide\)", log)
    grandes = [float(o) for o in over if float(o) > 6]
    print(f"cajas desbordadas > 6 pt: {len(grandes)}")


if __name__ == "__main__":
    f = escribir()
    print("→", f.relative_to(ROOT))
    if "--sin-pdf" not in sys.argv:
        compilar(f)
