"""
Parte I del informe final: las matrices insumo-producto, método y resultados.

Reemplaza la nota técnica de septiembre (que describía el repositorio y el formato de los libros) por un texto de
método y resultados. Las cifras salen de los reportes del proyecto:
    reports/comparacion_dom_total.csv   multiplicadores doméstico y total, contenido importado, sectores clave
    reports/estado_ras.csv, ras_celdas.csv   cómo se cerró cada cuadro y cuánto movió el RAS
    reports/validacion_oficiales.csv, multiplicadores_oficiales.csv   contraste con las matrices de los institutos
    output/presentacion/cuadrantes.json   sectores clave del año del análisis estructural
El sesgo de la proporcionalidad viene de reports/sesgo_proporcionalidad.md y la validación de Uruguay 2016 de
reports/uruguay_validacion.md (tablas de esos documentos).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import pickle

from informe_final import AZ, CIE, COLOR, GRI, KE, MAR, NAR, PA, QCOL, QD, ROOT, _mpl, es, guardar, pc, tx

R = ROOT / "reports"
D = pd.read_csv(R / "comparacion_dom_total.csv")
D["pais"] = D["pais"].replace({"Mexico": "México"})
# México: la serie usa las MIP oficiales; la reconstruida desde el COU 2013 queda como contraste
SERIE = D[~((D.pais == "México") & (D.variante == "COU · medido"))].copy()
RAS = pd.read_csv(R / "ras_celdas.csv").drop_duplicates(["pais", "anio"])
EST = pd.read_csv(R / "estado_ras.csv")
VAL = pd.read_csv(R / "validacion_oficiales.csv")
MOF = pd.read_csv(R / "multiplicadores_oficiales.csv", encoding="utf-8")
MOF["ad"] = MOF.dif_pct.abs()

# reports/sesgo_proporcionalidad.md: multiplicador medio con proporcionalidad y con el dato medido
SESGO = [("México", 2013, 1.6032, 1.5174), ("Uruguay", 2017, 1.6689, 1.6023), ("Colombia", 2020, 1.7728, 1.7046),
         ("Colombia", 2019, 1.7553, 1.7073), ("Brasil", 2015, 1.8411, 1.8118), ("Brasil", 2010, 1.8372, 1.8132)]
# reports/uruguay_validacion.md
URU16 = {"vbp": (2778445, 2778447), "vab": (1544203, 1544182), "ci": 2.25}

FUENTE = {"Argentina": "INDEC", "Brasil": "IBGE", "Colombia": "DANE", "México": "INEGI", "Uruguay": "BCU"}
ORIGEN = {"Argentina": "Medido en 1997 (MIPAr97); proporcionalidad en 2004 y 2018--2023",
          "Brasil": "Medido en 2010 y 2015 (matrices del IBGE); proporcionalidad en los otros diez años",
          "Colombia": "Medido en 2014--2023 (matriz de utilización nacional e importada del DANE); 2024 con la estructura de 2023",
          "México": "Medido: las cuatro MIP oficiales del INEGI y el COU 2013, que separa el origen",
          "Uruguay": "Medido en 2017 (BCU); proporcionalidad en 2012 y 2016"}


# ─── tipología de los sectores: año del análisis estructural, sectores relevantes (≥ 0,2 % de la producción) ───
GRUPOS = ["Clave", "Impulsor", "Base", "Independiente"]
PLURAL = {"Clave": "Sectores clave", "Impulsor": "Sectores impulsores", "Base": "Sectores base", "Independiente": "Sectores independientes"}
# nombres que en la fuente vienen en mayúsculas, en portugués o cortados sin sentido
NOMBRE = {"ACTIVIDADES DE TRANSPORTE…": "Actividades de transporte", "Fabricação de produtos de metal…": "Productos de metal",
          "SERVICIOS SOCIALES Y DE SALUD -…": "Salud y servicios sociales públicos", "Enseñanza Pública - Todos los…": "Enseñanza pública",
          "Fabricação de máquinas e…": "Máquinas y equipos", "Desenvolvimento de sistemas e…": "Desarrollo de sistemas e informática",
          "Extração de petróleo e gás…": "Extracción de petróleo y gas", "Armazenamento, atividades…": "Almacenamiento y apoyo al transporte",
          "Atividades imobiliárias": "Inmobiliarias", "Educação pública": "Educación pública", "Saúde privada": "Salud privada",
          "Comercios por mayor y menor…": "Comercio y reparación de vehículos", "Alquiler sin intermediación de…": "Alquiler de inmuebles",
          "Escuelas de educación básica…": "Escuelas de educación básica", "Fabricación de partes para…": "Autopartes",
          "Servicios de contabilidad…": "Contabilidad y auditoría", "Cultivo de semillas oleaginosas…": "Oleaginosas y granos",
          "Actividades profesionales…": "Actividades profesionales", "Construcción de carreteras y vías…": "Carreteras y vías",
          "Impartición de justicia…": "Justicia y seguridad", "Captación, tratamiento…": "Agua: captación y distribución",
          "Actividades de servicios…": "Servicios de apoyo a empresas", "Generación, transmisión…": "Electricidad",
          "Actividades de informática…": "Informática", "Actividades complementarias de…": "Servicios complementarios del transporte",
          "Elaboración de productos de…": "Productos de panadería", "Construcción de edificios y otras…": "Construcción de edificios",
          "Enseñanza primaria y preescolar": "Enseñanza primaria y preescolar"}


def _tipologia() -> dict[str, pd.DataFrame]:
    S = pickle.loads((R / "estructural" / "_cache.pkl").read_bytes())
    out = {}
    for p in PA:
        T = S[KE[p]]["T"].copy()
        T["codigo"] = T.codigo.astype(str)
        pts = pd.DataFrame(QD[p]["mip"]["puntos"]).rename(columns={"c": "codigo", "n": "nombre", "q": "grupo"})
        r = T.merge(pts[["codigo", "nombre", "grupo"]], on="codigo", validate="one_to_one")
        assert len(r) == QD[p]["mip"]["n"], p
        r["nombre"] = r.nombre.map(lambda s: NOMBRE.get(s, s))
        out[p] = r
    return out


TIP = _tipologia()


def perfil(p: str) -> pd.DataFrame:
    """Peso y rasgos medios de cada grupo; las participaciones son sobre los sectores relevantes del país."""
    r = TIP[p]
    filas = {}
    for q in GRUPOS:
        d = r[r.grupo == q]
        w = d.peso_x
        filas[q] = {"n": len(d), "pib": d.peso_pib.sum() / r.peso_pib.sum(), "exp": d.peso_export.sum() / r.peso_export.sum(),
                    "emp": d.empleo.sum() / r.empleo.sum(), "mult": (d.mult_prod * w).sum() / w.sum(), "vax": d.va.sum() / d.x.sum(),
                    "imp": (d.m_tot * w).sum() / w.sum(), "orient": d.ex.sum() / d.x.sum(),
                    "memp": (d.mult_empleo * d.empleo).sum() / d.empleo.sum()}
    return pd.DataFrame(filas).T


PERF = {p: perfil(p) for p in PA}


def anios(p: str) -> str:
    a = sorted(SERIE[SERIE.pais == p].anio.unique())
    tramos, ini = [], a[0]
    for k in range(1, len(a) + 1):
        if k == len(a) or a[k] != a[k - 1] + 1:
            fin = a[k - 1]
            tramos.append(str(ini) if ini == fin else f"{ini}--{fin}")
            if k < len(a):
                ini = a[k]
    return ", ".join(tramos)


# ═══════════════════════════════════════════ figuras ═══════════════════════════════════════════

def fig_flujo():
    plt = _mpl()
    from matplotlib.patches import FancyBboxPatch
    pasos = [("Cuadro de oferta\ny utilización", "precios de comprador"), ("Precios básicos", "se retiran impuestos\ny márgenes"),
             ("Nacional e\nimportado", "dato medido o\nproporcionalidad"), ("Cierre del cuadro", "sin ajuste, discrepancia\no RAS"),
             ("Matriz simétrica", "Z = D U (modelo D)"), ("Análisis", "A, L, B, G,\nmultiplicadores")]
    fig, ax = plt.subplots(figsize=(7.2, 1.9))
    w, h, g = 1.0, 0.92, 0.22
    for k, (t, s) in enumerate(pasos):
        x0 = k * (w + g)
        col = MAR if k in (0, 5) else AZ
        ax.add_patch(FancyBboxPatch((x0, 0), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=col, ec="none"))
        ax.text(x0 + w / 2, h * 0.66, t, ha="center", va="center", color="white", fontsize=8.6, fontweight="bold", linespacing=1.05)
        ax.text(x0 + w / 2, h * 0.22, s, ha="center", va="center", color="#DCEAF5", fontsize=7.2, linespacing=1.05)
        if k < len(pasos) - 1:
            ax.annotate("", xy=(x0 + w + g - 0.03, h / 2), xytext=(x0 + w + 0.03, h / 2),
                        arrowprops=dict(arrowstyle="-|>", color=GRI, lw=1.0))
    ax.set_xlim(-0.05, len(pasos) * (w + g) - g + 0.05)
    ax.set_ylim(-0.05, h + 0.05)
    ax.axis("off")
    guardar(fig, "fig_mip_flujo")
    plt.close(fig)


def fig_multiplicadores():
    plt = _mpl()
    fig, ax = plt.subplots(figsize=(6.6, 3.1))
    for p in PA:
        s = SERIE[SERIE.pais == p].sort_values("anio")
        ax.plot(s.anio, s.dom_mult_medio, color=COLOR[p], lw=1.4, marker="o", ms=4.2, label=p, zorder=3)
        u = s.iloc[-1]
        ax.text(u.anio + 0.5, u.dom_mult_medio, p, color=COLOR[p], fontsize=8.6, va="center", fontweight="bold")
    ax.set_xlim(1996, 2028)
    ax.set_ylim(1.38, 1.95)
    ax.set_yticks(np.arange(1.4, 1.96, 0.1), [es(v, 1) for v in np.arange(1.4, 1.96, 0.1)])
    ax.set_xticks([1997, 2004, 2008, 2012, 2016, 2020, 2024])
    ax.grid(axis="y", color="#E3E9EF", lw=0.6)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    ax.set_ylabel("Multiplicador medio de producción")
    guardar(fig, "fig_mip_mult")
    plt.close(fig)


def fig_tipologia():
    """Peso de cada grupo en el PIB, las exportaciones y el empleo de los sectores relevantes, por país."""
    plt = _mpl()
    med = [("pib", "PIB"), ("exp", "Exportaciones"), ("emp", "Empleo")]
    fig, ax = plt.subplots(figsize=(7.0, 5.2))
    y, yt, yl, ypais = 0.0, [], [], []
    for p in PA:
        ini = y
        for k, et in med:
            izq = 0.0
            for q, c in zip(GRUPOS, QCOL):
                v = PERF[p].loc[q, k]
                ax.barh(y, v, left=izq, height=0.72, color=c, edgecolor="white", linewidth=0.8)
                if v >= 0.09:
                    ax.text(izq + v / 2, y, es(100 * v, 0), ha="center", va="center", fontsize=7.4,
                            color="white" if q != "Independiente" else "#22313F")
                izq += v
            yt.append(y)
            yl.append(et)
            y += 1
        ypais.append(((ini + y - 1) / 2, p))
        y += 0.7
    ax.set_yticks(yt, yl, fontsize=7.8)
    ax.invert_yaxis()
    for yc, p in ypais:
        ax.text(-0.215, yc, p, ha="right", va="center", fontsize=9, fontweight="bold", color=COLOR[p], transform=ax.get_yaxis_transform())
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "25", "50", "75", "100 %"])
    for s_ in ("top", "right", "left"):
        ax.spines[s_].set_visible(False)
    ax.tick_params(axis="y", length=0)
    from matplotlib.patches import Patch
    ax.legend([Patch(color=c) for c in QCOL], GRUPOS, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.45, 1.07),
              fontsize=8.2, handlelength=1.0, columnspacing=1.4)
    fig.subplots_adjust(left=0.27, right=0.98, top=0.93, bottom=0.06)
    guardar(fig, "fig_mip_tipologia")
    plt.close(fig)


def figuras():
    fig_flujo()
    fig_multiplicadores()
    fig_tipologia()


# ═══════════════════════════════════════════ tablas ═══════════════════════════════════════════

def tabla_cobertura() -> str:
    modo = {"no hizo falta": "sin ajuste", "discrepancia": "discrepancia", "RAS": "RAS"}
    filas = []
    for p in PA:
        s = SERIE[SERIE.pais == p]
        dims = sorted(s.n.unique())
        dim = str(dims[0]) if len(dims) == 1 else f"{dims[0]}--{dims[-1]}"
        e = EST[EST.pais.replace({"Mexico": "México"}) == p]
        cierre = ", ".join(f"{modo[m]} {c}" for m, c in e.modo.value_counts().reindex(list(modo)).dropna().astype(int).items())
        if p == "México":
            cierre = "las cuatro oficiales vienen cerradas; el COU 2013 cerraba sin ajuste"
        filas.append(f"{p} & {FUENTE[p]} & {anios(p)} & {len(s) + (1 if p == 'México' else 0)} & {dim} & {ORIGEN[p]} & {cierre} \\\\")
    return "\n".join(filas)


def tabla_multiplicadores() -> str:
    filas = []
    for p in PA:
        s = SERIE[SERIE.pais == p].sort_values("anio")
        for _, r in s.iterrows():
            filas.append(f"{p if r.anio == s.anio.min() else ''} & {r.anio} & {r.n} & {es(r.dom_mult_medio, 3)} & {es(r.tot_mult_medio, 3)} & "
                         f"{es(r.dif_mult_medio_pct, 1)}\\,\\% & {es(r.importado_pct, 1)}\\,\\% & {r.dom_claves} \\\\")
        filas.append("\\addlinespace[2pt]")
    return "\n".join(filas[:-1])


def tabla_cuadrante() -> str:
    filas = []
    for p in PA:
        v = QD[p]
        r = v["mip"]["resumen"]["Clave"]
        claves = sorted([t for t in v["mip"]["puntos"] if t["q"] == "Clave"], key=lambda t: -t["w"])[:3]
        bl = max(v["mip"]["puntos"], key=lambda t: t["x"])
        fl = max(v["mip"]["puntos"], key=lambda t: t["y"])
        filas.append(f"{p} {v['anio']} & {r['n']} de {v['mip']['n']} & {pc(r['peso'])} & {', '.join(tx(t['n']) for t in claves)} & "
                     f"{tx(bl['n'])} ({es(bl['x'], 2)}) & {tx(fl['n'])} ({es(fl['y'], 2)}) \\\\")
    return "\n".join(filas)


def tabla_perfil() -> str:
    filas = []
    for p in PA:
        for q in GRUPOS:
            v = PERF[p].loc[q]
            filas.append(f"{p if q == 'Clave' else ''} & {q} & {int(v.n)} & {pc(v.pib)} & {pc(v.exp)} & {pc(v.emp)} & "
                         f"{es(v.mult, 2)} & {pc(v.vax)} & {pc(v.imp)} & {es(v.memp, 2)} \\\\")
        filas.append("\\addlinespace[3pt]")
    return "\n".join(filas[:-1])


def tabla_grupo(q: str, k: int = 5) -> str:
    filas = []
    for p in PA:
        d = TIP[p][TIP[p].grupo == q].sort_values("peso_pib", ascending=False).head(k)
        for i, (_, s) in enumerate(d.iterrows()):
            filas.append(f"{p if i == 0 else ''} & {tx(s.nombre)} & {pc(s.peso_pib, 1)} & {es(s.BL, 2)} & {es(s.FL_ghosh, 2)} & "
                         f"{es(s.mult_prod, 2)} & {pc(s.orient_export)} \\\\")
        filas.append("\\addlinespace[3pt]")
    return rf"""
