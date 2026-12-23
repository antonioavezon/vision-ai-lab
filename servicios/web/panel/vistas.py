import json
from dataclasses import asdict

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .acceso import clave_correcta, recordar
from .aprendizaje import nombres
from .autor import AUTOR
from .consultas import MOTOR, SinDatos, describir_datos, elegir_momento, formato_hora
from .etapas import APRENDIZAJE, ETAPAS, POR_TEMA
from .interprete import interpretar, narrar, resumir
from .preferencias import VELOCIDADES, VOCES
from .preferencias import leer as leer_preferencias
from .servicios import (
    ErrorVision,
    comprobar_servicios,
    consultar_resultado,
    leer_codigo,
    sintetizar,
)

LARGO_MAXIMO = 200
LARGO_MAXIMO_VOZ = 800
PREGUNTAS_MANOS = (
    "¿Qué estás viendo?",
    "¿Cuántas manos detectas?",
    "¿Cuántos dedos tengo extendidos?",
    "¿Qué dedos tengo doblados?",
    "¿Es mi mano izquierda o derecha?",
    "¿Qué cambió respecto de la posición anterior?",
    "¿Tengo el dedo índice extendido?",
    "¿Cuántos dedos están orientados hacia arriba?",
    "¿Tengo el puño cerrado?",
)
PREGUNTAS_CARA = (
    "¿Ves mi cara?",
    "¿Qué expresión tengo?",
    "¿Estoy sonriendo?",
    "¿Tengo los ojos abiertos?",
    "¿Tengo la boca abierta?",
    "¿Tengo las cejas levantadas?",
    "¿Hacia dónde tengo girada la cabeza?",
    "¿Qué cambió en mi expresión?",
    "¿Estoy despierto?",
)
VER = ("todo", "manos", "cara")


@require_GET
@ensure_csrf_cookie
def camara(request):
    return render(request, "panel/camara.html")


@require_GET
@ensure_csrf_cookie
def como_funciona(request):
    contexto = {"etapas": ETAPAS, "temas": POR_TEMA, "pasos": APRENDIZAJE}
    if settings.POC_ROSTROS:  # prueba de concepto: añade un tercer tema
        from .experimental import acceso, etapas

        if acceso.contexto(request)["poc_rostros"]:
            contexto = etapas.ampliar(contexto)
    return render(request, "panel/como_funciona.html", contexto)


@require_GET
def codigo(request, nombre: str):
    """Código que ejecuta la aplicación, para enseñarlo en una lección."""
    try:
        return JsonResponse(leer_codigo(nombre))
    except ErrorVision as error:
        return JsonResponse({"error": str(error)}, status=error.codigo)


def _manos(respuesta: dict) -> list[dict] | None:
    return (respuesta["resultado"] or {}).get("manos")


@require_POST
def voz(request):
    """Convierte un texto en audio WAV, con la voz configurada o con la que se indique."""
    try:
        datos = json.loads(request.body)
        texto = datos["texto"]
        elegida = leer_preferencias()["voz"]
        id, velocidad = (
            datos.get("voz", elegida["id"]),
            datos.get("velocidad", elegida["velocidad"]),
        )
    except (ValueError, KeyError, TypeError, AttributeError):
        return JsonResponse({"error": "La petición no es válida."}, status=400)
    if not isinstance(texto, str) or not 0 < len(texto.strip()) <= LARGO_MAXIMO_VOZ:
        return JsonResponse({"error": "El texto está vacío o es demasiado largo."}, status=400)
    if id not in VOCES:
        return JsonResponse({"error": "Esa voz no existe."}, status=400)
    if type(velocidad) not in (int, float) or not VELOCIDADES[0] <= velocidad <= VELOCIDADES[1]:
        return JsonResponse({"error": "La velocidad no es válida."}, status=400)
    audio = sintetizar(texto.strip(), VOCES[id].archivo, VOCES[id].locutor, velocidad)
    if audio is None:
        error = "La voz no está disponible. El texto sigue funcionando."
        return JsonResponse({"error": error}, status=503)
    return HttpResponse(audio, content_type="audio/wav")


@require_GET
def interpretacion(request):
    """Describe en español el último resultado."""
    respuesta = consultar_resultado()
    if respuesta is None:
        return JsonResponse({"error": "El servicio de visión no responde."}, status=503)
    ver = request.GET.get("ver", "todo")
    if ver not in VER:
        return JsonResponse({"error": "La petición no es válida."}, status=400)
    frases = interpretar(respuesta, ver)
    analizado = _manos(respuesta) is not None
    return JsonResponse(
        {
            "texto": " ".join(f.texto for f in frases),
            "narracion": narrar(respuesta["resultado"], ver) if analizado else None,
            "frases": [asdict(f) for f in frases],
            "fotograma": (respuesta["resultado"] or {}).get("id"),
        }
    )


@require_GET
@ensure_csrf_cookie
def consulta(request):
    return render(
        request,
        "panel/consulta.html",
        {"grupos": (("Manos", PREGUNTAS_MANOS), ("Cara", PREGUNTAS_CARA))},
    )


@require_POST
def preguntar(request):
    """Responde una pregunta sobre la imagen actual, la congelada o un resultado anterior."""
    try:
        datos = json.loads(request.body)
        pregunta, evento = datos["pregunta"], datos.get("evento")
    except (ValueError, KeyError, TypeError, AttributeError):
        return JsonResponse({"error": "La petición no es válida."}, status=400)
    if not isinstance(pregunta, str) or not 0 < len(pregunta.strip()) <= LARGO_MAXIMO:
        return JsonResponse({"error": f"Escribe hasta {LARGO_MAXIMO} caracteres."}, status=400)
    if evento is not None and type(evento) is not int:
        return JsonResponse({"error": "El momento elegido no es válido."}, status=400)
    actual = consultar_resultado()
    if actual is None:
        return JsonResponse({"error": "El servicio de visión no responde."}, status=503)
    try:
        momento = elegir_momento(actual, evento, (*nombres("cara"), *nombres("manos")))
    except SinDatos as error:
        return JsonResponse({"error": str(error)}, status=409)
    respuesta = MOTOR.responder(pregunta, momento)
    return JsonResponse(
        asdict(respuesta)
        | {
            "momento": momento.describir(),
            # Los datos en que se basa, para poder comprobar la respuesta.
            "datos": describir_datos(momento),
        }
    )


@require_GET
def historial(request):
    """Cambios relevantes, del más reciente al más antiguo."""
    actual = consultar_resultado()
    if actual is None:
        return JsonResponse({"error": "El servicio de visión no responde."}, status=503)
    eventos = [
        {
            "id": e["id"],
            "hora": formato_hora(e["hora"]),
            "texto": resumir(e["manos"], e.get("rostro")),
        }
        for e in reversed(actual["eventos"])
    ]
    return JsonResponse({"eventos": eventos})


@require_GET
def acerca(request):
    return render(request, "panel/acerca.html", {"autor": AUTOR})


@require_http_methods(["GET", "POST"])
def entrar(request):
    """Pide la clave a quien llega desde otro equipo."""
    error = False
    if request.method == "POST":
        if clave_correcta(request.POST.get("clave", "")):
            respuesta = redirect("camara")
            recordar(respuesta)
            return respuesta
        error = True
    return render(request, "panel/entrar.html", {"error": error}, status=403 if error else 200)


@require_GET
def estado(request):
    return JsonResponse({"servicios": comprobar_servicios()})


@require_GET
def salud(request):
    return JsonResponse({"status": "healthy", "inicio": settings.INICIO})
