"""
Recalculo de fórmulas en un .xlsx vía LibreOffice headless, para Windows.

`soffice --headless --convert-to xlsx` no siempre converge en una sola pasada
cuando hay una cadena larga de fórmulas encadenadas entre hojas (una hoja que
referencia a otra que referencia a otra...): una celda que en la primera
pasada ve una dependencia todavía sin calcular puede quedar con un valor
equivocado que las pasadas siguientes no vuelven a tocar. Para
`colombia_2021_formulas.py` (D → Z → A/B → L/G, con MMULT y MINVERSE de por
medio) hacen falta dos pasadas para que las seis matrices converjan a
precisión de máquina — probado explícitamente.

(Se probó también la vía "oficial" del skill xlsx, con una macro StarBasic
que llama `ThisComponent.calculateAll()`: en este caso particular, con
divisiones envueltas en IFERROR, quedaba pegada en un valor equivocado sin
importar cuántas veces se la llamara. El problema real resultó ser el
IFERROR, no el método de recálculo — ver el comentario en
`colombia_2021_formulas.py`. Repetir pasadas externas de `--convert-to` es
más simple y ya probado, así que es lo que usa esta función.)
"""

import shutil
import subprocess
import tempfile
import time
from pathlib import Path

SOFFICE = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")


def _una_pasada(ruta: Path, timeout: int) -> None:
    with tempfile.TemporaryDirectory(prefix="lo_recalc_") as tmp:
        r = subprocess.run(
            [str(SOFFICE), "--headless", "--convert-to",
             "xlsx:Calc MS Excel 2007 XML", "--outdir", tmp, str(ruta)],
            capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            raise RuntimeError(f"soffice devolvió {r.returncode}: {r.stderr[:2000]}")
        salida = next(Path(tmp).glob("*.xlsx"), None)
        if salida is None:
            raise RuntimeError(f"soffice no generó salida: {r.stdout[:500]} {r.stderr[:500]}")
        for intento in range(5):                 # el destino puede estar bloqueado un momento (antivirus, indexador)
            try:
                shutil.copyfile(salida, ruta)
                break
            except OSError:
                if intento == 4:
                    raise
                time.sleep(2 * (intento + 1))


def recalc(ruta: str | Path, pasadas: int = 2, timeout: int = 120, reintentos: int = 3) -> None:
    """Recalcula `ruta` in-place, haciendo `pasadas` rondas de conversión.

    `soffice --headless` falla de vez en cuando con el código 143 (SIGTERM) y
    stderr vacío -- un cuelgue transitorio al arrancar el proceso, no un
    problema del archivo (confirmado: reintentar la MISMA pasada sin cambiar
    nada más la resuelve siempre). Cada pasada reintenta antes de rendirse.
    """
    ruta = Path(ruta).resolve()
    if not ruta.exists():
        raise FileNotFoundError(ruta)

    for i in range(pasadas):
        for intento in range(reintentos):
            try:
                _una_pasada(ruta, timeout)
                break
            except RuntimeError:
                if intento == reintentos - 1:
                    raise
                time.sleep(3)


if __name__ == "__main__":
    import sys
    recalc(sys.argv[1], pasadas=int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    print("[OK] recalculado")
