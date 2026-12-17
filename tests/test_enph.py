"""ENPH 2016-17: los microdatos reproducen los cuadros publicados del DANE (se omite si faltan los microdatos)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import aperturas_enph as enph  # noqa: E402
import aperturas  # noqa: E402


@pytest.mark.skipif(not enph.DIR.exists(), reason="sin microdatos de la ENPH")
def test_enph_reproduce_los_cuadros():
    R = enph.calcular()
    assert (R["deciles"] / R["c17"] - 1).abs().max().max() < 0.002                     # cuadro 17
    k = R["contraste"].drop(index=list(enph.NO_CONSUMO))
    assert abs(k.microdato.sum() / k.cuadro13.sum() - 1) < 0.01                        # cuadro 13
    assert abs(R["gasto"].sum().sum() - k.cuadro13.sum()) < 1
    assert abs(R["sigma"].sum(axis=1) - 1).max() < 1e-12


def test_concepto_no_casa_a_mitad_de_palabra():
    c = aperturas.concepto
    assert c("Agricultura, inclusive o apoio à agricultura") == "alimentos"
    assert c("Fabricação de produtos de metal, exceto máquinas e equipamentos") == "otros"       # «fabri-cacao»
    assert c("Cría de ganado bovino") != "alcohol"                                               # «bo-vino»
