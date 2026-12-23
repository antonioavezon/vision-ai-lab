"""Habla con los demás servicios."""

import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from urllib.parse import urlencode

from django.conf import settings

ESPERA_S = 1.5
ESPERA_CALCULO_S = 20  # reclasificar cientos de ejemplos lleva unos segundos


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


def consultar_resultado() -> dict | None:
    """Último resultado del reconocimiento, o None si «vision» no responde."""
    try:
        with urllib.request.urlopen(f"{settings.URL_VISION}/resultado", timeout=ESPERA_S) as r:
            return json.load(r)
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=32)
def _sintetizar(texto: str, archivo: str, locutor: int, velocidad: float) -> bytes:
    """Las frases se repiten mucho: se recuerdan las últimas (unos 200 KB cada una)."""
    peticion = urllib.request.Request(
        f"{settings.URL_VOZ}/synthesize",
        data=json.dumps(
            {
                "text": texto,
                "voice": archivo,
                "speaker_id": locutor,
                "length_scale": round(1 / velocidad, 3),  # Piper mide duración, no velocidad
            }
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(peticion, timeout=ESPERA_CALCULO_S) as respuesta:
        return respuesta.read()


def sintetizar(texto: str, archivo: str, locutor: int, velocidad: float) -> bytes | None:
    """Audio WAV, o None si «voz» no responde. Los fallos no se recuerdan."""
    try:
        return _sintetizar(texto, archivo, locutor, velocidad)
    except OSError:
        return None


class ErrorVision(Exception):
    """«vision» no responde o rechaza la petición. El mensaje se muestra al usuario."""

    def __init__(self, mensaje: str, codigo: int = 503):
        super().__init__(mensaje)
        self.codigo = codigo


def _enviar(metodo: str, ruta: str, datos: object = None) -> dict:
    peticion = urllib.request.Request(
        f"{settings.URL_VISION}{ruta}",
        data=None if datos is None else json.dumps(datos).encode(),
        headers={"Content-Type": "application/json"},
        method=metodo,
    )
    try:
        with urllib.request.urlopen(peticion, timeout=ESPERA_CALCULO_S) as respuesta:
            return json.load(respuesta)
    except urllib.error.HTTPError as error:
        try:
            detalle = json.load(error).get("detail")
        except ValueError:
            detalle = None
        # FastAPI devuelve un texto si el error es nuestro, y una lista si falla el formato.
        mensaje = detalle if isinstance(detalle, str) else "Los datos no son válidos."
        raise ErrorVision(mensaje, 400) from error
    except (OSError, ValueError) as error:
        raise ErrorVision("El servicio de visión no responde.") from error


def clasificar(manos: list[dict], umbrales: dict) -> list[list[str]]:
    """Estados de los cinco dedos de cada mano, según unos límites."""
    datos = {"umbrales": umbrales, "manos": manos}
    return _enviar("POST", "/clasificar", datos)["estados"]


def aplicar_umbrales(umbrales: dict) -> None:
    _enviar("PUT", "/umbrales", umbrales)


def leer_imagen(camara: str) -> dict:
    return _enviar("GET", f"/imagen?{urlencode({'camara': camara})}")


def ajustar_imagen(camara: str, valores: dict) -> dict:
    return _enviar("PUT", "/imagen", {"camara": camara, "valores": valores})


def leer_codigo(nombre: str) -> dict:
    """Código de una función de «vision»: { archivo, linea, texto }."""
    return _enviar("GET", f"/codigo/{nombre}")


def cambiar_limite(grados: int) -> None:
    _enviar("PUT", "/limite", {"grados": grados})


def leer_expresion(base: dict | None, solo_reglas: bool = False) -> dict:
    """Expresión del rostro: { expresion, motivo, gestos, giro }. Tarda cerca de un segundo."""
    return _enviar("POST", "/expresion", {"base": base, "solo_reglas": solo_reglas})


def entrenar(tema: str, ejemplos: list[dict]) -> dict:
    """Entrena con todos los ejemplos: { radios, pesos, validacion }."""
    return _enviar("PUT", "/aprendizaje", {"tema": tema, "ejemplos": ejemplos})


def aplicar_criterio_cara(limites: dict, cara_seria: dict | None) -> None:
    _enviar("PUT", "/rostro", {"limites": limites, "cara_seria": cara_seria})


def clasificar_caras(caras: list[list[dict]], limites: dict, cara_seria: dict | None) -> list[dict]:
    """Por cada ejemplo, la expresión de cada imagen y la del conjunto, según unos límites."""
    datos = {"limites": limites, "cara_seria": cara_seria, "rostros": caras}
    return _enviar("POST", "/clasificar_rostros", datos)["expresiones"]
