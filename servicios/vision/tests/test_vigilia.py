"""Ojos cerrados, parpadeos y somnolencia, con secuencias construidas."""

import pytest
from test_expresion import rostro
from test_rostro import seguir

from vision_app.analisis.vigilia import Vigilia
from vision_app.contratos import EstadoVigilia

V = EstadoVigilia
LARGO = 0.7


def ver(*tramos, fps=30, vigilia=None):
    """Cada tramo es (cerrados, segundos). Devuelve lo que se dijo en cada imagen."""
    vigilia = vigilia or Vigilia()
    t, dichos = 0.0, []
    for cerrados, segundos in tramos:
        for _ in range(round(segundos * fps)):
            dichos.append(vigilia.observar(cerrados, t, LARGO))
            t += 1 / fps
    return dichos


def parpadeando(segundos, cada=4.0, duracion=0.2):
    return [(False, cada - duracion), (True, duracion)] * round(segundos / cada)


def test_parpadear_con_normalidad_es_estar_despierto():
    fin = ver(*parpadeando(60))[-1]
    assert fin.estado is V.DESPIERTO
    assert fin.parpadeos == pytest.approx(15, abs=1)
    assert fin.largos == 0
    assert fin.perclos == pytest.approx(0.05, abs=0.01)


@pytest.mark.parametrize("fps", [10, 15, 30])
def test_un_cierre_largo_avisa_a_tiempo(fps):
    dichos = ver((False, 2), (True, 2), fps=fps)
    primero = next(i for i, d in enumerate(dichos) if d.estado is V.OJOS_CERRADOS)
    assert primero / fps - 2 == pytest.approx(LARGO, abs=1.5 / fps)


def test_un_parpadeo_de_medio_segundo_no_avisa():
    dichos = ver((False, 12), (True, 0.5), (False, 1))
    assert V.OJOS_CERRADOS not in {d.estado for d in dichos}
    assert dichos[-1].parpadeos == 1


def test_un_error_de_una_imagen_no_interrumpe_el_cierre():
    dichos = ver((False, 1), (True, 0.5), (False, 0.034), (True, 0.5))
    assert dichos[-1].estado is V.OJOS_CERRADOS
    assert dichos[-1].cerrados_s == pytest.approx(1.0, abs=0.07)


def test_perder_la_cara_un_instante_no_reinicia_la_cuenta():
    dichos = ver((False, 1), (True, 0.4), (None, 0.1), (True, 0.3))
    assert dichos[-1].estado is V.OJOS_CERRADOS
    assert ver((True, 0.6), (None, 1), (True, 0.3))[-1].estado is not V.OJOS_CERRADOS


def test_dos_cierres_largos_en_un_minuto_son_somnolencia_y_se_olvidan():
    vistos = [(False, 12), (True, 1), (False, 5), (True, 1), (False, 2)]
    fin = ver(*vistos)[-1]
    assert (fin.estado, fin.largos) == (V.SOMNOLIENTO, 2)
    assert ver(*vistos, (False, 61))[-1].estado is V.DESPIERTO


def test_muchos_cierres_medianos_tambien_son_somnolencia():
    fin = ver(*parpadeando(40, cada=2.5, duracion=0.6))[-1]
    assert fin.largos == 0
    assert fin.perclos > 0.2
    assert fin.estado is V.SOMNOLIENTO


def test_no_opina_sin_haber_observado_lo_suficiente():
    assert ver((False, 5))[-1].estado is V.OBSERVANDO


def test_no_ver_los_ojos_no_es_tenerlos_cerrados():
    dichos = ver((False, 11), (None, 5), (False, 1))
    assert {d.estado for d in dichos[-60:]} == {V.DESPIERTO}
    assert dichos[-1].perclos == 0
    assert dichos[-1].observado_s == pytest.approx(12, abs=0.3)


def test_reiniciar():
    vigilia = Vigilia()
    ver((True, 3), vigilia=vigilia)
    vigilia.reiniciar()
    assert vigilia.observar(False, 99, LARGO).observado_s == 0


def test_con_rostros():
    cerrados = rostro(ojo_izquierdo_cerrado=0.9, ojo_derecho_cerrado=0.9)
    un_ojo = rostro(ojo_izquierdo_cerrado=0.9)
    de_perfil = rostro(giro=2, ojo_izquierdo_cerrado=0.9, ojo_derecho_cerrado=0.9)
    for cara, esperado in (
        (cerrados, V.OJOS_CERRADOS),
        (un_ojo, V.OBSERVANDO),
        (de_perfil, V.OBSERVANDO),
    ):
        vistos, _ = seguir([rostro()] * 10 + [cara] * 30)
        assert vistos[-1].vigilancia.estado is esperado
