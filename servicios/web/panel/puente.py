"""Une el WebSocket del navegador con el del servicio de visión.

Gracias a este puente basta con abrir un puerto hacia la red: el servicio que controla
la cámara nunca queda expuesto, y la clave se comprueba en un solo lugar.
"""

import asyncio
import logging

from asgiref.sync import sync_to_async
from django.conf import settings
from django.db import DatabaseError
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, WebSocketException

from . import aprendizaje
from .acceso import websocket_permitido
from .preferencias import aplicar_en_vision
from .servicios import ErrorVision
from .temas import TEMAS

registro = logging.getLogger(__name__)

# «vision» solo acepta este origen. Ninguna página web puede tenerlo.
ORIGEN_INTERNO = "http://web.vision-ai-lab.internal"
NO_PERMITIDO = 1008
NO_DISPONIBLE = 1013


def _recordar() -> None:
    for tema in TEMAS.values():
        tema.aplicar(tema.umbrales_activos())
    aprendizaje.recordar()
    aplicar_en_vision()


async def _aplicar_configuracion() -> None:
    """«vision» no guarda nada: al conectar se le recuerdan los ajustes elegidos.

    La cámara solo funciona con alguien conectado, así que siempre usa los correctos.
    """
    try:
        await sync_to_async(_recordar)()
    except (ErrorVision, DatabaseError):
        registro.exception("No se pudieron aplicar los límites guardados")


async def puente(scope, receive, send) -> None:
    await receive()  # websocket.connect
    if scope["path"] != "/ws" or not websocket_permitido(scope):
        await send({"type": "websocket.close", "code": NO_PERMITIDO})
        return
    url = settings.URL_VISION.replace("http", "ws", 1) + "/ws"
    try:
        # Sin compresión: las imágenes ya son JPEG y comprimirlas otra vez solo gasta CPU.
        vision = await connect(url, origin=ORIGEN_INTERNO, max_size=None, compression=None)
    except (OSError, WebSocketException):  # OSError incluye el tiempo de espera agotado
        await send({"type": "websocket.close", "code": NO_DISPONIBLE})
        return

    async def hacia_el_navegador() -> None:
        async for mensaje in vision:
            tipo = "bytes" if isinstance(mensaje, bytes) else "text"
            await send({"type": "websocket.send", tipo: mensaje})
        await send({"type": "websocket.close", "code": NO_DISPONIBLE})

    async def hacia_vision() -> None:
        while (mensaje := await receive())["type"] != "websocket.disconnect":
            await vision.send(mensaje.get("text") or "")

    async with vision:
        await send({"type": "websocket.accept"})
        await _aplicar_configuracion()
        tareas = [asyncio.create_task(hacia_el_navegador()), asyncio.create_task(hacia_vision())]
        try:
            terminadas, _ = await asyncio.wait(tareas, return_when=asyncio.FIRST_COMPLETED)
            for tarea in terminadas:
                error = tarea.exception()
                # Que uno de los dos lados se desconecte es lo normal.
                if error and not isinstance(error, ConnectionClosed | OSError):
                    raise error
        finally:
            for tarea in tareas:
                tarea.cancel()
            await asyncio.gather(*tareas, return_exceptions=True)
