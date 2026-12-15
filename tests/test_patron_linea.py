"""El patron de trazo y punto de un bloque en mm no debe quedar continuo al insertarlo reducido en un plano en metros."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sondas"))
import sonda_diseno as sd


class _E:
    def __init__(self, ls):
        self.LinetypeScale = ls


def test_el_patron_se_escala_una_sola_vez():
    d = [_E(400.0), _E(1.0)]
    assert sd.ajustar_patron_linea(d, 0.001) == 1
    assert abs(d[0].LinetypeScale - 0.4) < 1e-9 and d[1].LinetypeScale == 1.0
    assert sd.ajustar_patron_linea(d, 0.001) == 0           # repetir la insercion no lo vuelve a reducir
    assert abs(d[0].LinetypeScale - 0.4) < 1e-9


def test_sin_reduccion_no_se_toca():
    d = [_E(400.0)]
    assert sd.ajustar_patron_linea(d, 1.0) == 0 and d[0].LinetypeScale == 400.0
