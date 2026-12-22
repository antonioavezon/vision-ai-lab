"""Contratos entre los módulos de visión.

Los módulos solo se comunican con estos tipos. Gracias a ello se puede cambiar
MediaPipe por otro modelo, o la webcam por otra fuente, sin tocar el resto.

Este archivo no debe importar OpenCV, MediaPipe ni FastAPI.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

import numpy as np

PUNTOS_POR_MANO = 21


class Lado(StrEnum):
    """Lado de la mano de la persona, no de la pantalla."""

    IZQUIERDA = "izquierda"
    DERECHA = "derecha"


class Dedo(StrEnum):
    PULGAR = "pulgar"
    INDICE = "índice"
    MEDIO = "medio"
    ANULAR = "anular"
    MENIQUE = "meñique"


class EstadoDedo(StrEnum):
    EXTENDIDO = "extendido"
    PARCIAL = "parcialmente doblado"
    DOBLADO = "doblado"
    INDETERMINADO = "indeterminado"


@dataclass(frozen=True, slots=True)
class Fotograma:
    """Una imagen tal como la entrega la cámara: comprimida y sin espejar."""

    id: int
    instante: float  # segundos del reloj monótono, que nunca retrocede
    jpeg: bytes
    ancho: int
    alto: int


@dataclass(frozen=True, slots=True)
class Punto:
    x: float
    y: float
    z: float


@dataclass(frozen=True, slots=True)
class Mano:
    """Lo que afirma el modelo de IA sobre una mano. No contiene cálculos propios."""

    lado: Lado
    confianza_lado: float
    puntos_imagen: tuple[Punto, ...]  # x, y entre 0 y 1 respecto de la imagen
    puntos_metros: tuple[Punto, ...]  # origen en el centro de la mano

    def __post_init__(self):
        for puntos in (self.puntos_imagen, self.puntos_metros):
            if len(puntos) != PUNTOS_POR_MANO:
                raise ValueError(f"Se esperaban {PUNTOS_POR_MANO} puntos y llegaron {len(puntos)}")


@dataclass(frozen=True, slots=True)
class Seleccion:
    """Cámara y resolución elegidas por el usuario."""

    camara: str
    ancho: int
    alto: int


class ErrorCamara(Exception):
    """La cámara no se puede usar. El mensaje se muestra al usuario."""


class FuenteImagenes(Protocol):
    """Origen de los fotogramas. Solo una puede usar la cámara a la vez.

    «abrir» y «leer» lanzan ErrorCamara si algo falla. «cerrar» se puede llamar
    siempre, aunque «abrir» haya fallado.
    """

    def abrir(self) -> None: ...
    def leer(self) -> Fotograma: ...
    def cerrar(self) -> None: ...


class DetectorManos(Protocol):
    """Modelo que localiza manos y sus puntos anatómicos.

    Recibe fotogramas sucesivos: «instante» debe crecer de una llamada a otra.
    """

    def detectar(self, rgb: np.ndarray, instante: float) -> tuple[Mano, ...]: ...
    def cerrar(self) -> None: ...


@dataclass(frozen=True, slots=True)
class Recuadro:
    """Esquinas entre 0 y 1 respecto de la imagen."""

    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True, slots=True)
class GeometriaDedo:
    """Medidas de un dedo. Un valor None indica que no se pudo calcular."""

    angulos: dict[int, float | None]  # grados en cada articulación, por número de punto
    huesos_cm: tuple[float, ...]  # longitud de cada tramo, de la palma a la punta
    rectitud: float | None  # 1 si está recto; disminuye al doblarse
    alejamiento: float | None  # cuánto se aleja la punta de la mano; ver geometria.py


@dataclass(frozen=True, slots=True)
class GeometriaMano:
    palma_cm: float  # de la muñeca al nudillo del dedo medio
    dedos: dict[Dedo, GeometriaDedo]


class Orientacion(StrEnum):
    """Hacia dónde apunta un dedo en la imagen. No indica si está extendido."""

    ARRIBA = "hacia arriba"
    ABAJO = "hacia abajo"
    LADO = "de lado"
    FRONTAL = "en la dirección de la cámara"


@dataclass(frozen=True, slots=True)
class ClasificacionDedo:
    estado: EstadoDedo
    motivo: str  # por qué se eligió ese estado, con las medidas reales
    orientacion: Orientacion | None


@dataclass(frozen=True, slots=True)
class Seguimiento:
    """Resultado estable de una mano a lo largo de varias imágenes."""

    id: int  # se conserva mientras se sigue la misma mano
    lado: Lado
    estados: dict[Dedo, EstadoDedo]
    segundos: float  # tiempo que lleva en seguimiento


@dataclass(frozen=True, slots=True)
class ManoAnalizada:
    """Reúne lo que afirma la IA («mano») y lo que se calcula a partir de ello."""

    mano: Mano
    recuadro: Recuadro
    geometria: GeometriaMano
    dedos: dict[Dedo, ClasificacionDedo]  # solo con esta imagen
    seguimiento: Seguimiento | None = None  # teniendo en cuenta las anteriores


@dataclass(frozen=True, slots=True)
class Rostro:
    """Lo que afirma el modelo sobre un rostro. No contiene nada que permita identificarlo."""

    recuadro: Recuadro
    gestos: dict[str, float]  # entre 0 y 1, con los nombres del modelo
    giro: float  # 0 de frente; cerca de 1 a 45° y más de 1,5 de perfil, con signo


class DetectorRostro(Protocol):
    """Modelo que localiza el rostro principal y mide sus gestos."""

    def detectar(self, rgb: np.ndarray, instante: float) -> Rostro | None: ...
    def cerrar(self) -> None: ...


@dataclass(frozen=True, slots=True)
class Analisis:
    """Lo obtenido de un fotograma y cuánto tardó cada paso."""

    manos: tuple[ManoAnalizada, ...]
    preproceso_ms: float
    inferencia_ms: float
    calculo_ms: float
    entrada: tuple[int, int] = (0, 0)  # ancho y alto de la imagen entregada al modelo
    ganancia: float = 1.0  # cuánto se aclaró; 1 si no hizo falta
    rostro: Rostro | None = None  # solo si se pidió analizarlo


@dataclass(frozen=True, slots=True)
class Resultado:
    """Un fotograma con su análisis, o sin él si el modelo no está disponible."""

    fotograma: Fotograma
    analisis: Analisis | None