\begin{{table}}[H]
\centering\footnotesize\setlength{{\tabcolsep}}{{4pt}}
\caption{{{PLURAL[q]} de mayor peso en el PIB, por país}}\label{{mip:tab:g_{q.lower()}}}
\begin{{tabular}}{{@{{}}lP{{5.6cm}}rrrrr@{{}}}}
\toprule
País & Sector & PIB & $BL$ & $FL$ & Mult. & Exporta \\
\midrule
{chr(10).join(filas[:-1])}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright PIB: peso en el PIB del país. Mult.: multiplicador de producción. Exporta: parte de su producción que se exporta.\par}}
\end{{table}}
"""


def cap_tipologia() -> str:
    def rg(q, c, f=pc, d=0):
        v = [PERF[p].loc[q, c] for p in PA]
        return f"{f(min(v), d) if f is pc else es(min(v), d)} y {f(max(v), d) if f is pc else es(max(v), d)}"

    def de(q, c):
        return {p: PERF[p].loc[q, c] for p in PA}
    exp_cl, exp_im = de("Clave", "exp"), de("Impulsor", "exp")
    mx_rel = TIP["México"].peso_pib.sum()
    v = lambda p, q, c, d=0: pc(PERF[p].loc[q, c], d)  # noqa: E731
    n = lambda p, q, c, d=2: es(PERF[p].loc[q, c], d)  # noqa: E731
    return rf"""
