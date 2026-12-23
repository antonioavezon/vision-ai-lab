"""Compara las estrategias de detección con los mismos fotogramas y posiciones conocidas.

Las escenas son COMPUESTAS: rostros reales de LFW pegados a un tamaño exacto sobre un fondo de
1920 × 1080, con ruido y compresión. Sirven para comparar estrategias entre sí, no para saber
qué pasará en una habitación.

Uso, desde servicios/vision (ESCENAS por tamaño; 12 tarda cerca de un minuto):
    PYTHONPATH=. .venv/bin/python ../../experimentos/poc_rostros/medir_deteccion.py LFW [ESCENAS] [HILOS]
"""

import sys
import time
from pathlib import Path

import cv2
import numpy as np

from vision_app.analisis.mediapipe_rostro import RostroMediaPipe
from vision_app.analisis.preproceso import preparar
from vision_app.experimental.contratos import Deteccion, Estrategia
from vision_app.experimental.estrategias import buscar
from vision_app.experimental.geometria import iou
from vision_app.experimental.yunet import YuNet

MODELOS = Path("../../modelos")
ANCHO, ALTO = 1920, 1080
ANCHOS = (15, 25, 40, 65, 100, 140, 180, 260, 360, 420)  # las tres últimas, muy cerca
PERSONAS = 4


def preparar_caras(lfw: Path, red: YuNet, cuantas: int = 80):
    caras = []
    for ruta in sorted(lfw.glob("*/*_0001.jpg"))[::60]:
        imagen = cv2.imread(str(ruta))
        hallados = [d for d in red.detectar(imagen) if d.ancho > 60]
        if len(hallados) == 1:
            caras.append((imagen, hallados[0]))
        if len(caras) == cuantas:
            break
    return caras


def componer(caras, ancho_cara: int, azar) -> tuple[bytes, list[Deteccion]]:
    """Un fondo con textura y varias personas sin pisarse. Devuelve el JPEG y sus posiciones."""
    ruido = azar.integers(60, 190, (9, 16, 3), dtype=np.uint8)
    fondo = cv2.resize(ruido, (ANCHO, ALTO), interpolation=cv2.INTER_CUBIC)
    verdad, ocupado = [], []
    for _ in range(200):
        if len(verdad) == PERSONAS:
            break
        imagen, d = caras[azar.integers(len(caras))]
        f = ancho_cara / d.ancho
        modo = cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC
        foto = cv2.resize(imagen, None, fx=f, fy=f, interpolation=modo)
        h, w = foto.shape[:2]
        if h >= ALTO or w >= ANCHO:
            continue
        x, y = int(azar.integers(ANCHO - w)), int(azar.integers(ALTO - h))
        if any(x < X + W and X < x + w and y < Y + H and Y < y + h for X, Y, W, H in ocupado):
            continue
        fondo[y : y + h, x : x + w] = foto
        ocupado.append((x, y, w, h))
        verdad.append(Deteccion(d.x * f + x, d.y * f + y, d.ancho * f, d.alto * f, 1.0))
    sucio = np.clip(fondo + azar.normal(0, 4, fondo.shape), 0, 255).astype(np.uint8)
    return cv2.imencode(".jpg", sucio, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes(), verdad


def contar(hallados, verdad) -> tuple[int, int]:
    """Rostros encontrados y recuadros que no corresponden a ninguno."""
    vistos = sum(any(iou(h, v) >= 0.4 for h in hallados) for v in verdad)
    sobran = sum(all(iou(h, v) < 0.2 for v in verdad) for h in hallados)
    return vistos, sobran


def main(lfw: Path, escenas: int, hilos: int) -> None:
    cv2.setNumThreads(hilos)
    red = YuNet(MODELOS / "experimental/face_detection_yunet_2026may.onnx")
    actual = RostroMediaPipe(MODELOS / "face_landmarker.task")
    caras, azar, t = preparar_caras(lfw, red), np.random.default_rng(0), 0.0
    print(f"{escenas} escenas por tamaño, {PERSONAS} rostros en cada una, {hilos} hilos")
    print("encontrados % / sobrantes por escena")
    print(
        f"{'ancho':>6}", "  ".join(f"{e.value:>14}" for e in Estrategia), "   MediaPipe (1 rostro)"
    )
    ms = {e: [] for e in Estrategia} | {"mediapipe": []}
    for ancho in ANCHOS:
        suma = {e: [0, 0] for e in Estrategia}
        total, alguno = 0, 0
        for _ in range(escenas):
            jpeg, verdad = componer(caras, ancho, azar)
            bgr = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            total += len(verdad)
            for e in Estrategia:
                h = buscar(red.detectar, bgr, e)
                vistos, sobran = contar(h.detecciones, verdad)
                suma[e][0] += vistos
                suma[e][1] += sobran
                ms[e].append(h.ms)
            # El actual entrega un solo rostro y necesita varias imágenes para recorrer las zonas.
            hallado = None
            for _ in range(4):
                t += 0.034
                inicio = time.perf_counter()
                hallado = actual.detectar(preparar(jpeg, ANCHO).rgb, t)
                ms["mediapipe"].append((time.perf_counter() - inicio) * 1000)
                if hallado:
                    break
            if hallado:
                r = hallado.recuadro
                d = Deteccion(
                    r.x0 * ANCHO, r.y0 * ALTO, (r.x1 - r.x0) * ANCHO, (r.y1 - r.y0) * ALTO, 1.0
                )
                alguno += contar([d], verdad)[0]
        celdas = [f"{100 * v / total:3.0f}% / {s / escenas:4.2f}" for v, s in suma.values()]
        print(
            f"{ancho:>6}",
            "  ".join(f"{c:>14}" for c in celdas),
            f"   {100 * alguno / escenas:3.0f}%",
        )
    print("ms, mediana y p95:")
    for e, v in ms.items():
        print(f"  {getattr(e, 'value', e):<14} {np.median(v):6.1f} {np.percentile(v, 95):6.1f}")


if __name__ == "__main__":
    extra = [int(a) for a in sys.argv[2:4]]
    main(Path(sys.argv[1]), *(extra + [12, 4][len(extra) :]))
