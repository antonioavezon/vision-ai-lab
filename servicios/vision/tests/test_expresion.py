"""Expresiones con gestos construidos, y el modelo real con fotografías."""

import threading
import time

import cv2
import numpy as np
import pytest
from test_deteccion import MODELOS, en_jpeg, foto

from vision_app.analisis.analizador import Analizador
from vision_app.analisis.expresion import GESTOS, Expresion, leer
from vision_app.analisis.mediapipe_rostro import RostroMediaPipe
from vision_app.analisis.modo_rostro import ModoRostro, RostroNoDisponible
from vision_app.analisis.preproceso import preparar
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion, Rastreador
from vision_app.contratos import Fotograma, Recuadro, Rostro

E = Expresion
CAJA = Recuadro(0.3, 0.3, 0.6, 0.7)


def rostro(giro=0.0, **gestos):
    """Gestos con los nombres de este proyecto, traducidos a los del modelo."""
    return Rostro(CAJA, {o: v for g, v in gestos.items() for o in GESTOS[g]}, giro)


@pytest.mark.parametrize(
    ("gestos", "esperada"),
    [
        ({}, E.SERIO),
        ({"sonrisa": 0.9, "cejas_abajo": 0.85}, E.FELIZ),  # al reír también bajan las cejas
        ({"sonrisa": 0.9, "ojo_izquierdo_cerrado": 0.6, "ojo_derecho_cerrado": 0.6}, E.FELIZ),
        ({"sonrisa": 0.4}, E.CONTENTO),
        ({"boca_abierta": 0.5, "cejas_arriba": 0.7}, E.SORPRENDIDO),
        ({"boca_abierta": 0.5}, E.SERIO),  # hablar no es sorprenderse
        ({"ojo_izquierdo_cerrado": 0.8, "ojo_derecho_cerrado": 0.8}, E.OJOS_CERRADOS),
        ({"ojo_izquierdo_cerrado": 0.8, "ojo_derecho_cerrado": 0.1}, E.GUINO),
        ({"comisuras_abajo": 0.3}, E.TRISTE),
        ({"cejas_abajo": 0.9}, E.ENOJADO),
        ({"cejas_abajo": 0.7}, E.SERIO),  # hay personas serias así: sin su referencia, no se afirma
    ],
)
def test_sin_referencia(gestos, esperada):
    assert leer([rostro(**gestos)] * 5).expresion is esperada


@pytest.mark.parametrize(
    ("base", "gestos", "esperada"),
    [
        ({"cejas_abajo": 0.7}, {"cejas_abajo": 0.75}, E.SERIO),
        ({"cejas_abajo": 0.1}, {"cejas_abajo": 0.5}, E.ENOJADO),
        ({"comisuras_abajo": 0.02}, {"comisuras_abajo": 0.12}, E.TRISTE),
        ({"comisuras_abajo": 0.25}, {"comisuras_abajo": 0.27}, E.SERIO),
        ({"cejas_juntas_arriba": 0.1}, {"cejas_juntas_arriba": 0.5}, E.TRISTE),
        ({"sonrisa": 0.35}, {"sonrisa": 0.38}, E.SERIO),
        ({"sonrisa": 0.05}, {"sonrisa": 0.38}, E.CONTENTO),
    ],
)
def test_comparando_con_la_propia_cara_seria(base, gestos, esperada):
    assert leer([rostro(**gestos)] * 5, base).expresion is esperada


def test_un_parpadeo_no_cambia_la_respuesta():
    parpadeo = rostro(ojo_izquierdo_cerrado=1, ojo_derecho_cerrado=1)
    assert leer([rostro()] * 8 + [parpadeo] * 3).expresion is E.SERIO


@pytest.mark.parametrize("muestras", [[], [None] * 10, [rostro()] * 3 + [None] * 7])
def test_si_no_se_ve_el_rostro_no_se_opina(muestras):
    lectura = leer(muestras)
    assert lectura.expresion is E.NO_VISIBLE
    assert lectura.gestos == {}


