"""Usa la cámara real durante unos segundos. No guarda ni muestra imágenes."""

import time

import cv2
import numpy as np
import pytest

from vision_app.captura.camaras import listar_camaras
from vision_app.captura.webcam import Webcam
from vision_app.contratos import ErrorCamara, Seleccion

pytestmark = pytest.mark.camara


@pytest.fixture(scope="module")
def ruta():
    camaras = listar_camaras()
    if not camaras:
        pytest.skip("No hay cámara")
    return camaras[0].ruta


def test_entrega_jpeg_validos_a_720p(ruta):
    fuente = Webcam(Seleccion(ruta, 1280, 720))
    try:
        fuente.abrir()
        for _ in range(15):  # la cámara tarda un poco en estabilizarse
            fuente.leer()
        inicio = time.monotonic()
        fotogramas = [fuente.leer() for _ in range(60)]
        fps = 60 / (time.monotonic() - inicio)
    finally:
        fuente.cerrar()
    imagen = cv2.imdecode(np.frombuffer(fotogramas[-1].jpeg, np.uint8), cv2.IMREAD_COLOR)
    assert imagen.shape == (720, 1280, 3)
    assert fps > 25


def test_un_segundo_uso_recibe_un_mensaje_claro(ruta):
    primera, segunda = (Webcam(Seleccion(ruta, 640, 480)) for _ in range(2))
    try:
        primera.abrir()
        primera.leer()
        with pytest.raises(ErrorCamara, match="otro programa"):
            segunda.abrir()
    finally:
        segunda.cerrar()
        primera.cerrar()


def test_camara_inexistente():
    with pytest.raises(ErrorCamara, match="no está conectada"):
        Webcam(Seleccion("/dev/video99", 640, 480)).abrir()
