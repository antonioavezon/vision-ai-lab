"""Qué responde «¿Cómo me siento?» según cuánto se gira la cabeza.

Usa la base de datos Pointing'04 (15 personas, de -90° a 90°), que no está en el repositorio:
http://crowley-coutaz.fr/Head%20Pose%20Image%20Database.html

Uso, desde servicios/vision:
    PYTHONPATH=. .venv/bin/python ../../experimentos/rostro/medir_giro.py CARPETA
"""

import collections
import re
import sys
from pathlib import Path

import cv2
import numpy as np

from vision_app.analisis.expresion import leer, resumir
from vision_app.analisis.mediapipe_rostro import RostroMediaPipe
from vision_app.analisis.preproceso import preparar

NOMBRE = re.compile(r"person(\d\d)(\d)\d\d([+-]\d+)([+-]\d+)\.jpg$")
MODELO = Path("../../modelos/face_landmarker.task")


def escena(ruta: Path) -> np.ndarray:
    """La foto ampliada, en el centro de una imagen de 1280×720, como la de la cámara."""
    lienzo = np.full((720, 1280, 3), 160, np.uint8)
    lienzo[:, 160:1120] = cv2.resize(cv2.imread(str(ruta)), (960, 720))
    return preparar(cv2.imencode(".jpg", lienzo)[1].tobytes(), 1280).rgb


def main(carpeta: Path) -> None:
    rostros = {}
    for ruta in sorted(carpeta.rglob("*.jpg")):
        if (m := NOMBRE.search(ruta.name)) and int(m[3]) == 0:
            modelo = RostroMediaPipe(
                MODELO
            )  # uno por foto: no debe recordar la anterior
            rgb = escena(ruta)
            rostros[m[1], m[2], int(m[4])] = [
                modelo.detectar(rgb, i / 30) for i in range(4)
            ][-1]
            modelo.cerrar()
    for titulo, con_base in (("Sin cara seria", False), ("Con cara seria", True)):
        print(titulo)
        for giro in range(0, 91, 15):
            respuestas = collections.Counter()
            for (persona, serie, angulo), rostro in rostros.items():
                if abs(angulo) == giro:
                    base = resumir([rostros[persona, serie, 0]]) if con_base else None
                    respuestas[str(leer([rostro], base).expresion)] += 1
            print(f"  {giro:>2}°", dict(respuestas.most_common()))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
