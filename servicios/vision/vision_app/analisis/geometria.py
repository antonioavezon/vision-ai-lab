"""Distancias y ángulos de la mano. Aquí no interviene la IA: con los mismos puntos,
el resultado es siempre el mismo.

Se usan los puntos en metros, que tienen tres dimensiones, y no su posición en la
imagen. En la imagen, un dedo doblado hacia la cámara puede parecer recto: con una
fotografía de prueba, la articulación media de tres dedos doblados medía entre 145 y
163 grados sobre la imagen, y entre 90 y 106 en el espacio (docs/07, sección 3).
"""

import numpy as np

from ..contratos import Dedo, GeometriaDedo, GeometriaMano, Mano, Recuadro
from .anatomia import MUNECA, PUNTOS_DE

MARGEN = 0.12  # los puntos están dentro de la mano: sin margen se cortarían los bordes
LONGITUD_MINIMA_M = 1e-6  # por debajo, dos puntos coinciden y no definen una dirección
NUDILLO_MEDIO = PUNTOS_DE[Dedo.MEDIO][0]
NUDILLO_MENIQUE = PUNTOS_DE[Dedo.MENIQUE][0]


def _articulaciones() -> dict[int, tuple[int, int]]:
    """Para cada articulación, el punto anterior y el siguiente.

    La primera de cada dedo se mide respecto de la muñeca. La punta no tiene ángulo.
    """
    vecinos = {}
    for puntos in PUNTOS_DE.values():
        cadena = (MUNECA, *puntos)
        for anterior, vertice, siguiente in zip(cadena, cadena[1:], cadena[2:], strict=False):
            vecinos[vertice] = (anterior, siguiente)
    return vecinos


ARTICULACIONES = _articulaciones()


def angulo(anterior: np.ndarray, vertice: np.ndarray, siguiente: np.ndarray) -> float | None:
    """Ángulo en «vertice», en grados: 180 si los tres puntos están en línea recta.

    Se obtiene del producto escalar de los dos vectores que salen del vértice:
        u · v = |u| |v| cos(θ)
    """
    u, v = anterior - vertice, siguiente - vertice
    largo_u, largo_v = np.linalg.norm(u), np.linalg.norm(v)
    if min(largo_u, largo_v) < LONGITUD_MINIMA_M:
        return None
    # El redondeo puede dar 1,0000001, que no es un coseno válido.
    coseno = np.clip(u @ v / (largo_u * largo_v), -1.0, 1.0)
    return float(np.degrees(np.arccos(coseno)))


def _alejamiento(p: np.ndarray, dedo: Dedo, puntos: tuple[int, ...]) -> float | None:
    """Compara dos distancias: la de la punta y la de una articulación intermedia.

    - Dedos largos: distancia a la muñeca de la punta, dividida por la de la
      articulación media. Al doblar el dedo, la punta vuelve hacia la muñeca.
    - Pulgar: se dobla cruzando la palma, no hacia la muñeca. Se mide la distancia al
      nudillo del meñique, respecto de la que tiene el nudillo del propio pulgar.

    Mayor que 1 significa que la punta se aleja de la mano. Al ser un cociente, no
    depende del tamaño de la mano ni de su distancia a la cámara.
    """
    referencia = NUDILLO_MENIQUE if dedo is Dedo.PULGAR else MUNECA
    base = np.linalg.norm(p[puntos[1]] - p[referencia])
    if base < LONGITUD_MINIMA_M:
        return None
    return float(np.linalg.norm(p[puntos[-1]] - p[referencia]) / base)


def _medir_dedo(p: np.ndarray, dedo: Dedo, puntos: tuple[int, ...]) -> GeometriaDedo:
    tramos = np.linalg.norm(np.diff(p[list(puntos)], axis=0), axis=1)
    total = float(tramos.sum())
    directo = float(np.linalg.norm(p[puntos[-1]] - p[puntos[0]]))
    return GeometriaDedo(
        angulos={
            id: angulo(p[ARTICULACIONES[id][0]], p[id], p[ARTICULACIONES[id][1]])
            for id in puntos[:-1]
        },
        huesos_cm=tuple(float(t) * 100 for t in tramos),
        # Distancia en línea recta entre los extremos, dividida por la que sigue el dedo.
        rectitud=directo / total if total > LONGITUD_MINIMA_M else None,
        alejamiento=_alejamiento(p, dedo, puntos),
    )


def medir_mano(mano: Mano) -> GeometriaMano:
    p = np.array([(q.x, q.y, q.z) for q in mano.puntos_metros])
    return GeometriaMano(
        palma_cm=float(np.linalg.norm(p[NUDILLO_MEDIO] - p[MUNECA])) * 100,
        dedos={dedo: _medir_dedo(p, dedo, puntos) for dedo, puntos in PUNTOS_DE.items()},
    )


def recuadro(mano: Mano) -> Recuadro:
    """El menor rectángulo que contiene los 21 puntos, con un margen y sin salir de la imagen."""
    xs = [p.x for p in mano.puntos_imagen]
    ys = [p.y for p in mano.puntos_imagen]
    margen_x = (max(xs) - min(xs)) * MARGEN
    margen_y = (max(ys) - min(ys)) * MARGEN

    def limitar(v: float) -> float:
        return min(max(v, 0.0), 1.0)

    return Recuadro(
        limitar(min(xs) - margen_x),
        limitar(min(ys) - margen_y),
        limitar(max(xs) + margen_x),
        limitar(max(ys) + margen_y),
    )
