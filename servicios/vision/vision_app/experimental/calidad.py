"""¿Sirve este rostro para identificar? Medidas con fórmulas, sin IA, y límites ajustables.

Si no sirve, la respuesta es «calidad insuficiente», nunca «desconocido»: no ver bien a una
persona no dice nada sobre quién es.
"""

import math
from dataclasses import asdict, dataclass, fields

import cv2
import numpy as np

from .contratos import Calidad, Deteccion


@dataclass(frozen=True, slots=True)
class LimitesCalidad:
    ancho_minimo_px: float = 40
    nitidez_minima: float = 25
    brillo_minimo: float = 45
    brillo_maximo: float = 215
    contraste_minimo: float = 18
    giro_maximo: float = 0.8
    inclinacion_maxima: float = 35
    confianza_minima: float = 0.8
    # Para afirmar que alguien NO está registrado se pide más: con menos detalle, una persona
    # registrada también deja de parecerse a sí misma (docs/08).
    ancho_para_descartar_px: float = 60
    nitidez_para_descartar: float = 40

    def __post_init__(self):
        for campo in fields(self):
            valor = getattr(self, campo.name)
            if type(valor) not in (int, float) or not 0 <= valor <= 1000:
                raise ValueError("Los límites de calidad deben ser números entre 0 y 1000.")

    @classmethod
    def desde(cls, datos: dict) -> "LimitesCalidad":
        if not isinstance(datos, dict) or not set(datos) <= {c.name for c in fields(cls)}:
            raise ValueError("Hay un límite de calidad desconocido.")
        return cls(**(asdict(cls()) | datos))


def permite_descartar(c: Calidad, limites: LimitesCalidad) -> bool:
    """¿Se ve tan bien que no parecerse a nadie significa algo?"""
    return (
        c.suficiente
        and c.ancho_px >= limites.ancho_para_descartar_px
        and c.nitidez >= limites.nitidez_para_descartar
    )


def _coma(valor: float, decimales: int = 0) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def medir(bgr: np.ndarray, alineado: np.ndarray, d: Deteccion, limites: LimitesCalidad) -> Calidad:
    """«alineado» es el recorte de 112 × 112 que recibirá SFace."""
    alto, ancho = bgr.shape[:2]
    gris = cv2.cvtColor(alineado, cv2.COLOR_BGR2GRAY)
    centro = gris[16:96, 16:96]  # sin fondo ni pelo
    # Varianza del laplaciano: cuánto detalle fino hay. Baja si está borroso o ampliado.
    nitidez = float(cv2.Laplacian(centro, cv2.CV_64F).var())
    brillo, contraste = float(centro.mean()), float(centro.std())

    ojo_d, ojo_i, nariz, boca_d, boca_i = (np.array(p) for p in d.puntos)
    ojos = ojo_i - ojo_d
    entre_ojos = max(float(np.linalg.norm(ojos)), 1e-6)
    eje = ojos / entre_ojos
    medio = (ojo_d + ojo_i + boca_d + boca_i) / 4
    giro = abs(float((nariz - medio) @ eje)) / entre_ojos * 2
    inclinacion = abs(math.degrees(math.atan2(ojos[1], ojos[0])))

    dentro = min(d.x + d.ancho, ancho) - max(d.x, 0), min(d.y + d.alto, alto) - max(d.y, 0)
    visible = max(dentro[0], 0) * max(dentro[1], 0) / max(d.ancho * d.alto, 1e-6)

    u, motivos = limites, []
    if d.ancho < u.ancho_minimo_px:
        motivos.append(f"Muy pequeño: {_coma(d.ancho)} px, mínimo {_coma(u.ancho_minimo_px)}")
    if nitidez < u.nitidez_minima:
        motivos.append(f"Borroso: nitidez {_coma(nitidez)}, mínimo {_coma(u.nitidez_minima)}")
    if brillo < u.brillo_minimo:
        motivos.append(f"Poca luz: brillo {_coma(brillo)}, mínimo {_coma(u.brillo_minimo)}")
    if brillo > u.brillo_maximo:
        motivos.append(f"Demasiada luz: brillo {_coma(brillo)}, máximo {_coma(u.brillo_maximo)}")
    if contraste < u.contraste_minimo:
        motivos.append(f"Poco contraste: {_coma(contraste)}, mínimo {_coma(u.contraste_minimo)}")
    if giro > u.giro_maximo:
        motivos.append(f"Girado: {_coma(giro, 2)}, máximo {_coma(u.giro_maximo, 2)}")
    if inclinacion > u.inclinacion_maxima:
        motivos.append(f"Inclinado: {_coma(inclinacion)}°, máximo {_coma(u.inclinacion_maxima)}°")
    if visible < 0.9:
        motivos.append("Cortado por el borde de la imagen")
    # No hay un detector de oclusiones: la confianza baja cuando algo tapa la cara.
    if d.confianza < u.confianza_minima:
        motivos.append(
            f"Tapado o dudoso: confianza {_coma(d.confianza, 2)}, "
            f"mínimo {_coma(u.confianza_minima, 2)}"
        )
    return Calidad(
        ancho_px=round(d.ancho, 1),
        nitidez=round(nitidez, 1),
        brillo=round(brillo, 1),
        contraste=round(contraste, 1),
        giro=round(giro, 2),
        inclinacion=round(inclinacion, 1),
        confianza=round(d.confianza, 3),
        motivos=tuple(motivos),
    )
