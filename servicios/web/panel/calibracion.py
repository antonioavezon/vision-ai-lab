"""Registro de ejemplos, evaluación, configuraciones y exportación, de manos y de caras."""

import csv
import io
import json

from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import evaluacion, evaluacion_cara
from .etapas import POR_TEMA
from .models import Ejemplo
from .servicios import ErrorVision
from .temas import CUADROS_MAXIMOS, MANOS, DatosInvalidos, Tema

NOMBRE_INICIAL = "Inicial"
Conjunto = Ejemplo.Conjunto  # el mismo para ambos temas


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
def pagina(request, tema: Tema = MANOS):
    contexto = {
        "temas": POR_TEMA,
        "tema": tema.clave,
        "condiciones": tema.CONDICIONES,
        "dedos": evaluacion.DEDOS,
        "expresiones": evaluacion_cara.EXPRESIONES,
    }
    return render(request, "panel/calibracion.html", contexto)


# --- Ejemplos -----------------------------------------------------------------


def _validar_ejemplo(tema: Tema, datos: dict):
    if datos.get("autorizo") is not True:
        raise DatosInvalidos("Falta tu autorización para guardar el ejemplo.")
    condiciones, cuadros = datos.get("condiciones", []), datos.get("cuadros")
    if datos.get("conjunto") not in Conjunto.values:
        raise DatosInvalidos("Elige si el ejemplo es para calibrar o para evaluar.")
    if not isinstance(condiciones, list) or not set(condiciones) <= set(tema.CONDICIONES):
        raise DatosInvalidos("Hay una condición desconocida.")
    if not isinstance(cuadros, list) or len(cuadros) > CUADROS_MAXIMOS:
        raise DatosInvalidos("Las imágenes analizadas no son válidas.")
    medidas = {}
    for clave in ("inferencia_ms", "retardo_ms"):
        valor = datos.get(clave)
        medidas[clave] = float(valor) if type(valor) in (int, float) else None
    return tema.Ejemplo(
        conjunto=datos["conjunto"],
        condiciones=sorted(set(condiciones)),
        **medidas,
        **tema.leer(datos),
    )


def _describir(tema: Tema, ejemplo, resumen: dict) -> dict:
    return {
        "id": ejemplo.id,
        "creado": ejemplo.creado.isoformat(timespec="seconds"),
        "conjunto": ejemplo.conjunto,
        **tema.describir(ejemplo),
        "condiciones": ejemplo.condiciones,
        "resultado": resumen,
    }


@require_http_methods(["GET", "POST", "DELETE"])
@_responder_errores
def ejemplos(request, tema: Tema):
    if request.method == "DELETE":
        borrados, _ = tema.Ejemplo.objects.all().delete()
        return JsonResponse({"borrados": borrados})
    if request.method == "POST":
        ejemplo = _validar_ejemplo(tema, _leer(request))
        # Se evalúa antes de guardar: si «vision» no responde, no queda nada a medias.
        ejemplo.id = 0
        (prueba,) = tema.evaluar([ejemplo], tema.umbrales_activos())
        ejemplo.id = None
        ejemplo.save()
        resumen = tema.resumir(prueba) | {"id": ejemplo.id}
        return JsonResponse(_describir(tema, ejemplo, resumen), status=201)
    todos = list(tema.Ejemplo.objects.all())
    pruebas = tema.evaluar(todos, tema.umbrales_activos())
    lista = [_describir(tema, e, tema.resumir(p)) for e, p in zip(todos, pruebas, strict=True)]
    return JsonResponse({"ejemplos": lista})


@require_http_methods(["DELETE"])
def ejemplo(request, tema: Tema, id):
    get_object_or_404(tema.Ejemplo, id=id).delete()
    return JsonResponse({"borrados": 1})


# --- Límites y evaluación -----------------------------------------------------


@require_GET
@_responder_errores
def metricas(request, tema: Tema, conjunto):
    """Métricas de un conjunto con los límites activos."""
    if conjunto not in Conjunto.values:
        raise DatosInvalidos("Conjunto desconocido.")
    elegidos = list(tema.Ejemplo.objects.filter(conjunto=conjunto))
    return JsonResponse(tema.medir(tema.evaluar(elegidos, tema.umbrales_activos())))


@require_POST
@_responder_errores
def comparar(request, tema: Tema):
    """Compara unos límites con los activos, solo con los ejemplos de calibración.

    Los de evaluación quedan fuera a propósito: si se ajustaran los límites mirándolos,
    dejarían de medir cómo funciona la aplicación con ejemplos nuevos.
    """
    propuestos = _leer(request).get("umbrales")
    tema.comprobar_umbrales(propuestos)
    elegidos = list(tema.Ejemplo.objects.filter(conjunto=Conjunto.CALIBRACION))
    return JsonResponse(
        {
            "activos": tema.medir(tema.evaluar(elegidos, tema.umbrales_activos())),
            "propuestos": tema.medir(tema.evaluar(elegidos, propuestos)),
        }
    )