\chapter{{Los sectores según su tipología}}\label{{mip:cap:tipologia}}

La tipología de la tabla~\ref{{mip:tab:tipos}} reparte los sectores en cuatro grupos según cuánto compran y cuánto venden a
las demás actividades. Este capítulo mira cada grupo por dentro: cuánto pesa en el PIB, en las exportaciones y en el
empleo, qué tan grande es su arrastre y qué sectores lo forman en cada país. Se usa el mismo año y los mismos sectores
relevantes de la sección~\ref{{mip:sec:clave}}; las participaciones se calculan sobre esos sectores, que en México son
{QD['México']['mip']['n']} de 263 ramas y suman el {pc(mx_rel)} del PIB, y en los demás países, más del 97\,\%.

\section{{Cuánto pesa cada grupo}}\label{{mip:sec:pesos}}

La figura~\ref{{mip:fig:tipologia}} y la tabla~\ref{{mip:tab:perfil}} muestran el resultado central: \textbf{{el tamaño y el
arrastre van en sentido contrario}}. Los sectores independientes son la mitad de la economía (entre {rg('Independiente', 'pib')}
del PIB y entre {rg('Independiente', 'emp')} del empleo), pero tienen los multiplicadores más bajos, entre
{rg('Independiente', 'mult', es, 2)}. Los sectores clave pesan poco, entre {rg('Clave', 'pib')} del PIB, y son los que más
arrastran: entre {rg('Clave', 'mult', es, 2)} unidades de producción por unidad de demanda final.

\begin{{figure}}[H]
\centering
\includegraphics[width=0.94\linewidth]{{nuevas/fig_mip_tipologia}}
\caption{{Peso de cada grupo en el PIB, las exportaciones y el empleo de los sectores relevantes (\%)}}\label{{mip:fig:tipologia}}
\end{{figure}}

La razón está en la estructura de costos. Un sector independiente agrega mucho valor por cada peso que produce (entre
{rg('Independiente', 'vax')} de su producción es valor agregado) y compra pocos insumos; su efecto sobre el resto pasa por los
salarios que paga más que por sus compras. Un sector clave hace lo contrario: su valor agregado es apenas entre
{rg('Clave', 'vax')} de la producción y el resto son insumos, de modo que cada peso de su demanda se reparte por la cadena.
Ese mismo rasgo lo hace más dependiente de afuera: es el grupo con más contenido importado, entre {rg('Clave', 'imp')} de su
demanda final se va en importaciones, frente a {rg('Independiente', 'imp')} en los independientes.

\begin{{table}}[H]
\centering\footnotesize\setlength{{\tabcolsep}}{{4pt}}
\caption{{Perfil de cada grupo de sectores, por país}}\label{{mip:tab:perfil}}
\begin{{tabular}}{{@{{}}llrrrrrrrr@{{}}}}
\toprule
& & & \multicolumn{{3}}{{c}}{{Participación}} & & & & \\ \cmidrule(lr){{4-6}}
País & Grupo & Sectores & PIB & Export. & Empleo & Mult. & VA/VBP & Importado & Mult. empleo \\
\midrule
{tabla_perfil()}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Participaciones sobre los sectores relevantes. Mult.: multiplicador de producción,
promedio ponderado por la producción. VA/VBP: valor agregado sobre producción. Importado: contenido importado directo e
indirecto por unidad de demanda final, ponderado por la producción. Mult. empleo: multiplicador de empleo tipo~I,
ponderado por el empleo (Parte~\ref{{parte:emp}}).\par}}
\end{{table}}

Las exportaciones separan a los países. En \textbf{{Colombia}} los sectores clave concentran el {pc(exp_cl['Colombia'])} de las
exportaciones, porque el petróleo y la refinación son a la vez clave y exportadores. En \textbf{{Argentina}} y
\textbf{{Uruguay}} el grupo exportador son los impulsores ({pc(exp_im['Argentina'])} y {pc(exp_im['Uruguay'])}): aceites
vegetales, carne, papel y turismo, que compran mucho a la cadena nacional y venden afuera. En \textbf{{Brasil}} las
exportaciones se reparten entre los cuatro grupos, con la agricultura del lado independiente. \textbf{{México}} es el
caso aparte: el {v('México', 'Independiente', 'exp')} de sus exportaciones sale de sectores independientes, sobre todo
autopartes, comercio y transporte de carga, que exportan mucho pero compran poco a la cadena nacional porque sus
insumos son importados.

Con el empleo pasa algo parecido a lo que pasa con la producción. Los independientes concentran el trabajo, pero cada
empleo suyo arrastra poco empleo en otros sectores (multiplicador entre {rg('Independiente', 'memp', es, 2)}). En los
sectores clave cada empleo directo viene acompañado de mucho empleo en la cadena: el multiplicador está entre
{rg('Clave', 'memp', es, 2)}. Por eso una política que busque empleo de forma directa mira a los independientes, y una que
busque arrastre mira a los clave e impulsores.

\section{{Los sectores clave: el núcleo de la cadena}}

Son los que compran y venden por encima del promedio, y por eso cualquier cambio en ellos se siente en ambas
direcciones. La tabla~\ref{{mip:tab:g_clave}} muestra los de mayor peso. Se repite la energía: la electricidad es clave en
Argentina, Brasil y Colombia, y la refinación del petróleo, en los cuatro países que refinan a escala (en México, como
derivados del petróleo). Con ella aparecen insumos industriales de uso general: minerales no metálicos, siderurgia,
químicos básicos, plásticos.

{tabla_grupo('Clave')}

Lo que cambia entre países es el lugar del campo. En \textbf{{Uruguay}} los sectores clave son casi todos agropecuarios:
la ganadería, la lechería, la silvicultura, la soja y los cereales, que compran insumos y servicios y venden a la
agroindustria. En \textbf{{Argentina}} los cultivos y la cría de animales encabezan la lista, junto a la electricidad. En
\textbf{{Colombia}} la ganadería entra como clave y el petróleo, que exporta más de la mitad de lo que produce, lidera el
grupo. \textbf{{Brasil}} tiene el núcleo más industrial y de servicios de transporte, y \textbf{{México}} el más pequeño
en peso ({v('México', 'Clave', 'pib')} del PIB relevante), aunque incluye a los bovinos y los servicios corporativos.

\section{{Los impulsores: arrastran a sus proveedores}}

Compran mucho a la cadena nacional, pero venden casi todo a la demanda final. Son la puerta de entrada de los
estímulos: lo que se gasta en ellos se reparte entre sus proveedores. Su multiplicador de producción está entre
{rg('Impulsor', 'mult', es, 2)}, casi igual al de los clave, y su multiplicador de empleo es el más alto en Argentina
({n('Argentina', 'Impulsor', 'memp')}) y Uruguay ({n('Uruguay', 'Impulsor', 'memp')}).

{tabla_grupo('Impulsor')}

Hay dos familias. La primera es la \textbf{{agroindustria}}: la industria de la carne aparece en los cinco países, y la
acompañan los aceites vegetales en Argentina, los alimentos en Brasil y el papel en Uruguay; transforman materias
primas nacionales y muchas exportan buena parte de su producción. La segunda son \textbf{{la construcción y los servicios
al consumidor}}: edificaciones y carreteras, restaurantes, alojamiento y salud. No exportan, pero cada peso que reciben
se convierte en compras de cemento, alimentos, transporte y servicios. En México el impulsor de más peso, después de
la edificación, es la fabricación de automóviles, que exporta dos tercios de lo que produce.

\section{{Los sectores base: proveen a todos}}

Venden una parte grande de su producción como insumo a otras actividades, pero compran relativamente poco. Son la
infraestructura de servicios de la economía. Su multiplicador es moderado (entre {rg('Base', 'mult', es, 2)}) y su
valor agregado, alto (entre {rg('Base', 'vax')} de la producción).

{tabla_grupo('Base')}

El grupo es muy parecido en los cinco países: finanzas y seguros, servicios profesionales y administrativos,
informática, transporte y almacenamiento. Las diferencias están en la energía primaria. El petróleo y el gas son base en
Argentina, Brasil y México, donde se venden sobre todo a la refinación y a la generación eléctrica; en México la
electricidad también es base, y en Uruguay lo es la generación eléctrica, que en 2017 era casi toda renovable y compraba
pocos insumos. Un shock en estos sectores, como una suba de tarifas o del costo del crédito, no se nota en su propio
multiplicador: se nota en los costos de todos sus clientes.

\section{{Los independientes: el grueso de la economía}}

Compran y venden poco a las demás actividades. Son el comercio, la vivienda, la administración pública, la educación
y la salud: sectores grandes, intensivos en trabajo, que venden casi todo a los hogares y al gobierno.

