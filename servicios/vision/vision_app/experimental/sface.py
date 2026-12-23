"""Extractor SFace, de OpenCV Zoo: convierte un rostro alineado en 128 números.

Dos fotos de la misma persona dan números parecidos. Este código no lo entrena ni lo ajusta.
"""

from pathlib import Path

import cv2
import numpy as np

from .contratos import Deteccion

DIMENSIONES = 128


class SFace:
    def __init__(self, modelo: Path):
        self._red = cv2.FaceRecognizerSF.create(
            str(modelo), "", cv2.dnn.DNN_BACKEND_OPENCV, cv2.dnn.DNN_TARGET_CPU
        )

    def alinear(self, bgr: np.ndarray, d: Deteccion) -> np.ndarray:
        """Gira y escala para que ojos, nariz y boca queden siempre en el mismo sitio."""
        return self._red.alignCrop(bgr, d.fila())

    def extraer(self, alineado: np.ndarray) -> np.ndarray:
        """Vector de longitud 1: así la similitud coseno es un simple producto."""
        vector = self._red.feature(alineado).flatten().astype(np.float32)
        return vector / max(float(np.linalg.norm(vector)), 1e-12)
