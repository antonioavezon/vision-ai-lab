"""Registro de los cambios relevantes. Vive en memoria: se pierde al reiniciar el servicio.

Permite preguntar por un resultado anterior y saber qué cambió. No guarda imágenes ni
puntos, solo el lado de cada mano, el estado de sus dedos y la expresión del rostro.
"""

import itertools
import threading
from collections import deque
from dataclasses import dataclass

from .contratos import Resultado

MAXIMO = 50
REPOSO_S = 0.4  # al abrir la mano, evita anotar cada dedo por separado


@dataclass(frozen=True, slots=True)
class Evento:
    id: int
    hora: float  # segundos desde 1970
    manos: list[dict]
    rostro: dict | None = None  # null si no había ninguno o no se buscó
    rostro_analizado: bool = False


class Registro:
    def __init__(self):
        self._eventos: deque[Evento] = deque(maxlen=MAXIMO)
        self._ids = itertools.count(1)
        self._cerrojo = threading.Lock()
        self._anotada = self._candidata = None
        self._desde = 0.0

    def observar(
        self, resultado: Resultado | None, describir_mano, describir_rostro, hora: float
    ) -> None:
        """Se llama con cada imagen. Anota el resultado si cambió y se mantuvo un instante."""
        if resultado is None or resultado.analisis is None:
            self._candidata = None
            return
        analisis = resultado.analisis
        manos, rostro = analisis.manos, analisis.rostro
        # Sin el identificador: perder y recuperar la misma mano no es un cambio.
        firma = (
            tuple(
                sorted(
                    (
                        m.seguimiento.lado,
                        tuple(m.seguimiento.estados.values()),
                        m.seguimiento.aprendido.nombre if m.seguimiento.aprendido else "",
                    )
                    for m in manos
                )
            ),
            rostro.expresion if rostro else None,
        )
        instante = resultado.fotograma.instante
        if firma != self._candidata:
            self._candidata, self._desde = firma, instante
        if firma == self._anotada or instante - self._desde < REPOSO_S:
            return
        self._anotada = firma
        with self._cerrojo:
            self._eventos.append(
                Evento(
                    next(self._ids),
                    hora,
                    [describir_mano(m) for m in manos],
                    describir_rostro(rostro) if rostro else None,
                    analisis.rostro_analizado,
                )
            )

    def eventos(self) -> list[Evento]:
        """Del más antiguo al más reciente."""
        with self._cerrojo:
            return list(self._eventos)

    @property
    def ultimo_id(self) -> int:
        eventos = self.eventos()
        return eventos[-1].id if eventos else 0
