"""«¿Cómo me siento?»: pide a «vision» la expresión del rostro y la dice en español.

Se describe la expresión visible. Lo que siente la persona no se puede saber por su cara.
"""

import contextlib

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST

from .interprete import EXPRESIONES, decir_expresion
from .models import Preferencia
from .preferencias import CARA_SERIA, guardar
from .servicios import ErrorVision, leer_expresion
from .temas import CARA

NO_VISIBLE, DE_LADO = "no visible", "de lado"
# Con estas no se puede guardar la cara seria: la comparación dejaría de servir.
NO_SON_SERIAS = ("feliz", "sorprendido", "guiño", "ojos cerrados")

GIRO_DE_FRENTE = 0.5  # unos 20°: girada, la referencia tendría otros gestos


def _error(error: ErrorVision) -> JsonResponse:
    return JsonResponse({"error": str(error)}, status=error.codigo)


def _usar(respuesta: dict) -> JsonResponse:
    """Aplica el cambio a la cámara en vivo. Si ahora no responde, se hará al reconectar."""
    with contextlib.suppress(ErrorVision):
        CARA.aplicar(CARA.umbrales_activos())
    return JsonResponse(respuesta)


@require_POST
def animo(request):
    """Analiza el rostro durante un segundo. No guarda nada."""
    base = CARA.cara_seria()
    try:
        lectura = leer_expresion(base)
    except ErrorVision as error:
        return _error(error)
    gestos = [
        {"nombre": CARA.GESTOS[g], "valor": v, "serio": (base or {}).get(g)}
        for g, v in lectura["gestos"].items()
    ]
    return JsonResponse(
        {
            "expresion": lectura["expresion"],
            "texto": decir_expresion(lectura["expresion"]),
            "motivo": lectura["motivo"],
            "gestos": gestos,
        }
    )


@require_http_methods(["POST", "DELETE"])
def cara_seria(request):
    """Guarda los gestos de la persona cuando está seria (once números, sin imagen) o los borra."""
    if request.method == "DELETE":
        Preferencia.objects.filter(clave=CARA_SERIA).delete()
        return _usar({"guardada": False})
    try:
        lectura = leer_expresion(None, solo_reglas=True)
    except ErrorVision as error:
        return _error(error)
    respuesta = EXPRESIONES[lectura["expresion"]]
    if lectura["expresion"] in (NO_VISIBLE, DE_LADO):
        return JsonResponse({"error": respuesta}, status=409)
    if lectura["expresion"] in NO_SON_SERIAS:
        error = f"{respuesta} Ponte serio, mira a la cámara y vuelve a intentarlo."
        return JsonResponse({"error": error}, status=409)
    if lectura["giro"] > GIRO_DE_FRENTE:
        error = "Tienes la cara algo girada. Mira de frente y vuelve a intentarlo."
        return JsonResponse({"error": error}, status=409)
    guardar(CARA_SERIA, lectura["gestos"])
    return _usar({"guardada": True})
