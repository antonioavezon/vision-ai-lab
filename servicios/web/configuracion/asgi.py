"""Punto de entrada: las páginas las atiende Django y el video pasa por el puente."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "configuracion.settings")
paginas = get_asgi_application()  # antes que el puente: prepara la configuración

from django.conf import settings

from panel.puente import puente

if settings.POC_ROSTROS:
    from panel.experimental import puente as experimental


async def application(scope, receive, send):
    if scope["type"] == "websocket":
        if settings.POC_ROSTROS and scope["path"] == experimental.RUTA:
            await experimental.puente(scope, receive, send)
        else:
            await puente(scope, receive, send)
    else:
        await paginas(scope, receive, send)
