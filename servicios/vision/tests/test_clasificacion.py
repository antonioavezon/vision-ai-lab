"""Estado de los dedos en fotografías conocidas y en manos construidas."""

import cv2
import numpy as np
import pytest
from test_deteccion import analizar, foto

from vision_app.analisis.anatomia import PUNTOS_DE
from vision_app.analisis.clasificacion import clasificar_mano, orientar
from vision_app.analisis.geometria import medir_mano
from vision_app.contratos import Dedo, EstadoDedo, Lado, Mano, Orientacion, Punto

E, P, D, I = EstadoDedo.EXTENDIDO, EstadoDedo.PARCIAL, EstadoDedo.DOBLADO, EstadoDedo.INDETERMINADO
LARGOS = (Dedo.INDICE, Dedo.MEDIO, Dedo.ANULAR, Dedo.MENIQUE)
RECTO, CURVO, GANCHO, CERRADO = (0, 0, 0), (0, 45, 40), (0, 65, 40), (75, 100, 60)


def estados(mano):
    return [mano.dedos[d].estado for d in Dedo]


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("puno.jpg", [D, D, D, D, D]),
        ("indice.jpg", [D, E, D, D, D]),
        ("victoria.jpg", [D, E, E, D, D]),
        ("pulgar_arriba.jpg", [E, D, D, D, D]),
        ("pulgar_abajo.jpg", [E, D, D, D, D]),
        ("manos_izquierdas.jpg", [E, E, E, E, E]),
        ("manos_derechas.jpg", [E, E, E, E, E]),
    ],
)
def test_fotografias_conocidas(nombre, esperado):
    """El orden es pulgar, índice, medio, anular y meñique."""
    manos = analizar(foto(nombre), 5).manos
    assert manos
    for mano in manos:
        assert estados(mano) == esperado


@pytest.mark.parametrize("giro", [cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180])
def test_girar_la_imagen_no_cambia_el_resultado(giro):
    (mano,) = analizar(cv2.rotate(foto("victoria.jpg"), giro), 5).manos
    assert [mano.dedos[d].estado for d in LARGOS] == [E, E, D, D]


def test_extendido_no_es_lo_mismo_que_apuntar_hacia_arriba():
    """En la foto hay una mano con los dedos hacia arriba y otra hacia abajo."""
    manos = analizar(foto("manos_izquierdas.jpg"), 5).manos
    assert all(m.dedos[Dedo.MEDIO].estado is E for m in manos)
    assert {m.dedos[Dedo.MEDIO].orientacion for m in manos} == {
        Orientacion.ARRIBA,
        Orientacion.ABAJO,
    }


# --- Manos construidas --------------------------------------------------------


def construir(posturas, giro=None, escala_px=2.0, centro=(0.5, 0.8)):
    """Mano con cada dedo largo en la postura indicada. El pulgar queda extendido."""
    puntos = np.zeros((21, 3))
    huesos = (0.045, 0.027, 0.022)
    for ids, base, dobleces in zip(
        PUNTOS_DE.values(), (-55, -15, 0, 13, 26), (RECTO, *posturas), strict=True
    ):
        a = np.radians(base)
        direccion = np.array([np.sin(a), -np.cos(a), 0])
        actual = direccion * (0.04 if base == -55 else 0.09)
        puntos[ids[0]] = actual
        inclinacion = 0.0
        for id, largo, doblez in zip(ids[1:], huesos, dobleces, strict=True):
            inclinacion += np.radians(doblez)
            paso = direccion * np.cos(inclinacion) - np.array([0, 0, 1]) * np.sin(inclinacion)
            actual = actual + paso * largo
            puntos[id] = actual
    if giro is not None:
        puntos = puntos @ giro.T
    metros = tuple(Punto(*map(float, p)) for p in puntos)
    imagen = tuple(
        Punto(centro[0] + p.x * escala_px, centro[1] + p.y * escala_px * 16 / 9, p.z)
        for p in metros
    )
    return Mano(Lado.DERECHA, 0.9, imagen, metros)


def clasificar(mano):
    c = clasificar_mano(mano, medir_mano(mano), 1280, 720)
    return [c[d] for d in Dedo]


@pytest.mark.parametrize("extendidos", range(5))
def test_cuenta_de_cero_a_cuatro_dedos_largos(extendidos):
    posturas = [RECTO] * extendidos + [CERRADO] * (4 - extendidos)
    resultado = [c.estado for c in clasificar(construir(posturas))]
    assert resultado == [E] + [E] * extendidos + [D] * (4 - extendidos)


@pytest.mark.parametrize("postura", [CURVO, GANCHO])
def test_un_dedo_a_medio_doblar(postura):
    assert [c.estado for c in clasificar(construir([postura] * 4))[1:]] == [P] * 4


@pytest.mark.parametrize("semilla", range(6))
def test_ninguna_rotacion_en_el_espacio_cambia_el_estado(semilla):
    giro, _ = np.linalg.qr(np.random.default_rng(semilla).normal(size=(3, 3)))
    mano = construir([RECTO, GANCHO, CERRADO, RECTO], giro, escala_px=1.0, centro=(0.5, 0.5))
    metros = clasificar_mano(mano, medir_mano(mano), 4000, 4000)
    assert [metros[d].estado for d in Dedo] == [E, E, P, D, E]


def test_una_mano_pequena_es_indeterminada():
    lejos = clasificar(construir([RECTO] * 4, escala_px=0.3))
    assert {c.estado for c in lejos} == {I}
    assert "pequeña" in lejos[0].motivo


def test_solo_es_indeterminado_el_dedo_que_sale_de_la_imagen():
    # Muñeca abajo a la izquierda: el pulgar cruza el borde y los demás no.
    resultado = clasificar(construir([RECTO] * 4, centro=(0.1, 0.9), escala_px=2.0))
    assert [c.estado for c in resultado] == [I, E, E, E, E]
    assert "fuera de la imagen" in resultado[0].motivo


def test_puntos_sin_medida_son_indeterminados():
    iguales = (Punto(0, 0, 0),) * 21
    mano = Mano(Lado.DERECHA, 0.9, construir([RECTO] * 4).puntos_imagen, iguales)
    resultado = clasificar(mano)
    assert {c.estado for c in resultado} == {I}
    assert {c.orientacion for c in resultado} == {None}


@pytest.mark.parametrize(
    ("punta", "esperada"),
    [
        ((0, -1, 0), Orientacion.ARRIBA),
        ((0.5, -1, 0), Orientacion.ARRIBA),
        ((1, -0.5, 0), Orientacion.LADO),
        ((-1, 0, 0), Orientacion.LADO),
        ((0.2, 1, 0), Orientacion.ABAJO),
        ((0.1, -0.1, -1), Orientacion.FRONTAL),
    ],
)
def test_orientacion(punta, esperada):
    assert orientar(Punto(0, 0, 0), Punto(*punta)) is esperada
