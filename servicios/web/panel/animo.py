"""«¿Cómo me siento?»: pide a «vision» la expresión del rostro y la dice en español.

Se describe la expresión visible. Lo que siente la persona no se puede saber por su cara.
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST

from .models import Preferencia
from .preferencias import CARA_SERIA, guardar
from .servicios import ErrorVision, leer_expresion

NO_VISIBLE, DE_LADO = "no visible", "de lado"
RESPUESTAS = {
    NO_VISIBLE: "No puedo verte, mírame a la cámara.",
    DE_LADO: "Te veo de lado, mírame a la cámara.",
    "feliz": "Te ves feliz.",
    "contento": "Te ves contento, con una sonrisa leve.",
    "triste": "Te ves triste.",
    "enojado": "Te ves enojado.",
    "sorprendido": "Te ves sorprendido.",
    "guiño": "Me estás guiñando un ojo.",
    "ojos cerrados": "Tienes los ojos cerrados.",
    "serio": "Te ves serio.",
}
# Con estas no se puede guardar la cara seria: la comparación dejaría de servir.
NO_SON_SERIAS = ("feliz", "sorprendido", "guiño", "ojos cerrados")

GIRO_DE_FRENTE = 0.5  # unos 20°: girada, la referencia tendría otros gestos

NOMBRES = {
    "sonrisa": "Sonrisa",
    "comisuras_abajo": "Comisuras hacia abajo",
    "cejas_abajo": "Cejas bajas",
    "cejas_juntas_arriba": "Centro de las cejas alto",
    "cejas_arriba": "Cejas altas",
    "ojos_abiertos": "Ojos muy abiertos",
    "ojo_izquierdo_cerrado": "Ojo izquierdo cerrado",
    "ojo_derecho_cerrado": "Ojo derecho cerrado",
    "boca_abierta": "Boca abierta",
    "labio_inferior_arriba": "Labio inferior alto",
}


def _base() -> dict | None:
    guardada = Preferencia.objects.filter(clave=CARA_SERIA).first()
    return guardada.valor if guardada else None


def _error(error: ErrorVision) -> JsonResponse:
    return JsonResponse({"error": str(error)}, status=error.codigo)


@require_POST
def animo(request):
    """Analiza el rostro durante un segundo. No guarda nada."""
    base = _base()
    try:
        lectura = leer_expresion(base)
    except ErrorVision as error:
        return _error(error)
    gestos = [
        {"nombre": NOMBRES[g], "valor": v, "serio": (base or {}).get(g)}
        for g, v in lectura["gestos"].items()
    ]
    return JsonResponse(
        {
            "expresion": lectura["expresion"],
            "texto": RESPUESTAS[lectura["expresion"]],
            "motivo": lectura["motivo"],
            "gestos": gestos,
        }
    )


@require_http_methods(["POST", "DELETE"])
def cara_seria(request):
    """Guarda los gestos de la persona cuando está seria (diez números, sin imagen) o los borra."""
    if request.method == "DELETE":
        Preferencia.objects.filter(clave=CARA_SERIA).delete()
        return JsonResponse({"guardada": False})
    try:
        lectura = leer_expresion(None)
    except ErrorVision as error:
        return _error(error)
    respuesta = RESPUESTAS[lectura["expresion"]]
    if lectura["expresion"] in (NO_VISIBLE, DE_LADO):
        return JsonResponse({"error": respuesta}, status=409)
    if lectura["expresion"] in NO_SON_SERIAS:
        error = f"{respuesta} Ponte serio, mira a la cámara y vuelve a intentarlo."
        return JsonResponse({"error": error}, status=409)
    if lectura["giro"] > GIRO_DE_FRENTE:
        error = "Tienes la cara algo girada. Mira de frente y vuelve a intentarlo."
        return JsonResponse({"error": error}, status=409)
    guardar(CARA_SERIA, lectura["gestos"])
    return JsonResponse({"guardada": True})
