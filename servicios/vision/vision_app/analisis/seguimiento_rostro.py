"""Evita que la expresión parpadee. Aquí no interviene la IA.

En lugar de votar, como con los dedos, se toma la mediana de cada gesto durante los últimos
milisegundos y se aplican las reglas a ese resultado. Un parpadeo suele durar de 0,1 a 0,5
segundos: en la ventana inicial, casi todos quedan en minoría y no cambian nada.
"""

from collections import deque

from ..contratos import Rostro, RostroAnalizado
from .expresion import INICIALES, LimitesRostro, exigencias, leer, resumir
from .geometria_rostro import medir_rostro
from .seguimiento import OLVIDO_S, Ajustes, Fluctuacion
from .vigilia import Vigilia


class CriterioRostro:
    """Límites y cara seria vigentes. Se pueden cambiar mientras la cámara funciona."""

    def __init__(self, limites: LimitesRostro = INICIALES, base: dict[str, float] | None = None):
        self.limites = limites
        self.base = base


class RastreadorRostro:
    def __init__(
        self,
        ajustes: Ajustes,
        fluctuacion: Fluctuacion,
        criterio: CriterioRostro,
        vigilia: Vigilia | None = None,
    ):
        self._ajustes = ajustes
        self._fluctuacion = fluctuacion
        self._criterio = criterio
        self._vigilia = vigilia or Vigilia()
        self._recientes: deque[tuple[float, Rostro]] = deque()
        self._inicio = 0.0
        self._anterior = None  # últimas expresiones: de una imagen y estable

    def seguir(
        self, rostro: Rostro | None, ancho: int, alto: int, instante: float
    ) -> RostroAnalizado | None:
        if self._recientes and instante - self._recientes[-1][0] > OLVIDO_S:
            self._recientes.clear()
        vigilancia = self._vigilia.observar(
            self._ojos_cerrados(rostro), instante, self._ajustes.parpadeo_largo_ms / 1000
        )
        if rostro is None:
            return None
        if not self._recientes:
            self._inicio, self._anterior = instante, None
        self._recientes.append((instante, rostro))
        ventana_s = self._ajustes.ventana_rostro_ms / 1000
        while self._recientes[0][0] < instante - ventana_s:
            self._recientes.popleft()

        criterio = self._criterio
        base, limites = criterio.base, criterio.limites
        una = leer([rostro], base, limites)
        estable = leer([r for _, r in self._recientes], base, limites)
        actual = (una.expresion, estable.expresion)
        if self._anterior is not None:
            cambios = [a is not b for a, b in zip(actual, self._anterior, strict=True)]
            self._fluctuacion.anotar(instante, *cambios)
        self._anterior = actual
        desde = exigencias(base, limites)
        return RostroAnalizado(
            rostro,
            medir_rostro(rostro, ancho, alto),
            una,
            estable,
            tuple(g for g, v in estable.gestos.items() if v >= desde[g]),
            instante - self._inicio,
            vigilancia,
        )

    def _ojos_cerrados(self, rostro: Rostro | None) -> bool | None:
        """Con esta sola imagen. None si no se ven bien: ni abiertos ni cerrados."""
        limites = self._criterio.limites
        if rostro is None or abs(rostro.giro) > limites.giro_maximo:
            return None
        g = resumir([rostro])
        return min(g["ojo_izquierdo_cerrado"], g["ojo_derecho_cerrado"]) >= limites.ojos_cerrados
