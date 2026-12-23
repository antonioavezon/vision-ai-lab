"""Páginas, paso de peticiones a «vision» y exportación de los ensayos."""

import csv
import io
import json
import re

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods

from ..servicios import ErrorVision, _enviar
from .acceso import solo_este_equipo

CUERPO_MAXIMO = 10_000
# Lo único que se deja pasar. «vision» vuelve a comprobar los datos.
PERMITIDAS = tuple(
    (metodo, re.compile(patron))
    for metodo, patron in (
        ("GET", r"estado"),
        ("GET", r"detalle/\d+/\d+"),
        ("PUT", r"ajustes"),
        ("POST", r"muestras"),
        ("POST", r"muestras/\d+"),
        ("DELETE", r"muestras/\d+"),
        ("DELETE", r"personas/\d+"),
        ("DELETE", r"referencias/\d+"),
        ("DELETE", r"galeria"),
        ("PUT", r"galeria/guardada"),
        ("POST", r"ensayos"),
        ("DELETE", r"ensayos"),
    )
)


@solo_este_equipo
@require_GET
@ensure_csrf_cookie
def reconoceme(request):
    return render(request, "panel/experimental/reconoceme.html", {"pagina": "reconoceme"})


@solo_este_equipo
@require_GET
@ensure_csrf_cookie
def rostros(request):
    return render(request, "panel/experimental/rostros.html", {"pagina": "rostros"})


@solo_este_equipo
@require_GET
@ensure_csrf_cookie
def registro(request):
    return render(request, "panel/experimental/registro.html", {"pagina": "registro"})


@solo_este_equipo
@require_http_methods(["GET", "PUT", "POST", "DELETE"])
def api(request, ruta: str):
    if not any(request.method == m and p.fullmatch(ruta) for m, p in PERMITIDAS):
        return JsonResponse({"error": "Esa operación no existe."}, status=404)
    datos = None
    if request.method in ("PUT", "POST"):
        try:
            datos = json.loads(request.body[: CUERPO_MAXIMO + 1])
        except ValueError:
            datos = None
        if not isinstance(datos, dict):
            return JsonResponse({"error": "La petición no es válida."}, status=400)
    try:
        return JsonResponse(_enviar(request.method, f"/experimental/{ruta}", datos))
    except ErrorVision as error:
        return JsonResponse({"error": str(error)}, status=error.codigo)


def _aplanar(ensayo: dict) -> dict:
    """Una fila por ensayo: los grupos pasan a ser columnas."""
    fila = {}
    for clave, valor in ensayo.items():
        if isinstance(valor, dict):
            for sub, v in valor.items():
                if isinstance(v, dict):
                    fila |= {f"{clave}.{sub}.{k}": x for k, x in v.items()}
                else:
                    fila[f"{clave}.{sub}"] = v
        elif isinstance(valor, list):
            fila[clave] = "; ".join(map(str, valor))
        else:
            fila[clave] = valor
    return fila


@solo_este_equipo
@require_GET
def exportar(request, formato: str):
    """Métricas de los ensayos. Nunca hay imágenes, vectores ni nombres."""
    try:
        ensayos = _enviar("GET", "/experimental/estado")["ensayos"]["terminados"]
    except ErrorVision as error:
        return JsonResponse({"error": str(error)}, status=error.codigo)
    if formato == "json":
        nota = "Prueba de concepto. Similitud coseno: no es una probabilidad."
        contenido = json.dumps({"nota": nota, "ensayos": ensayos}, ensure_ascii=False, indent=1)
        tipo = "application/json"
    else:
        filas = [_aplanar(e) for e in ensayos]
        columnas = list(dict.fromkeys(c for f in filas for c in f))
        salida = io.StringIO()
        escritor = csv.DictWriter(salida, columnas)
        escritor.writeheader()
        # Una celda que empieza por estos signos se ejecutaría como fórmula al abrirla.
        escritor.writerows(
            {c: f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v for c, v in f.items()}
            for f in filas
        )
        contenido = "\ufeff" + salida.getvalue()
        tipo = "text/csv; charset=utf-8"
    respuesta = HttpResponse(contenido, content_type=tipo)
    respuesta.headers["Content-Disposition"] = f'attachment; filename="ensayos_rostros.{formato}"'
    return respuesta
