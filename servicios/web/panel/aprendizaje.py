"""«Entrenamiento»: el usuario enseña estados de la cara o de las manos y confirma cada ejemplo.

Se guardan los ejemplos; quien aprende es «vision» (aprendizaje.py en ese servicio). Cada
cambio vuelve a entrenar con todos, que son pocos, y el resultado se usa al momento.
"""

import json
import math
import re

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import Estado, Muestra
from .servicios import ErrorVision, entrenar
from .temas import TEMAS, DatosInvalidos, Tema, responder_errores

MINIMO = 3  # ejemplos para que un estado se use; el mismo que en «vision»
CUADROS = (3, 10)
MUESTRAS_MAXIMAS = 40  # por estado
VALORES_MAXIMOS = 80  # por imagen: más no puede venir de la página
SUGERIDOS = {
    "cara": ("serio", "feliz", "triste", "enojado", "sorprendido"),
    "manos": ("puño", "palma abierta", "victoria", "pulgar arriba"),
}
RESERVADOS = {"no visible", "de lado", "ninguno", "observando"}
CLAVES = {"cara": {"gestos", "medidas", "apariencia"}, "manos": {"lado", "puntos_metros"}}


@require_GET
@ensure_csrf_cookie
def pagina(request):
    return render(request, "panel/entrenamiento.html", {"minimo": MINIMO, "sugeridos": SUGERIDOS})


# --- Validación ---------------------------------------------------------------


def _leer(request) -> dict:
    try:
        datos = json.loads(request.body)
    except ValueError:
        datos = None
    if not isinstance(datos, dict):
        raise DatosInvalidos("La petición no es válida.")
    return datos


def _leer_nombre(datos: dict) -> str:
    nombre = datos.get("nombre")
    if not isinstance(nombre, str):
        raise DatosInvalidos("Escribe un nombre para el estado.")
    nombre = " ".join(nombre.lower().split())
    if not re.fullmatch(r"[^\W_][\w ]{0,29}", nombre):
        raise DatosInvalidos("Usa hasta 30 letras, números o espacios.")
    if nombre in RESERVADOS:
        raise DatosInvalidos("Ese nombre lo usa la aplicación. Elige otro.")
    return nombre


def _numeros(valor) -> int:
    """Cuántos números contiene. Lanza un error si hay algo que no lo sea."""
    if type(valor) in (int, float):
        if not math.isfinite(valor):
            raise DatosInvalidos("El ejemplo contiene datos que no son válidos.")
        return 1
    hijos = valor.values() if isinstance(valor, dict) else valor
    if not isinstance(valor, dict | list):
        raise DatosInvalidos("El ejemplo contiene datos que no son válidos.")
    return sum(_numeros(v) for v in hijos)


def _leer_cuadros(tema: Tema, datos: dict) -> list[dict]:
    """Solo las medidas previstas: aunque la página enviara una imagen, no se guardaría."""
    if datos.get("confirmado") is not True:
        raise DatosInvalidos("Falta que confirmes el ejemplo.")
    cuadros = datos.get("cuadros")
    if not isinstance(cuadros, list) or not CUADROS[0] <= len(cuadros) <= CUADROS[1]:
        raise DatosInvalidos("El ejemplo no tiene suficientes imágenes. Repítelo.")
    limpios = []
    for c in cuadros:
        if not isinstance(c, dict) or not CLAVES[tema.clave] <= set(c):
            raise DatosInvalidos("El ejemplo contiene datos que no son válidos.")
        limpio = {k: c[k] for k in CLAVES[tema.clave]}
        medidas = {k: v for k, v in limpio.items() if k != "lado"}
        if "lado" in limpio and limpio["lado"] not in ("derecha", "izquierda"):
            raise DatosInvalidos("El ejemplo contiene datos que no son válidos.")
        if _numeros(medidas) > VALORES_MAXIMOS:
            raise DatosInvalidos("El ejemplo contiene datos que no son válidos.")
        limpios.append(limpio)
    return limpios


# --- Entrenar -----------------------------------------------------------------


def aprender(tema: Tema) -> dict:
    """Vuelve a entrenar con todo lo guardado y lo pone en uso."""
    muestras = Muestra.objects.filter(estado__tema=tema.clave).select_related("estado")
    return entrenar(
        tema.clave, [{"estado": m.estado.nombre, "cuadros": m.cuadros} for m in muestras]
    )


