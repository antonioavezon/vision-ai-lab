"""Datos que se intercambian las piezas de la prueba de concepto. Coordenadas en píxeles
de la imagen original de la cámara."""

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np


class Modo(StrEnum):
    MEDIAPIPE = "mediapipe"  # el modelo actual, sin cambios
    DETECCION = "deteccion"  # YuNet
    IDENTIDAD = "identidad"  # YuNet y SFace
    COMPARACION = "comparacion"  # todas las estrategias sobre la misma imagen


class Estrategia(StrEnum):
    COMPLETA = "completa"  # imagen original entera
    REDUCIDA = "reducida"  # se detecta en una copia menor y se recorta de la original
    REGIONES_2 = "regiones 2x2"
    REGIONES_3 = "regiones 3x3"
    HIBRIDA = "hibrida"  # global, y por regiones solo si hay dificultad


class Estado(StrEnum):
    """Situación de un rostro. «Sin coincidencia» exige haberlo visto bien varias veces."""

    CONOCIDO = "conocido"
    SIN_COINCIDENCIA = "sin coincidencia"
    AMBIGUO = "identidad ambigua"
    CALIDAD = "calidad insuficiente"
    ANALIZANDO = "analizando"
    SIN_REFERENCIAS = "sin referencias"
    DETECTADO = "detectado"  # en los modos que no identifican


@dataclass(frozen=True, slots=True)
class Deteccion:
    x: float
    y: float
    ancho: float
    alto: float
    confianza: float  # del detector: que es un rostro, no de quién
    # Ojo derecho, ojo izquierdo, nariz y comisuras derecha e izquierda, de la persona.
    puntos: tuple[tuple[float, float], ...] = ()

    @property
    def centro(self) -> tuple[float, float]:
        return self.x + self.ancho / 2, self.y + self.alto / 2

    def fila(self) -> np.ndarray:
        """Formato que espera FaceRecognizerSF."""
        planos = [v for p in self.puntos for v in p]
        return np.array(
            [self.x, self.y, self.ancho, self.alto, *planos, self.confianza], dtype=np.float32
        )


@dataclass(frozen=True, slots=True)
class Hallazgo:
    """Lo que encontró una estrategia en una imagen, y cuánto costó."""

    detecciones: tuple[Deteccion, ...]
    ms: float
    pasadas: int  # veces que se ejecutó la red
    pixeles: int  # total que recorrió la red
    duplicados: int = 0  # eliminados al unir regiones


@dataclass(frozen=True, slots=True)
class Calidad:
    """Medidas del recorte. «motivos» explica por qué no sirve; vacío si sirve."""

    ancho_px: float
    nitidez: float
    brillo: float
    contraste: float
    giro: float  # 0 de frente; crece al girar la cabeza
    inclinacion: float  # grados
    confianza: float
    motivos: tuple[str, ...] = ()

    @property
    def suficiente(self) -> bool:
        return not self.motivos


@dataclass(frozen=True, slots=True)
class Comparacion:
    """Parecido con la galería. La similitud coseno NO es una probabilidad."""

    persona: int | None  # la más parecida, aunque no baste
    similitud: float | None
    segunda: float | None  # la de la siguiente persona


@dataclass(slots=True)
class Tiempos:
    """Milisegundos dedicados a cada etapa de un análisis."""

    decodificar: float = 0.0
    detectar: float = 0.0
    calidad: float = 0.0
    alinear: float = 0.0
    extraer: float = 0.0
    comparar: float = 0.0
    seguir: float = 0.0
    total: float = 0.0
    extracciones: int = 0
    extra: dict = field(default_factory=dict)
