from dataclasses import asdict

from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .acceso import clave_correcta, recordar
from .autor import AUTOR
from .etapas import ETAPAS
from .interprete import interpretar
from .servicios import comprobar_servicios, consultar_resultado


@require_GET
def camara(request):
    return render(request, "panel/camara.html")


@require_GET
def recorrido(request):
    return render(request, "panel/recorrido.html", {"etapas": ETAPAS})


@require_GET
def entrenamiento(request):
    return render(request, "panel/entrenamiento.html", {"etapas": ETAPAS})


@require_GET
def interpretacion(request):
    """Describe en español el último resultado."""
    respuesta = consultar_resultado()
    if respuesta is None:
        return JsonResponse({"error": "El servicio de visión no responde."}, status=503)
    frases = interpretar(respuesta)
    return JsonResponse(
        {
            "texto": " ".join(f.texto for f in frases),
            "frases": [asdict(f) for f in frases],
            "fotograma": (respuesta["resultado"] or {}).get("id"),
        }
    )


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
    return JsonResponse({"status": "healthy"})
