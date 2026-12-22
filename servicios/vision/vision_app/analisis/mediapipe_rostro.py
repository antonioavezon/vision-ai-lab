"""Rostro y gestos con MediaPipe Face Landmarker. No identifica a nadie.

El modelo busca rostros en una copia de 128 × 128 píxeles. En una imagen de 1280 × 720, a un
metro de la cámara la cara ocuparía 12 de esos píxeles y no la vería. Por eso se le entrega
un cuadrado de la imagen: primero el centro y, si no hay nadie, uno de los lados.
"""

from dataclasses import replace
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from ..contratos import Punto, Recuadro, Rostro
from .apariencia import medir_apariencia

HILOS = 4
ROSTROS_MAXIMOS = 2  # si hay varios, se usa el más grande
ZONAS = (0.5, 0.0, 1.0)  # centro, izquierda y derecha; se solapan para no cortar una cara
NARIZ, LADO_DERECHO, LADO_IZQUIERDO = 1, 234, 454  # puntos del modelo


class RostroMediaPipe:
    def __init__(self, modelo: Path):
        self._modelo = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(modelo), cpu_num_threads=HILOS),
                running_mode=vision.RunningMode.VIDEO,
                num_faces=ROSTROS_MAXIMOS,
                output_face_blendshapes=True,
            )
        )
        self._ultimo_ms = -1
        self._zona = 0  # se mantiene mientras se vea el rostro

    def detectar(self, rgb: np.ndarray, instante: float) -> Rostro | None:
        self._ultimo_ms = max(int(instante * 1000), self._ultimo_ms + 1)
        alto, ancho = rgb.shape[:2]
        lado = min(ancho, alto)
        inicio = round((ancho - lado) * ZONAS[self._zona])
        # Si la imagen es vertical, el cuadrado no ayudaría: se usa entera.
        zona = np.ascontiguousarray(rgb[:, inicio : inicio + lado])
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=zona)
        r = self._modelo.detect_for_video(imagen, self._ultimo_ms)
        candidatos = [
            self._describir(puntos, gestos, inicio / ancho, lado / ancho)
            for puntos, gestos in zip(r.face_landmarks, r.face_blendshapes, strict=True)
        ]
        if not candidatos:
            self._zona = (self._zona + 1) % len(ZONAS)
        rostro = max(candidatos, key=lambda c: c.recuadro.x1 - c.recuadro.x0, default=None)
        return rostro and replace(rostro, apariencia=medir_apariencia(rgb, rostro))

    @staticmethod
    def _describir(puntos, gestos, desde: float, escala: float) -> Rostro:
        xs, ys = [desde + p.x * escala for p in puntos], [p.y for p in puntos]
        a, b = puntos[LADO_DERECHO].x, puntos[LADO_IZQUIERDO].x
        # De frente, la nariz queda a la mitad entre ambos lados de la cara.
        giro = (2 * (puntos[NARIZ].x - a) / (b - a) - 1) if b != a else 1.0
        return Rostro(
            recuadro=Recuadro(
                max(min(xs), 0.0), max(min(ys), 0.0), min(max(xs), 1.0), min(max(ys), 1.0)
            ),
            gestos={g.category_name: g.score for g in gestos},
            giro=giro,
            puntos=tuple(Punto(x, y, p.z * escala) for x, y, p in zip(xs, ys, puntos, strict=True)),
        )

    def cerrar(self) -> None:
        self._modelo.close()
