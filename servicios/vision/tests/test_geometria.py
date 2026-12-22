"""Geometrías de resultado conocido y fotografías con dedos conocidos."""

import json

import numpy as np
import pytest
from test_deteccion import analizar, foto

from vision_app.analisis.anatomia import PUNTOS_DE
from vision_app.analisis.geometria import ARTICULACIONES, angulo, medir_mano
from vision_app.contratos import Dedo, Lado, Mano, Punto
from vision_app.descripcion import describir_mano

LARGOS_CM = (4.0, 2.5, 2.0)


def punto(*v):
    return np.array(v, float)


@pytest.mark.parametrize(
    ("anterior", "siguiente", "esperado"),
    [
        ((1, 0, 0), (-1, 0, 0), 180),
        ((1, 0, 0), (0, 1, 0), 90),
        ((1, 0, 0), (0, 0, 5), 90),  # la longitud no influye
        ((1, 0, 0), (1, 1, 0), 45),
        ((1, 0, 0), (-1, 0, 3**0.5), 120),
        ((1, 0, 0), (2, 0, 0), 0),
    ],
)
def test_angulos_conocidos(anterior, siguiente, esperado):
    origen = punto(7, -3, 2)
    obtenido = angulo(origen + anterior, origen, origen + siguiente)
    assert obtenido == pytest.approx(esperado, abs=1e-4)


def test_puntos_coincidentes_no_tienen_angulo():
    p = punto(1, 2, 3)
    assert angulo(p, p, punto(0, 0, 0)) is None


def crear_mano(dobleces, transformar=lambda p: p):
    """Construye una mano cuyos dedos se doblan los grados indicados en cada articulación."""
    puntos = np.zeros((21, 3))
    for n, ids in enumerate(PUNTOS_DE.values()):
        base = np.radians(-30 + 15 * n)
        direccion = np.array([np.sin(base), np.cos(base), 0])
        actual = direccion * 0.09
        puntos[ids[0]] = actual
        inclinacion = 0
        for id, largo, doblez in zip(ids[1:], LARGOS_CM, dobleces, strict=True):
            inclinacion += np.radians(doblez)
            paso = direccion * np.cos(inclinacion) + np.array([0, 0, 1]) * np.sin(inclinacion)
            actual = actual + paso * largo / 100
            puntos[id] = actual
    lista = tuple(Punto(*map(float, transformar(p))) for p in puntos)
    return Mano(Lado.DERECHA, 0.9, lista, lista)


@pytest.mark.parametrize("dobleces", [(0, 0, 0), (10, 20, 5), (80, 100, 60)])
def test_recupera_los_dobleces_con_que_se_construyo_la_mano(dobleces):
    g = medir_mano(crear_mano(dobleces))
    for dedo, ids in PUNTOS_DE.items():
        medidos = [180 - g.dedos[dedo].angulos[id] for id in ids[:-1]]
        assert medidos == pytest.approx(dobleces, abs=1e-3)
        assert g.dedos[dedo].huesos_cm == pytest.approx(LARGOS_CM)
    assert g.palma_cm == pytest.approx(9)


def test_rectitud_de_un_dedo_recto_y_de_uno_doblado():
    assert medir_mano(crear_mano((0, 0, 0))).dedos[Dedo.INDICE].rectitud == pytest.approx(1)
    assert medir_mano(crear_mano((80, 100, 60))).dedos[Dedo.INDICE].rectitud < 0.5


@pytest.mark.parametrize("semilla", range(5))
def test_girar_mover_o_reflejar_la_mano_no_cambia_nada(semilla):
    azar = np.random.default_rng(semilla)
    giro, _ = np.linalg.qr(azar.normal(size=(3, 3)))  # incluye reflexiones
    traslado = azar.normal(size=3)
    original = medir_mano(crear_mano((10, 40, 20)))
    movida = medir_mano(crear_mano((10, 40, 20), lambda p: giro @ p + traslado))
    for dedo in Dedo:
        assert movida.dedos[dedo].angulos == pytest.approx(original.dedos[dedo].angulos, abs=1e-3)
        assert movida.dedos[dedo].rectitud == pytest.approx(original.dedos[dedo].rectitud)


def test_una_mano_mas_grande_conserva_los_angulos():
    normal = medir_mano(crear_mano((10, 40, 20)))
    doble = medir_mano(crear_mano((10, 40, 20), lambda p: p * 2))
    assert doble.palma_cm == pytest.approx(normal.palma_cm * 2)
    assert doble.dedos[Dedo.MEDIO].angulos == pytest.approx(normal.dedos[Dedo.MEDIO].angulos)


def test_puntos_todos_iguales_no_inventan_medidas():
    g = medir_mano(crear_mano((0, 0, 0), lambda p: p * 0))
    assert g.dedos[Dedo.INDICE].rectitud is None
    assert set(g.dedos[Dedo.INDICE].angulos.values()) == {None}


def test_cada_dedo_tiene_tres_articulaciones():
    assert len(ARTICULACIONES) == 15
    assert ARTICULACIONES[6] == (5, 7)
    assert ARTICULACIONES[5] == (0, 6)


# --- Con el modelo real -------------------------------------------------------


def articulacion_media(mano, dedo):
    return mano.geometria.dedos[dedo].angulos[PUNTOS_DE[dedo][1]]


def test_mano_abierta_tiene_dedos_rectos():
    for mano in analizar(foto("manos_izquierdas.jpg"), 5).manos:
        for dedo in (Dedo.INDICE, Dedo.MEDIO, Dedo.ANULAR, Dedo.MENIQUE):
            assert articulacion_media(mano, dedo) > 140
            assert mano.geometria.dedos[dedo].rectitud > 0.9
        assert 7 < mano.geometria.palma_cm < 12


def test_puno_con_el_indice_extendido():
    (mano,) = analizar(foto("indice.jpg"), 5).manos
    assert articulacion_media(mano, Dedo.INDICE) > 140
    for dedo in (Dedo.MEDIO, Dedo.ANULAR, Dedo.MENIQUE):
        assert articulacion_media(mano, dedo) < 115
        assert mano.geometria.dedos[dedo].rectitud < 0.6


def test_los_angulos_se_pueden_repetir_con_los_puntos_enviados():
    """La interfaz rehace el cálculo para explicarlo: debe dar el mismo número."""
    datos = json.loads(json.dumps(describir_mano(analizar(foto("indice.jpg")).manos[0])))
    p = np.array(datos["puntos_metros"])
    for dedo in datos["dedos"].values():
        for id, enviado in dedo["angulos"].items():
            a, c = ARTICULACIONES[int(id)]
            assert angulo(p[a], p[int(id)], p[c]) == pytest.approx(enviado, abs=0.1)
