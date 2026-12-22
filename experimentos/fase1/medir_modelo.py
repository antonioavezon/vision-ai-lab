"""Mide cuánto tarda MediaPipe en analizar un fotograma en este equipo.

Experimento de la Fase 1: no forma parte de la aplicación.

La imagen se coloca sobre un lienzo de 1280x720 y se desplaza un poco en cada
fotograma, para imitar una mano en movimiento. Así todas las configuraciones
reciben exactamente la misma entrada y se pueden comparar.

Ejemplo:
    python medir_modelo.py --modelo hand_landmarker.task --imagen manos.jpg --hilos 4
"""

import argparse
import time

import cv2
import mediapipe as mp
import numpy as np
import psutil
from mediapipe.tasks.python import BaseOptions, vision

ANCHO, ALTO = 1280, 720
CALENTAMIENTO = 20  # primeros fotogramas: más lentos, no se cuentan


def crear_lienzo(ruta):
    """Devuelve un lienzo de 720p con la imagen centrada."""
    imagen = cv2.imread(ruta)
    if imagen is None:
        raise SystemExit(f"No se pudo leer la imagen: {ruta}")
    escala = min(ALTO / imagen.shape[0], ANCHO / imagen.shape[1])
    imagen = cv2.resize(imagen, None, fx=escala, fy=escala)
    alto, ancho = imagen.shape[:2]
    lienzo = np.full((ALTO, ANCHO, 3), 90, np.uint8)
    y, x = (ALTO - alto) // 2, (ANCHO - ancho) // 2
    lienzo[y : y + alto, x : x + ancho] = imagen
    return lienzo


def main():
    p = argparse.ArgumentParser(description="Mide la latencia de MediaPipe")
    p.add_argument("--modelo", required=True)
    p.add_argument("--imagen", required=True)
    p.add_argument("--hilos", type=int, default=4)
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--sin-seguimiento", action="store_true", help="modo IMAGE")
    p.add_argument("--fotogramas", type=int, default=150)
    a = p.parse_args()

    delegado = BaseOptions.Delegate.GPU if a.gpu else BaseOptions.Delegate.CPU
    modo = vision.RunningMode.IMAGE if a.sin_seguimiento else vision.RunningMode.VIDEO
    opciones = vision.HandLandmarkerOptions(
        base_options=BaseOptions(
            model_asset_path=a.modelo, delegate=delegado, cpu_num_threads=a.hilos
        ),
        running_mode=modo,
        num_hands=2,
    )
    lienzo = crear_lienzo(a.imagen)
    proceso = psutil.Process()
    latencias, manos, cpu = [], 0, 0.0

    with vision.HandLandmarker.create_from_options(opciones) as detector:
        for i in range(a.fotogramas + CALENTAMIENTO):
            movido = np.roll(lienzo, int(40 * np.sin(i / 8)), axis=1)
            # OpenCV trabaja en BGR y MediaPipe espera RGB.
            rgb = cv2.cvtColor(movido, cv2.COLOR_BGR2RGB)
            imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

            cpu_antes = sum(proceso.cpu_times()[:2])
            inicio = time.perf_counter()
            if a.sin_seguimiento:
                resultado = detector.detect(imagen)
            else:
                resultado = detector.detect_for_video(imagen, i * 33)
            duracion = time.perf_counter() - inicio
            if i >= CALENTAMIENTO:
                latencias.append(duracion * 1000)
                cpu += sum(proceso.cpu_times()[:2]) - cpu_antes
                manos += len(resultado.hand_landmarks)

    p50, p95 = np.percentile(latencias, [50, 95])
    print(f"Mediana (p50): {p50:.2f} ms | p95: {p95:.2f} ms | máximo: {max(latencias):.2f} ms")
    print(f"CPU por fotograma: {cpu / a.fotogramas * 1000:.1f} ms")
    print(f"Manos por fotograma: {manos / a.fotogramas:.2f}")


if __name__ == "__main__":
    main()
