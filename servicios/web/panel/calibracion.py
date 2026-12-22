"""Registro de ejemplos, evaluación, configuraciones y exportación."""

import csv
import io
import json
import math

from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import evaluacion
from .etapas import ETAPAS
from .models import Configuracion, Ejemplo
from .servicios import ErrorVision, aplicar_umbrales, clasificar

ESTADOS = {"extendido", "doblado", "parcialmente doblado"}
LADOS = {"derecha", "izquierda"}
CONDICIONES = (
    "por el dorso",
    "girada",
    "inclinada",
    "lejos",
    "cerca",
    "poca luz",
    "parcialmente tapada",
    "junto al rostro",
)
CUADROS_MAXIMOS = 10
PUNTOS = 21


class DatosInvalidos(Exception):
    pass


def _responder_errores(vista):
    """Convierte los errores previstos en una respuesta que la página puede mostrar."""

    def envuelta(request, *args, **kwargs):
        try:
            return vista(request, *args, **kwargs)
        except DatosInvalidos as error:
            return JsonResponse({"error": str(error)}, status=400)
        except ErrorVision as error:
            return JsonResponse({"error": str(error)}, status=error.codigo)

    return envuelta


def _leer(request) -> dict:
    try:
        datos = json.loads(request.body)
    except ValueError:
        datos = None
    if not isinstance(datos, dict):
        raise DatosInvalidos("La petición no es válida.")
    return datos


@require_GET
@ensure_csrf_cookie
def pagina(request):
    contexto = {"etapas": ETAPAS, "condiciones": CONDICIONES, "dedos": evaluacion.DEDOS}
    return render(request, "panel/calibracion.html", contexto)


# --- Ejemplos -----------------------------------------------------------------


def _validar_puntos(puntos) -> list[list[float]]:
    correcto = (
        isinstance(puntos, list)
        and len(puntos) == PUNTOS
        and all(
            isinstance(p, list)
            and len(p) == 3
            and all(type(v) in (int, float) and math.isfinite(v) for v in p)
            for p in puntos
        )
    )
    if not correcto:
        raise DatosInvalidos("Los puntos de la mano no son válidos.")
    return puntos


def _validar_ejemplo(datos: dict) -> Ejemplo:
    if datos.get("autorizo") is not True:
        raise DatosInvalidos("Falta tu autorización para guardar el ejemplo.")
    estados, condiciones = datos.get("estados"), datos.get("condiciones", [])
    cuadros = datos.get("cuadros")
    if datos.get("conjunto") not in Ejemplo.Conjunto.values:
        raise DatosInvalidos("Elige si el ejemplo es para calibrar o para evaluar.")
    if datos.get("lado") not in LADOS:
        raise DatosInvalidos("Indica si la mano es la derecha o la izquierda.")
    if not isinstance(estados, list) or len(estados) != 5 or not set(estados) <= ESTADOS:
        raise DatosInvalidos("Indica el estado esperado de los cinco dedos.")
    if not isinstance(condiciones, list) or not set(condiciones) <= set(CONDICIONES):
        raise DatosInvalidos("Hay una condición desconocida.")
    if not isinstance(cuadros, list) or len(cuadros) > CUADROS_MAXIMOS:
        raise DatosInvalidos("Las imágenes analizadas no son válidas.")
    medidas = {}
    for clave in ("ancho", "alto"):
        if type(datos.get(clave)) is not int or not 0 < datos[clave] <= 10_000:
            raise DatosInvalidos("El tamaño de la imagen no es válido.")
        medidas[clave] = datos[clave]
    for clave in ("inferencia_ms", "retardo_ms"):
        valor = datos.get(clave)
        medidas[clave] = float(valor) if type(valor) in (int, float) else None
    limpios = []
    for c in cuadros:
        if not isinstance(c, dict) or c.get("lado") not in LADOS:
            raise DatosInvalidos("Las imágenes analizadas no son válidas.")
        puntos = {k: _validar_puntos(c.get(k)) for k in ("puntos_imagen", "puntos_metros")}
        limpios.append({"lado": c["lado"], **puntos})
    return Ejemplo(
        conjunto=datos["conjunto"],
        lado=datos["lado"],
        estados=estados,
        condiciones=sorted(set(condiciones)),
        cuadros=limpios,
        **medidas,
    )


