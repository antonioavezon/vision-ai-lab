"""Decide el estado de cada dedo a partir de sus medidas. No interviene la IA.

Los umbrales se eligieron con 179 manos etiquetadas y se evaluaron con otras 180
(docs/07, sección 7). No se usa la posición vertical en la pantalla: un dedo puede
estar extendido y apuntar hacia abajo.
"""

import math
from dataclasses import dataclass

from ..contratos import (
    ClasificacionDedo,
    Dedo,
    EstadoDedo,
    GeometriaDedo,
    GeometriaMano,
    Mano,
    Orientacion,
    Punto,
)
from .anatomia import MUNECA, PUNTOS_DE

EXTENDIDO, PARCIAL = EstadoDedo.EXTENDIDO, EstadoDedo.PARCIAL
DOBLADO, INDETERMINADO = EstadoDedo.DOBLADO, EstadoDedo.INDETERMINADO


@dataclass(frozen=True, slots=True)
class Umbral:
    """Hasta «bajo» se considera doblado y desde «alto», extendido. En medio hay duda."""

    bajo: float
    alto: float

    def __post_init__(self):
        if not 0 <= self.bajo < self.alto <= 3:
            raise ValueError("Cada límite inferior debe ser menor que el superior, entre 0 y 3.")

    def zona(self, valor: float) -> int:
        """-1: doblado, 1: extendido, 0: intermedio."""
        if valor >= self.alto:
            return 1
        return -1 if valor <= self.bajo else 0


@dataclass(frozen=True, slots=True)
class Umbrales:
    alejamiento: Umbral = Umbral(1.03, 1.17)
    rectitud_minima: float = 0.87  # por debajo, un dedo alejado está curvado, no extendido
    pulgar_alejamiento: Umbral = Umbral(1.05, 1.10)
    pulgar_rectitud: Umbral = Umbral(0.92, 0.95)
    palma_minima_px: float = 60  # por debajo, los errores graves pasan del 1 al 6 %

    def __post_init__(self):
        if not 0 <= self.rectitud_minima <= 1:
            raise ValueError("La rectitud mínima debe estar entre 0 y 1.")
        if not 0 <= self.palma_minima_px <= 500:
            raise ValueError("El tamaño mínimo de la palma debe estar entre 0 y 500 píxeles.")

    @classmethod
    def desde(cls, datos: dict) -> "Umbrales":
        """Lee lo que produce «asdict». Lanza ValueError si falta algo o no es válido."""
        try:
            return cls(
                alejamiento=Umbral(**datos["alejamiento"]),
                rectitud_minima=datos["rectitud_minima"],
                pulgar_alejamiento=Umbral(**datos["pulgar_alejamiento"]),
                pulgar_rectitud=Umbral(**datos["pulgar_rectitud"]),
                palma_minima_px=datos["palma_minima_px"],
            )
        except (KeyError, TypeError) as error:
            raise ValueError("Los límites están incompletos o no son números.") from error


INICIALES = Umbrales()
SECTOR_VERTICAL = 45  # grados a cada lado de la vertical
PROYECCION_MINIMA = 0.4  # si se ve menos de su largo, el dedo apunta a la cámara o se aleja


