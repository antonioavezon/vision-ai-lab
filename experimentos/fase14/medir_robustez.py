"""Mide cómo empeora el reconocimiento con poca luz, movimiento, recortes y dedos tapados.

Experimento de la Fase 14. Usa las mismas imágenes que el de la fase 8 y se ejecuta igual:

    .venv/bin/python ../../experimentos/fase14/medir_robustez.py RUTA/rps_data_sample

Las degradaciones son simuladas: orientan sobre los límites, pero no equivalen a probar con
una cámara a oscuras o una mano real en movimiento.
"""

import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, ".")
from vision_app.analisis.analizador import Analizador
from vision_app.analisis.mediapipe_manos import ManosMediaPipe
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion, Rastreador
from vision_app.contratos import Dedo, EstadoDedo, Fotograma

EXTENDIDOS = {"rock": set(), "paper": set(Dedo), "scissors": {Dedo.INDICE, Dedo.MEDIO}}
UNA_DE_CADA = 6
MODELO = Path("../../modelos/hand_landmarker.task")
AZAR = np.random.default_rng(14)


def oscurecer(factor):
    """Reduce la luz y añade el ruido propio de una cámara a oscuras."""

    def aplicar(imagen, _caja):
        ruido = AZAR.normal(0, 6, imagen.shape)
        return np.clip(imagen * factor + ruido, 0, 255).astype(np.uint8)

    return aplicar


def mover(pixeles):
    def aplicar(imagen, _caja):
        nucleo = np.zeros((pixeles, pixeles), np.float32)
        nucleo[pixeles // 2] = 1 / pixeles
        return cv2.filter2D(imagen, -1, nucleo)

    return aplicar


def cortar(fraccion):
    """La mano sale por la derecha de la imagen en la proporción indicada."""

    def aplicar(imagen, caja):
        x0, _, x1, _ = caja
        return imagen[:, : max(int(x1 - (x1 - x0) * fraccion), 40)].copy()

    return aplicar


def tapar(fraccion):
    """Cubre con un rectángulo liso la parte superior de la mano."""

    def aplicar(imagen, caja):
        x0, y0, x1, y1 = map(int, caja)
        tapada = imagen.copy()
        tapada[y0 : int(y0 + (y1 - y0) * fraccion), x0:x1] = (90, 110, 120)
        return tapada

    return aplicar


CONDICIONES = {
    "Sin degradar": lambda imagen, _caja: imagen,
    "Luz al 50 %": oscurecer(0.5),
    "Luz al 25 %": oscurecer(0.25),
    "Luz al 12 %": oscurecer(0.12),
    "Luz al 6 %": oscurecer(0.06),
    "Movimiento de 15 px": mover(15),
    "Movimiento de 35 px": mover(35),
    "Movimiento de 70 px": mover(70),
    "Mano cortada un 20 %": cortar(0.2),
    "Mano cortada un 40 %": cortar(0.4),
    "Mano tapada un 25 %": tapar(0.25),
    "Mano tapada un 45 %": tapar(0.45),
}


def encuadrar(imagen):
    """Coloca la foto en un cuadro de 1280x720, como el que entrega la cámara."""
    escala = 620 / max(imagen.shape[:2])
    foto = cv2.resize(imagen, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
    alto, ancho = foto.shape[:2]
    arriba, izquierda = (720 - alto) // 2, (1280 - ancho) // 2
    return cv2.copyMakeBorder(
        foto,
        arriba,
        720 - alto - arriba,
        izquierda,
        1280 - ancho - izquierda,
        cv2.BORDER_REPLICATE,
    )


def analizar(imagen):
    alto, ancho = imagen.shape[:2]
    jpeg = cv2.imencode(".jpg", imagen)[1].tobytes()
    a = Analizador(lambda: ManosMediaPipe(MODELO), Rastreador(Ajustes(), Fluctuacion()))
    try:
        manos = a.analizar(Fotograma(1, 0.0, jpeg, ancho, alto)).manos
    finally:
        a.cerrar()
    return manos[0] if manos else None


def main() -> None:
    carpeta = Path(sys.argv[1])
    casos = []
    for clase, extendidos in EXTENDIDOS.items():
        for ruta in sorted(carpeta.glob(f"{clase}/*"))[::UNA_DE_CADA]:
            imagen = encuadrar(cv2.imread(str(ruta)))
            if (mano := analizar(imagen)) is None:
                continue  # se mide cuánto empeora, así que se parte de manos que sí se ven
            alto, ancho = imagen.shape[:2]
            r = mano.recuadro
            caja = (r.x0 * ancho, r.y0 * alto, r.x1 * ancho, r.y1 * alto)
            casos.append((imagen, caja, extendidos))

    print(f"{len(casos)} manos. Dedos largos, sobre las manos detectadas.")
    print(f"{'Condición':22s} | detectadas | exactos | dudas | al revés")
    for nombre, degradar in CONDICIONES.items():
        detectadas = exactos = dudas = graves = 0
        for imagen, caja, extendidos in casos:
            mano = analizar(degradar(imagen, caja))
            if mano is None:
                continue
            detectadas += 1
            for dedo in list(Dedo)[1:]:
                esperado = EstadoDedo.EXTENDIDO if dedo in extendidos else EstadoDedo.DOBLADO
                obtenido = mano.dedos[dedo].estado
                if obtenido is esperado:
                    exactos += 1
                elif obtenido in (EstadoDedo.EXTENDIDO, EstadoDedo.DOBLADO):
                    graves += 1
                else:
                    dudas += 1
        total = max(exactos + dudas + graves, 1)
        print(
            f"{nombre:22s} | {detectadas / len(casos):9.0%}  | {exactos / total:6.1%} | "
            f"{dudas / total:5.1%} | {graves / total:5.1%}"
        )


if __name__ == "__main__":
    main()
