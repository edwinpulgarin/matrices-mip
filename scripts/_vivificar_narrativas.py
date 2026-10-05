"""
Convierte en FÓRMULAS VIVAS las cifras de las pestañas narrativas del libro
`MIP_Colombia_2021_FORMULAS.xlsx` (Resumen, Cómo auditar, Ejemplo resuelto,
Paso a paso).

Pedido de Edwin (2026-10-04): «en la de fórmulas incluso las pestañas de
resumen pueden ser fórmulas?». Esas pestañas las escribe `export_libro.py`
con VALORES calculados en Python (el libro publicado es de valores a
propósito). Acá se les reemplaza cada cifra por una referencia a las hojas de
cálculo, sin tocar el diseño: la celda conserva fuente, formato y gráfico.

Regla de los textos: nada de `TEXT(x,"0.0%")` — el código de formato depende
del idioma de Excel (en es-CO el decimal es la coma y "0.0%" sale mal). Se usa
`FIXED()` y `ROUND()&"%"`, que respetan el separador decimal del equipo.

Las celdas de TEXTO ESTÁTICO (títulos, la receta, las explicaciones) siguen
siendo texto: no hay nada que calcular en ellas.

Una hoja auxiliar oculta (`_auxiliar`) guarda lo que Excel necesita para
ordenar y elegir sin fórmulas matriciales: la suma de cada columna de L, el
ranking, la celda mayor de Z y los aportes de la celda del ejemplo.
"""

from __future__ import annotations

from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as gcl
from openpyxl.worksheet.formula import ArrayFormula


def _esperar(ws, celda, contiene):
    """Falla si la celda no dice lo que esperamos: el layout lo fija export_libro."""
    v = ws[celda].value
    assert isinstance(v, str) and contiene in v, (ws.title, celda, v)