{tabla_grupo('Independiente')}

Que un sector sea independiente no quiere decir que sea poco importante. Es el grupo que más empleo genera de forma
directa y el que más valor agregado genera; su efecto sobre el resto llega por el gasto de esos salarios, que el multiplicador
tipo~II de la Parte~\ref{{parte:est}} sí recoge. Dos casos se apartan del patrón: la agricultura de Brasil y los cultivos de
Colombia caen en este grupo porque venden mucho a la exportación y a los hogares y compran poco, y en México las
autopartes y el transporte de carga lo hacen porque sus insumos vienen de afuera.

\section{{Lo que dice la tipología de cada país}}

\begin{{description}}
\item[Argentina.] Tiene la cadena interna más agroindustrial: el campo es clave, la agroindustria es impulsora y exportadora, y
la energía conecta todo. Los impulsores dan el {v('Argentina', 'Impulsor', 'exp')} de las exportaciones.
\item[Brasil.] Es la economía más integrada: sus sectores clave tienen el multiplicador más alto ({n('Brasil', 'Clave', 'mult')}) y
sus impulsores, {n('Brasil', 'Impulsor', 'mult')}. El núcleo es industrial y de transporte.
\item[Colombia.] Sus exportaciones pasan por el núcleo de la cadena: el {pc(exp_cl['Colombia'])} sale de sectores clave, sobre
todo petróleo y refinación, lo que hace que los choques externos se transmitan rápido al resto.
\item[México.] Tiene los multiplicadores más bajos en todos los grupos y el contenido importado más alto (de
{v('México', 'Base', 'imp')} en los sectores base a {v('México', 'Clave', 'imp')} en los clave). Su sector exportador
está desconectado de la cadena nacional.
\item[Uruguay.] Es la economía más pequeña y la más agropecuaria en su núcleo: los clave son el campo, los impulsores son la
agroindustria y el turismo, y entre los dos dan más de la mitad de las exportaciones.
\end{{description}}
"""


def tabla_oficiales() -> str:
    filas = []
    for (p, a), g in MOF.groupby(["pais", "anio"], sort=False):
        p = p.replace("Mexico", "México")
        for obj, h in g.groupby("objeto", sort=False):
            fuente = h.fuente.iloc[0].split(",")[0].split("(")[0].strip()
            filas.append(f"{p} {a} & {fuente} & {obj} & {len(h)} & {es(h.mult_nuestro.mean(), 3)} & {es(h.mult_oficial.mean(), 3)} & "
                         f"{es(h.ad.mean(), 2)}\\,\\% & {es(h.ad.max(), 1)}\\,\\% \\\\")
    return "\n".join(filas)


# ═══════════════════════════════════════════ texto ═══════════════════════════════════════════

def exportar_presentacion():
    """Datos de la sección «Resultados de la MIP» de la presentación (scripts/presentacion_cepal.js)."""
    import json
    serie = {p: [{"anio": int(r.anio), "dom": float(r.dom_mult_medio), "tot": float(r.tot_mult_medio), "imp": float(r.importado_pct) / 100,
                  "dif": float(r.dif_mult_medio_pct) / 100, "clave": int(r.dom_claves)}
                 for _, r in SERIE[SERIE.pais == p].sort_values("anio").iterrows()] for p in PA}
    perf = {p: {q: {k: float(v) for k, v in PERF[p].loc[q].items()} for q in GRUPOS} for p in PA}
    top = {p: {q: [{"n": s.nombre, "pib": float(s.peso_pib), "ex": float(s.orient_export)}
                   for _, s in TIP[p][TIP[p].grupo == q].sort_values("peso_pib", ascending=False).head(3).iterrows()] for q in GRUPOS} for p in PA}
    out = ROOT / "output" / "presentacion" / "mip_resultados.json"
    out.write_text(json.dumps({"serie": serie, "perfil": perf, "top": top}, ensure_ascii=False, indent=1), encoding="utf-8")


def parte_mip() -> str:
    figuras()
    exportar_presentacion()
    s = SERIE
    n_lib = len(D)
    medido = {"Argentina": [1997], "Brasil": [2010, 2015], "Colombia": list(range(2014, 2024)), "México": [2008, 2012, 2013, 2018],
              "Uruguay": [2017]}
    n_medido = sum(len(v) for v in medido.values()) + 1  # + México 2013 desde el COU
    modos = EST.modo.value_counts()
    ras_ar, ras_co = RAS[(RAS.pais == "Argentina") & (RAS.anio == 1997)].iloc[0], RAS[(RAS.pais == "Colombia") & (RAS.anio == 2023)].iloc[0]
    ult = {p: s[s.pais == p].sort_values("anio").iloc[-1] for p in PA}
    rng = lambda col: (min(s[col]), max(s[col]))  # noqa: E731
    dif = {p: s[s.pais == p].dif_mult_medio_pct for p in PA}
    mx = s[s.pais == "México"].sort_values("anio")
    br = s[s.pais == "Brasil"].sort_values("anio")
    co = s[s.pais == "Colombia"].sort_values("anio")
    ar = s[s.pais == "Argentina"].sort_values("anio")
    ar97 = VAL[VAL.caso == "Argentina 1997"].iloc[0]
    mof = lambda p, a, o: MOF[(MOF.pais.replace({"Mexico": "México"}) == p) & (MOF.anio == a) & (MOF.objeto == o)]  # noqa: E731
    br_l = VAL[(VAL.caso == "Brasil 2015") & (VAL.objeto == "L")].iloc[0]
    mx13 = D[(D.pais == "México") & (D.anio == 2013)]
    mx_cou, mx_of = mx13[mx13.variante == "COU · medido"].iloc[0], mx13[mx13.variante != "COU · medido"].iloc[0]
    sesgo = "\n".join(f"{p} {a} & {es(c, 4)} & {es(m, 4)} & +{es(100 * (c / m - 1), 2)}\\,\\% \\\\" for p, a, c, m in SESGO)
    nmin = min(QD[p]["mip"]["resumen"]["Clave"]["n"] for p in PA)
    nmax = max(QD[p]["mip"]["resumen"]["Clave"]["n"] for p in PA)
    ind = {p: QD[p]["mip"]["resumen"]["Independiente"]["peso"] for p in PA}
    return rf"""
\chapter{{Qué es una matriz insumo-producto y de dónde sale}}\label{{mip:cap:intro}}

Una matriz insumo-producto (MIP) cuenta quién le compra a quién dentro de una economía. Cada columna es una actividad
y muestra qué compró para producir: insumos de las demás actividades, insumos importados, impuestos y el valor agregado
que pagó a sus trabajadores y a su capital. Cada fila muestra a quién le vendió esa actividad, ya sea a otras
actividades como insumo o a la demanda final (los hogares, el gobierno, la inversión y las exportaciones). Con esa
red se puede seguir el efecto de una compra: cuando alguien demanda un producto, su productor compra insumos, sus
proveedores compran los suyos, y así sucesivamente. Los multiplicadores resumen la suma de todas esas rondas.

Pocos institutos publican la MIP cada año. Lo que sí publican, y con más frecuencia, son los \emph{{cuadros de oferta y
utilización}} (COU), que describen la economía por productos: qué actividad produce cada producto, cuánto se importa y
quién lo usa. La MIP se deriva de esos cuadros. Por eso este proyecto parte de los COU oficiales de cada país y los
transforma en matrices simétricas actividad $\times$ actividad siguiendo el \emph{{Handbook on Supply, Use and
Input-Output Tables}} de Naciones Unidas (2018). Cuando el instituto publica la MIP, como el INEGI en México, se usa
la suya y se contrasta con la reconstruida.

\begin{{figure}}[H]
\centering
\includegraphics[width=\linewidth]{{nuevas/fig_mip_flujo}}
\caption{{Del cuadro de oferta y utilización a la matriz insumo-producto}}\label{{mip:fig:flujo}}
\end{{figure}}

La figura~\ref{{mip:fig:flujo}} resume el camino. Primero se llevan las transacciones a precios básicos, quitando los
impuestos y los márgenes de comercio y transporte. Después se separa lo que cada actividad compró de producción
nacional de lo que compró importado. Luego se verifica que el cuadro cierre (que la oferta de cada producto sea igual a
su uso) y, con el cuadro cerrado, se construye la matriz simétrica. De ella salen los coeficientes técnicos, las
inversas de Leontief y de Ghosh y los multiplicadores. Los capítulos siguientes recorren cada paso con sus fórmulas y
terminan con lo que las 39 matrices muestran.

\section{{Las 39 matrices}}

