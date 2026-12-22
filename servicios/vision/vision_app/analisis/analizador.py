"""Encadena las etapas del análisis y mide cuánto tarda cada una."""

import logging
import time
from collections.abc import Callable

import numpy as np

from ..contratos import (
    Analisis,
    DetectorManos,
    DetectorRostro,
    Fotograma,
    Mano,
    ManoAnalizada,
    RostroAnalizado,
)
from .clasificacion import INICIALES, Umbrales, clasificar_mano
from .geometria import medir_mano, recuadro
from .modo_rostro import ModoRostro
from .preproceso import preparar
from .seguimiento import Rastreador
from .seguimiento_rostro import RastreadorRostro

registro = logging.getLogger(__name__)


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
        modo_rostro: ModoRostro | None = None,
        crear_detector_rostro: Callable[[], DetectorRostro] | None = None,
        rastreador_rostro: RastreadorRostro | None = None,
    ):
        self._detector = crear_detector()
        self._rastreador = rastreador
        self._criterio = criterio or Criterio()
        self._modo_rostro = modo_rostro or ModoRostro()
        self._modo_rostro.marcar_fallido(False)
        self._crear_detector_rostro = crear_detector_rostro
        self._rastreador_rostro = rastreador_rostro
        self._detector_rostro: DetectorRostro | None = None  # se carga la primera vez

    def analizar(self, fotograma: Fotograma) -> Analisis:
        inicio = time.perf_counter()
        imagen = preparar(fotograma.jpeg, fotograma.ancho)
        preparada = time.perf_counter()
        manos = self._detector.detectar(imagen.rgb, fotograma.instante)
        detectada = time.perf_counter()
        # Las medidas en píxeles se refieren a la imagen original, no a la reducida.
        ancho, alto = fotograma.ancho, fotograma.alto
        analizadas = tuple(_examinar(mano, ancho, alto, self._criterio.umbrales) for mano in manos)
        analizadas = self._rastreador.seguir(analizadas, ancho, alto, fotograma.instante)
        fin = time.perf_counter()
        buscado, rostro = self._buscar_rostro(imagen.rgb, fotograma)
        rostro_ms = (time.perf_counter() - fin) * 1000 if buscado else None
        return Analisis(
            analizadas,
            preproceso_ms=(preparada - inicio) * 1000,
            inferencia_ms=(detectada - preparada) * 1000,
            calculo_ms=(fin - detectada) * 1000,
            entrada=(imagen.rgb.shape[1], imagen.rgb.shape[0]),
            ganancia=imagen.ganancia,
            rostro=rostro,
            rostro_analizado=buscado,
            rostro_ms=rostro_ms,
        )

    def _buscar_rostro(
        self, rgb: np.ndarray, fotograma: Fotograma
    ) -> tuple[bool, RostroAnalizado | None]:
        """Indica si se buscó y, en ese caso, lo encontrado."""
        if not self._modo_rostro.activo or self._crear_detector_rostro is None:
            return False, None
        try:
            if self._detector_rostro is None:
                self._detector_rostro = self._crear_detector_rostro()
            rostro = self._detector_rostro.detectar(rgb, fotograma.instante)
            analizado = self._rastreador_rostro.seguir(
                rostro, fotograma.ancho, fotograma.alto, fotograma.instante
            )
        except Exception:  # noqa: BLE001 - el rostro nunca debe impedir reconocer las manos
            registro.exception("El análisis del rostro falló")
            self._modo_rostro.marcar_fallido(True)
            return False, None
        self._modo_rostro.anotar(rostro)
        return True, analizado

    def cerrar(self) -> None:
        self._detector.cerrar()
        if self._detector_rostro is not None:
            self._detector_rostro.cerrar()
