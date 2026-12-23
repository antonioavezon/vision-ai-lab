"""Sigue cada rostro de una imagen a la siguiente y le da un número provisional.

Es un cálculo sencillo: posición, tamaño y solape. Cuando no está claro cuál es cuál, el
rostro conserva el número pero pierde la identidad, que debe confirmarse otra vez. Es
preferible volver a preguntar que pasarle el nombre de una persona a otra.
"""

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from .contratos import Calidad, Comparacion, Deteccion
from .geometria import iou
from .identidad import Expediente

OLVIDO_S = 1.5  # después, quien aparezca será un rostro nuevo
AUSENCIA_DUDOSA_S = 0.6  # al volver tras este tiempo, hay que confirmar otra vez
SALTO_BASE = 0.8  # desplazamiento admitido, en anchos de rostro
SALTO_POR_SEGUNDO = 2.5
TAMANO_MAXIMO = 1.8  # un rostro no crece ni mengua más de esto entre dos análisis
VENTAJA_MINIMA = 0.35  # si otra pareja es casi igual de buena, la asociación es dudosa
CAMBIO_DE_ROSTRO = 0.25  # parecido con lo visto antes en la misma trayectoria


@dataclass(frozen=True)
class Observacion:
    """Lo que ocurrió la última vez que se examinó un rostro, para poder enseñarlo."""

    instante: float
    recorte: np.ndarray  # la cara antes de alinearla, reducida
    puntos: tuple[tuple[float, float], ...]  # en el recorte
    alineado: np.ndarray  # lo que recibió SFace
    vector: np.ndarray | None  # None si la calidad no bastó
    parecido_previo: float | None  # con la observación anterior del mismo rostro


@dataclass
class Trayectoria:
    id: int
    deteccion: Deteccion
    inicio: float
    visto: float
    expediente: Expediente = field(default_factory=Expediente)
    calidad: Calidad | None = None
    comparacion: Comparacion | None = None
    vector: np.ndarray | None = None  # media de lo visto; se borra con la trayectoria
    vistas: int = 1
    nueva: bool = True
    observacion: "Observacion | None" = None  # solo si alguien mira la lección

    @property
    def nombre(self) -> str:
        return f"Rostro {self.id:02d}"

    def reiniciar(self) -> None:
        self.expediente.reiniciar()
        self.comparacion = None
        self.vector = None

    def anotar_vector(self, vector: np.ndarray) -> bool:
        """Devuelve False si parece otra persona: entonces se empieza de nuevo."""
        if self.vector is not None and float(self.vector @ vector) < CAMBIO_DE_ROSTRO:
            self.reiniciar()
            self.vector = vector
            return False
        media = vector if self.vector is None else 0.7 * self.vector + 0.3 * vector
        self.vector = media / max(float(np.linalg.norm(media)), 1e-12)
        return True


def coste(t: Trayectoria, d: Deteccion, segundos: float) -> float:
    """0 si es el mismo recuadro; infinito si no puede ser el mismo rostro."""
    a = t.deteccion
    tamano = max(a.ancho, d.ancho) / max(min(a.ancho, d.ancho), 1e-6)
    if tamano > TAMANO_MAXIMO:
        return math.inf
    distancia = math.dist(a.centro, d.centro) / max(a.ancho, d.ancho)
    if distancia > SALTO_BASE + SALTO_POR_SEGUNDO * segundos:
        return math.inf
    return distancia + 0.5 * (1 - iou(a, d)) + 0.5 * (tamano - 1)


class Rastreador:
    def __init__(self):
        self._ids = itertools.count(1)
        self.trayectorias: list[Trayectoria] = []
        self.dudosas = 0  # asociaciones en las que se reinició la identidad

    def reiniciar(self) -> None:
        self.__init__()

    def olvidar_identidades(self) -> None:
        """Al cambiar la galería o los límites, nada de lo concluido sigue valiendo."""
        for t in self.trayectorias:
            t.reiniciar()

    def seguir(self, detecciones: Sequence[Deteccion], instante: float) -> list[Trayectoria]:
        """Devuelve las trayectorias visibles, en el orden de «detecciones»."""
        self.trayectorias = [t for t in self.trayectorias if instante - t.visto <= OLVIDO_S]
        costes = {
            (i, j): c
            for i, t in enumerate(self.trayectorias)
            for j, d in enumerate(detecciones)
            if math.isfinite(c := coste(t, d, instante - t.visto))
        }
        parejas: dict[int, int] = {}
        for (i, j), c in sorted(costes.items(), key=lambda x: x[1]):
            if i in parejas.values() or j in parejas:
                continue
            parejas[j] = i
            rivales = [v for (a, b), v in costes.items() if (a == i) != (b == j)]
            t = self.trayectorias[i]
            dudosa = any(v - c < VENTAJA_MINIMA for v in rivales)
            if dudosa or instante - t.visto > AUSENCIA_DUDOSA_S:
                self.dudosas += bool(t.expediente.utiles)
                t.reiniciar()

        visibles = []
        for j, d in enumerate(detecciones):
            if j in parejas:
                t = self.trayectorias[parejas[j]]
                t.deteccion, t.visto, t.nueva = d, instante, False
                t.vistas += 1
            else:
                t = Trayectoria(next(self._ids), d, instante, instante)
                self.trayectorias.append(t)
            visibles.append(t)
        return visibles