def _n(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def _clasificar_largo(d: GeometriaDedo, umbrales: Umbrales) -> tuple[EstadoDedo, str]:
    if d.alejamiento is None or d.rectitud is None:
        return INDETERMINADO, "No se pudo medir."
    u = umbrales.alejamiento
    valor = f"alejamiento {_n(d.alejamiento)}"
    match u.zona(d.alejamiento):
        case 1 if d.rectitud < umbrales.rectitud_minima:
            return PARCIAL, f"Se aleja de la muñeca, pero está curvado: rectitud {_n(d.rectitud)}."
        case 1:
            return EXTENDIDO, f"La punta está lejos de la muñeca: {valor}, desde {_n(u.alto)}."
        case -1:
            return DOBLADO, f"La punta vuelve hacia la muñeca: {valor}, hasta {_n(u.bajo)}."
    return PARCIAL, f"Posición intermedia: {valor}, entre {_n(u.bajo)} y {_n(u.alto)}."


def _clasificar_pulgar(d: GeometriaDedo, u: Umbrales) -> tuple[EstadoDedo, str]:
    """Exige que dos medidas coincidan, porque ninguna basta por sí sola.

    El pulgar puede estar recto y pegado a la palma, o separado y doblado.
    """
    if d.alejamiento is None or d.rectitud is None:
        return INDETERMINADO, "No se pudo medir."
    valores = f"alejamiento {_n(d.alejamiento)} y rectitud {_n(d.rectitud)}"
    separado = u.pulgar_alejamiento.zona(d.alejamiento)
    recto = u.pulgar_rectitud.zona(d.rectitud)
    if separado == recto == 1:
        return EXTENDIDO, f"Está separado de la palma y recto: {valores}."
    if separado == recto == -1:
        return DOBLADO, f"Está junto a la palma y doblado: {valores}."
    if separado * recto == -1:
        return INDETERMINADO, f"Sus dos medidas se contradicen: {valores}."
    return PARCIAL, f"Posición intermedia: {valores}."


def orientar(base: Punto, punta: Punto) -> Orientacion | None:
    """Usa los puntos en metros, cuyos ejes x e y son los de la imagen (y hacia abajo)."""
    x, y, z = punta.x - base.x, punta.y - base.y, punta.z - base.z
    largo, visible = math.hypot(x, y, z), math.hypot(x, y)
    if largo == 0:
        return None
    if visible / largo < PROYECCION_MINIMA:
        return Orientacion.FRONTAL
    desviacion = math.degrees(math.atan2(abs(x), -y))  # 0 es arriba y 180, abajo
    if desviacion <= SECTOR_VERTICAL:
        return Orientacion.ARRIBA
    if desviacion >= 180 - SECTOR_VERTICAL:
        return Orientacion.ABAJO
    return Orientacion.LADO


def _palma_px(mano: Mano, ancho: int, alto: int) -> float:
    """El mayor de dos lados de la palma: así no se reduce si la mano está inclinada."""

    def distancia(a: int, b: int) -> float:
        p, q = mano.puntos_imagen[a], mano.puntos_imagen[b]
        return math.hypot((p.x - q.x) * ancho, (p.y - q.y) * alto)

    nudillos = {dedo: puntos[0] for dedo, puntos in PUNTOS_DE.items()}
    return max(
        distancia(MUNECA, nudillos[Dedo.MEDIO]),
        distancia(nudillos[Dedo.INDICE], nudillos[Dedo.MENIQUE]),
    )


def clasificar_mano(
    mano: Mano, geometria: GeometriaMano, ancho: int, alto: int, umbrales: Umbrales = INICIALES
) -> dict[Dedo, ClasificacionDedo]:
    pequena = _palma_px(mano, ancho, alto) < umbrales.palma_minima_px
    resultado = {}
    for dedo, puntos in PUNTOS_DE.items():
        en_imagen = [mano.puntos_imagen[i] for i in puntos]
        if pequena:
            estado, motivo = INDETERMINADO, "La mano se ve demasiado pequeña. Acércala."
        elif not all(0 <= p.x <= 1 and 0 <= p.y <= 1 for p in en_imagen):
            estado, motivo = INDETERMINADO, "Parte del dedo queda fuera de la imagen."
        elif dedo is Dedo.PULGAR:
            estado, motivo = _clasificar_pulgar(geometria.dedos[dedo], umbrales)
        else:
            estado, motivo = _clasificar_largo(geometria.dedos[dedo], umbrales)
        orientacion = orientar(mano.puntos_metros[puntos[0]], mano.puntos_metros[puntos[-1]])
        resultado[dedo] = ClasificacionDedo(estado, motivo, orientacion)
    return resultado
