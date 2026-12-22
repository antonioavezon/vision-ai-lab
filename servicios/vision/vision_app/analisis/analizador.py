"""Encadena las etapas del análisis y mide cuánto tarda cada una."""

import time
from collections.abc import Callable

from ..contratos import Analisis, DetectorManos, Fotograma, ManoAnalizada
from .geometria import medir_mano, recuadro
from .preproceso import descomprimir


class Analizador:
    def __init__(self, crear_detector: Callable[[], DetectorManos]):
        self._detector = crear_detector()

    def analizar(self, fotograma: Fotograma) -> Analisis:
        inicio = time.perf_counter()
        rgb = descomprimir(fotograma.jpeg)
        preparada = time.perf_counter()
        manos = self._detector.detectar(rgb, fotograma.instante)
        detectada = time.perf_counter()
        analizadas = tuple(ManoAnalizada(m, recuadro(m), medir_mano(m)) for m in manos)
        fin = time.perf_counter()
        return Analisis(
            analizadas,
            preproceso_ms=(preparada - inicio) * 1000,
            inferencia_ms=(detectada - preparada) * 1000,
            calculo_ms=(fin - detectada) * 1000,
        )

    def cerrar(self) -> None:
        self._detector.cerrar()
