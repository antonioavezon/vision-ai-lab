"""Detector YuNet, de OpenCV Zoo. Encuentra rostros; no sabe de quién son."""

from pathlib import Path

import cv2
import numpy as np

from .contratos import Deteccion

CONFIANZA_MINIMA = 0.7
IOU_NMS = 0.3
CANDIDATOS = 500


class YuNet:
    """Solo CPU: OpenCV 5.1 acepta que se le pida la GPU, pero no la usa (docs/08)."""

    def __init__(self, modelo: Path, confianza: float = CONFIANZA_MINIMA):
        self._red = cv2.FaceDetectorYN.create(
            str(modelo),
            "",
            (320, 320),
            confianza,
            IOU_NMS,
            CANDIDATOS,
            cv2.dnn.DNN_BACKEND_OPENCV,
            cv2.dnn.DNN_TARGET_CPU,
        )

    def fijar_confianza(self, confianza: float) -> None:
        self._red.setScoreThreshold(confianza)

    def detectar(self, bgr: np.ndarray) -> list[Deteccion]:
        """Coordenadas respecto de la imagen recibida."""
        alto, ancho = bgr.shape[:2]
        self._red.setInputSize((ancho, alto))
        _, filas = self._red.detect(bgr)
        if filas is None:
            return []
        return [
            Deteccion(
                *(float(v) for v in f[:4]),
                confianza=float(f[14]),
                puntos=tuple((float(f[4 + 2 * i]), float(f[5 + 2 * i])) for i in range(5)),
            )
            for f in filas
            if f[2] > 0 and f[3] > 0
        ]
