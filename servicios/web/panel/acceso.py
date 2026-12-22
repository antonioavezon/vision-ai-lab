"""Quién puede usar la aplicación.

- Desde este mismo equipo se entra sin clave.
- Desde otro equipo de la red, solo si RED=si y con la clave de acceso.
"""

import ipaddress
from http.cookies import SimpleCookie
from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect
from django.utils.crypto import constant_time_compare, salted_hmac

COOKIE = "acceso"
DURACION_S = 30 * 24 * 3600


def equipo_permitido(host: str) -> bool:
    """Acepta direcciones IP y «localhost», pero ningún dominio.

    Una web maliciosa puede hacer que su dominio apunte a este equipo para que el
    navegador la trate como si fuera esta aplicación. Con una IP eso no es posible.
    """
    nombre = urlsplit(f"//{host}").hostname or ""
    if nombre == "localhost":
        return True
    try:
        ipaddress.ip_address(nombre)
    except ValueError:
        return False
    return True


def _normalizar(clave: str) -> str:
    return "".join(c for c in clave.lower() if c.isalnum())


def clave_correcta(clave: str) -> bool:
    esperada = _normalizar(settings.CLAVE_ACCESO)
    return bool(esperada) and constant_time_compare(_normalizar(clave), esperada)


def _comprobante() -> str:
    """Valor de la cookie. Se deriva de la clave: al cambiarla, todos deben volver a entrar."""
    clave = _normalizar(settings.CLAVE_ACCESO)
    return salted_hmac("acceso", "permitido", secret=clave, algorithm="sha256").hexdigest()


def recordar(respuesta) -> None:
    respuesta.set_cookie(COOKIE, _comprobante(), max_age=DURACION_S, httponly=True, samesite="Lax")


def tiene_acceso(direccion: str, cookie: str) -> bool:
    try:
        if ipaddress.ip_address(direccion).is_loopback:
            return True
    except ValueError:
        return False
    return bool(settings.CLAVE_ACCESO) and constant_time_compare(cookie, _comprobante())


# --- Páginas ------------------------------------------------------------------


def solo_equipos_permitidos(siguiente):
    def intermediario(request):
        if not equipo_permitido(request.META.get("HTTP_HOST", "")):
            return HttpResponseBadRequest("Nombre de equipo no permitido.")
        return siguiente(request)

    return intermediario


def exigir_clave(siguiente):
    def intermediario(request):
        direccion = request.META.get("REMOTE_ADDR", "")
        if request.path == "/entrar/" or tiene_acceso(direccion, request.COOKIES.get(COOKIE, "")):
            return siguiente(request)
        return redirect("entrar")

    return intermediario


# --- WebSocket ----------------------------------------------------------------


def websocket_permitido(scope) -> bool:
    """Aplica las mismas reglas y, además, exige que la página sea de esta aplicación."""
    cabeceras = {nombre: valor.decode("latin-1") for nombre, valor in scope["headers"]}
    host = cabeceras.get(b"host", "")
    if not equipo_permitido(host) or cabeceras.get(b"origin") != f"http://{host}":
        return False
    galletas = SimpleCookie(cabeceras.get(b"cookie", ""))
    cookie = galletas[COOKIE].value if COOKIE in galletas else ""
    direccion = scope["client"][0] if scope.get("client") else ""
    return tiene_acceso(direccion, cookie)
