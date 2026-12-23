"""Lleva los resultados de «vision» al navegador. Solo en este equipo y en un sentido."""

import asyncio

from django.conf import settings
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from ..acceso import websocket_permitido
from ..puente import NO_DISPONIBLE, NO_PERMITIDO, ORIGEN_INTERNO
from .acceso import es_este_equipo

RUTA = "/ws/experimental"


async def puente(scope, receive, send) -> None:
    await receive()  # websocket.connect
    direccion = scope["client"][0] if scope.get("client") else ""
    if not es_este_equipo(direccion) or not websocket_permitido(scope):
        await send({"type": "websocket.close", "code": NO_PERMITIDO})
        return
    url = settings.URL_VISION.replace("http", "ws", 1) + "/experimental/ws"
    try:
        vision = await connect(url, origin=ORIGEN_INTERNO, max_size=None, compression=None)
    except (OSError, WebSocketException):
        await send({"type": "websocket.close", "code": NO_DISPONIBLE})
        return

    async def hacia_el_navegador() -> None:
        async for mensaje in vision:
            await send({"type": "websocket.send", "text": mensaje})
        await send({"type": "websocket.close", "code": NO_DISPONIBLE})

    async def esperar_cierre() -> None:
        while (await receive())["type"] != "websocket.disconnect":
            pass

    async with vision:
        await send({"type": "websocket.accept"})
        tareas = [asyncio.create_task(hacia_el_navegador()), asyncio.create_task(esperar_cierre())]
        try:
            await asyncio.wait(tareas, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for tarea in tareas:
                tarea.cancel()
            await asyncio.gather(*tareas, return_exceptions=True)
