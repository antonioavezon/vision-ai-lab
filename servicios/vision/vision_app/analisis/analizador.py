"""Encadena las etapas del análisis y mide cuánto tarda cada una."""

import time
from collections.abc import Callable

from ..contratos import Analisis, DetectorManos, Fotograma, Mano, ManoAnalizada
from .clasificacion import INICIALES, Umbrales, clasificar_mano
from .geometria import medir_mano, recuadro
from .preproceso import descomprimir
from .seguimiento import Rastreador


class Criterio:
    """Límites vigentes. Se pueden cambiar mientras la cámara funciona."""

    def __init__(self, umbrales: Umbrales = INICIALES):
        self.umbrales = umbrales


def _examinar(mano: Mano, ancho: int, alto: int, umbrales: Umbrales) -> ManoAnalizada:
    geometria = medir_mano(mano)
    dedos = clasificar_mano(mano, geometria, ancho, alto, umbrales)
    return ManoAnalizada(mano, recuadro(mano), geometria, dedos)


class Analizador:
    def __init__(
        self,
        crear_detector: Callable[[], DetectorManos],
        rastreador: Rastreador,
        criterio: Criterio | None = None,
    ):
        self._detector = crear_detector()
        self._rastreador = rastreador
        self._criterio = criterio or Criterio()

    def analizar(self, fotograma: Fotograma) -> Analisis:
        inicio = time.perf_counter()
        rgb = descomprimir(fotograma.jpeg)
        preparada = time.perf_counter()
        manos = self._detector.detectar(rgb, fotograma.instante)
        detectada = time.perf_counter()
        alto, ancho = rgb.shape[:2]
        analizadas = tuple(_examinar(mano, ancho, alto, self._criterio.umbrales) for mano in manos)
        analizadas = self._rastreador.seguir(analizadas, ancho, alto, fotograma.instante)
        fin = time.perf_counter()
        return Analisis(
            analizadas,
            preproceso_ms=(preparada - inicio) * 1000,
            inferencia_ms=(detectada - preparada) * 1000,
            calculo_ms=(fin - detectada) * 1000,
        )

    def cerrar(self) -> None:
        self._detector.cerrar()
