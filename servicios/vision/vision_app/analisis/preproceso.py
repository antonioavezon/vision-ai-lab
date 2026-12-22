"""Prepara la imagen de la cámara para el modelo."""

import cv2
import numpy as np


class ImagenDanada(Exception):
    """El JPEG no se puede descomprimir."""


def descomprimir(jpeg: bytes) -> np.ndarray:
    """Convierte el JPEG en una matriz de alto x ancho x 3, con los colores en orden RGB.

    OpenCV entrega los colores en orden BGR, pero el modelo se entrenó con RGB. Pedir RGB
    al descomprimir evita recorrer la imagen una segunda vez para reordenarlos.

    El modelo reduce después la imagen por su cuenta a 192x192 y 224x224 píxeles.
    """
    rgb = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR_RGB)
    if rgb is None:
        raise ImagenDanada
    return rgb
