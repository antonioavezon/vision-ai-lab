"""Nombres de los 21 puntos de la mano y huesos que los unen.

El modelo devuelve los puntos siempre en este orden. Los nombres no los da la IA:
son la convención publicada por MediaPipe, traducida.

Cada dedo tiene cuatro puntos, de la palma hacia la punta. El pulgar tiene una falange
menos que los demás, así que sus articulaciones se llaman de otra forma.
"""

from dataclasses import dataclass

from ..contratos import Dedo


@dataclass(frozen=True, slots=True)
class PuntoAnatomico:
    id: int
    dedo: Dedo | None  # la muñeca no pertenece a ninguno
    articulacion: str
    sigla: str


MUNECA = 0

_PULGAR = (
    ("base", "CMC"),
    ("nudillo", "MCP"),
    ("articulación", "IP"),
    ("punta", "TIP"),
)
_OTROS_DEDOS = (
    ("nudillo", "MCP"),
    ("articulación media", "PIP"),
    ("articulación final", "DIP"),
    ("punta", "TIP"),
)

PUNTOS: tuple[PuntoAnatomico, ...] = (
    PuntoAnatomico(MUNECA, None, "muñeca", "WRIST"),
    *(
        PuntoAnatomico(1 + 4 * n + i, dedo, articulacion, sigla)
        for n, dedo in enumerate(Dedo)
        for i, (articulacion, sigla) in enumerate(_PULGAR if dedo is Dedo.PULGAR else _OTROS_DEDOS)
    ),
)

# Los cuatro puntos de cada dedo, de la palma a la punta.
PUNTOS_DE: dict[Dedo, tuple[int, ...]] = {
    dedo: tuple(p.id for p in PUNTOS if p.dedo is dedo) for dedo in Dedo
}

# Pares de puntos unidos: a lo largo de cada dedo y alrededor de la palma.
HUESOS: tuple[tuple[int, int], ...] = (
    *((1 + 4 * n + i, 2 + 4 * n + i) for n in range(5) for i in range(3)),
    *((0, 1), (0, 5), (5, 9), (9, 13), (13, 17), (0, 17)),
)
