"""Lo que se ve en la piel del rostro y los puntos no dicen: la lengua, los dientes y las arrugas.

El modelo sitúa las cejas y los labios, pero no sabe si la frente se arruga ni si asoma la
lengua. Aquí se mira el color y la textura de unas zonas pequeñas, comparadas con las mejillas
de la misma imagen, para que no influyan la luz ni el tono de la piel. Sin IA.

Son medidas toscas. No deciden nada por sí solas: sirven para aprender los estados que enseña
cada persona, comparándola consigo misma (aprendizaje.py).
"""

import cv2
import numpy as np

from ..contratos import Rostro

LABIO_POR_DENTRO = (78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308)
LABIO_POR_DENTRO += (324, 318, 402, 317, 14, 87, 178, 88, 95)
MEJILLAS = (50, 280)
ANCHO_MINIMO_PX = 40  # una cara menor no tiene detalle suficiente
NINGUNA = {"lengua": 0.0, "dientes_claros": 0.0, "entrecejo": 0.0, "frente": 0.0}


def _limitar(valor: float) -> float:
    return round(float(np.clip(valor, -1.0, 1.0)), 4)


def medir_apariencia(rgb: np.ndarray, rostro: Rostro) -> dict[str, float]:
    alto, ancho = rgb.shape[:2]
    p = np.array([(q.x * ancho, q.y * alto) for q in rostro.puntos])
    cara = float(np.linalg.norm(p[234] - p[454]))
    if cara < ANCHO_MINIMO_PX:
        return dict(NINGUNA)
    margen = cara * 0.1
    x0, y0 = np.maximum(p.min(0) - margen, 0).astype(int)
    x1, y1 = (p.max(0) + margen).astype(int)
    recorte = rgb[y0:y1, x0:x1]
    if min(recorte.shape[:2]) < 2:
        return dict(NINGUNA)
    p = p - (x0, y0)
    lab = cv2.cvtColor(recorte, cv2.COLOR_RGB2LAB).astype(np.float32)
    luz, rojo = lab[..., 0], lab[..., 1]
    suave = cv2.GaussianBlur(luz, (3, 3), 0)
    vertical = np.abs(cv2.Sobel(suave, cv2.CV_32F, 1, 0))  # surcos verticales
    horizontal = np.abs(cv2.Sobel(suave, cv2.CV_32F, 0, 1))

    def zona(poligono: np.ndarray) -> np.ndarray:
        mascara = np.zeros(luz.shape, np.uint8)
        cv2.fillPoly(mascara, [np.round(poligono).astype(np.int32)], 1)
        return mascara.astype(bool)

    def media(canal: np.ndarray, donde: np.ndarray, si_vacia: float) -> float:
        return float(canal[donde].mean()) if donde.any() else si_vacia

    def cuadro(centro: np.ndarray, lado: float) -> np.ndarray:
        return centro + np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * lado / 2

    piel = zona(cuadro(p[MEJILLAS[0]], cara * 0.12)) | zona(cuadro(p[MEJILLAS[1]], cara * 0.12))
    luz_piel, rojo_piel = media(luz, piel, 128.0), media(rojo, piel, 128.0)

    # La lengua fuera tapa el labio inferior y parte del mentón.
    bajo = p[17] + (p[152] - p[17]) * 0.35
    medio_ancho = (p[291] - p[61]) * 0.22
    lengua = zona(
        np.array([p[17] - medio_ancho, p[17] + medio_ancho, bajo + medio_ancho, bajo - medio_ancho])
    )
    boca = zona(p[list(LABIO_POR_DENTRO)])
    abertura = np.linalg.norm(p[13] - p[14]) / cara
    hueco = min(abertura / 0.08, 1.0)  # con la boca cerrada no hay dientes que ver

    entrecejo = zona(np.array([p[107], p[336], p[285], p[168], p[55]]))
    cejas = (p[105] + p[334]) / 2
    centro_frente = cejas + (p[10] - cejas) * 0.45
    lateral = (p[334] - p[105]) * 0.5
    subida = (p[10] - cejas) * 0.25
    frente = zona(
        np.array(
            [
                centro_frente - lateral - subida,
                centro_frente + lateral - subida,
                centro_frente + lateral + subida,
                centro_frente - lateral + subida,
            ]
        )
    )

    def surcos(canal: np.ndarray, donde: np.ndarray) -> float:
        lisa = media(canal, piel, 0.0)
        return (media(canal, donde, lisa) - lisa) / max(luz_piel, 30.0) * 2

    return {
        "lengua": _limitar((media(rojo, lengua, rojo_piel) - rojo_piel) / 25),
        "dientes_claros": _limitar(hueco * (media(luz, boca, luz_piel) - luz_piel) / 100),
        "entrecejo": _limitar(surcos(vertical, entrecejo)),
        "frente": _limitar(surcos(horizontal, frente)),
    }
