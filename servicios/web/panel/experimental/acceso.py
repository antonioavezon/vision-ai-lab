"""El reconocimiento de personas no se ofrece por la red, tampoco con la clave de acceso.

Quien entra desde el móvil puede usar el resto de la aplicación. Abrir esto a la red exigiría
antes decidir quién puede registrar y ver a quién.
"""

import ipaddress
from functools import wraps

from django.http import HttpResponse, JsonResponse


def es_este_equipo(scope: dict) -> bool:
    """¿La conexión viene del propio equipo? Vale 127.0.0.1 y también su dirección de red.

    Si quien llama y quien atiende tienen la misma dirección, es la misma máquina: otro equipo no
    puede completar una conexión con una dirección que no es la suya.
    """
    cliente, servidor = scope.get("client"), scope.get("server")
    if not cliente:
        return False
    try:
        direccion = ipaddress.ip_address(cliente[0])
        return (
            direccion.is_loopback
            or bool(servidor)
            and direccion == ipaddress.ip_address(servidor[0])
        )
    except ValueError:
        return False


def _conexion(request) -> dict:
    """Las direcciones reales de la conexión, nunca lo que diga una cabecera."""
    return getattr(request, "scope", None) or {"client": (request.META.get("REMOTE_ADDR", ""), 0)}


def solo_este_equipo(vista):
    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        if es_este_equipo(_conexion(request)):
            return vista(request, *args, **kwargs)
        mensaje = "El reconocimiento facial experimental solo funciona en el propio equipo."
        if request.path.startswith("/api/"):
            return JsonResponse({"error": mensaje}, status=403)
        return HttpResponse(mensaje, status=403, content_type="text/plain; charset=utf-8")

    return envuelta


def contexto(request) -> dict:
    """Muestra el enlace del menú únicamente donde se puede usar."""
    return {"poc_rostros": es_este_equipo(_conexion(request))}