@pytest.mark.parametrize("sentido", [-1, 1])
def test_de_medio_lado_se_opina_y_de_perfil_no(sentido):
    medio = leer([rostro(giro=1.1 * sentido, sonrisa=0.9)] * 5)
    assert (medio.expresion, medio.giro) == (E.FELIZ, 1.1)
    perfil = leer([rostro(giro=2.0 * sentido, sonrisa=0.9)] * 5)
    assert perfil.expresion is E.DE_LADO
    assert perfil.gestos == {}


def mirar(imagen, veces=6):
    modelo = RostroMediaPipe(MODELOS / "face_landmarker.task")
    rgb = preparar(en_jpeg(imagen), imagen.shape[1]).rgb
    try:
        return [modelo.detectar(rgb, i / 30) for i in range(veces)]
    finally:
        modelo.cerrar()


@pytest.mark.parametrize(
    ("nombre", "esperada"),
    [
        ("retrato.jpg", E.FELIZ),
        ("rostro_y_mano.jpg", E.FELIZ),
        ("dos_manos.jpg", E.SERIO),
        ("manos_izquierdas.jpg", E.NO_VISIBLE),
        ("indice.jpg", E.NO_VISIBLE),
    ],
)
def test_fotografias(nombre, esperada):
    assert leer(mirar(foto(nombre))).expresion is esperada


def test_el_recuadro_rodea_el_rostro():
    """En la foto de 640x960, los ojos y la boca están entre estas coordenadas."""
    r = mirar(foto("dos_manos.jpg"))[-1].recuadro
    assert r.x0 * 640 < 235
    assert r.x1 * 640 > 340
    assert r.y0 * 960 < 480
    assert r.y1 * 960 > 590


@pytest.mark.parametrize("centro", [200, 640, 1080])
def test_ve_un_rostro_pequeno_en_cualquier_zona(centro):
    """Unos 80 píxeles de 1280: como alguien a metro y medio de la cámara."""
    retrato = foto("retrato.jpg")
    alto = 430
    ancho = retrato.shape[1] * alto // retrato.shape[0]
    escena = np.full((720, 1280, 3), 160, np.uint8)
    x = centro - ancho // 2
    escena[200 : 200 + alto, x : x + ancho] = cv2.resize(retrato, (ancho, alto))
    vistos = mirar(escena, veces=12)
    assert leer(vistos).expresion is E.FELIZ
    r = vistos[-1].recuadro
    assert abs((r.x0 + r.x1) / 2 * 1280 - centro) < 60
    assert 60 < (r.x1 - r.x0) * 1280 < 110


# --- Encendido solo cuando se pide --------------------------------------------


def test_apagado_salvo_que_se_pida():
    modo = ModoRostro()
    assert not modo.activo
    modo.anotar(rostro())  # sin nadie observando, se ignora
    recibidos = []
    hilo = threading.Thread(target=lambda: recibidos.extend(modo.observar(2, imagenes=3)))
    hilo.start()
    while not modo.activo:
        time.sleep(0.001)
    for _ in range(5):
        modo.anotar(rostro())
    hilo.join(3)
    assert len(recibidos) >= 3
    assert not modo.activo


def test_no_espera_para_siempre():
    inicio = time.monotonic()
    assert ModoRostro().observar(0.1) == []
    assert time.monotonic() - inicio < 1


def test_cada_pagina_decide_si_quiere_ver_el_rostro():
    modo = ModoRostro()
    modo.mostrar("a", True)
    modo.mostrar("b", True)
    modo.mostrar("a", False)
    assert modo.activo
    modo.mostrar("b", False)
    assert not modo.activo


class SinManos:
    def detectar(self, rgb, instante):
        return ()

    def cerrar(self):
        pass


def test_si_falla_el_modelo_de_rostros_las_manos_siguen():
    def crear_rostro():
        raise RuntimeError("falta el archivo")

    modo = ModoRostro()
    modo.mostrar("a", True)
    analizador = Analizador(
        SinManos, Rastreador(Ajustes(), Fluctuacion()), None, modo, crear_rostro
    )
    imagen = foto("retrato.jpg")
    alto, ancho = imagen.shape[:2]
    analisis = analizador.analizar(Fotograma(1, 0.0, en_jpeg(imagen), ancho, alto))
    assert analisis.manos == ()
    assert analisis.rostro is None
    assert not modo.activo
    with pytest.raises(RostroNoDisponible):
        modo.observar(1)