La tabla~\ref{{mip:tab:cobertura}} resume qué hay por país. Son {n_lib} matrices de {s.groupby(['pais', 'anio']).ngroups} país-año
entre 1997 y 2024: México 2013 tiene dos versiones, la oficial del INEGI y la reconstruida desde su COU, que se conserva
porque sirve para comprobar el método (sección~\ref{{mip:sec:oficiales}}). Todas son actividad $\times$ actividad, a
precios básicos y en moneda corriente del año.

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3pt}}
\caption{{Las matrices de cada país}}\label{{mip:tab:cobertura}}
\begin{{tabular}}{{@{{}}P{{1.5cm}}P{{1.1cm}}P{{1.9cm}}P{{0.9cm}}P{{1.2cm}}P{{4.6cm}}P{{3.0cm}}@{{}}}}
\toprule
País & Fuente & Años & Matrices & Actividades & Origen de los insumos & Cierre del cuadro \\
\midrule
{tabla_cobertura()}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Origen de los insumos: si la separación entre insumo nacional e importado viene medida por el instituto o se estima con el supuesto de proporcionalidad (sección~\ref{{mip:sec:origen}}). Cierre del cuadro: número de matrices que cerraban sin ajuste, que anotan un residuo como discrepancia estadística o que necesitaron el balanceo RAS (sección~\ref{{mip:sec:cierre}}).\par}}
\end{{table}}

Aparte de estas 39, el informe usa una serie de 16 matrices de México para 2003--2018 que estima el INEGI como
estadística experimental. Se presentan como serie separada en la Parte~\ref{{parte:emp}} y no se mezclan con las
oficiales.

\section{{Qué matriz es: la versión doméstica}}

Una MIP puede presentarse de dos maneras. En la \emph{{versión total}}, cada celda suma lo que una actividad compró a otra
sin importar si el insumo se produjo en el país o afuera. En la \emph{{versión doméstica}}, las celdas solo llevan insumo
nacional, y lo importado se registra en una fila aparte, junto al valor agregado, como un costo más de cada actividad.
Este proyecto usa la doméstica, que es la que publican el INDEC, el INEGI y el BCU y la que recomienda el Handbook para
el análisis (§12.82): si los insumos importados quedan dentro de la matriz, el modelo supone que al crecer la demanda
también crece la producción de lo que en realidad se importa, y los multiplicadores se inflan. Con la versión doméstica,
un multiplicador mide cuánta producción se genera \emph{{dentro}} del país.

\chapter{{Del cuadro de oferta y utilización a la matriz simétrica}}\label{{mip:cap:metodo}}

\section{{Notación}}

En toda esta parte, las matrices van en negrita mayúscula y los vectores en negrita minúscula. El acento circunflejo
convierte un vector en matriz diagonal ($\hat{{\bm{{x}}}}$ tiene los valores de $\bm{{x}}$ en la diagonal y ceros fuera),
el superíndice $\mathsf{{T}}$ indica la transpuesta y $\bm{{\imath}}$ es un vector de unos, que sirve para sumar filas o
columnas. La economía tiene $n$ productos y $m$ actividades; los índices $i$ y $j$ recorren actividades y $p$, productos.

\begin{{table}}[H]
\centering
\small
\caption{{Objetos del cálculo}}\label{{mip:tab:objetos}}
\begin{{tabular}}{{@{{}}llP{{9.6cm}}@{{}}}}
\toprule
Objeto & Dimensión & Qué representa \\
\midrule
$\mathbf{{V}}$ & $m \times n$ & Producción: cuánto produce cada actividad de cada producto \\
$\bm{{q}}$ & $n \times 1$ & Producción total de cada producto \\
$\mathbf{{U}}$ & $n \times m$ & Utilización intermedia: cuánto usa cada actividad de cada producto \\
$\mathbf{{Y}}$ & $n \times k$ & Demanda final por producto, en $k$ componentes \\
$\mathbf{{D}}$ & $m \times n$ & Cuotas de mercado: qué parte de cada producto produce cada actividad \\
$\mathbf{{Z}}$ & $m \times m$ & Transacciones intermedias entre actividades \\
$\bm{{x}}$, $\bm{{f}}$, $\bm{{v}}$ & $m \times 1$ & Producción, demanda final y valor agregado de cada actividad \\
$\mathbf{{A}}$, $\mathbf{{L}}$ & $m \times m$ & Coeficientes técnicos e inversa de Leontief \\
$\mathbf{{B}}$, $\mathbf{{G}}$ & $m \times m$ & Coeficientes de distribución e inversa de Ghosh \\
\bottomrule
\end{{tabular}}
\end{{table}}

\section{{Las identidades de partida}}

El COU se apoya en dos igualdades. Por producto, todo lo que se ofrece (producción nacional más importaciones) se usa
como insumo o en la demanda final:
\begin{{equation}}
\bm{{q}} + \bm{{m}} = \mathbf{{U}}\bm{{\imath}} + \mathbf{{Y}}\bm{{\imath}},
\label{{mip:eq:producto}}
\end{{equation}}
donde $\bm{{m}}$ son las importaciones de cada producto. Por actividad, lo que se produce paga los insumos y el valor
agregado:
\begin{{equation}}
\bm{{x}}^{{\mathsf{{T}}}} = \bm{{\imath}}^{{\mathsf{{T}}}}\mathbf{{U}} + \bm{{v}}^{{\mathsf{{T}}}}.
\label{{mip:eq:actividad}}
\end{{equation}}
Las dos tienen que cumplirse a la vez y en la misma valoración. Que se cumpla una no garantiza la otra: una matriz puede
cerrar por actividad y no por producto si alguna columna del cuadro quedó mal leída.

\section{{Precios básicos}}\label{{mip:sec:valoracion}}

Los institutos publican la utilización a precios de comprador, que incluyen los impuestos sobre los productos y los
márgenes de comercio y transporte. Para la MIP se necesitan precios básicos, que son los que recibe el productor:
\begin{{equation}}
\mathbf{{U}}^{{\mathrm{{pc}}}} = \mathbf{{U}}^{{\mathrm{{pb}}}} + \mathbf{{T}} + \mathbf{{M}}^{{\mathrm{{com}}}} + \mathbf{{M}}^{{\mathrm{{tr}}}},
\label{{mip:eq:valoracion}}
\end{{equation}}
donde $\mathbf{{T}}$ son los impuestos netos de subsidios y $\mathbf{{M}}^{{\mathrm{{com}}}}$ y $\mathbf{{M}}^{{\mathrm{{tr}}}}$, los
márgenes. Los márgenes no desaparecen: se suman a la fila del comercio y del transporte, que son las actividades que los
producen. Cuando el instituto publica estas matrices celda a celda (Argentina 1997, Brasil 2010 y 2015, México 2013 y
Colombia, que ya publica a precios básicos), se usan tal cual. Cuando solo publica el total por producto, se reparte en
proporción a la utilización de cada fila (Handbook, §7.76). Este reparto tiene poco efecto: es dos órdenes de magnitud
menor que el del paso siguiente.

\section{{Insumo nacional e insumo importado}}\label{{mip:sec:origen}}

La celda del cuadro que cruza un producto con una actividad dice cuánto de ese producto usó la actividad, pero no qué
parte era nacional. Para la versión doméstica hay que separarlo. Si el instituto publica la matriz de importaciones, se
usa el dato. Si no, se aplica el supuesto de proporcionalidad del Handbook (§8.33): cada actividad importa la misma
fracción de un producto que la economía en su conjunto,
\begin{{equation}}
u^{{\mathrm{{nac}}}}_{{pj}} = \frac{{q_p}}{{q_p + m_p}}\, u_{{pj}}, \qquad u^{{\mathrm{{imp}}}}_{{pj}} = u_{{pj}} - u^{{\mathrm{{nac}}}}_{{pj}}.
\label{{mip:eq:proporcionalidad}}
\end{{equation}}
Si el 90\,\% de las computadoras que se usan en el país son importadas, se supone que cada actividad que compra
computadoras importa el 90\,\% de las suyas.

El supuesto se puede poner a prueba donde el instituto mide el dato: basta con construir el mismo año por los dos
caminos. La tabla~\ref{{mip:tab:sesgo}} muestra el resultado. La proporcionalidad siempre falla en la misma dirección:
deja insumo importado dentro de la matriz nacional y eleva el multiplicador medio entre 1 y 6\,\%. Por eso se buscó el
dato medido antes de suponer, y hoy {n_medido} de las {n_lib} matrices tienen el origen medido.

\begin{{table}}[H]
\centering
\small
\caption{{Cuánto eleva la proporcionalidad el multiplicador medio}}\label{{mip:tab:sesgo}}
\begin{{tabular}}{{@{{}}lrrr@{{}}}}
\toprule
País y año & Con proporcionalidad & Con el dato medido & Diferencia \\
\midrule
{sesgo}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Multiplicador medio de producción de la versión doméstica, construido con el mismo cuadro por los dos caminos.\par}}
\end{{table}}