def _listar_configuraciones(tema: Tema) -> JsonResponse:
    guardadas = list(tema.Configuracion.objects.all())
    inicial = {
        "id": 0,
        "nombre": NOMBRE_INICIAL,
        "umbrales": tema.INICIALES,
        "activa": not any(c.activa for c in guardadas),
    }
    otras = [
        {"id": c.id, "nombre": c.nombre, "umbrales": tema.completar(c.umbrales), "activa": c.activa}
        for c in guardadas
    ]
    return JsonResponse({"configuraciones": [inicial, *otras]})


@require_http_methods(["GET", "POST"])
@_responder_errores
def configuraciones(request, tema: Tema):
    if request.method == "POST":
        datos = _leer(request)
        nombre, umbrales = datos.get("nombre"), datos.get("umbrales")
        if not isinstance(nombre, str) or not 0 < len(nombre.strip()) <= 40:
            raise DatosInvalidos("Escribe un nombre de hasta 40 caracteres.")
        nombre = nombre.strip()
        existe = tema.Configuracion.objects.filter(nombre__iexact=nombre).exists()
        if existe or nombre.lower() == NOMBRE_INICIAL.lower():
            raise DatosInvalidos("Ya existe una configuración con ese nombre.")
        tema.comprobar_umbrales(umbrales)
        tema.Configuracion.objects.create(nombre=nombre, umbrales=umbrales)
    return _listar_configuraciones(tema)


@require_POST
@_responder_errores
def activar(request, tema: Tema, id):
    """Aplica una configuración a la cámara en vivo. La número 0 es la inicial."""
    elegida = get_object_or_404(tema.Configuracion, id=id) if id else None
    tema.aplicar(tema.completar(elegida.umbrales) if elegida else tema.INICIALES)
    with transaction.atomic():
        tema.Configuracion.objects.filter(activa=True).update(activa=False)
        if elegida:
            tema.Configuracion.objects.filter(id=id).update(activa=True)
    return _listar_configuraciones(tema)


@require_http_methods(["DELETE"])
@_responder_errores
def configuracion(request, tema: Tema, id):
    elegida = get_object_or_404(tema.Configuracion, id=id)
    if elegida.activa:
        raise DatosInvalidos("Está en uso. Activa otra antes de borrarla.")
    elegida.delete()
    return _listar_configuraciones(tema)


# --- Exportación --------------------------------------------------------------


@require_GET
@_responder_errores
def exportar(request, tema: Tema, formato):
    todos = list(tema.Ejemplo.objects.order_by("id"))
    umbrales = tema.umbrales_activos()
    pruebas = tema.evaluar(todos, umbrales)
    if formato == "json":
        contenido = json.dumps(
            {
                "tema": tema.clave,
                "nota": "Evaluación de límites. El modelo de IA no ha sido reentrenado.",
                "umbrales": umbrales,
                "metricas": {
                    c: tema.medir(
                        [p for e, p in zip(todos, pruebas, strict=True) if e.conjunto == c]
                    )
                    for c in Conjunto.values
                },
                "ejemplos": [
                    _describir(tema, e, tema.resumir(p))
                    | {c: getattr(e, c) for c in ("ancho", "alto") if hasattr(e, c)}
                    | {"cuadros": e.cuadros}
                    for e, p in zip(todos, pruebas, strict=True)
                ],
            },
            ensure_ascii=False,
            indent=1,
        )
        tipo = "application/json"
    else:
        salida = io.StringIO()
        escritor = csv.writer(salida)
        escritor.writerow(
            ["id", "creado", "conjunto", *tema.COLUMNAS]
            + ["acierta", "estabilidad", "inferencia_ms", "retardo_ms", "condiciones"]
        )
        for e, p in zip(todos, pruebas, strict=True):
            r = tema.resumir(p)
            escritor.writerow(
                [e.id, e.creado.isoformat(timespec="seconds"), e.conjunto, *tema.fila(e, r)]
                + ["sí" if r["acierta"] else "no", r["estabilidad"]]
                + [e.inferencia_ms, e.retardo_ms, "; ".join(e.condiciones)]
            )
        contenido = "\ufeff" + salida.getvalue()  # la marca inicial permite abrirlo en Excel
        tipo = "text/csv; charset=utf-8"
    respuesta = HttpResponse(contenido, content_type=tipo)
    respuesta.headers["Content-Disposition"] = (
        f'attachment; filename="evaluacion_{tema.clave}.{formato}"'
    )
    return respuesta
