"""Compara ventanas de estabilización: cuánto parpadeo quitan y cuánto retraso añaden.

Experimento de la Fase 9. Usa las mismas imágenes que el de la fase 8 y se ejecuta igual:

    .venv/bin/python ../../experimentos/fase9/medir_estabilizacion.py RUTA/rps_data_sample

Cada secuencia dura dos segundos a 30 FPS: uno con un puño y otro con la mano abierta. En
cada imagen se añaden temblor, cambios de brillo y ruido, y se analiza con el modelo real.
La mano está quieta salvo en el cambio, así que cualquier otra variación es parpadeo.
"""

import itertools
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, ".")
from vision_app.analisis.analizador import Analizador
from vision_app.analisis.mediapipe_manos import ManosMediaPipe
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion, Rastreador, _situar
from vision_app.contratos import Fotograma

FPS, SEGUNDO = 30, 30
VENTANAS_MS = (0, 100, 200, 300, 500, 800)
SECUENCIAS = 12
LARGOS = slice(1, 5)  # sin el pulgar, que tiene más dudas


def perturbar(imagen, azar):
    alto, ancho = imagen.shape[:2]
    m = cv2.getRotationMatrix2D((ancho / 2, alto / 2), azar.normal(0, 4), 1 + azar.normal(0, 0.03))
    m[:, 2] += azar.normal(0, 7, 2)
    movida = cv2.warpAffine(imagen, m, (ancho, alto), borderMode=cv2.BORDER_REPLICATE)
    ruido = azar.normal(azar.normal(0, 12), 22, movida.shape)
    return np.clip(movida + ruido, 0, 255).astype(np.uint8)


def crear_analizador():
    modelo = Path("../../modelos/hand_landmarker.task")
    return Analizador(lambda: ManosMediaPipe(modelo), Rastreador(Ajustes(), Fluctuacion()))


def analizar(analizador, imagen, i):
    alto, ancho = imagen.shape[:2]
    jpeg = cv2.imencode(".jpg", imagen)[1].tobytes()
    return analizador.analizar(Fotograma(i + 1, i / FPS, jpeg, ancho, alto)).manos[:1]


def alinear(abierta, puno):
    """Mueve y escala la mano abierta para que su palma coincida con la del puño.

    Sin esto parecerían dos manos distintas, y el cambio de una a otra no se estabiliza.
    """
    lugares = []
    for imagen in (abierta, puno):
        a = crear_analizador()
        manos = analizar(a, imagen, 0)
        a.cerrar()
        if not manos:
            return None
        lugares.append(_situar(manos[0], *imagen.shape[1::-1]))
    (centro_a, palma_a), (centro_p, palma_p) = lugares
    m = cv2.getRotationMatrix2D(centro_a, 0, palma_p / palma_a)
    m[:, 2] += np.subtract(centro_p, centro_a)
    return cv2.warpAffine(abierta, m, puno.shape[1::-1], borderMode=cv2.BORDER_REPLICATE)


def habitual(estados, dedo):
    """Estado más frecuente de un dedo en un tramo, o None si no se vio la mano."""
    vistos = Counter(e[dedo] for e in estados if e)
    return vistos.most_common(1)[0][0] if vistos else None


def reproducir(detector_real, ventana_ms):
    """Repite la estabilización sobre manos ya analizadas, sin volver a usar el modelo."""
    rastreador = Rastreador(Ajustes(ventana_ms=ventana_ms), Fluctuacion())
    for i, (manos, ancho, alto) in enumerate(detector_real):
        manos = rastreador.seguir(manos, ancho, alto, i / FPS)
        yield list(manos[0].seguimiento.estados.values())[LARGOS] if manos else None


def main() -> None:
    carpeta = Path(sys.argv[1])
    punos = sorted(carpeta.glob("rock/*"))[::10][:SECUENCIAS]
    abiertas = sorted(carpeta.glob("paper/*"))[::10][:SECUENCIAS]
    azar = np.random.default_rng(7)
    analizadas = []
    for ruta_puno, ruta_abierta in zip(punos, abiertas, strict=True):
        # Un borde amplio evita que la mano abierta se salga de la imagen.
        puno = cv2.copyMakeBorder(
            cv2.imread(str(ruta_puno)), 200, 200, 200, 200, cv2.BORDER_REPLICATE
        )
        abierta = alinear(cv2.imread(str(ruta_abierta)), puno)
        if abierta is None:
            continue
        a = crear_analizador()
        secuencia = []
        for i in range(2 * SEGUNDO):
            imagen = perturbar(puno if i < SEGUNDO else abierta, azar)
            secuencia.append((analizar(a, imagen, i), *imagen.shape[1::-1]))
        a.cerrar()
        analizadas.append(secuencia)
    print(f"{len(analizadas)} secuencias")

    print("Ventana | cambios por segundo con la mano quieta | retraso tras un cambio real")
    sin_estabilizar = [list(reproducir(secuencia, 0)) for secuencia in analizadas]
    for ventana in VENTANAS_MS:
        cambios, segundos, retrasos = 0, 0.0, []
        for secuencia, crudos in zip(analizadas, sin_estabilizar, strict=True):
            estados = list(reproducir(secuencia, ventana))
            for tramo in (estados[8:SEGUNDO], estados[SEGUNDO + 27 :]):  # sin la transición
                for antes, ahora in itertools.pairwise(tramo):
                    if antes and ahora:
                        cambios += sum(x is not y for x, y in zip(antes, ahora, strict=True))
                        segundos += 1 / FPS
            for dedo in range(4):
                antes = habitual(crudos[SEGUNDO - 15 : SEGUNDO], dedo)
                final = habitual(crudos[-15:], dedo)
                if antes is None or final is None or antes is final:
                    continue
                llegadas = [
                    next((i for i, e in enumerate(lista[SEGUNDO:]) if e and e[dedo] is final), None)
                    for lista in (crudos, estados)
                ]
                if None not in llegadas:
                    retrasos.append((llegadas[1] - llegadas[0]) / FPS * 1000)
        print(
            f"{ventana:4d} ms | {cambios / segundos:5.2f} | "
            f"mediana {np.median(retrasos):.0f} ms, p95 {np.percentile(retrasos, 95):.0f} ms "
            f"({len(retrasos)} dedos)"
        )


if __name__ == "__main__":
    main()
