"""Lo que enseña «Cómo funciona» debe ser lo que de verdad ocurrió."""

import base64

import cv2
import numpy as np
import pytest

from vision_app.experimental.contratos import Deteccion
from vision_app.experimental.leccion import (
    LADO_RECORTE,
    PLANTILLA,
    describir_leccion,
    observar,
    parecido,
    semejanza,
)
from vision_app.experimental.seguimiento import Trayectoria


class Galeria:
    def __init__(self, vectores=None):
        self._vectores = vectores or {}

    def vectores(self):
        return self._vectores

    def alias(self, id):
        return f"Persona {id}"


def unitario(*valores):
    v = np.zeros(128, np.float32)
    v[: len(valores)] = valores
    return v / np.linalg.norm(v)


def rostro(vector=None):
    puntos = tuple((float(x * 2 + 300), float(y * 2 + 200)) for x, y in PLANTILLA)
    d = Deteccion(300, 200, 200, 240, 0.9, puntos)
    imagen = np.random.default_rng(1).integers(0, 255, (720, 1280, 3), np.uint8)
    r = Trayectoria(3, d, 0.0, 0.0)
    r.observacion = observar(imagen, d, np.zeros((112, 112, 3), np.uint8), 10.0)
    if vector is not None:
        r.observacion = type(r.observacion)(
            **{c: getattr(r.observacion, c) for c in ("instante", "recorte", "puntos", "alineado")},
            vector=vector,
            parecido_previo=None,
        )
    return r


@pytest.mark.parametrize(("grados", "escala"), [(0, 1), (25, 0.5), (-40, 2.3)])
def test_recupera_un_giro_y_una_escala_conocidos(grados, escala):
    a, b = escala * np.cos(np.radians(grados)), escala * np.sin(np.radians(grados))
    m = np.array([(a, -b, 12), (b, a, -7)])
    llevados = PLANTILLA @ m[:, :2].T + m[:, 2]
    assert np.allclose(semejanza(PLANTILLA, llevados), m)


def test_la_plantilla_es_la_de_opencv():
    """Alinear con nuestra matriz da la misma imagen que «alignCrop», sin cargar el modelo real."""
    from pathlib import Path

    modelo = Path("../../modelos/experimental/face_recognition_sface_2021dec.onnx")
    if not modelo.exists():
        pytest.skip("Falta el modelo SFace.")
    red = cv2.FaceRecognizerSF.create(str(modelo), "")
    imagen = cv2.GaussianBlur(
        np.random.default_rng(2).integers(0, 255, (400, 400, 3), np.uint8), (0, 0), 6
    )
    angulo = np.radians(18)
    giro = np.array([(np.cos(angulo), -np.sin(angulo)), (np.sin(angulo), np.cos(angulo))])
    puntos = (PLANTILLA - 56) * 1.7 @ giro.T + 200
    d = Deteccion(100, 100, 190, 200, 0.9, tuple(map(tuple, puntos)))
    esperado = red.alignCrop(imagen, d.fila()).astype(int)
    propio = cv2.warpAffine(imagen, semejanza(puntos, PLANTILLA), (112, 112)).astype(int)
    assert np.abs(esperado - propio).mean() < 1


def test_el_recorte_y_sus_puntos_se_corresponden():
    o = describir_leccion(rostro(), Galeria(), None, 12.5)["observacion"]
    assert o["hace_s"] == 2.5
    assert o["vector"] is None
    assert abs(o["giro"]) < 0.1
    imagen = cv2.imdecode(np.frombuffer(base64.b64decode(o["recorte"]), np.uint8), 1)
    assert imagen.shape == (LADO_RECORTE, LADO_RECORTE, 3)
    m = np.array(o["matriz"])
    llevados = np.array(o["puntos"]) @ m[:, :2].T + m[:, 2]
    assert np.abs(llevados - PLANTILLA).max() < 0.2


def test_sin_observacion_no_se_inventa_nada():
    r = rostro()
    r.observacion = None
    assert describir_leccion(r, Galeria(), None, 1.0) == {"id": 3, "observacion": None}


def test_el_puntaje_es_el_mismo_que_decide():
    from vision_app.experimental.identidad import comparar

    vector = unitario(1, 0.2)
    galeria = {
        1: np.stack([unitario(1), unitario(1, 1), unitario(0, 1), unitario(1, -0.3)]),
        2: np.stack([unitario(0, 0, 1)]),
    }
    d = describir_leccion(rostro(vector), Galeria(galeria), None, 11.0)
    c = comparar(vector, galeria)
    assert d["personas"][0]["id"] == c.persona == 1
    assert d["personas"][0]["similitud"] == pytest.approx(c.similitud, abs=1e-3)
    ref = d["referencia"]
    assert ref["similitudes"][ref["mejor"]] == max(ref["similitudes"])
    assert np.dot(ref["vector"], d["observacion"]["vector"]) == pytest.approx(
        ref["similitudes"][ref["mejor"]], abs=2e-3
    )
    # Se puede elegir a otra persona, aunque se parezca menos.
    assert (
        describir_leccion(rostro(vector), Galeria(galeria), 2, 11.0)["referencia"]["persona"] == 2
    )


def test_parecido_entre_observaciones():
    assert parecido(unitario(1), None) is None
    assert parecido(unitario(1), rostro(unitario(1)).observacion) == pytest.approx(1)