Colombia permite ver el mecanismo completo, porque el DANE publica la matriz nacional y la total. Construida con
proporcionalidad, la matriz nacional de 2019 queda 3,8\,\% por encima del cuadro del DANE y el insumo importado, 21,7\,\%
por debajo: es el mismo dinero mal ubicado. Construida con la matriz de utilización nacional e importada del DANE,
reproduce su cuadro al peso.

\section{{La matriz simétrica}}\label{{mip:sec:modeloD}}

El COU es rectangular (productos por actividades) y la MIP es cuadrada (actividades por actividades). Para pasar de uno
a otra hay que decidir a qué actividad atribuir el uso de cada producto, porque un mismo producto puede venir de varias
actividades. Se usa el \emph{{modelo D}} del Handbook, el de estructura fija de ventas por producto: cada producto se
reparte entre las actividades que lo producen según su cuota de mercado, sin importar quién lo compra. Es el método del
INDEC y del BCU y nunca produce negativos. Primero se calculan la producción por producto y las cuotas de mercado,
\begin{{equation}}
\bm{{q}} = \mathbf{{V}}^{{\mathsf{{T}}}}\bm{{\imath}}, \qquad \mathbf{{D}} = \mathbf{{V}}\hat{{\bm{{q}}}}^{{-1}},
\label{{mip:eq:D}}
\end{{equation}}
de modo que $d_{{ip}}$ es la parte del producto $p$ que produce la actividad $i$ y cada columna de $\mathbf{{D}}$ suma uno.
Con ellas, la utilización nacional se convierte en transacciones entre actividades y la demanda final se lleva a la
misma dimensión:
\begin{{equation}}
\mathbf{{Z}} = \mathbf{{D}}\,\mathbf{{U}}^{{\mathrm{{nac}}}}, \qquad \bm{{f}} = \mathbf{{D}}\,\mathbf{{Y}}^{{\mathrm{{nac}}}}\bm{{\imath}}.
\label{{mip:eq:Z}}
\end{{equation}}
La utilización importada no entra en $\mathbf{{Z}}$: se suma por columna y forma la fila de consumo intermedio importado,
$\bm{{z}}^{{\mathrm{{imp}}\,\mathsf{{T}}}} = \bm{{\imath}}^{{\mathsf{{T}}}}\mathbf{{U}}^{{\mathrm{{imp}}}}$. Como las columnas de
$\mathbf{{D}}$ suman uno, da lo mismo sumar antes o después de transformar.

La MIP queda armada así: arriba, $\mathbf{{Z}}$ y la demanda final; abajo de $\mathbf{{Z}}$, la fila de insumos importados, los
impuestos sobre los productos y el valor agregado. Cada fila y cada columna suman la producción de la actividad:
\begin{{equation}}
\bm{{x}} = \mathbf{{Z}}\bm{{\imath}} + \bm{{f}}, \qquad \bm{{x}}^{{\mathsf{{T}}}} = \bm{{\imath}}^{{\mathsf{{T}}}}\mathbf{{Z}} + \bm{{z}}^{{\mathrm{{imp}}\,\mathsf{{T}}}} + \bm{{t}}^{{\mathsf{{T}}}} + \bm{{v}}^{{\mathsf{{T}}}}.
\label{{mip:eq:cierre}}
\end{{equation}}

Los valores negativos que publica la fuente, como la variación de existencias cuando hay desacumulación, se conservan con
su valor exacto. Caen en la demanda final y no en el consumo intermedio, de modo que $\mathbf{{Z}}$ queda sin negativos
sin tocar ninguna celda del cuadro oficial.

\section{{El cierre del cuadro}}\label{{mip:sec:cierre}}

Antes de transformar, el cuadro tiene que cerrar: la identidad~\eqref{{mip:eq:producto}} debe cumplirse para cada producto.
Se dieron tres situaciones:

\begin{{itemize}}
\item \textbf{{El cuadro cierra solo}} ({modos.get('no hizo falta', 0)} matrices). No se toca nada.
\item \textbf{{Queda un residuo pequeño}} ({modos.get('discrepancia', 0)} matrices). Se anota en una columna de demanda
final llamada discrepancia estadística, como hacen las cuentas nacionales. Ninguna celda leída cambia, así que la
matriz se puede rehacer a mano desde el cuadro.
\item \textbf{{El residuo es grande}} ({modos.get('RAS', 0)} matrices). Si supera el 2\,\% de la oferta de algún producto, se
ajusta la utilización con el método RAS.
\end{{itemize}}

El RAS escala la matriz por filas y por columnas, alternadamente, hasta que cada fila sume la oferta de su producto y
cada columna, el consumo intermedio de su actividad. Partiendo de la matriz observada $\mathbf{{U}}^{{(0)}}$, cada vuelta hace
\begin{{equation}}
\mathbf{{U}}^{{(k+1)}} = \hat{{\bm{{r}}}}^{{(k)}}\,\mathbf{{U}}^{{(k)}}\,\hat{{\bm{{s}}}}^{{(k)}},
\label{{mip:eq:ras}}
\end{{equation}}
donde $\bm{{r}}^{{(k)}}$ corrige las filas y $\bm{{s}}^{{(k)}}$ las columnas, hasta que el error queda por debajo de $10^{{-12}}$.
Las celdas en cero siguen en cero y los negativos se apartan del ajuste y se devuelven luego con su valor, porque el
método es multiplicativo.

Solo dos matrices lo necesitaron, y en las dos el ajuste es chico (tabla~\ref{{mip:tab:ras}}). En Argentina 1997 mueve
{es(ras_ar.mueve_pct, 2)}\,\% del valor de la utilización y cambia el multiplicador medio en {es(abs(ras_ar.mult_dif_pct), 3)}\,\%;
en Colombia 2023, que es un año provisional del DANE, {es(ras_co.mueve_pct, 2)}\,\% y {es(abs(ras_co.mult_dif_pct), 3)}\,\%.
Ningún sector cambia su multiplicador en más de {es(max(ras_ar.peor_sector_dif_pct, ras_co.peor_sector_dif_pct), 2)}\,\%.

\begin{{table}}[H]
\centering
\small
\caption{{Las dos matrices que necesitaron balanceo}}\label{{mip:tab:ras}}
\begin{{tabular}}{{@{{}}lrrrrr@{{}}}}
\toprule
Matriz & Desbalance inicial & Iteraciones & Valor movido & Cambio del multiplicador & Mayor cambio sectorial \\
\midrule
Argentina 1997 & {es(ras_ar.desbalance_entrada_pct, 1)}\,\% & {ras_ar.iteraciones} & {es(ras_ar.mueve_pct, 2)}\,\% & {es(ras_ar.mult_dif_pct, 3)}\,\% & {es(ras_ar.peor_sector_dif_pct, 2)}\,\% \\
Colombia 2023 & {es(ras_co.desbalance_entrada_pct, 1)}\,\% & {ras_co.iteraciones} & {es(ras_co.mueve_pct, 2)}\,\% & {es(ras_co.mult_dif_pct, 3)}\,\% & {es(ras_co.peor_sector_dif_pct, 2)}\,\% \\
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Desbalance inicial: mayor diferencia entre oferta y uso de un producto, en \% de su oferta. Valor movido: suma de los cambios absolutos sobre el total de la utilización.\par}}
\end{{table}}

\chapter{{Coeficientes, Leontief y Ghosh}}\label{{mip:cap:analisis}}

\section{{Coeficientes técnicos y la inversa de Leontief}}

Dividir cada columna de $\mathbf{{Z}}$ por la producción de su actividad da los coeficientes técnicos: $a_{{ij}}$ es lo que
la actividad $j$ compra a la actividad $i$ por cada peso que produce,
\begin{{equation}}
\mathbf{{A}} = \mathbf{{Z}}\hat{{\bm{{x}}}}^{{-1}}, \qquad a_{{ij}} = \frac{{z_{{ij}}}}{{x_j}}.
\label{{mip:eq:A}}
\end{{equation}}
Cada columna de $\mathbf{{A}}$ es la estructura de costos de una actividad. Reemplazando en la identidad por filas,
$\bm{{x}} = \mathbf{{A}}\bm{{x}} + \bm{{f}}$, y despejando,
\begin{{equation}}
\bm{{x}} = (\mathbf{{I}} - \mathbf{{A}})^{{-1}}\bm{{f}} = \mathbf{{L}}\bm{{f}}.
\label{{mip:eq:L}}
\end{{equation}}
$\mathbf{{L}}$ es la inversa de Leontief. Su elemento $l_{{ij}}$ dice cuánto tiene que producir la actividad $i$, sumando
todas las rondas de compras, para que la demanda final de $j$ aumente en un peso. La inversa existe y no tiene negativos
porque las columnas de $\mathbf{{A}}$ suman menos de uno: ninguna actividad gasta en insumos nacionales más de lo que
produce.

