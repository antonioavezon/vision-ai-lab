"""Consulta el estado de los demás servicios."""

import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings

ESPERA_S = 1.5


def _comprobar(servicio):
    nombre, url = servicio
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=ESPERA_S) as respuesta:
            activo = respuesta.status == 200
    except OSError:  # incluye conexión rechazada, tiempo agotado y errores HTTP
        activo = False
    demora = round((time.perf_counter() - inicio) * 1000, 1)
    return {"nombre": nombre, "activo": activo, "respuesta_ms": demora if activo else None}


def comprobar_servicios():
    """Pregunta a todos a la vez, para que uno caído no retrase a los demás."""
    servicios = [("vision", settings.URL_VISION), ("voz", settings.URL_VOZ)]
    with ThreadPoolExecutor(len(servicios)) as hilos:
        return list(hilos.map(_comprobar, servicios))
