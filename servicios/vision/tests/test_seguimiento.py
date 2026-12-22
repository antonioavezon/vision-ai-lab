"""Identidad de las manos, estabilización y memoria del lado."""

import dataclasses

import pytest
from test_clasificacion import CERRADO, RECTO, construir

from vision_app.analisis.clasificacion import clasificar_mano
from vision_app.analisis.geometria import medir_mano, recuadro
from vision_app.analisis.seguimiento import (
    Ajustes,
    Fluctuacion,
    LadoEstable,
    Rastreador,
    Votacion,
)
from vision_app.contratos import Dedo, EstadoDedo, Lado, ManoAnalizada

E, D = EstadoDedo.EXTENDIDO, EstadoDedo.DOBLADO
DERECHA, IZQUIERDA = Lado.DERECHA, Lado.IZQUIERDA
PASO = 1 / 30


def mano(x=0.5, extendidos=4, lado=DERECHA):
    posturas = [RECTO] * extendidos + [CERRADO] * (4 - extendidos)
    m = dataclasses.replace(construir(posturas, escala_px=1.0, centro=(x, 0.6)), lado=lado)
    g = medir_mano(m)
    return ManoAnalizada(m, recuadro(m), g, clasificar_mano(m, g, 1280, 720))


class Escena:
    """Entrega imágenes a 30 por segundo y recuerda el último resultado."""

    def __init__(self, **ajustes):
        self.fluctuacion = Fluctuacion()
        self.rastreador = Rastreador(Ajustes(**ajustes), self.fluctuacion)
        self.t = 0.0

    def ver(self, *manos, veces=1):
        for _ in range(veces):
            self.t += PASO
            vistas = self.rastreador.seguir(manos, 1280, 720, self.t)
        return [m.seguimiento for m in vistas]


def test_dos_manos_conservan_su_identidad_aunque_cambie_el_orden():
    escena = Escena()
    a, b = mano(0.2), mano(0.8, lado=IZQUIERDA)
    primera = {s.lado: s.id for s in escena.ver(a, b)}
    segunda = {s.lado: s.id for s in escena.ver(b, a)}
    assert primera == segunda
    assert len(set(primera.values())) == 2


def test_una_mano_rapida_sigue_siendo_la_misma():
    escena = Escena()
    ids = {escena.ver(mano(0.2 + 0.05 * i))[0].id for i in range(12)}  # unos 2 m/s
    assert len(ids) == 1


@pytest.mark.parametrize(("perdida_s", "misma"), [(0.3, True), (0.8, False)])
def test_perdida_temporal(perdida_s, misma):
    escena = Escena()
    (antes,) = escena.ver(mano(), veces=5)
    assert escena.ver(veces=round(perdida_s / PASO)) == []  # no se inventa la mano ausente
    (despues,) = escena.ver(mano())
    assert (antes.id == despues.id) is misma


def test_una_mano_que_aparece_lejos_es_otra():
    escena = Escena()
    (una,) = escena.ver(mano(0.1))
    (otra,) = escena.ver(mano(0.9))
    assert una.id != otra.id


def test_al_cruzarse_dos_manos_no_se_intercambian():
    escena = Escena()
    ids = []
    for i in range(41):
        x = 0.25 + 0.0125 * i
        vistas = escena.ver(mano(x), mano(1 - x, lado=IZQUIERDA))
        ids.append((vistas[0].id, vistas[1].id))
    assert len(set(ids)) == 1


def test_un_error_de_una_imagen_no_se_nota():
    escena = Escena(ventana_ms=300)
    escena.ver(mano(extendidos=4), veces=15)
    (s,) = escena.ver(mano(extendidos=0))
    assert s.estados[Dedo.INDICE] is E
    assert escena.fluctuacion.describir() == {"cambios_sin": 4, "cambios_con": 0}


@pytest.mark.parametrize(("ventana_ms", "maximo_s"), [(0, 0.04), (300, 0.2), (1000, 0.55)])
def test_un_cambio_real_tarda_la_mitad_de_la_ventana(ventana_ms, maximo_s):
    escena = Escena(ventana_ms=ventana_ms)
    escena.ver(mano(extendidos=4), veces=40)
    inicio = escena.t
    while escena.ver(mano(extendidos=0))[0].estados[Dedo.INDICE] is E:
        assert escena.t - inicio < 2
    assert ventana_ms / 2000 * 0.8 <= escena.t - inicio <= maximo_s


def test_en_un_empate_se_mantiene_el_valor():
    v = Votacion("a")
    v.votar("a", 0.0, 1)
    assert v.votar("b", 0.1, 1) == "a"
    assert v.votar("b", 0.2, 1) == "b"


def test_el_error_de_lado_que_observo_el_usuario():
    """Con el puño y el meñique hacia la cámara, el modelo cambia de lado por un instante."""
    escena = Escena(memoria_lado_ms=2000)
    escena.ver(mano(lado=IZQUIERDA), veces=90)
    lados = {escena.ver(mano(lado=DERECHA))[0].lado for _ in range(30)}  # un segundo
    assert lados == {IZQUIERDA}
    assert escena.ver(mano(lado=IZQUIERDA))[0].lado is IZQUIERDA


def test_un_comienzo_equivocado_se_corrige_pronto():
    escena = Escena()
    escena.ver(mano(lado=DERECHA), veces=3)
    assert escena.ver(mano(lado=IZQUIERDA), veces=6)[0].lado is IZQUIERDA


def test_sin_memoria_se_sigue_al_modelo():
    lado = LadoEstable()
    lado.anotar(DERECHA, 0.9, 1, 0)
    assert lado.anotar(IZQUIERDA, 0.9, PASO, 0) is IZQUIERDA


@pytest.mark.parametrize("valores", [(-1, 0), (1501, 0), (0, 5001), (True, 0), ("300", 0)])
def test_ajustes_invalidos(valores):
    ajustes = Ajustes()
    with pytest.raises(ValueError, match="1500"):
        ajustes.fijar(*valores)
    assert ajustes == Ajustes()
