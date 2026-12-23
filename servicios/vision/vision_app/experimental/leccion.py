"""Reúne lo que se calculó con un rostro para enseñarlo en «Cómo funciona».

No añade cálculos al reconocimiento: solo conserva, en memoria y mientras alguien mira la
lección, lo que normalmente se descarta. El recorte y los 128 números son datos biométricos.
"""

import base64
import math

import cv2
import numpy as np

from .contratos import Deteccion
from .galeria import Galeria
from .identidad import MEJORES
from .seguimiento import Observacion, Trayectoria

LADO_RECORTE = 224
MARGEN = 0.6  # alrededor de la cara, para que quepa al girarla
# Dónde quedan ojos, nariz y comisuras en la imagen de 112 × 112. Es la plantilla que usa
# «alignCrop» de OpenCV; una prueba comprueba que coincide.
PLANTILLA = np.array(
    [
        (38.2946, 51.6963),
        (73.5318, 51.5014),
        (56.0252, 71.7366),
        (41.5493, 92.3655),
        (70.7299, 92.2041),
    ]
)


def semejanza(origen: np.ndarray, destino: np.ndarray) -> np.ndarray:
    """Giro, escala y traslado que mejor llevan unos puntos a otros, por mínimos cuadrados.

    Devuelve la matriz [[a, -b, tx], [b, a, ty]]. La cara no se deforma: conserva sus
    proporciones, y por eso los cinco puntos no caen exactamente en su sitio.
    """
    filas, valores = [], []
    for (x, y), (u, v) in zip(origen, destino, strict=True):
        filas += [(x, -y, 1, 0), (y, x, 0, 1)]
        valores += [u, v]
    a, b, tx, ty = np.linalg.lstsq(np.array(filas, float), np.array(valores, float))[0]
    return np.array([(a, -b, tx), (b, a, ty)])


def observar(bgr: np.ndarray, d: Deteccion, alineado: np.ndarray, instante: float) -> Observacion:
    """Guarda un cuadrado alrededor de la cara, tal como estaba antes de alinearla."""
    lado = max(d.ancho, d.alto) * (1 + 2 * MARGEN)
    cx, cy = d.centro
    e = LADO_RECORTE / lado
    al_recorte = np.array([(e, 0, LADO_RECORTE / 2 - cx * e), (0, e, LADO_RECORTE / 2 - cy * e)])
    recorte = cv2.warpAffine(bgr, al_recorte, (LADO_RECORTE, LADO_RECORTE), flags=cv2.INTER_AREA)
    puntos = tuple(
        (float(x * e + al_recorte[0, 2]), float(y * e + al_recorte[1, 2])) for x, y in d.puntos
    )
    return Observacion(instante, recorte, puntos, alineado.copy(), None, None)


def parecido(vector: np.ndarray, previa: Observacion | None) -> float | None:
    if previa is None or previa.vector is None:
        return None
    return float(vector @ previa.vector)


def _png(imagen: np.ndarray) -> str:
    return base64.b64encode(cv2.imencode(".png", imagen)[1]).decode()


def _numeros(vector: np.ndarray) -> list[float]:
    return [round(float(v), 4) for v in vector]


def describir_leccion(r: Trayectoria, galeria: Galeria, persona: int | None, ahora: float) -> dict:
    o = r.observacion
    if o is None:
        return {"id": r.id, "observacion": None}
    m = semejanza(np.array(o.puntos), PLANTILLA)
    respuesta = {
        "id": r.id,
        "observacion": {
            "hace_s": round(ahora - o.instante, 1),
            "recorte": _png(o.recorte),
            "puntos": [[round(v, 1) for v in p] for p in o.puntos],
            "alineado": _png(o.alineado),
            "matriz": [[round(float(v), 4) for v in fila] for fila in m],
            "giro": round(math.degrees(math.atan2(m[1, 0], m[0, 0])), 1),
            "escala": round(float(math.hypot(m[0, 0], m[1, 0])), 3),
            "vector": None if o.vector is None else _numeros(o.vector),
            "parecido_previo": o.parecido_previo and round(o.parecido_previo, 3),
        },
        "plantilla": PLANTILLA.tolist(),
        "personas": [],
        "referencia": None,
    }
    vectores = galeria.vectores()
    if o.vector is None or not vectores:
        return respuesta
    parecidos = {p: referencias @ o.vector for p, referencias in vectores.items()}
    puntajes = {p: float(np.sort(s)[-MEJORES:].mean()) for p, s in parecidos.items()}
    respuesta["personas"] = [
        {"id": p, "alias": galeria.alias(p), "similitud": round(puntajes[p], 3)}
        for p in sorted(puntajes, key=puntajes.get, reverse=True)
    ]
    elegida = persona if persona in vectores else respuesta["personas"][0]["id"]
    similitudes = parecidos[elegida]
    mejor = int(np.argmax(similitudes))
    respuesta["referencia"] = {
        "persona": elegida,
        "alias": galeria.alias(elegida),
        "similitud": round(puntajes[elegida], 3),
        "similitudes": [round(float(s), 3) for s in similitudes],
        "promediadas": MEJORES,
        "mejor": mejor,
        "vector": _numeros(vectores[elegida][mejor]),
    }
    return respuesta