\section{{Multiplicadores de producción}}

El multiplicador de producción de la actividad $j$ es la suma de su columna de $\mathbf{{L}}$,
\begin{{equation}}
\mu_j = \sum_i l_{{ij}} = (\bm{{\imath}}^{{\mathsf{{T}}}}\mathbf{{L}})_j .
\label{{mip:eq:mult}}
\end{{equation}}
Un multiplicador de 1,8 quiere decir que un peso de demanda final de $j$ genera 1,8 pesos de producción en toda la
economía: el peso que produce la propia actividad y 0,8 en sus proveedores, en los proveedores de estos y así
sucesivamente. Como la matriz es doméstica, el multiplicador solo cuenta producción hecha en el país. El mismo cálculo
sirve para cualquier variable que se pueda expresar por unidad producida: con el empleo por unidad da el multiplicador
de empleo (Parte~\ref{{parte:emp}}) y con las emisiones por unidad, el de emisiones (Parte~\ref{{parte:amb}}).

\section{{Coeficientes de distribución y la inversa de Ghosh}}

Leontief mira la economía desde la demanda: qué hace falta producir para atender una compra final. Ghosh la mira desde
la oferta: a dónde va lo que produce cada actividad. Sus coeficientes dividen cada fila de $\mathbf{{Z}}$ por la producción
de la actividad que vende,
\begin{{equation}}
\mathbf{{B}} = \hat{{\bm{{x}}}}^{{-1}}\mathbf{{Z}}, \qquad b_{{ij}} = \frac{{z_{{ij}}}}{{x_i}},
\label{{mip:eq:B}}
\end{{equation}}
de modo que $b_{{ij}}$ es la parte de la producción de $i$ que se vende como insumo a $j$. La diferencia con $\mathbf{{A}}$ está
solo en el denominador: la producción del que vende y no la del que compra. Por columnas, $\bm{{x}}^{{\mathsf{{T}}}} =
\bm{{x}}^{{\mathsf{{T}}}}\mathbf{{B}} + \bm{{w}}^{{\mathsf{{T}}}}$, donde $\bm{{w}}$ reúne los insumos primarios de cada actividad (valor agregado,
impuestos e importaciones), y despejando,
\begin{{equation}}
\bm{{x}}^{{\mathsf{{T}}}} = \bm{{w}}^{{\mathsf{{T}}}}(\mathbf{{I}} - \mathbf{{B}})^{{-1}} = \bm{{w}}^{{\mathsf{{T}}}}\mathbf{{G}}.
\label{{mip:eq:G}}
\end{{equation}}
La inversa de Ghosh $\mathbf{{G}}$ se usa para medir encadenamientos hacia adelante: cuánto depende el resto de la
economía de lo que vende una actividad. No conviene leerla como un modelo de causalidad (un aumento del valor agregado
no obliga a nadie a comprar más), sino como una descripción de hacia dónde fluye la producción.

\section{{Encadenamientos y sectores clave}}\label{{mip:sec:encadenamientos}}

Con las dos inversas se miden los encadenamientos de cada actividad a la manera de Rasmussen. El encadenamiento hacia
atrás ($BL$) compara lo que una actividad arrastra al comprar con el promedio de la economía; el hacia adelante ($FL$),
lo que arrastra al vender:
\begin{{equation}}
BL_j = \frac{{\sum_i l_{{ij}}}}{{\tfrac{{1}}{{m}}\sum_{{i,k}} l_{{ik}}}}, \qquad FL_i = \frac{{\sum_j g_{{ij}}}}{{\tfrac{{1}}{{m}}\sum_{{k,j}} g_{{kj}}}}.
\label{{mip:eq:rasmussen}}
\end{{equation}}
Los dos valen uno en promedio. Una actividad con $BL > 1$ compra más que el promedio a sus proveedores nacionales; una con
$FL > 1$ es proveedora importante del resto. Cruzando los dos se forman cuatro grupos:

\begin{{table}}[H]
\centering
\small
\caption{{Tipología de los sectores según sus encadenamientos}}\label{{mip:tab:tipos}}
\begin{{tabular}}{{@{{}}lllP{{8.0cm}}@{{}}}}
\toprule
Grupo & Hacia atrás & Hacia adelante & Qué significa \\
\midrule
Clave & $BL \ge 1$ & $FL \ge 1$ & Compra y vende por encima del promedio: conecta la economía en las dos direcciones \\
Impulsor & $BL \ge 1$ & $FL < 1$ & Arrastra a sus proveedores, pero vende sobre todo a la demanda final \\
Base & $BL < 1$ & $FL \ge 1$ & Provee insumos a muchos, pero compra poco \\
Independiente & $BL < 1$ & $FL < 1$ & Está poco conectado: compra y vende poco a las demás actividades \\
\bottomrule
\end{{tabular}}
\end{{table}}

\chapter{{Cómo se comprobó cada matriz}}\label{{mip:cap:controles}}

\section{{Las comprobaciones internas}}

Cada una de las {n_lib} matrices se volvió a abrir una vez terminada y pasó las mismas siete comprobaciones, hechas con
las matrices ya terminadas:
\begin{{enumerate}}
\item las dimensiones de $\mathbf{{Z}}$, $\mathbf{{A}}$, $\mathbf{{L}}$ y $\mathbf{{B}}$ coinciden y los códigos van en el mismo orden;
\item cada fila suma la producción de su actividad, ecuación~\eqref{{mip:eq:cierre}};
\item cada columna suma lo mismo, con insumos importados, impuestos y valor agregado;
\item $\mathbf{{A}} = \mathbf{{Z}}\hat{{\bm{{x}}}}^{{-1}}$ se reproduce y sus columnas suman menos de uno;
\item la inversa reproduce la producción, $\mathbf{{L}}\bm{{f}} = \bm{{x}}$;
\item cada actividad conserva el código y el nombre de la fuente;
\item cada matriz se recalcula desde el cuadro de oferta y utilización y da el mismo resultado.
\end{{enumerate}}
Las diferencias que quedan son del orden de $10^{{-12}}$ en unidades relativas, es decir, errores de redondeo de la
computadora. Además, se verificó que $\mathbf{{Z}}$ no tenga negativos y que la utilización leída reproduzca la oferta que
declara cada fuente. Esta última comprobación existe porque el cierre del cuadro, por sí solo, no garantiza que el dato
esté completo: el balanceo cerraría igual una fila a la que le falta una columna mal leída.

\section{{El contraste con las matrices de los institutos}}\label{{mip:sec:oficiales}}

La prueba más exigente es comparar con la MIP que publica el propio instituto, allí donde existe. La
tabla~\ref{{mip:tab:oficiales}} compara los multiplicadores sector por sector.

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3.5pt}}
\caption{{Multiplicadores de producción frente a los de la matriz oficial}}\label{{mip:tab:oficiales}}
\begin{{tabular}}{{@{{}}llP{{1.6cm}}rrrrr@{{}}}}
\toprule
Matriz & Fuente & Versión & Sectores & Nuestro & Oficial & Diferencia media & Mayor diferencia \\
\midrule
{tabla_oficiales()}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Nuestro y Oficial: multiplicador medio. Diferencia media: promedio de las diferencias absolutas sector por sector, en \% del multiplicador oficial. En Colombia, la comparación se hace con los 58 sectores de la matriz del DANE.\par}}
\end{{table}}