def nombres(tema: str) -> tuple[str, ...]:
    """Los estados enseñados, sin los contraejemplos."""
    estados = Estado.objects.filter(tema=tema).exclude(nombre=Estado.CONTRAEJEMPLOS)
    return tuple(estados.values_list("nombre", flat=True))


def _listar(tema: Tema, resultado: dict, codigo: int = 200) -> JsonResponse:
    estados, contraejemplos = [], []
    for e in Estado.objects.filter(tema=tema.clave).prefetch_related("muestras"):
        muestras = [
            {"id": m.id, "creada": m.creada.isoformat(timespec="seconds")} for m in e.muestras.all()
        ]
        if e.nombre == Estado.CONTRAEJEMPLOS:
            contraejemplos = muestras
            continue
        prueba = resultado["validacion"].get(e.nombre)
        estados.append(
            {
                "id": e.id,
                "nombre": e.nombre,
                "muestras": muestras,
                "faltan": max(0, MINIMO - len(muestras)),
                # Qué respondió ante cada ejemplo al entrenar sin él. null: aún no se puede medir.
                "prueba": prueba,
            }
        )
    return JsonResponse({"estados": estados, "contraejemplos": contraejemplos}, status=codigo)


@require_http_methods(["GET", "POST", "DELETE"])
@responder_errores
def estados(request, tema: Tema):
    """Lista los estados, crea uno o los olvida todos."""
    if request.method == "GET":
        return _listar(tema, aprender(tema))
    if request.method == "DELETE":
        with transaction.atomic():
            Estado.objects.filter(tema=tema.clave).delete()
            return _listar(tema, aprender(tema))
    nombre = _leer_nombre(_leer(request))
    if Estado.objects.filter(tema=tema.clave, nombre=nombre).exists():
        raise DatosInvalidos("Ya existe un estado con ese nombre.")
    Estado.objects.create(tema=tema.clave, nombre=nombre)
    return _listar(tema, aprender(tema), 201)


@require_http_methods(["DELETE"])
@responder_errores
def estado(request, tema: Tema, id):
    with transaction.atomic():  # si «vision» no responde, no se borra a medias
        get_object_or_404(Estado, id=id, tema=tema.clave).delete()
        return _listar(tema, aprender(tema))


def _guardar(tema: Tema, elegido: Estado, cuadros: list[dict]) -> JsonResponse:
    if elegido.muestras.count() >= MUESTRAS_MAXIMAS:
        raise DatosInvalidos(f"Ya tiene {MUESTRAS_MAXIMAS} ejemplos. Borra alguno antes.")
    Muestra.objects.create(estado=elegido, cuadros=cuadros)
    return _listar(tema, aprender(tema), 201)


@require_POST
@responder_errores
def muestras(request, tema: Tema, id):
    """Guarda un ejemplo que el usuario vio y confirmó, y entrena con él."""
    cuadros = _leer_cuadros(tema, _leer(request))
    with transaction.atomic():
        return _guardar(tema, get_object_or_404(Estado, id=id, tema=tema.clave), cuadros)


@require_http_methods(["POST", "DELETE"])
@responder_errores
def contraejemplos(request, tema: Tema):
    """«No es ninguno de estos»: enseña lo que no se debe reconocer."""
    with transaction.atomic():
        if request.method == "DELETE":
            Estado.objects.filter(tema=tema.clave, nombre=Estado.CONTRAEJEMPLOS).delete()
            return _listar(tema, aprender(tema))
        cuadros = _leer_cuadros(tema, _leer(request))
        elegido, _ = Estado.objects.get_or_create(tema=tema.clave, nombre=Estado.CONTRAEJEMPLOS)
        return _guardar(tema, elegido, cuadros)


@require_http_methods(["DELETE"])
@responder_errores
def muestra(request, tema: Tema, id):
    with transaction.atomic():
        get_object_or_404(Muestra, id=id, estado__tema=tema.clave).delete()
        return _listar(tema, aprender(tema))


def recordar() -> None:
    """Al conectar alguien, «vision» vuelve a aprender: ella no guarda nada."""
    for tema in TEMAS.values():
        try:
            aprender(tema)
        except ErrorVision as error:
            if error.codigo != 400:
                raise
            # Un ejemplo que ya no se entiende no debe impedir aplicar lo demás.
