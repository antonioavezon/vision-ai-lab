"""Evalúa la clasificación de dedos con manos etiquetadas.

Experimento de la Fase 8. Usa el conjunto «piedra, papel y tijera» de Google, donde
los dedos extendidos se conocen por la clase. No se incluye en el repositorio:

    curl -O https://storage.googleapis.com/mediapipe-tasks/gesture_recognizer/rps_data_sample.zip
    unzip rps_data_sample.zip

Se ejecuta desde servicios/vision, porque prueba el código real de la aplicación:

    .venv/bin/python ../../experimentos/fase8/evaluar_clasificacion.py RUTA/rps_data_sample

Mide el conjunto completo, incluidas las imágenes con que se eligieron los umbrales, así
que el resultado es algo optimista. La evaluación con imágenes apartadas está en docs/07.
"""

import sys
from collections import Counter
from pathlib import Path

import cv2

sys.path.insert(0, ".")
from vision_app.analisis.analizador import Analizador
from vision_app.analisis.mediapipe_manos import ManosMediaPipe
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion, Rastreador
from vision_app.contratos import Dedo, EstadoDedo, Fotograma

EXTENDIDOS = {
    "rock": set(),
    "paper": set(Dedo),
    "scissors": {Dedo.INDICE, Dedo.MEDIO},
}
MODELO = Path("../../modelos/hand_landmarker.task")


def analizar(ruta: Path):
    """Devuelve la única mano de la imagen, o None. Cada imagen empieza sin seguimiento."""
    jpeg = ruta.read_bytes()
    alto, ancho = cv2.imread(str(ruta)).shape[:2]
    analizador = Analizador(lambda: ManosMediaPipe(MODELO), Rastreador(Ajustes(), Fluctuacion()))
    try:
        manos = analizador.analizar(Fotograma(1, 0.0, jpeg, ancho, alto)).manos
    finally:
        analizador.cerrar()
    return manos[0] if manos else None


def resumir(nombre: str, casos: Counter) -> None:
    total = casos.total()
    graves = casos["grave"]
    dudas = casos[EstadoDedo.PARCIAL] + casos[EstadoDedo.INDETERMINADO]
    print(
        f"  {nombre:14s} {total:4d} dedos | exactos {casos['exacto'] / total:6.1%} | "
        f"dudas {dudas / total:6.1%} | errores graves {graves} ({graves / total:.1%})"
    )


def main() -> None:
    carpeta = Path(sys.argv[1])
    largos, pulgar, ingenuo, sin_mano, manos_exactas, manos = Counter(), Counter(), 0, 0, 0, 0
    for clase, extendidos in EXTENDIDOS.items():
        for ruta in sorted(carpeta.glob(f"{clase}/*")):
            analizada = analizar(ruta)
            if analizada is None:
                sin_mano += 1
                continue
            manos += 1
            exacta = True
            for dedo in Dedo:
                esperado = EstadoDedo.EXTENDIDO if dedo in extendidos else EstadoDedo.DOBLADO
                obtenido = analizada.dedos[dedo].estado
                if obtenido is esperado:
                    caso = "exacto"
                elif obtenido in (EstadoDedo.EXTENDIDO, EstadoDedo.DOBLADO):
                    caso = "grave"  # afirma lo contrario de lo que es
                else:
                    caso = obtenido
                (pulgar if dedo is Dedo.PULGAR else largos)[caso] += 1
                exacta &= caso == "exacto"
                if dedo is not Dedo.PULGAR:
                    # Método ingenuo: la punta está más arriba que la articulación media.
                    i = 6 + 4 * (list(Dedo).index(dedo) - 1)
                    puntos = analizada.mano.puntos_imagen
                    ingenuo += (puntos[i + 2].y < puntos[i].y) == (dedo in extendidos)
            manos_exactas += exacta
    print(f"{manos} manos analizadas y {sin_mano} no detectadas")
    resumir("Dedos largos", largos)
    resumir("Pulgar", pulgar)
    print(f"  Los cinco dedos exactos a la vez: {manos_exactas / manos:.1%} de las manos")
    print(f"  Método ingenuo en dedos largos: {ingenuo / largos.total():.1%} de aciertos")


if __name__ == "__main__":
    main()
