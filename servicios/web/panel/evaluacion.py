"""Compara lo esperado con lo obtenido y calcula las métricas. Son funciones puras.

Lo propio del rostro está en evaluacion_cara.py.
"""

import math
import statistics
from collections import Counter
from dataclasses import dataclass

DEDOS = ("pulgar", "índice", "medio", "anular", "meñique")
FIRMES = {"extendido", "doblado"}


@dataclass(frozen=True)
class Prueba:
    """Un ejemplo con el resultado de aplicarle unos límites."""

    id: int
    lado: str
    esperados: list[str]
    condiciones: list[str]
    lados: list[str]  # el que dijo el modelo en cada imagen
    obtenidos: list[list[str]]  # estados de los cinco dedos en cada imagen
    inferencia_ms: float | None = None
    retardo_ms: float | None = None


def mas_repetido(valores: list[str]) -> str | None:
    return Counter(valores).most_common(1)[0][0] if valores else None


def resumir(prueba: Prueba) -> dict:
    """Resultado de un ejemplo: el estado más repetido de cada dedo y si acierta."""
    por_dedo = list(zip(*prueba.obtenidos, strict=True)) or [()] * len(DEDOS)
    obtenidos = [mas_repetido(e) for e in por_dedo]
    lado = mas_repetido(prueba.lados)
    dedos = []
    for esperado, obtenido in zip(prueba.esperados, obtenidos, strict=True):
        if obtenido == esperado:
            dedos.append("acierto")
        elif obtenido in FIRMES and esperado in FIRMES:
            dedos.append("contrario")  # afirma lo contrario: es el error más serio
        else:
            dedos.append("duda" if obtenido else "sin mano")
    iguales = [
        sum(e == final for e in estados) / len(estados)
        for estados, final in zip(por_dedo, obtenidos, strict=True)
        if estados
    ]
    return {
        "id": prueba.id,
        "detectada": bool(prueba.obtenidos),
        "obtenidos": obtenidos,
        "dedos": dedos,
        "lado": lado,
        "acierta_lado": lado == prueba.lado,
        "acierta": all(d == "acierto" for d in dedos),
        "estabilidad": statistics.mean(iguales) if iguales else None,
    }


def intervalo(aciertos: int, total: int) -> tuple[float, float] | None:
    """Intervalo de Wilson al 95 %: entre qué valores es razonable situar la exactitud.

    Con pocas pruebas es muy ancho, y evita sacar conclusiones de tres aciertos.
    """
    if not total:
        return None
    z, p = 1.96, aciertos / total
    centro = p + z**2 / (2 * total)
    margen = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2))
    divisor = 1 + z**2 / total
    return max(0.0, (centro - margen) / divisor), min(1.0, (centro + margen) / divisor)


def proporcion(resumenes: list[dict]) -> dict:
    aciertos = sum(r["acierta"] for r in resumenes)
    return {
        "pruebas": len(resumenes),
        "aciertos": aciertos,
        "errores": len(resumenes) - aciertos,
        "exactitud": aciertos / len(resumenes) if resumenes else None,
        "intervalo": intervalo(aciertos, len(resumenes)),
    }


def agrupar(pruebas: list, resumenes: list[dict], claves) -> dict:
    """Aciertos por grupo. «claves» devuelve a qué grupos pertenece una prueba."""
    grupos: dict[str, list[dict]] = {}
    for prueba, resumen in zip(pruebas, resumenes, strict=True):
        for clave in claves(prueba):
            grupos.setdefault(clave, []).append(resumen)
    return {clave: proporcion(g) for clave, g in sorted(grupos.items())}


def por_condicion(prueba) -> list[str]:
    return prueba.condiciones or ["sin condiciones especiales"]


def mediana(valores) -> float | None:
    presentes = [v for v in valores if v is not None]
    return round(statistics.median(presentes), 2) if presentes else None


def medir(pruebas: list[Prueba]) -> dict:
    resumenes = [resumir(p) for p in pruebas]
    por_dedo = {
        dedo: dict(Counter(r["dedos"][i] for r in resumenes)) for i, dedo in enumerate(DEDOS)
    }

    def desglosar(claves) -> dict:
        return agrupar(pruebas, resumenes, claves)

    estabilidades = [r["estabilidad"] for r in resumenes if r["estabilidad"] is not None]
    return {
        **proporcion(resumenes),
        "sin_mano": sum(not r["detectada"] for r in resumenes),
        "por_dedo": por_dedo,
        "lado_correcto": sum(r["acierta_lado"] for r in resumenes),
        "estabilidad": statistics.mean(estabilidades) if estabilidades else None,
        "inferencia_ms": mediana(p.inferencia_ms for p in pruebas),
        "retardo_ms": mediana(p.retardo_ms for p in pruebas),
        "por_extendidos": desglosar(lambda p: [str(p.esperados.count("extendido"))]),
        "por_lado": desglosar(lambda p: [p.lado]),
        "por_condicion": desglosar(por_condicion),
        "resumenes": resumenes,
    }
