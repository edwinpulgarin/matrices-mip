"""
Página HTML del análisis ambiental: `output/informes_html/analisis_ambiental.html`.

Autocontenida (sin librerías externas): datos incrustados en JSON, gráficos en SVG
dibujados por JavaScript, tema claro/oscuro, tooltips, vista de tabla de cada
figura y explorador de todos los sectores. Todas las cifras del texto se calculan
acá desde `data/ambiental/*.csv`; ninguna está escrita a mano.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from src import ambiental_bm as bm

D = ROOT / "data" / "ambiental"
SALIDA = ROOT / "output" / "informes_html" / "analisis_ambiental.html"
ISO = {"Argentina": "ARG", "Brasil": "BRA", "Colombia": "COL", "México": "MEX", "Uruguay": "URY"}
MACRO = {"AGRO": "Agropecuario", "ENER": "Energía y refinación", "MANU": "Manufactura y construcción",
         "RESI": "Agua, saneamiento y residuos", "TRAN": "Transporte",
         "RESTO": "Resto (minería, silvicultura, pesca, comercio, servicios)"}
REF = {"Argentina": (2018, "OCDE"), "Brasil": (2018, "OCDE"), "Colombia": (2018, "OCDE"),
       "México": (2018, "OCDE"), "Uruguay": (2017, "INGEI")}


def f(v, d=0):
    """Número con formato es-CO: punto de miles, coma decimal."""
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "—"
    s = f"{v:,.{d}f}"
    return s.replace(",", "\u0001").replace(".", ",").replace("\u0001", ".")


def pct(v, d=1):
    return f(100 * v, d) + " %"


def esc(s):
    return html.escape(str(s))


def main():
    tot = pd.read_csv(D / "resultados_pais_anio.csv")
    mac = pd.read_csv(D / "resultados_macro.csv")
    sec = pd.read_csv(D / "resultados_sectores.csv")
    qa = pd.read_csv(D / "libros_qa.csv")
    qa["pais"] = qa.pais.replace({"Mexico": "México"})
    st = pd.read_csv(D / "straddle.csv")
    wb = bm.tabla().reset_index()

    def T(pais, anio, base, nivel):
        r = tot[(tot.pais == pais) & (tot.anio == anio) & (tot.base == base) & (tot.nivel == nivel)]
        return r.iloc[0]

    nivel_ref = lambda p: "macro" if p == "Uruguay" else "sector"
    ref = {p: T(p, a, b, nivel_ref(p)) for p, (a, b) in REF.items()}

    # ── datos incrustados ─────────────────────────────────────────────────────
    cols_tot = ["pais", "anio", "base", "nivel", "e_Gg", "t_per_capita", "int_pib", "huella_por_f", "sh_consumo",
                "sh_inversion", "sh_export", "sh_otros", "f_sobre_pib", "pib_Mint"]
    cols_sec = ["pais", "anio", "base", "nivel", "sector", "nombre", "e_Gg", "x_Mint", "eps", "m", "h_Gg", "directa"]
    secu = pd.concat([sec, mac[mac.pais == "Uruguay"]], ignore_index=True)
    r3 = lambda df, cols: json.loads(df[cols].round(4).to_json(orient="records", force_ascii=False))
    DATA = dict(tot=r3(tot, cols_tot), mac=r3(mac, cols_sec), sec=r3(secu, cols_sec), macroNames=MACRO)

    # ── texto calculado ──────────────────────────────────────────────────────
    ury = tot[tot.pais == "Uruguay"]
    ury_pct = ury.no_asignable_Gg / (ury.e_Gg + ury.no_asignable_Gg)
    URY_PCT = f"{f(100 * ury_pct.min(), 0)}–{f(100 * ury_pct.max(), 0)} %"
    URY_NOASIG = f(float(ury[ury.anio == 2017].no_asignable_Gg.iloc[0]), 0)

    ocde = [p for p in ("Argentina", "Brasil", "Colombia", "México")]
    rank = lambda m, desc=True: sorted(ocde, key=lambda p: ref[p][m], reverse=desc)
    pc, ip = rank("t_per_capita"), rank("int_pib")
    shE = {}
    shH = {}
    for p in REF:
        a, b = REF[p]
        m = mac[(mac.pais == p) & (mac.anio == a) & (mac.base == b)].set_index("sector")
        shE[p] = (m.e_Gg / m.e_Gg.sum()).to_dict()
        shH[p] = (m.h_Gg / m.h_Gg.sum()).to_dict()
    agro = {p: shE[p].get("AGRO", 0) for p in REF}
    _o = tot[(tot.nivel == "sector") & (tot.base == "OCDE")]
    exp_lo, exp_hi = _o.sh_export.min(), _o.sh_export.max()
    con_lo, con_hi = _o.sh_consumo.min(), _o.sh_consumo.max()
    inv_lo, inv_hi = _o.sh_inversion.min(), _o.sh_inversion.max()

    def var(p, b, col):
        r = tot[(tot.pais == p) & (tot.base == b) & (tot.nivel == nivel_ref(p))].sort_values("anio")
        return r.iloc[0].anio, r.iloc[-1].anio, 100 * (r.iloc[-1][col] / r.iloc[0][col] - 1)

    v_arg, v_bra, v_col, v_mex = (var("Argentina", "OCDE", "int_pib"), var("Brasil", "OCDE", "int_pib"),
                                  var("Colombia", "OCDE", "int_pib"), var("México", "OCDE", "int_pib"))
    sg = lambda v: ("+" if v >= 0 else "−") + f(abs(v), 1) + " %"
    # cadena: macrosector donde se emite vs cuya demanda provoca
    res_e = {p: shE[p].get("RESTO", 0) for p in ocde}
    res_h = {p: shH[p].get("RESTO", 0) for p in ocde}
    man_e = {p: shE[p].get("MANU", 0) for p in ocde}
    man_h = {p: shH[p].get("MANU", 0) for p in ocde}
    col_dane = tot[(tot.pais == "Colombia") & (tot.base == "DANE") & (tot.anio == 2021)].iloc[0].e_Gg
    col_oecd = tot[(tot.pais == "Colombia") & (tot.base == "OCDE") & (tot.anio == 2021) & (tot.nivel == "sector")].iloc[0].e_Gg
    COL_RATIO = pct(col_dane / col_oecd, 0)

    halla = [
        ("Brasil emite más, Uruguay emite más por habitante",
         f"En 2018, Brasil emitió {f(ref['Brasil'].e_Gg / 1000, 0)} Mt CO₂eq y Argentina {f(ref['Argentina'].e_Gg / 1000, 0)}. Por habitante el orden es "
         f"{', '.join(f'{p} ({f(ref[p].t_per_capita, 1)} t)' for p in pc)}. Uruguay, en 2017, llega a {f(ref['Uruguay'].t_per_capita, 1)} t por habitante "
         f"aun sin transporte ni otros sectores: la ganadería lo pone por encima de todos."),
        ("La intensidad del PIB ordena distinto que el tamaño",
         f"Por millón de int$ de PIB, el orden es {', '.join(f'{p} ({f(ref[p].int_pib, 0)} t)' for p in ip)}. "
         f"Colombia es la menos intensiva con la base de inventario completo; con la cuenta de combustión del DANE baja a {f(T('Colombia', 2018, 'DANE', 'sector').int_pib, 0)} t porque deja fuera el agro."),
        ("El agro pesa mucho más de lo que sugiere su tamaño económico",
         f"El sector agropecuario concentra {pct(agro['Argentina'], 0)} de las emisiones de Argentina, {pct(agro['Brasil'], 0)} de Brasil, "
         f"{pct(agro['México'], 0)} de México y {pct(agro['Colombia'], 0)} de Colombia (base OCDE); en Uruguay, {pct(agro['Uruguay'], 0)} de lo asignado."),
        ("Las emisiones se originan en un sector pero las provoca la demanda de otro",
         "Los servicios, el comercio y el resto de la economía emiten poco directamente pero su demanda arrastra a toda la cadena: "
         + "; ".join(f"en {p} emiten {pct(res_e[p], 0)} y su demanda provoca {pct(res_h[p], 0)}" for p in ocde) + "."),
        ("Entre una quinta parte y casi un tercio se emite para exportar",
         f"En los países con base OCDE, las exportaciones explican entre {pct(exp_lo, 0)} y {pct(exp_hi, 0)} de la huella territorial según el país y el año; "
         f"el consumo final explica la mayor parte ({pct(con_lo, 0)}–{pct(con_hi, 0)}) y la inversión entre {pct(inv_lo, 0)} y {pct(inv_hi, 0)}."),
        ("En el tiempo, la intensidad cambia poco, salvo donde cambió la economía",
         f"Intensidad del PIB, primer a último año: Argentina {sg(v_arg[2])} ({int(v_arg[0])}–{int(v_arg[1])}), Brasil {sg(v_bra[2])} ({int(v_bra[0])}–{int(v_bra[1])}), "
         f"Colombia {sg(v_col[2])} ({int(v_col[0])}–{int(v_col[1])}), México {sg(v_mex[2])} ({int(v_mex[0])}–{int(v_mex[1])})."),
        ("La fuente importa tanto como el método",
         f"La cuenta de combustión del DANE da {COL_RATIO} del total que da la OCDE para Colombia en 2021. La diferencia casi completa es agropecuaria. "
         "Antes de leer una diferencia entre países hay que mirar si viene de la economía o de qué fuente mide qué."),
    ]
    HALLAZGOS = "".join(f'<div class="finding"><div class="num">{i + 1}</div><div><b>{esc(t)}</b>{esc(d)}</div></div>' for i, (t, d) in enumerate(halla))

    n_lib = len(qa)
    anios_all = sorted(set(qa.anio))
    max_cierre = qa.cierre.abs().max()
    tiles = [
        (str(n_lib), "libros Excel", "todos con fórmulas vivas"),
        ("5", "países", "Argentina, Brasil, Colombia, México, Uruguay"),
        (f"{anios_all[0]}–{anios_all[-1]}", "años cubiertos", "según la fuente de cada país"),
        (f"{int(qa.excel_igual_python.sum())}/{n_lib}", "Excel = Python", "fórmulas contra el motor"),
        (f"{max_cierre / 10 ** np.floor(np.log10(max_cierre)):.1f}".replace(".", ",") + "×10" + str(int(np.floor(np.log10(max_cierre)))).replace("-", "⁻").replace("5", "⁵").replace("6", "⁶").replace("7", "⁷").replace("4", "⁴").replace("3", "³").replace("8", "⁸"), "máx. |Σh − Σe| (Gg)", "la huella suma lo que se emite"),
    ]
    TILES = "".join(f'<div class="tile"><div class="v">{esc(v)}</div><div class="l">{esc(l)}</div><div class="n">{esc(n)}</div></div>' for v, l, n in tiles)
    QA_TILES = TILES

    # ejemplo resuelto: Brasil 2021, alimentos
    ex = sec[(sec.pais == "Brasil") & (sec.anio == 2021) & (sec.nombre.str.startswith("Alimentos"))].iloc[0]
    ex2 = sec[(sec.pais == "Brasil") & (sec.anio == 2021) & (sec.nombre.str.startswith("Agricultura"))].iloc[0]
    EJEMPLO = f"""<p class="muted" style="margin-top:0">Brasil 2021, base OCDE. Millones de int$ de 2021 y toneladas de CO₂eq.</p>
    <div class="tw free"><table><thead><tr><th>Sector</th><th class="n">x</th><th class="n">e (Gg)</th><th class="n">ε</th><th class="n">m</th></tr></thead><tbody>
    <tr><td>{esc(ex2.nombre)}</td><td class="n">{f(ex2.x_Mint, 0)}</td><td class="n">{f(ex2.e_Gg, 0)}</td><td class="n">{f(ex2.eps, 0)}</td><td class="n">{f(ex2.m, 0)}</td></tr>
    <tr><td>{esc(ex.nombre)}</td><td class="n">{f(ex.x_Mint, 0)}</td><td class="n">{f(ex.e_Gg, 0)}</td><td class="n">{f(ex.eps, 0)}</td><td class="n">{f(ex.m, 0)}</td></tr></tbody></table></div>
    <p style="margin-top:10px"><b>{esc(ex.nombre)}</b> emite poco por sí misma (ε = {f(ex.eps, 0)} t por millón producido), pero su multiplicador es <b>{f(ex.m, 0)}</b>:
    {pct(1 - ex.directa, 0)} de lo que provoca su demanda se emite en otros sectores, sobre todo en el agropecuario que la abastece
    (ε = {f(ex2.eps, 0)}). Ese contraste entre ε y m es lo que mide la extensión ambiental.</p>"""

    # fuentes
    filas_src = [
        ("Argentina", "OCDE · GHG Footprints 2025 (alcance 1)", "Todos los GEI, con agro. Sin hogares.", "107 industrias → 42 sectores", "2018–2022"),
        ("Brasil", "OCDE · GHG Footprints 2025 (alcance 1)", "Todos los GEI, con agro. Sin hogares.", "67–68 industrias → 44 sectores", "2010–2021"),
        ("Colombia", "DANE · Cuenta ambiental de emisiones al aire", "GEI de combustión (fósiles + biomasa), con hogares. Sin agro ni suelo.", "61 industrias = 61 actividades (1:1)", "2014–2023"),
        ("Colombia", "OCDE · GHG Footprints 2025 (alcance 1)", "Todos los GEI, con agro. Sin hogares.", "61 industrias → 39 sectores", "2014–2022"),
        ("México", "OCDE · GHG Footprints 2025 (alcance 1)", "Todos los GEI, con agro. Sin hogares.", "262–263 industrias → 46 sectores", "2013, 2018"),
        ("Uruguay", "Inventario Nacional de GEI (Ministerio de Ambiente)", f"GEI por categoría IPCC. {URY_PCT} sin asignar.", "95 industrias → 6 sectores", "2012, 2016, 2017"),
    ]
    FUENTES_TABLA = "".join(f"<tr><td><b>{esc(a)}</b></td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td>{esc(e)}</td></tr>" for a, b, c, d, e in filas_src)

    # cobertura
    filas_cov = [("Argentina", "OCDE", "ARG", False), ("Brasil", "OCDE", "BRA", False), ("Colombia", "OCDE", "COL", False),
                 ("Colombia", "DANE", "COL", True), ("México", "OCDE", "MEX", False), ("Uruguay", "INGEI", "URY", False)]
    have = {(r.pais, int(r.anio), "DANE" if r.base == "GEI" else ("INGEI" if r.base == "GEI_INGEI" else "OCDE")) for r in qa.itertuples()}
    yrs = list(range(2010, 2024))
    cov = ["<table class='cov'><thead><tr><th></th>" + "".join(f"<th>{y}</th>" for y in yrs) + "</tr></thead><tbody>"]
    for p, b, k, alt in filas_cov:
        cov.append(f"<tr><th class='r'>{esc(p)} · {esc({'OCDE': 'OCDE', 'DANE': 'DANE', 'INGEI': 'inventario'}[b])}</th>")
        for y in yrs:
            ok = (p, y, b) in have
            cov.append(f"<td class='{k + (' alt' if alt else '') if ok else 'e'}'>{'✓' if ok else ''}</td>")
        cov.append("</tr>")
    cov.append("</tbody></table>")
    COBERTURA = "".join(cov)

    # factores
    usados = sorted({(ISO[r.pais], int(r.anio)) for r in tot.itertuples()})
    w = wb.set_index(["iso", "anio"])
    FACTORES = "".join(f"<tr><td>{esc(p)}</td><td class='n'>{a}</td><td class='n'>{f(w.loc[(p, a), 'deflactor'], 1)}</td><td class='n'>{f(w.loc[(p, a), 'ppa'], 2)}</td><td class='n'>{f(w.loc[(p, a), 'poblacion'], 0)}</td></tr>"
                       for p, a in usados if (p, a) in w.index)

    # straddle
    stg = st.groupby(["pais", "sector", "macro"]).agg(n=("anio", "count"), tot=("emision_total", "mean"), minor=("emision_minoritaria", "mean")).reset_index()
    pais_e = tot[tot.nivel == "sector"].groupby("pais").e_Gg.mean()
    STRADDLE = "".join(
        f"<tr><td>{esc(r.pais)}</td><td>{esc(' + '.join(s for s in r.sector.split('+')))}</td><td>{esc(MACRO[r.macro].split(' (')[0])}</td><td class='n'>{r.n}</td>"
        f"<td class='n'>{f(r.tot, 0)}</td><td class='n'>{f(r.minor, 0)}</td><td class='n'>{pct(r.minor / pais_e[r.pais], 2)}</td></tr>" for r in stg.itertuples())
    N_STRADDLE = (f"{len(stg)} sectores fusionados cruzan macrosectores: "
                  + "; ".join(f"{r.pais} ({r.sector}, {f(r.minor / pais_e[r.pais] * 100, 1)} % de las emisiones del país en el lado minoritario)" for r in stg.itertuples()))

    # QA
    nomb = {"GEI": "DANE", "GEI_OCDE": "OCDE", "GEI_INGEI": "Inventario"}
    QA_FILAS = "".join(
        f"<tr><td>{esc(r.pais)}</td><td class='n'>{r.anio}</td><td>{esc(nomb.get(r.base, r.base))}</td><td class='n'>{r.sectores}</td><td class='n'>{f(r.e_Gg, 0)}</td>"
        f"<td class='n'>{r.cierre:.1e}</td><td class='{'ok' if r.excel_igual_python else 'bad'}'>{'✓' if r.excel_igual_python else '✗'}</td></tr>" for r in qa.sort_values(['pais', 'base', 'anio']).itertuples())
    fp = tot[tot.nivel.isin(["sector", "macro"]) & tot.base.isin(["OCDE", "INGEI"])].groupby("pais").f_sobre_pib.agg(["min", "max"])
    FPIB_TXT = "; ".join(f"{p} {f(r['min'], 2)}–{f(r['max'], 2)}" for p, r in fp.iterrows())

    # demanda: texto
    cons = {p: ref[p].sh_consumo for p in ocde}
    DEM = (f"En 2018 el consumo final explica {pct(cons['Colombia'], 0)} de la huella en Colombia, {pct(cons['Argentina'], 0)} en Argentina, "
           f"{pct(cons['México'], 0)} en México y {pct(cons['Brasil'], 0)} en Brasil; las exportaciones, entre {pct(min(ref[p].sh_export for p in ocde), 0)} y {pct(max(ref[p].sh_export for p in ocde), 0)}.")

    META_ANIOS = f"{len(set(zip(tot.pais, tot.anio)))} combinaciones país-año"
    T_ = open(ROOT / "scripts" / "ambiental_html_template.html", encoding="utf-8").read()
    rep = {"{{META_LIBROS}}": str(n_lib), "{{META_ANIOS}}": META_ANIOS, "{{FECHA}}": dt.date.today().strftime("%d/%m/%Y"),
           "{{TILES}}": TILES, "{{QA_TILES}}": QA_TILES, "{{HALLAZGOS}}": HALLAZGOS, "{{EJEMPLO}}": EJEMPLO,
           "{{FUENTES_TABLA}}": FUENTES_TABLA, "{{COBERTURA}}": COBERTURA, "{{FACTORES}}": FACTORES,
           "{{N_STRADDLE}}": N_STRADDLE, "{{URY_NOASIG}}": URY_NOASIG, "{{URY_PCT}}": URY_PCT, "{{COL_RATIO}}": COL_RATIO,
           "{{N_SECROWS}}": f(len(secu), 0), "{{QA_FILAS}}": QA_FILAS, "{{STRADDLE}}": STRADDLE, "{{FPIB_TXT}}": FPIB_TXT, "{{DEM_TXT}}": DEM,
           "/*DATA*/": json.dumps(DATA, ensure_ascii=False, separators=(",", ":"))}
    for k, v in rep.items():
        T_ = T_.replace(k, v)
    left = [x for x in ("{{",) if x in T_.split("<script>")[0]]
    assert not left, "quedan marcadores sin reemplazar"
    SALIDA.write_text(T_, encoding="utf-8")
    print(f"[OK] {SALIDA.relative_to(ROOT)} ({SALIDA.stat().st_size / 1024:,.0f} KB)")


if __name__ == "__main__":
    main()
