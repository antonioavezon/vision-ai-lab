"""Métricas de las expresiones. Son funciones puras, equivalentes a las de las manos."""

import statistics
from collections import Counter
from dataclasses import dataclass

from .evaluacion import agrupar, mediana, por_condicion, proporcion

EXPRESIONES = (
    "serio",
    "feliz",
    "contento",
    "triste",
    "enojado",
    "sorprendido",
    "guiño",
    "ojos cerrados",
)
SIN_CARA = {None, "no visible", "de lado"}
PRUDENTES = {"serio", "contento"}  # no reconoce el gesto, pero tampoco afirma otro


@dataclass(frozen=True)
class PruebaCara:
    """Un ejemplo con el resultado de aplicarle unos límites."""

    id: int
    esperada: str
    condiciones: list[str]
    imagenes: list[str]  # expresión que se vería con cada imagen por separado
    final: str | None  # la del conjunto, como en vivo
    inferencia_ms: float | None = None
    retardo_ms: float | None = None


def _comparar(esperada: str, obtenida: str | None) -> str:
    if obtenida in SIN_CARA:
        return "sin cara"
    if obtenida == esperada:
        return "acierto"
    if obtenida in PRUDENTES or {esperada, obtenida} == {"feliz", "contento"}:
        return "duda"
    return "contrario"  # atribuye una expresión que no hay: es el error más serio


def resumir(prueba: PruebaCara) -> dict:
    tipo = _comparar(prueba.esperada, prueba.final)
    iguales = [e == prueba.final for e in prueba.imagenes]
    return {
        "id": prueba.id,
        "detectada": bool(prueba.imagenes),
        "obtenida": prueba.final,
        "tipo": tipo,
        "acierta": tipo == "acierto",
        "estabilidad": statistics.mean(iguales) if iguales else None,
    }


def medir(pruebas: list[PruebaCara]) -> dict:
    resumenes = [resumir(p) for p in pruebas]
    pares = list(zip(pruebas, resumenes, strict=True))
    estabilidades = [r["estabilidad"] for r in resumenes if r["estabilidad"] is not None]
    return {
        **proporcion(resumenes),
        "sin_cara": sum(r["tipo"] == "sin cara" for r in resumenes),
        "tipos": dict(Counter(r["tipo"] for r in resumenes)),
        "por_expresion": {
            e: dict(Counter(r["tipo"] for p, r in pares if p.esperada == e)) for e in EXPRESIONES
        },
        # Qué respondió para cada expresión esperada: la llamada matriz de confusión.
        "confusion": {
            e: dict(Counter(r["obtenida"] or "no visible" for p, r in pares if p.esperada == e))
            for e in EXPRESIONES
        },
        "estabilidad": statistics.mean(estabilidades) if estabilidades else None,
        "inferencia_ms": mediana(p.inferencia_ms for p in pruebas),
        "retardo_ms": mediana(p.retardo_ms for p in pruebas),
        "por_condicion": agrupar(pruebas, resumenes, por_condicion),
        "resumenes": resumenes,
    }