Los resultados se leen así:
\begin{{itemize}}
\item \textbf{{Brasil 2010 y 2015}} reproduce la inversa de Leontief del IBGE: la diferencia en la suma de $\mathbf{{L}}$ es de
{es(abs(br_l.dif_suma_pct), 4)}\,\%. Es la confirmación de que la lectura del cuadro, la valoración y el modelo D son los del
instituto.
\item \textbf{{México 2013}} reconstruida desde el COU da un multiplicador medio de {es(mx_cou.dom_mult_medio, 4)}, frente a
{es(mx_of.dom_mult_medio, 4)} de la matriz oficial del INEGI, que se construyó con su propio método.
\item \textbf{{Colombia 2019 y 2021}} se aparta del DANE en 0,3 a 0,4\,\% en promedio. La versión total, donde el corte
nacional e importado se cancela, reproduce el cuadro del DANE con una diferencia de 0,01\,\% en 2019, así que toda la
brecha de la versión doméstica viene del origen de los insumos.
\item \textbf{{Argentina 1997}} tiene la misma suma de $\mathbf{{Z}}$ que la matriz del INDEC y las mismas columnas, pero las
celdas se apartan en {es(ar97.desvio_abs_pct, 0)}\,\% en valor absoluto (correlación {es(ar97.correlacion, 3)}). La diferencia
está en las filas: el INDEC deja en cero las ventas intermedias de las actividades de no mercado (enseñanza y salud
públicas, servicios sociales, servicio doméstico) y aplica ajustes propios en comercio mayorista y transporte de carga,
que su metodología no documenta y que la propia publicación advierte. Aun así, los multiplicadores difieren
{es(mof('Argentina', 1997, 'doméstica').ad.mean(), 2)}\,\% en promedio. No se forzó la coincidencia: hacerlo habría
sido calzar con la respuesta.
\item \textbf{{Uruguay 2016}} se contrastó con la MIP del BCU, que se publica en 11 sectores: la producción coincide en
100,0\,\% y el valor agregado en 99,999\,\%; el consumo intermedio agregado difiere en {es(URU16['ci'], 2)}\,\%.
\end{{itemize}}

\chapter{{Lo que muestran las matrices}}\label{{mip:cap:resultados}}

\section{{Multiplicadores de producción}}

En las {n_lib} matrices, una unidad de demanda final genera en promedio entre {es(rng('dom_mult_medio')[0], 2)} y
{es(rng('dom_mult_medio')[1], 2)} unidades de producción nacional. La figura~\ref{{mip:fig:mult}} muestra el multiplicador medio
de cada país en el tiempo y la tabla~\ref{{mip:tab:mult}} trae el detalle.

\begin{{figure}}[H]
\centering
\includegraphics[width=0.92\linewidth]{{nuevas/fig_mip_mult}}
\caption{{Multiplicador medio de producción de la versión doméstica, por país y año}}\label{{mip:fig:mult}}
\end{{figure}}

Los países se ordenan casi sin cambios a lo largo del tiempo. \textbf{{Brasil}} tiene los multiplicadores más altos, entre
{es(br.dom_mult_medio.min(), 2)} y {es(br.dom_mult_medio.max(), 2)}: su economía produce adentro buena parte de los insumos
que usa. \textbf{{Argentina}} le sigue, muy estable entre {es(ar.dom_mult_medio.min(), 2)} y {es(ar.dom_mult_medio.max(), 2)}
desde 1997. \textbf{{Colombia}} se mantiene alrededor de {es(co.dom_mult_medio.mean(), 2)} y \textbf{{Uruguay}}, entre
{es(s[s.pais == 'Uruguay'].dom_mult_medio.min(), 2)} y {es(s[s.pais == 'Uruguay'].dom_mult_medio.max(), 2)}.
\textbf{{México}} es el caso distinto: tiene los más bajos y además en descenso, de {es(mx.dom_mult_medio.iloc[0], 2)} en 2008 a
{es(mx.dom_mult_medio.iloc[-1], 2)} en 2018, mientras la parte importada de sus insumos intermedios pasó de
{es(mx.importado_pct.iloc[0], 0)}\,\% a {es(mx.importado_pct.iloc[-1], 0)}\,\%. Sus cadenas productivas son largas, pero una parte
creciente de ellas pasa por el exterior.

\section{{Lo que se va afuera: doméstica frente a total}}

La distancia entre el multiplicador de la versión total y el de la doméstica mide cuánto del arrastre de la demanda se
filtra en importaciones. En Argentina y Brasil la versión total es entre {es(min(dif['Argentina'].min(), dif['Brasil'].min()), 0)}
y {es(max(dif['Argentina'].max(), dif['Brasil'].max()), 0)}\,\% más alta; en Colombia y Uruguay, entre
{es(min(dif['Colombia'].min(), dif['Uruguay'].min()), 0)} y {es(max(dif['Colombia'].max(), dif['Uruguay'].max()), 0)}\,\%; en
México, entre {es(dif['México'].min(), 0)} y {es(dif['México'].max(), 0)}\,\%. Por eso los dos multiplicadores no se comparan
entre sí, y por eso los resultados del informe usan siempre la versión doméstica.

\begin{{longtable}}{{@{{}}lrrrrrrr@{{}}}}
\caption{{Multiplicadores medios, contenido importado y sectores clave de cada matriz}}\label{{mip:tab:mult}}\\
\toprule
País & Año & Actividades & Doméstica & Total & Diferencia & Insumo importado & Clave \\
\midrule
\endfirsthead
\toprule
País & Año & Actividades & Doméstica & Total & Diferencia & Insumo importado & Clave \\
\midrule
\endhead
{tabla_multiplicadores()}
\bottomrule
\end{{longtable}}
{{\footnotesize Doméstica y Total: multiplicador medio de producción, promedio simple de las actividades. Insumo importado: parte importada del consumo intermedio. Clave: actividades con $BL \ge 1$ y $FL \ge 1$. México usa las matrices oficiales del INEGI.\par}}

\section{{Los sectores clave}}\label{{mip:sec:clave}}

Para el año del análisis estructural (Argentina, Brasil y México 2018; Colombia y Uruguay 2017), la
figura~\ref{{fig:cuad_mip}} ubica cada sector relevante, los que pesan al menos 0,2\,\% de la producción, según sus dos
encadenamientos. Entre {nmin} y {nmax} sectores por país son clave, y pesan poco en el PIB: entre
{pc(min(QD[p]['mip']['resumen']['Clave']['peso'] for p in PA))} y {pc(max(QD[p]['mip']['resumen']['Clave']['peso'] for p in PA))}
(tabla~\ref{{tab:cuad_mip}}). Son sobre todo la energía y la refinación, la química, los metales y los minerales, que
compran mucho a sus proveedores y venden a casi todos; en Argentina y Colombia se suma la ganadería. En Uruguay ese
lugar lo ocupan el agro y la silvicultura.

\begin{{figure}}[H]
\centering
\includegraphics[width=\linewidth]{{nuevas/fig_cuad_mip}}
\caption{{Encadenamientos hacia atrás y hacia adelante de cada sector relevante}}\label{{fig:cuad_mip}}
\end{{figure}}

\begin{{table}}[H]
\centering
\footnotesize\setlength{{\tabcolsep}}{{3pt}}
\caption{{Sectores clave y encadenamientos extremos}}\label{{tab:cuad_mip}}
\begin{{tabular}}{{@{{}}P{{1.9cm}}P{{1.4cm}}rP{{4.7cm}}P{{2.7cm}}P{{2.7cm}}@{{}}}}
\toprule
País y año & Clave & PIB & Clave de mayor peso & Mayor hacia atrás ($BL$) & Mayor hacia adelante ($FL$) \\
\midrule
{tabla_cuadrante()}
\bottomrule
\end{{tabular}}
\par\smallskip{{\footnotesize\raggedright Clave: número de sectores clave entre los relevantes. PIB: peso de los sectores clave en el PIB de las actividades relevantes.\par}}
\end{{table}}

Los mayores encadenamientos hacia atrás están en la agroindustria. La industria de la carne es la que más arrastra en
Argentina, Brasil y México, y en Colombia y Uruguay la superan por poco el café elaborado y la madera; los lácteos
aparecen en tres de los cinco países. Son actividades que transforman materias primas nacionales y por eso cada peso de
su demanda vuelve al campo. Los mayores encadenamientos hacia adelante son más variados: servicios petroleros en
Argentina, medios audiovisuales en Brasil, almacenamiento y transporte en Colombia, servicios corporativos en México y
cereales en Uruguay.

El capítulo~\ref{{mip:cap:tipologia}} mira por dentro cada uno de los cuatro grupos.

{cap_tipologia()}

\section{{Cuidados al usar las matrices}}

Las matrices describen la tecnología de un año a precios de ese año. El modelo supone que las actividades mantienen su
estructura de compras cuando cambia la demanda, que no hay límites de capacidad y que los precios no cambian; para
cambios grandes o de largo plazo es una aproximación. Los montos están en moneda corriente de cada país, así que los
niveles no se comparan entre países ni entre años sin deflactar; los multiplicadores y las composiciones sí. Las
clasificaciones también cambian: Argentina pasa de 124 actividades en 1997 a 162 en 2004 y 107 desde 2018, Uruguay de
107 en 2012 a 95 en 2016, y México 2012 tiene 259 ramas sobre el año base 2008, frente a 262 y 263 de 2013 y 2018. Por
eso las comparaciones en el tiempo se hacen con promedios y no actividad por actividad. Por último, donde el origen de
los insumos se estimó con proporcionalidad, el multiplicador puede estar algunos puntos por encima del que daría el
dato medido (tabla~\ref{{mip:tab:sesgo}}).
"""
