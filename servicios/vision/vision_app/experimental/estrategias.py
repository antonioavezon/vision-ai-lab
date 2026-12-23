"""Cinco maneras de buscar rostros con la misma red.

YuNet encuentra caras de unos 10 a 300 píxeles. En una imagen entera a 1080p se ven las
lejanas, pero cuesta más; reducida es rápida y pierde las pequeñas. Dividir en regiones NO
amplía nada: cada región conserva los píxeles originales, y ampliarlos no añadiría
información. Aquí se comparan costes y resultados (docs/08).
"""

import time
from collections.abc import Callable
from dataclasses import replace

import cv2
import numpy as np

from .contratos import Deteccion, Estrategia, Hallazgo
from .geometria import iou, unir

ANCHO_REDUCIDO = 640
SOLAPE = 0.2  # parte de cada región que comparte con la siguiente
BORDE_PX = 2  # un recuadro pegado a un borde interior está cortado

ANCHO_AFINADO = 60  # a esta escala los puntos de YuNet son más estables (docs/08)
MARGEN_AFINADO = 0.6

Detector = Callable[[np.ndarray], list[Deteccion]]


def dividir(
    ancho: int, alto: int, columnas: int, filas: int, solape: float
) -> list[tuple[int, int, int, int]]:
    """Regiones (x, y, ancho, alto) que cubren toda la imagen y se pisan entre sí."""

    def tramos(largo: int, partes: int) -> list[tuple[int, int]]:
        if partes == 1:
            return [(0, largo)]
        tamano = round(largo / (partes - (partes - 1) * solape))
        paso = (largo - tamano) / (partes - 1)
        return [(round(i * paso), tamano) for i in range(partes)]

    return [(x, y, w, h) for y, h in tramos(alto, filas) for x, w in tramos(ancho, columnas)]


def _trasladar(d: Deteccion, escala: float, x: float, y: float) -> Deteccion:
    return replace(
        d,
        x=d.x * escala + x,
        y=d.y * escala + y,
        ancho=d.ancho * escala,
        alto=d.alto * escala,
        puntos=tuple((px * escala + x, py * escala + y) for px, py in d.puntos),
    )


def _global(detectar: Detector, bgr: np.ndarray, ancho_maximo: int | None):
    ancho = bgr.shape[1]
    if ancho_maximo is None or ancho <= ancho_maximo:
        return detectar(bgr), bgr.shape[0] * ancho
    escala = ancho / ancho_maximo
    menor = cv2.resize(
        bgr, (ancho_maximo, round(bgr.shape[0] / escala)), interpolation=cv2.INTER_AREA
    )
    halladas = [_trasladar(d, escala, 0, 0) for d in detectar(menor)]
    return halladas, menor.shape[0] * menor.shape[1]


def _por_regiones(detectar: Detector, bgr: np.ndarray, partes: int, solape: float):
    alto, ancho = bgr.shape[:2]
    halladas, pixeles = [], 0
    for x, y, w, h in dividir(ancho, alto, partes, partes, solape):
        # Los rostros cortados por un borde interior se ven enteros en la región vecina.
        for d in detectar(np.ascontiguousarray(bgr[y : y + h, x : x + w])):
            cortado = (
                (x > 0 and d.x < BORDE_PX)
                or (y > 0 and d.y < BORDE_PX)
                or (x + w < ancho and d.x + d.ancho > w - BORDE_PX)
                or (y + h < alto and d.y + d.alto > h - BORDE_PX)
            )
            if not cortado or max(d.ancho, d.alto) > solape * min(w, h):
                halladas.append(_trasladar(d, 1.0, x, y))
        pixeles += w * h
    return halladas, pixeles


def buscar(
    detectar: Detector,
    bgr: np.ndarray,
    estrategia: Estrategia,
    *,
    solape: float = SOLAPE,
    ancho_reducido: int = ANCHO_REDUCIDO,
    profundizar: bool = True,
) -> Hallazgo:
    """Las coordenadas devueltas son siempre las de la imagen original.

    «profundizar» solo afecta a la híbrida: indica si ahora conviene buscar por regiones.
    """
    inicio = time.perf_counter()
    match estrategia:
        case Estrategia.COMPLETA:
            halladas, pixeles = _global(detectar, bgr, None)
            pasadas = 1
        case Estrategia.REDUCIDA:
            halladas, pixeles = _global(detectar, bgr, ancho_reducido)
            pasadas = 1
        case Estrategia.REGIONES_2 | Estrategia.REGIONES_3:
            partes = 2 if estrategia is Estrategia.REGIONES_2 else 3
            halladas, pixeles = _por_regiones(detectar, bgr, partes, solape)
            pasadas = partes**2
        case Estrategia.HIBRIDA:
            halladas, pixeles = _global(detectar, bgr, ancho_reducido)
            pasadas = 1
            if profundizar:
                mas, otros = _por_regiones(detectar, bgr, 2, solape)
                halladas, pixeles, pasadas = halladas + mas, pixeles + otros, 5
    unidas, duplicados = unir(halladas)
    ms = (time.perf_counter() - inicio) * 1000
    return Hallazgo(unidas, ms, pasadas, pixeles, duplicados)


def afinar(detectar: Detector, bgr: np.ndarray, d: Deteccion) -> Deteccion:
    """Vuelve a situar los puntos del rostro en su recorte, siempre al mismo tamaño.

    Los puntos de YuNet varían con la escala, sobre todo en caras inclinadas o tapadas, y una
    alineación distinta cambia la identidad: una misma foto a dos tamaños llegó a parecerse
    solo 0,37 a sí misma. Un rostro menor nunca se amplía.
    """
    alto, ancho = bgr.shape[:2]
    margen = MARGEN_AFINADO * max(d.ancho, d.alto)
    x0, y0 = int(max(d.x - margen, 0)), int(max(d.y - margen, 0))
    x1 = int(min(d.x + d.ancho + margen, ancho))
    y1 = int(min(d.y + d.alto + margen, alto))
    if x1 - x0 < 16 or y1 - y0 < 16:
        return d
    recorte = np.ascontiguousarray(bgr[y0:y1, x0:x1])
    escala = max(d.ancho / ANCHO_AFINADO, 1.0)
    if escala > 1:
        menor = (max(round((x1 - x0) / escala), 16), max(round((y1 - y0) / escala), 16))
        recorte = cv2.resize(recorte, menor, interpolation=cv2.INTER_AREA)
        escala = (x1 - x0) / menor[0]
    candidatos = [_trasladar(c, escala, x0, y0) for c in detectar(recorte)]
    mejor = max(candidatos, key=lambda c: iou(c, d), default=None)
    if mejor is None or iou(mejor, d) < 0.4:
        return d
    # Se conservan el recuadro y la confianza de la detección original.
    return replace(d, puntos=mejor.puntos)