def vivificar(wb, *, ind_keys, prod_keys, ind_code, ind_name, prod_code, prod_name,
              r_g0, r_imp0, r_zm0, r_vab0, r_f0, r_Z, c0Z, r_L, r_D, c0D, r07, r_Upc,
              r_Udom, col0, nombre_Z, nombre_D, nombre_L, nombre_U, nombre_q,
              nombre_1a, nombre_1b):
    n, m = len(ind_keys), len(prod_keys)
    q = lambda h: f"'{h}'"
    Hq, HZ, HD, HL, HU, H1a, H1b = (q(nombre_q), q(nombre_Z), q(nombre_D), q(nombre_L),
                                    q(nombre_U), q(nombre_1a), q(nombre_1b))

    def rg(r, c, nf, nc):
        return f"{gcl(c)}{r}:{gcl(c + nc - 1)}{r + nf - 1}"

    rng_Z = f"{HZ}!{rg(r_Z, c0Z + 1, n, n)}"
    rng_D = f"{HD}!{rg(r_D, c0D + 1, n, m)}"
    rng_L = f"{HL}!{rg(r_L, 2, n, n)}"
    rng_U = f"{HU}!{rg(r07, 3, m, n)}"
    rng_Upc = f"{H1a}!{rg(r_Upc, col0, m, n)}"
    rng_Udom = f"{H1b}!{rg(r_Udom, col0, m, n)}"
    col = lambda r0, k: f"{Hq}!B{r0}:B{r0 + k - 1}"
    rng_g, rng_imp, rng_zm = col(r_g0, n), col(r_imp0, n), col(r_zm0, n)
    rng_vab, rng_f = col(r_vab0, n), col(r_f0, n)

    # ── hoja auxiliar oculta ───────────────────────────────────────────────
    aux = wb.create_sheet("_auxiliar")
    aux.sheet_state = "hidden"
    A = "_auxiliar"
    cab = ["#", "código", "actividad", "multiplicador (Σ col. de L)", "clave de orden",
           "g", "Σ col. de Z", "mayor D de la fila", "elegible p/ «más repartida»",
           "código · actividad", "mayor Z de la fila"]
    for c, h in enumerate(cab):
        aux.cell(1, 1 + c, h).font = Font(bold=True)
    for j in range(n):
        r = 2 + j
        cl = gcl(2 + j)  # columna j de L
        aux.cell(r, 1, j + 1)
        aux.cell(r, 2, ind_code[ind_keys[j]])
        aux.cell(r, 3, ind_name[ind_keys[j]])
        aux.cell(r, 4).value = f"=SUM({HL}!{cl}{r_L}:{cl}{r_L + n - 1})"
        aux.cell(r, 5).value = f"=D{r}-ROW()*0.000000000001"
        aux.cell(r, 6).value = f"={Hq}!B{r_g0 + j}"
        zc = gcl(c0Z + 1 + j)
        aux.cell(r, 7).value = f"=SUM({HZ}!{zc}{r_Z}:{zc}{r_Z + n - 1})"
        aux.cell(r, 8).value = f"=MAX({HD}!{rg(r_D + j, c0D + 1, 1, m)})"
        aux.cell(r, 9).value = f"=IF(G{r}>0.002*SUM($G$2:$G${n + 1}),H{r},2)"
        aux.cell(r, 10).value = f'=B{r}&" · "&C{r}'
        aux.cell(r, 11).value = f"=MAX({HZ}!{rg(r_Z + j, c0Z + 1, 1, n)})"
    f1, fn = 2, n + 1
    RA = lambda c: f"{A}!${c}${f1}:${c}${fn}"

    # celda mayor de Z (i = fila, j = columna), sin matrices: máximo por fila y luego su columna
    aux["M1"], aux["M2"] = "fila de la celda mayor de Z", "columna de la celda mayor de Z"
    aux["N1"] = f"=MATCH(MAX({RA('K')}),{RA('K')},0)"
    aux["N2"] = f"=MATCH(MAX(INDEX({rng_Z},N1,0)),INDEX({rng_Z},N1,0),0)"
    aux["M3"], aux["M4"] = "industria más repartida (fila)", "mayor D de esa industria"
    aux["N3"] = f"=MATCH(MIN({RA('I')}),{RA('I')},0)"
    aux["N4"] = f"=INDEX({RA('H')},N3)"
    # aportes de la celda: Z[i,j] = Σp D[i,p] · U[p,j]
    aux["P1"], aux["Q1"], aux["R1"], aux["S1"] = "#", "producto", "aporte D·U", "clave de orden"
    aux["T1"] = "nombre del producto"
    for p in range(m):
        r = 2 + p
        aux.cell(r, 16, p + 1)
        aux.cell(r, 17, f"{prod_code[prod_keys[p]]} · {prod_name[prod_keys[p]]}")
        aux.cell(r, 18).value = f"=INDEX({rng_D},$N$1,P{r})*INDEX({rng_U},P{r},$N$2)"
        aux.cell(r, 19).value = f"=R{r}-ROW()*0.000000000001"
        aux.cell(r, 20, prod_name[prod_keys[p]])
    pf, pl = 2, m + 1
    RP = lambda c: f"{A}!${c}${pf}:${c}${pl}"

    # ── Resumen ────────────────────────────────────────────────────────────
    ws = wb["Resumen"]
    _esperar(ws, "B8", "Producción bruta")
    _esperar(ws, "B15", "Multiplicador de producción medio")
    ws["C7"] = f'=ROWS({rng_L})&" × "&COLUMNS({rng_L})'
    ws["C8"] = f"=SUM({rng_g})"
    ws["C9"] = f"=SUM({rng_vab})"
    ws["C10"] = f"=SUM({rng_Z})"
    ws["C11"] = f"=SUM({rng_imp})"
    ws["C12"] = f"=SUM({rng_zm})"
    ws["C13"] = f"=SUM({rng_f})"
    ws["C15"] = f"=AVERAGE({RA('D')})"
    ws["C16"] = f"=MEDIAN({RA('D')})"
    ws["C17"] = f'=FIXED(MIN({RA("D")}),4,TRUE)&"  /  "&FIXED(MAX({RA("D")}),4,TRUE)'
    _esperar(ws, "B19", "SECTORES DE MAYOR ARRASTRE")
    for k in range(1, 16):
        r = 20 + k
        pos = f"MATCH(LARGE({RA('E')},{k}),{RA('E')},0)"
        ws.cell(r, 2).value = f"=LEFT(INDEX({RA('C')},{pos}),60)"
        ws.cell(r, 3).value = f"=INDEX({RA('D')},{pos})"
        ws.cell(r, 4).value = f"=INDEX({RA('F')},{pos})/SUM({rng_g})"

    # ── Cómo auditar ───────────────────────────────────────────────────────
    ws = wb["Cómo auditar"]
    _esperar(ws, "B6", "Productos")
    ws["C6"] = f'=ROWS({rng_U})&"  (productos, divisiones CPC)"'
    ws["C7"] = f'=COLUMNS({rng_U})&"  (industrias, divisiones CIIU)"'
    ws["B8"] = (f'="El COU es RECTANGULAR ("&ROWS({rng_U})&" productos × "&COLUMNS({rng_U})&" industrias). '
                f'La MIP tiene que ser CUADRADA, y ésta es industria × industria ("&ROWS({rng_Z})&"×"'
                f'&COLUMNS({rng_Z})&"). Que los números de filas no coincidan entre pestañas no es un error: '
                f'es que cambió la dimensión. Cada hoja lo dice en su fila 1."')

    # ── Ejemplo resuelto ───────────────────────────────────────────────────
    ws = wb["Ejemplo resuelto"]
    _esperar(ws, "B6", "Industria que vende")
    I, J = f"{A}!$N$1", f"{A}!$N$2"
    ws["C6"] = f"=INDEX({RA('J')},{I})"
    ws["C7"] = f"=INDEX({RA('J')},{J})"
    # producto principal (k = 1) para los tres primeros pasos
    pos1 = f"MATCH(LARGE({RP('S')},1),{RP('S')},0)"
    _esperar(ws, "B12", "COU original")
    ws["B12"] = (f'="COU original · producto «"&INDEX({RP("T")},{pos1})&"» comprado por esta industria"')
    ws["C12"] = f"=INDEX({rng_Upc},{pos1},{J})"
    ws["C13"] = f"=INDEX({rng_Udom},{pos1},{J})"
    ws["C14"] = f"=INDEX({rng_U},{pos1},{J})"
    _esperar(ws, "B18", "Z[")
    ci, cj = f"INDEX({RA('B')},{I})", f"INDEX({RA('B')},{J})"
    ws["B18"] = f'="Z["&{ci}&" , "&{cj}&"]  =  Σₚ  D["&{ci}&" , p]  ×  U[p , "&{cj}&"]"'
    for k in range(1, 7):
        r = 21 + k
        pos = f"MATCH(LARGE({RP('S')},{k}),{RP('S')},0)"
        ws.cell(r, 2).value = f"=INDEX({RP('Q')},{pos})"
        ws.cell(r, 3).value = f"=INDEX({rng_D},{I},{pos})"
        ws.cell(r, 4).value = f"=INDEX({rng_U},{pos},{J})"
        ws.cell(r, 5).value = f"=INDEX({RP('R')},{pos})"
    _esperar(ws, "B28", "resto")
    ws["E28"] = f"=SUM({RP('R')})-SUM(E22:E27)"
    _esperar(ws, "B29", "TOTAL")
    ws["E29"] = f"=INDEX({rng_Z},{I},{J})"
    _esperar(ws, "B32", "participación del producto principal")
    m_ = f"{A}!$N$3"
    ws["B32"] = (
        '="Acá la participación del producto principal es "&FIXED(MAX(INDEX(' + rng_D + f',{I},0))*100,1,TRUE)&"%'
        ', así que el reparto casi no mueve el número. La industria más repartida de este libro es «"'
        f'&INDEX({RA("C")},{m_})&"» ("&INDEX({RA("B")},{m_})&"): produce apenas el "&FIXED({A}!$N$4*100,1,TRUE)'
        f'&"% de su producto principal, y ahí la celda de la MIP se aparta mucho más de la del COU. '
        f'Se ve en la hoja «6. D participaciones»."')

    # ── Paso a paso — las tres verificaciones, ahora con su resultado vivo ─
    ws = wb["Paso a paso"]
    _esperar(ws, "C31", "Cada sector coloca")
    H14 = "'14. Balances'"
    r_bal = 5
    ws["D31"] = ArrayFormula("D31", f"=MAX(ABS({H14}!D{r_bal}:D{r_bal + n - 1}))")
    ws["D32"] = ArrayFormula("D32", f"=MAX(ABS({H14}!F{r_bal}:F{r_bal + n - 1}))")
    ws["D33"] = ArrayFormula(
        "D33", f"=MAX(ABS(MMULT({rng_L},{rng_f})-{rng_g}))")
    for r in (31, 32, 33):
        ws[f"D{r}"].number_format = "0.00E+00"
        ws[f"F{r}"] = f'=IF(D{r}<0.01,"OK","REVISAR")'
        ws[f"F{r}"].font = Font(bold=True, color="2E7D32")
    ws["D30"] = "máx. |diferencia|"
    ws["D30"].font = Font(bold=True, size=9, color="595959")
    ws["F30"] = "resultado"
    ws["F30"].font = Font(bold=True, size=9, color="595959")