def _evaluar(ejemplos, umbrales: dict) -> list[evaluacion.Prueba]:
    """Aplica unos límites a los ejemplos, con las mismas reglas que la cámara en vivo."""
    ejemplos = list(ejemplos)
    manos = [
        {
            "ancho": e.ancho,
            "alto": e.alto,
            "puntos_imagen": c["puntos_imagen"],
            "puntos_metros": c["puntos_metros"],
        }
        for e in ejemplos
        for c in e.cuadros
    ]
    estados = iter(clasificar(manos, umbrales) if manos else [])
    return [
        evaluacion.Prueba(
            id=e.id,
            lado=e.lado,
            esperados=e.estados,
            condiciones=e.condiciones,
            lados=[c["lado"] for c in e.cuadros],
            obtenidos=[next(estados) for _ in e.cuadros],
            inferencia_ms=e.inferencia_ms,
            retardo_ms=e.retardo_ms,
        )
        for e in ejemplos
    ]


def _describir(ejemplo: Ejemplo, resumen: dict) -> dict:
    return {
        "id": ejemplo.id,
        "creado": ejemplo.creado.isoformat(timespec="seconds"),
        "conjunto": ejemplo.conjunto,
        "lado": ejemplo.lado,
        "estados": ejemplo.estados,
        "condiciones": ejemplo.condiciones,
        "resultado": resumen,
    }


@require_http_methods(["GET", "POST", "DELETE"])
@_responder_errores
def ejemplos(request):
    if request.method == "DELETE":
        borrados, _ = Ejemplo.objects.all().delete()
        return JsonResponse({"borrados": borrados})
    if request.method == "POST":
        ejemplo = _validar_ejemplo(_leer(request))
        # Se evalúa antes de guardar: si «vision» no responde, no queda nada a medias.
        ejemplo.id = 0
        (prueba,) = _evaluar([ejemplo], umbrales_activos())
        ejemplo.id = None
        ejemplo.save()
        resumen = evaluacion.resumir(prueba) | {"id": ejemplo.id}
        return JsonResponse(_describir(ejemplo, resumen), status=201)
    todos = list(Ejemplo.objects.all())
    pruebas = _evaluar(todos, umbrales_activos())
    lista = [_describir(e, evaluacion.resumir(p)) for e, p in zip(todos, pruebas, strict=True)]
    return JsonResponse({"ejemplos": lista})


@require_http_methods(["DELETE"])
def ejemplo(request, id):
    get_object_or_404(Ejemplo, id=id).delete()
    return JsonResponse({"borrados": 1})


# --- Límites y evaluación -----------------------------------------------------

INICIALES = {
    "alejamiento": {"bajo": 1.03, "alto": 1.17},
    "rectitud_minima": 0.87,
    "pulgar_alejamiento": {"bajo": 1.05, "alto": 1.10},
    "pulgar_rectitud": {"bajo": 0.92, "alto": 0.95},
    "palma_minima_px": 60,
}
NOMBRE_INICIAL = "Inicial"


def umbrales_activos() -> dict:
    activa = Configuracion.objects.filter(activa=True).first()
    return activa.umbrales if activa else INICIALES


@require_GET
@_responder_errores
def metricas(request, conjunto):
    """Métricas de un conjunto con los límites activos."""
    if conjunto not in Ejemplo.Conjunto.values:
        raise DatosInvalidos("Conjunto desconocido.")
    pruebas = _evaluar(Ejemplo.objects.filter(conjunto=conjunto), umbrales_activos())
    return JsonResponse(evaluacion.medir(pruebas))


@require_POST
@_responder_errores
def comparar(request):
    """Compara unos límites con los activos, solo con los ejemplos de calibración.

    Los de evaluación quedan fuera a propósito: si se ajustaran los límites mirándolos,
    dejarían de medir cómo funciona la aplicación con ejemplos nuevos.
    """
    propuestos = _leer(request).get("umbrales")
    ejemplos_calibracion = Ejemplo.objects.filter(conjunto=Ejemplo.Conjunto.CALIBRACION)
    return JsonResponse(
        {
            "activos": evaluacion.medir(_evaluar(ejemplos_calibracion, umbrales_activos())),
            "propuestos": evaluacion.medir(_evaluar(ejemplos_calibracion, propuestos)),
        }
    )


