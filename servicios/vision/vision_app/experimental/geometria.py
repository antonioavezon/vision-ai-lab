"""Cálculos sobre recuadros. Sin IA."""

from collections.abc import Sequence

from .contratos import Deteccion


def iou(a: Deteccion, b: Deteccion) -> float:
    """Superficie común entre la total: 1 si coinciden, 0 si no se tocan."""
    ancho = min(a.x + a.ancho, b.x + b.ancho) - max(a.x, b.x)
    alto = min(a.y + a.alto, b.y + b.alto) - max(a.y, b.y)
    if ancho <= 0 or alto <= 0:
        return 0.0
    comun = ancho * alto
    return comun / (a.ancho * a.alto + b.ancho * b.alto - comun)


def contenido(a: Deteccion, b: Deteccion) -> float:
    """Parte del menor que queda dentro del otro. Detecta los rostros cortados por un borde."""
    ancho = min(a.x + a.ancho, b.x + b.ancho) - max(a.x, b.x)
    alto = min(a.y + a.alto, b.y + b.alto) - max(a.y, b.y)
    if ancho <= 0 or alto <= 0:
        return 0.0
    return ancho * alto / min(a.ancho * a.alto, b.ancho * b.alto)


def unir(
    detecciones: Sequence[Deteccion], iou_maximo: float = 0.3, contenido_maximo: float = 0.7
) -> tuple[tuple[Deteccion, ...], int]:
    """Supresión de no máximos (NMS): de cada grupo de recuadros que se pisan queda uno.

    Un rostro en la zona que comparten dos regiones aparece dos veces, y a veces cortado. Un
    recorte tiene poco IoU con el entero, pero está casi todo dentro: por eso se miran ambas
    cosas. Entre dos recuadros se conserva el de más confianza; si es parecida, el mayor.
    """
    orden = sorted(
        detecciones, key=lambda d: (round(d.confianza, 1), d.ancho * d.alto), reverse=True
    )
    elegidas: list[Deteccion] = []
    for d in orden:
        if all(iou(d, e) < iou_maximo and contenido(d, e) < contenido_maximo for e in elegidas):
            elegidas.append(d)
    return tuple(elegidas), len(detecciones) - len(elegidas)
