"""Captura de una webcam con OpenCV."""

import itertools
import time
from pathlib import Path

import cv2

from ..contratos import ErrorCamara, Fotograma, Seleccion

MJPG = cv2.VideoWriter.fourcc(*"MJPG")
INICIO_JPEG = b"\xff\xd8"
INTENTOS_POR_LECTURA = 5

# Compartido por todas las aperturas: un identificador nunca se repite.
_ids = itertools.count(1)


class Webcam:
    """Entrega los JPEG originales de la cámara, sin descomprimirlos."""

    def __init__(self, seleccion: Seleccion):
        self._seleccion = seleccion
        self._captura: cv2.VideoCapture | None = None

    def abrir(self) -> None:
        s = self._seleccion
        if not Path(s.camara).exists():
            raise ErrorCamara("La cámara no está conectada.")
        self._captura = cv2.VideoCapture(s.camara, cv2.CAP_V4L2)
        if not self._captura.isOpened():
            raise ErrorCamara("No se pudo abrir la cámara. Puede que la use otro programa.")

        self._captura.set(cv2.CAP_PROP_CONVERT_RGB, 0)  # entrega el JPEG tal cual
        self._captura.set(cv2.CAP_PROP_FOURCC, MJPG)
        self._captura.set(cv2.CAP_PROP_FRAME_WIDTH, s.ancho)
        self._captura.set(cv2.CAP_PROP_FRAME_HEIGHT, s.alto)

        # La cámara puede aceptar otra cosa sin avisar: se comprueba lo que quedó.
        ancho = int(self._captura.get(cv2.CAP_PROP_FRAME_WIDTH))
        alto = int(self._captura.get(cv2.CAP_PROP_FRAME_HEIGHT))
        formato = int(self._captura.get(cv2.CAP_PROP_FOURCC))
        if (ancho, alto, formato) != (s.ancho, s.alto, MJPG):
            raise ErrorCamara(f"La cámara no admite {s.ancho}×{s.alto} en formato MJPG.")

    def leer(self) -> Fotograma:
        for _ in range(INTENTOS_POR_LECTURA):
            correcto, datos = self._captura.read()
            instante = time.monotonic()
            if not correcto:
                break
            jpeg = datos.tobytes()
            if jpeg.startswith(INICIO_JPEG):  # si no, llegó dañado y se descarta
                s = self._seleccion
                return Fotograma(next(_ids), instante, jpeg, s.ancho, s.alto)
        raise ErrorCamara("La cámara dejó de entregar imágenes.")

    def cerrar(self) -> None:
        if self._captura is not None:
            self._captura.release()
            self._captura = None
