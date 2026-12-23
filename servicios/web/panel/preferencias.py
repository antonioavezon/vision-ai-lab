"""Ajustes de video, imagen y voz elegidos en «Configurar»."""

import json
from dataclasses import dataclass

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import Preferencia
from .servicios import ErrorVision, ajustar_imagen, cambiar_limite, leer_imagen

# Texto fijo elegido por el autor para comparar las voces.
FRASE_DE_PRUEBA = "Antonio, no me cambies la voz, por favor... elige la mía"
VELOCIDADES = (0.5, 2.0)
CARA_SERIA = "cara_seria"  # la guarda y la usa animo.py


@dataclass(frozen=True)
class Voz:
    nombre: str
    pais: str
    tono: str  # medido sobre la frase de prueba: hasta 150 Hz, grave; desde 180, aguda
    archivo: str
    locutor: int = 0


VOCES = {
    "ald": Voz("Ald", "México", "grave", "es_MX-ald-medium"),
    "claude": Voz("Claude", "México", "aguda", "es_MX-claude-high"),
    "daniela": Voz("Daniela", "Argentina", "aguda", "es_AR-daniela-high"),
    "davefx": Voz("Davefx", "España", "grave", "es_ES-davefx-medium"),
    "sharvard-m": Voz("Sharvard 1", "España", "grave", "es_ES-sharvard-medium", 0),
    "sharvard-f": Voz("Sharvard 2", "España", "aguda", "es_ES-sharvard-medium", 1),
}


def _voz_inicial() -> str:
    """La de VOZ_MODELO en .env, o la primera."""
    return next((id for id, v in VOCES.items() if v.archivo == settings.VOZ_MODELO), "ald")


def leer() -> dict:
    guardadas = dict(Preferencia.objects.values_list("clave", "valor"))
    voz = {"id": _voz_inicial(), "velocidad": 1.0} | guardadas.get("voz", {})
    if voz["id"] not in VOCES:  # se guardó una voz que ya no existe
        voz["id"] = _voz_inicial()
    return {
        "video": guardadas.get("video"),  # None: 720p en la primera cámara
        "voz": voz,
        "limite_c": guardadas.get("limite_c"),  # None: el de TEMPERATURA_MAXIMA
        "imagen": guardadas.get("imagen", {}),  # valores por cámara
        "cara_seria": CARA_SERIA in guardadas,
    }


def guardar(clave: str, valor) -> None:
    Preferencia.objects.update_or_create(clave=clave, defaults={"valor": valor})


def aplicar_en_vision() -> None:
    """Recuerda a «vision» los ajustes guardados. La cámara olvida los suyos al reiniciar."""
    preferencias = leer()
    if preferencias["limite_c"] is not None:
        cambiar_limite(preferencias["limite_c"])
    for camara, valores in preferencias["imagen"].items():
        try:
            ajustar_imagen(camara, valores)
        except ErrorVision:
            continue  # esa cámara no está conectada, o ya no admite un valor


# --- Vistas -------------------------------------------------------------------


def contexto(request) -> dict:
    """Disponible en todas las plantillas, salvo para quien aún no ha entrado."""
    comun = {"inicio": settings.INICIO}
    if request.path == "/entrar/":
        return comun
    p = leer()
    return comun | {"preferencias": {c: p[c] for c in ("video", "voz", "cara_seria")}}


@require_GET
@ensure_csrf_cookie
def pagina(request):
    return render(
        request,
        "panel/configurar.html",
        {"voces": VOCES, "frase": FRASE_DE_PRUEBA, "velocidades": VELOCIDADES},
    )


def _error(mensaje: str, codigo: int = 400) -> JsonResponse:
    return JsonResponse({"error": mensaje}, status=codigo)


def _leer_cuerpo(request) -> dict | None:
    try:
        datos = json.loads(request.body)
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


@require_POST
def cambiar_voz(request):
    datos = _leer_cuerpo(request) or {}
    actual = leer()["voz"]
    id, velocidad = datos.get("id", actual["id"]), datos.get("velocidad", actual["velocidad"])
    if id not in VOCES:
        return _error("Esa voz no existe.")
    if type(velocidad) not in (int, float) or not VELOCIDADES[0] <= velocidad <= VELOCIDADES[1]:
        return _error("La velocidad debe estar entre 0,5 y 2.")
    guardar("voz", {"id": id, "velocidad": round(velocidad, 2)})
    return JsonResponse(leer()["voz"])


@require_POST
def cambiar_video(request):
    """Cámara y resolución que usará «Iniciar» en cualquier equipo."""
    datos = _leer_cuerpo(request) or {}
    camara, ancho, alto = datos.get("camara"), datos.get("ancho"), datos.get("alto")
    # «vision» vuelve a comprobar que exista antes de abrirla.
    if not isinstance(camara, str) or not camara.startswith("/dev/video") or len(camara) > 20:
        return _error("La cámara no es válida.")
    if any(type(v) is not int or not 0 < v <= 10_000 for v in (ancho, alto)):
        return _error("La resolución no es válida.")
    guardar("video", {"camara": camara, "ancho": ancho, "alto": alto})
    return JsonResponse(leer()["video"])


@require_POST
def cambiar_temperatura(request):
    grados = (_leer_cuerpo(request) or {}).get("grados")
    try:
        cambiar_limite(grados)
    except ErrorVision as error:
        return _error(str(error), error.codigo)
    guardar("limite_c", grados)
    return JsonResponse({"grados": grados})


@require_http_methods(["GET", "POST", "DELETE"])
def imagen(request):
    """Ajustes de imagen de una cámara: leerlos, cambiarlos o restablecerlos."""
    datos = request.GET if request.method == "GET" else _leer_cuerpo(request) or {}
    camara, valores = datos.get("camara"), datos.get("valores")
    if not isinstance(camara, str):
        return _error("Falta indicar la cámara.")
    guardados = leer()["imagen"]
    try:
        if request.method == "GET":
            return JsonResponse(leer_imagen(camara))
        if request.method == "DELETE":
            iniciales = {c["id"]: c["inicial"] for c in leer_imagen(camara)["controles"]}
            respuesta = ajustar_imagen(camara, iniciales)
            guardados.pop(camara, None)
        else:
            if not isinstance(valores, dict) or not valores:
                return _error("Falta indicar qué ajuste cambiar.")
            respuesta = ajustar_imagen(camara, valores)
            guardados[camara] = guardados.get(camara, {}) | valores
    except ErrorVision as error:
        return _error(str(error), error.codigo)
    guardar("imagen", guardados)
    return JsonResponse(respuesta)
