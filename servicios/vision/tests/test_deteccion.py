"""Detección con el modelo real y fotografías oficiales de MediaPipe."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from vision_app.analisis.analizador import Analizador
from vision_app.analisis.geometria import recuadro
from vision_app.analisis.mediapipe_manos import ManosMediaPipe
from vision_app.analisis.preproceso import ImagenDanada, descomprimir
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion, Rastreador
from vision_app.contratos import Fotograma, Lado, Mano, Punto

MODELOS = Path(__file__).resolve().parents[3] / "modelos"
IZQUIERDA, DERECHA = Lado.IZQUIERDA, Lado.DERECHA


def foto(nombre):
    imagen = cv2.imread(str(MODELOS / "pruebas" / nombre))
    assert imagen is not None, f"Falta {nombre}: ejecuta scripts/descargar_modelos.sh"
    return imagen


def analizar(imagen, veces=1):
    """Recorre las mismas etapas que la aplicación, desde el JPEG."""
    jpeg = cv2.imencode(".jpg", imagen, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()
    alto, ancho = imagen.shape[:2]
    modelo = MODELOS / "hand_landmarker.task"
    a = Analizador(lambda: ManosMediaPipe(modelo), Rastreador(Ajustes(), Fluctuacion()))
    try:
        for i in range(veces):
            resultado = a.analizar(Fotograma(i + 1, i / 30, jpeg, ancho, alto))
    finally:
        a.cerrar()
    return resultado


@pytest.mark.parametrize(
    ("nombre", "lados"),
    [
        ("manos_izquierdas.jpg", [IZQUIERDA, IZQUIERDA]),
        ("manos_derechas.jpg", [DERECHA, DERECHA]),
        ("dos_manos.jpg", [DERECHA, IZQUIERDA]),  # ambas manos, junto al rostro
        ("rostro_y_mano.jpg", [DERECHA]),
    ],
)
@pytest.mark.parametrize("veces", [1, 10])  # la primera imagen y con seguimiento
def test_cantidad_y_lado(nombre, lados, veces):
    manos = analizar(foto(nombre), veces).manos
    assert sorted(m.mano.lado for m in manos) == sorted(lados)


def test_un_rostro_sin_manos_no_produce_manos():
    retrato = foto("retrato.jpg")
    solo_rostro = retrato[: retrato.shape[0] // 2]  # las manos están en la mitad inferior
    assert analizar(solo_rostro, 10).manos == ()


@pytest.mark.parametrize("brillo", [0, 90, 255])
def test_una_imagen_lisa_no_produce_manos(brillo):
    assert analizar(np.full((720, 1280, 3), brillo, np.uint8), 5).manos == ()


def test_ruido_no_produce_manos():
    ruido = np.random.default_rng(1).integers(0, 256, (720, 1280, 3), np.uint8)
    assert analizar(ruido, 5).manos == ()


def test_espejar_la_imagen_invierte_los_lados():
    """Motivo por el que el servicio nunca debe analizar la imagen espejada."""
    manos = analizar(cv2.flip(foto("manos_izquierdas.jpg"), 1)).manos
    assert [m.mano.lado for m in manos] == [DERECHA, DERECHA]


def test_el_recuadro_rodea_cada_mano():
    """En la foto, la mano derecha está arriba y la izquierda abajo."""
    cajas = {m.mano.lado: m.recuadro for m in analizar(foto("dos_manos.jpg")).manos}
    derecha, izquierda = cajas[DERECHA], cajas[IZQUIERDA]
    assert derecha.y1 < izquierda.y0
    # Comparado con las posiciones medidas a ojo sobre la foto de 640x960.
    assert (derecha.x1 * 640, derecha.y0 * 960) == pytest.approx((478, 320), abs=25)
    assert (izquierda.x0 * 640, izquierda.y1 * 960) == pytest.approx((0, 768), abs=25)


def test_el_recuadro_no_sale_de_la_imagen():
    puntos = tuple(Punto(-0.2 + i * 0.07, 0.5 + i * 0.01, 0) for i in range(21))
    caja = recuadro(Mano(DERECHA, 0.9, puntos, puntos))
    assert (caja.x0, caja.x1) == (0.0, 1.0)
    assert 0 < caja.y0 < 0.5


def test_los_colores_llegan_en_orden_rgb():
    azul_en_bgr = np.full((16, 16, 3), (255, 0, 0), np.uint8)
    jpeg = cv2.imencode(".jpg", azul_en_bgr)[1].tobytes()
    rojo, _, azul = descomprimir(jpeg)[8, 8]
    assert azul > 240
    assert rojo < 15


def test_un_jpeg_danado_se_distingue():
    with pytest.raises(ImagenDanada):
        descomprimir(b"\xff\xd8 esto no es una imagen")


def test_mide_cada_etapa():
    a = analizar(foto("dos_manos.jpg"), 3)
    assert a.preproceso_ms > 0
    assert a.inferencia_ms > 0
    assert a.calculo_ms > 0