def _listar_configuraciones() -> JsonResponse:
    guardadas = list(Configuracion.objects.all())
    inicial = {
        "id": 0,
        "nombre": NOMBRE_INICIAL,
        "umbrales": INICIALES,
        "activa": not any(c.activa for c in guardadas),
    }
    otras = [
        {"id": c.id, "nombre": c.nombre, "umbrales": c.umbrales, "activa": c.activa}
        for c in guardadas
    ]
    return JsonResponse({"configuraciones": [inicial, *otras]})


@require_http_methods(["GET", "POST"])
@_responder_errores
def configuraciones(request):
    if request.method == "POST":
        datos = _leer(request)
        nombre, umbrales = datos.get("nombre"), datos.get("umbrales")
        if not isinstance(nombre, str) or not 0 < len(nombre.strip()) <= 40:
            raise DatosInvalidos("Escribe un nombre de hasta 40 caracteres.")
        nombre = nombre.strip()
        existe = Configuracion.objects.filter(nombre__iexact=nombre).exists()
        if existe or nombre.lower() == NOMBRE_INICIAL.lower():
            raise DatosInvalidos("Ya existe una configuración con ese nombre.")
        clasificar([], umbrales)  # «vision» valida los límites
        Configuracion.objects.create(nombre=nombre, umbrales=umbrales)
    return _listar_configuraciones()


@require_POST
@_responder_errores
def activar(request, id):
    """Aplica una configuración a la cámara en vivo. La número 0 es la inicial."""
    elegida = get_object_or_404(Configuracion, id=id) if id else None
    aplicar_umbrales(elegida.umbrales if elegida else INICIALES)
    with transaction.atomic():
        Configuracion.objects.filter(activa=True).update(activa=False)
        if elegida:
            Configuracion.objects.filter(id=id).update(activa=True)
    return _listar_configuraciones()


@require_http_methods(["DELETE"])
@_responder_errores
def configuracion(request, id):
    elegida = get_object_or_404(Configuracion, id=id)
    if elegida.activa:
        raise DatosInvalidos("Está en uso. Activa otra antes de borrarla.")
    elegida.delete()
    return _listar_configuraciones()


# --- Exportación --------------------------------------------------------------


@require_GET
@_responder_errores
def exportar(request, formato):
    todos = list(Ejemplo.objects.order_by("id"))
    umbrales = umbrales_activos()
    pruebas = _evaluar(todos, umbrales)
    if formato == "json":
        contenido = json.dumps(
            {
                "nota": "Evaluación de límites. El modelo de IA no ha sido reentrenado.",
                "umbrales": umbrales,
                "metricas": {
                    c: evaluacion.medir(
                        [p for e, p in zip(todos, pruebas, strict=True) if e.conjunto == c]
                    )
                    for c in Ejemplo.Conjunto.values
                },
                "ejemplos": [
                    _describir(e, evaluacion.resumir(p))
                    | {"ancho": e.ancho, "alto": e.alto, "cuadros": e.cuadros}
                    for e, p in zip(todos, pruebas, strict=True)
                ],
            },
            ensure_ascii=False,
            indent=1,
        )
        tipo = "application/json"
    else:
        salida = io.StringIO()
        columnas = [f"{d}_{c}" for d in evaluacion.DEDOS for c in ("esperado", "obtenido")]
        escritor = csv.writer(salida)
        escritor.writerow(
            ["id", "creado", "conjunto", "lado_esperado", "lado_obtenido", *columnas]
            + ["acierta", "estabilidad", "inferencia_ms", "retardo_ms", "condiciones"]
        )
        for e, p in zip(todos, pruebas, strict=True):
            r = evaluacion.resumir(p)
            dedos = [v or "sin mano" for par in zip(e.estados, r["obtenidos"]) for v in par]
            escritor.writerow(
                [e.id, e.creado.isoformat(timespec="seconds"), e.conjunto, e.lado]
                + [r["lado"] or "sin mano", *dedos, "sí" if r["acierta"] else "no"]
                + [r["estabilidad"], e.inferencia_ms, e.retardo_ms, "; ".join(e.condiciones)]
            )
        contenido = "\ufeff" + salida.getvalue()  # la marca inicial permite abrirlo en Excel
        tipo = "text/csv; charset=utf-8"
    respuesta = HttpResponse(contenido, content_type=tipo)
    respuesta.headers["Content-Disposition"] = f'attachment; filename="evaluacion.{formato}"'
    return respuesta
