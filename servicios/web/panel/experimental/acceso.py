"""El reconocimiento de personas no se ofrece por la red, tampoco con la clave de acceso.

Quien entra desde el móvil puede usar el resto de la aplicación. Abrir esto a la red exigiría
antes decidir quién puede registrar y ver a quién.
"""

import ipaddress
from functools import wraps

from django.http import HttpResponse, JsonResponse


def es_este_equipo(direccion: str) -> bool:
    try:
        return ipaddress.ip_address(direccion).is_loopback
    except ValueError:
        return False


def solo_este_equipo(vista):
    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        if es_este_equipo(request.META.get("REMOTE_ADDR", "")):
            return vista(request, *args, **kwargs)
        mensaje = "El reconocimiento facial experimental solo funciona en el propio equipo."
        if request.path.startswith("/api/"):
            return JsonResponse({"error": mensaje}, status=403)
        return HttpResponse(mensaje, status=403, content_type="text/plain; charset=utf-8")

    return envuelta


def contexto(request) -> dict:
    """Muestra el enlace del menú únicamente donde se puede usar."""
    return {"poc_rostros": es_este_equipo(request.META.get("REMOTE_ADDR", ""))}
