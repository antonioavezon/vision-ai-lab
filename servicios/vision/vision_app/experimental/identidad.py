"""Decide de quién es un rostro. Aquí ya no hay IA: comparaciones, límites y votos.

Se guardan separadas cinco cosas que es fácil confundir: la confianza del detector, la calidad
de la imagen, la similitud con la galería, la decisión y su estabilidad en el tiempo.

La similitud coseno va de -1 a 1 y NO es una probabilidad: 0,45 no significa «45 % seguro».
Los límites iniciales se midieron con LFW (docs/08); hay que confirmarlos con la cámara real.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields

import numpy as np

from .contratos import Comparacion, Estado

MEJORES = 3  # se promedian las referencias más parecidas: una sola podría ser un caso raro
RECORDADAS = 7  # observaciones útiles por rostro
MAYORIA = 2 / 3


@dataclass(frozen=True, slots=True)
class LimitesIdentidad:
    conocido: float = 0.45  # desde aquí se parece lo suficiente
    descartado: float = 0.363  # por debajo no se parece; es el valor publicado para SFace
    margen: float = 0.10  # ventaja mínima sobre la segunda persona
    observaciones: int = 3  # vistas útiles que deben coincidir
    separacion_ms: int = 300  # entre ellas: imágenes seguidas repiten el mismo error
    repaso_ms: int = 2000  # cada cuánto se comprueba un rostro ya resuelto

    def __post_init__(self):
        for campo in fields(self):
            if type(getattr(self, campo.name)) not in (int, float):
                raise ValueError("Los límites de identidad deben ser números.")
        if not 0 < self.descartado <= self.conocido < 1:
            raise ValueError("Debe cumplirse: 0 < descartado ≤ conocido < 1.")
        if not 0 <= self.margen < 1:
            raise ValueError("El margen debe estar entre 0 y 1.")
        if not 1 <= self.observaciones <= RECORDADAS:
            raise ValueError(f"Las observaciones deben estar entre 1 y {RECORDADAS}.")
        if not (0 <= self.separacion_ms <= 5000 and 0 <= self.repaso_ms <= 60_000):
            raise ValueError("Los tiempos no son válidos.")

    @classmethod
    def desde(cls, datos: dict) -> "LimitesIdentidad":
        if not isinstance(datos, dict) or not set(datos) <= {c.name for c in fields(cls)}:
            raise ValueError("Hay un límite de identidad desconocido.")
        return cls(**(asdict(cls()) | datos))


def comparar(vector: np.ndarray, galeria: Mapping[int, np.ndarray]) -> Comparacion:
    """«galeria»: por persona, una fila de longitud 1 por referencia."""
    puntajes = {
        persona: float(np.sort(referencias @ vector)[-MEJORES:].mean())
        for persona, referencias in galeria.items()
        if len(referencias)
    }
    if not puntajes:
        return Comparacion(None, None, None)
    orden = sorted(puntajes, key=puntajes.get, reverse=True)
    segunda = puntajes[orden[1]] if len(orden) > 1 else None
    return Comparacion(orden[0], puntajes[orden[0]], segunda)


@dataclass(frozen=True, slots=True)
class Observacion:
    instante: float
    voto: int | None  # persona, NINGUNA o None si no es concluyente
    similitud: float


NINGUNA = 0  # los identificadores de la galería empiezan en 1


def votar(c: Comparacion, limites: LimitesIdentidad, permite_descartar: bool) -> int | None:
    """Qué dice una sola imagen."""
    if c.persona is None:
        return None
    if c.similitud >= limites.conocido:
        hay_ventaja = c.segunda is None or c.similitud - c.segunda >= limites.margen
        return c.persona if hay_ventaja else None
    if c.similitud < limites.descartado and permite_descartar:
        return NINGUNA
    return None


class Expediente:
    """Lo que se sabe de un rostro mientras se sigue. Se vacía ante cualquier duda."""

    def __init__(self):
        self._observaciones: deque[Observacion] = deque(maxlen=RECORDADAS)
        self._ultima_mala = False
        self.reinicios = 0

    def reiniciar(self) -> None:
        if self._observaciones:
            self.reinicios += 1
        self._observaciones.clear()

    def anotar_mala_calidad(self) -> None:
        self._ultima_mala = True

    def anotar(
        self, instante: float, voto: int | None, similitud: float, limites: LimitesIdentidad
    ) -> None:
        self._ultima_mala = False
        resuelta = self.persona(limites)
        if voto and resuelta and voto != resuelta:
            self.reiniciar()  # dos nombres distintos: no se arrastra ninguno
        self._observaciones.append(Observacion(instante, voto, similitud))

    def toca_observar(self, instante: float, limites: LimitesIdentidad, resuelto: bool) -> bool:
        if not self._observaciones:
            return True
        espera = limites.repaso_ms if resuelto else limites.separacion_ms
        return (instante - self._observaciones[-1].instante) * 1000 >= espera

    @property
    def utiles(self) -> int:
        return len(self._observaciones)

    def _ganador(self, limites: LimitesIdentidad) -> tuple[int | None, int]:
        votos: dict[int, int] = {}
        for o in self._observaciones:
            if o.voto is not None:
                votos[o.voto] = votos.get(o.voto, 0) + 1
        if not votos:
            return None, 0
        mejor = max(votos, key=votos.get)
        bastan = votos[mejor] >= limites.observaciones
        return (mejor if bastan and votos[mejor] >= MAYORIA * self.utiles else None), votos[mejor]

    def persona(self, limites: LimitesIdentidad) -> int | None:
        ganador, _ = self._ganador(limites)
        return ganador or None

    def estado(self, limites: LimitesIdentidad, hay_galeria: bool) -> Estado:
        if not hay_galeria:
            return Estado.SIN_REFERENCIAS
        ganador, _ = self._ganador(limites)
        if ganador:
            return Estado.CONOCIDO
        if ganador == NINGUNA:
            return Estado.SIN_COINCIDENCIA
        if self._ultima_mala and self.utiles < limites.observaciones:
            return Estado.CALIDAD
        if self.utiles < limites.observaciones:
            return Estado.ANALIZANDO
        return Estado.AMBIGUO

    def estabilidad(self, limites: LimitesIdentidad) -> float | None:
        """Parte de las observaciones que apoya la respuesta más votada."""
        _, votos = self._ganador(limites)
        return round(votos / self.utiles, 2) if self.utiles else None
