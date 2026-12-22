"""Prepara la imagen de la cámara para el modelo."""

from dataclasses import dataclass

import cv2
import numpy as np

ANCHO_SUFICIENTE = 640  # no se reduce por debajo de este ancho
BRILLO_MINIMO = 100  # de 0 a 255; una imagen más oscura se aclara hasta aquí
GANANCIA_MAXIMA = 5.0


class ImagenDanada(Exception):
    """El JPEG no se puede descomprimir."""


@dataclass(frozen=True, slots=True)
class ImagenPreparada:
    rgb: np.ndarray
    ganancia: float  # 1 si no hizo falta aclararla


def _conviene_reducir(ancho: int) -> bool:
    """Descomprimir a la mitad es más rápido y promedia los píxeles vecinos.

    Ese promedio elimina parte del ruido que aparece con poca luz, que es lo que más
    confunde al modelo. No pierde detalle útil, porque el modelo trabaja con imágenes de
    192 y 224 píxeles (docs/07, sección 11).
    """
    return ancho // 2 >= ANCHO_SUFICIENTE


def _aclarar(imagen: np.ndarray, reducida: bool) -> tuple[np.ndarray, float]:
    """Multiplica los valores y suaviza, porque al aclarar también se amplifica el ruido.

    Solo aclarar empeora la detección. Reducir la imagen ya suaviza en parte, así que
    entonces basta con menos.
    """
    muestra = cv2.resize(imagen, (64, 36), interpolation=cv2.INTER_AREA)
    brillo = float(cv2.cvtColor(muestra, cv2.COLOR_BGR2GRAY).mean())
    ganancia = min(max(BRILLO_MINIMO / max(brillo, 1.0), 1.0), GANANCIA_MAXIMA)
    if ganancia == 1.0:
        return imagen, 1.0
    nucleo = (3, 3) if reducida else (7, 7)
    return cv2.GaussianBlur(cv2.convertScaleAbs(imagen, alpha=ganancia), nucleo, 0), ganancia


def preparar(jpeg: bytes, ancho: int) -> ImagenPreparada:
    """Descomprime el JPEG, lo aclara si está oscuro y ordena los colores como RGB.

    OpenCV entrega los colores en orden BGR, pero el modelo se entrenó con RGB. «ancho» es
    el de la imagen original. Las coordenadas que devuelve el modelo van de 0 a 1, así que
    reducir la imagen no las cambia.
    """
    reducir = _conviene_reducir(ancho)
    modo = cv2.IMREAD_REDUCED_COLOR_2 if reducir else cv2.IMREAD_COLOR
    bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), modo)
    if bgr is None:
        raise ImagenDanada
    bgr, ganancia = _aclarar(bgr, reducir)
    return ImagenPreparada(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), ganancia)
