"""Nombres y posición de los 21 puntos.

Las posiciones esperadas se midieron a ojo sobre las fotografías, en píxeles.
"""

import json

import numpy as np
import pytest
from test_deteccion import analizar, foto

from vision_app.analisis.anatomia import HUESOS, PUNTOS
from vision_app.contratos import Dedo
from vision_app.descripcion import describir_mano

PUNTAS = {p.dedo: p.id for p in PUNTOS if p.sigla == "TIP"}


def test_los_21_puntos_estan_en_orden():
    assert [p.id for p in PUNTOS] == list(range(21))
    assert PUNTAS == {
        Dedo.PULGAR: 4,
        Dedo.INDICE: 8,
        Dedo.MEDIO: 12,
        Dedo.ANULAR: 16,
        Dedo.MENIQUE: 20,
    }


def test_los_huesos_unen_toda_la_mano():
    alcanzados = {0}
    for _ in PUNTOS:
        alcanzados |= {b for par in HUESOS for a, b in (par, par[::-1]) if a in alcanzados}
    assert alcanzados == set(range(21))
    assert len(set(HUESOS)) == len(HUESOS) == 21


def en_pixeles(mano, imagen):
    alto, ancho = imagen.shape[:2]
    return np.array([(p.x * ancho, p.y * alto) for p in mano.puntos_imagen])


@pytest.mark.parametrize(
    ("nombre", "elegir", "esperadas"),
    [
        (
            "manos_izquierdas.jpg",
            0,  # la que aparece más a la izquierda, con los dedos hacia arriba
            {
                Dedo.PULGAR: (325, 205),
                Dedo.INDICE: (258, 58),
                Dedo.MEDIO: (185, 22),
                Dedo.ANULAR: (124, 45),
                Dedo.MENIQUE: (72, 92),
            },
        ),
        ("indice.jpg", 0, {Dedo.INDICE: (171, 75)}),
    ],
)
def test_cada_punta_esta_en_su_dedo(nombre, elegir, esperadas):
    imagen = foto(nombre)
    manos = sorted(analizar(imagen, 5).manos, key=lambda m: m.mano.puntos_imagen[0].x)
    puntos = en_pixeles(manos[elegir].mano, imagen)
    for dedo, posicion in esperadas.items():
        error = np.linalg.norm(puntos[PUNTAS[dedo]] - posicion)
        assert error < 20, f"{dedo}: {puntos[PUNTAS[dedo]].round()} en vez de {posicion}"


def test_el_mensaje_conserva_orden_y_precision():
    analizada = analizar(foto("indice.jpg")).manos[0]
    datos = json.loads(json.dumps(describir_mano(analizada)))
    assert len(datos["puntos_imagen"]) == len(datos["puntos_metros"]) == 21
    for enviado, original in zip(datos["puntos_imagen"], analizada.mano.puntos_imagen, strict=True):
        assert enviado == pytest.approx([original.x, original.y, original.z], abs=5e-5)
