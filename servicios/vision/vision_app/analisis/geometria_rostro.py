"""Medidas del rostro a partir de sus puntos. Aquí no interviene la IA.

Se comparan distancias entre sí, así que no cambian al acercarse. Se usan las tres
dimensiones, para que giren poco con la cabeza. No deciden la expresión: sirven para
entender qué hay detrás de los gestos que entrega el modelo (docs/07, sección 12).
"""

import math

import numpy as np

from ..contratos import MedidasRostro, Rostro


def medir_rostro(rostro: Rostro, ancho: int, alto: int) -> MedidasRostro:
    def p(i: int) -> np.ndarray:
        q = rostro.puntos[i]
        return np.array((q.x * ancho, q.y * alto, q.z * ancho))

    def distancia(a: int, b: int) -> float:
        return max(float(np.linalg.norm(p(a) - p(b))), 1e-6)

    ancho_boca = distancia(61, 291)
    separacion = distancia(33, 263)
    arriba = (p(10) - p(152)) / distancia(10, 152)
    desnivel = (p(61) + p(291)) / 2 - (p(13) + p(14)) / 2
    ojos = p(263) - p(33)
    return MedidasRostro(
        ojo_derecho=distancia(159, 145) / distancia(33, 133),
        ojo_izquierdo=distancia(386, 374) / distancia(263, 362),
        boca=distancia(13, 14) / ancho_boca,
        ancho_boca=ancho_boca / distancia(234, 454),
        comisuras=float(desnivel @ arriba) / ancho_boca,
        ceja_derecha=distancia(105, 159) / separacion,
        ceja_izquierda=distancia(334, 386) / separacion,
        inclinacion=math.degrees(math.atan2(ojos[1], ojos[0])),
    )
