"""Detección de manos con MediaPipe Hand Landmarker.

Es el único archivo del servicio que conoce MediaPipe. Para usar otro modelo basta
con escribir otra clase que cumpla «DetectorManos».
"""

from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from ..contratos import Lado, Mano, Punto

LADOS = {"Left": Lado.IZQUIERDA, "Right": Lado.DERECHA}
MANOS_MAXIMAS = 2
# Con 4 hilos la CPU supera a la GPU en este modelo (docs/02, sección 2.3).
HILOS = 4


def _puntos(lista) -> tuple[Punto, ...]:
    return tuple(Punto(p.x, p.y, p.z) for p in lista)


class ManosMediaPipe:
    def __init__(self, modelo: Path):
        self._modelo = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(modelo), cpu_num_threads=HILOS),
                # VIDEO aprovecha la posición anterior de la mano y no busca desde cero.
                running_mode=vision.RunningMode.VIDEO,
                num_hands=MANOS_MAXIMAS,
            )
        )
        self._ultimo_ms = -1

    def detectar(self, rgb: np.ndarray, instante: float) -> tuple[Mano, ...]:
        # MediaPipe exige milisegundos enteros siempre crecientes.
        self._ultimo_ms = max(int(instante * 1000), self._ultimo_ms + 1)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        r = self._modelo.detect_for_video(imagen, self._ultimo_ms)
        return tuple(
            Mano(
                lado=LADOS[lado[0].category_name],
                confianza_lado=lado[0].score,
                puntos_imagen=_puntos(en_imagen),
                puntos_metros=_puntos(en_metros),
            )
            for lado, en_imagen, en_metros in zip(
                r.handedness, r.hand_landmarks, r.hand_world_landmarks, strict=True
            )
        )

    def cerrar(self) -> None:
        self._modelo.close()
