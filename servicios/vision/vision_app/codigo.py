"""Código fuente de algunas funciones, para enseñar en «Cómo funciona» el que de verdad se usa.

Es una lista cerrada: no se puede pedir ningún otro archivo ni función.
"""

import inspect
import textwrap
from collections.abc import Callable
from pathlib import Path

from .analisis import clasificacion, geometria, preproceso
from .analisis.mediapipe_manos import ManosMediaPipe
from .analisis.mediapipe_rostro import RostroMediaPipe
from .captura.webcam import Webcam

RAIZ = Path(__file__).parent
FRAGMENTOS: dict[str, Callable] = {
    "leer-camara": Webcam.leer,
    "preparar": preproceso.preparar,
    "aclarar": preproceso._aclarar,
    "detectar-manos": ManosMediaPipe.detectar,
    "recuadro": geometria.recuadro,
    "detectar-cara": RostroMediaPipe.detectar,
    "angulo": geometria.angulo,
    "alejamiento": geometria._alejamiento,
    "medir-dedo": geometria._medir_dedo,
    "clasificar-largo": clasificacion._clasificar_largo,
    "clasificar-pulgar": clasificacion._clasificar_pulgar,
}


def leer(nombre: str) -> dict:
    """Lanza KeyError si no está en la lista."""
    funcion = FRAGMENTOS[nombre]
    lineas, primera = inspect.getsourcelines(funcion)
    archivo = Path(inspect.getfile(funcion)).relative_to(RAIZ.parent)
    return {
        "archivo": str(archivo),
        "linea": primera,
        "texto": textwrap.dedent("".join(lineas)).strip(),
    }
