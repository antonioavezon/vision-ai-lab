"""Medición de fotogramas por segundo y retardos."""

import statistics
import time
from collections import deque

VENTANA_S = 2.0


class Ritmo:
    """FPS de los últimos dos segundos."""

    def __init__(self, reloj=time.monotonic):
        self._reloj = reloj
        self._marcas: deque[float] = deque()

    def marcar(self) -> None:
        self._marcas.append(self._reloj())
        self._descartar_antiguas()

    def _descartar_antiguas(self) -> None:
        limite = self._reloj() - VENTANA_S
        while self._marcas and self._marcas[0] < limite:
            self._marcas.popleft()

    def fps(self) -> float:
        self._descartar_antiguas()
        marcas = tuple(self._marcas)
        if len(marcas) < 2:
            return 0.0
        return round((len(marcas) - 1) / (marcas[-1] - marcas[0]), 1)


class Retardo:
    """Mediana de los últimos valores, menos sensible que la media a casos aislados."""

    def __init__(self, cantidad: int = 60):
        self._valores: deque[float] = deque(maxlen=cantidad)

    def anotar(self, milisegundos: float) -> None:
        self._valores.append(milisegundos)

    def mediana_ms(self) -> float | None:
        valores = tuple(self._valores)
        return round(statistics.median(valores), 2) if valores else None
