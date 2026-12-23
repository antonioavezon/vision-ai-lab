from django.conf import settings
from django.urls import include, path, register_converter
from django.views.generic import RedirectView

from panel import animo, aprendizaje, calibracion, preferencias, vistas
from panel.temas import ConversorFormato, ConversorTema

register_converter(ConversorTema, "tema")
register_converter(ConversorFormato, "formato")

urlpatterns = [
    path("", vistas.camara, name="camara"),
    path("como-funciona/", vistas.como_funciona, name="como_funciona"),
    path("como-funciona/calibracion/<tema:tema>/", calibracion.pagina, name="calibracion"),
    path("entrenamiento/", aprendizaje.pagina, name="entrenamiento"),
    path("configurar/", preferencias.pagina, name="configurar"),
    path("consulta/", vistas.consulta, name="consulta"),
    # Direcciones de versiones anteriores.
    path("recorrido/", RedirectView.as_view(pattern_name="como_funciona")),
    path(
        "entrenamiento/calibracion/", RedirectView.as_view(url="/como-funciona/calibracion/manos/")
    ),
    path(
        "entrenamiento/calibracion/<tema:tema>/", RedirectView.as_view(pattern_name="calibracion")
    ),
    path("acerca/", vistas.acerca, name="acerca"),
    path("entrar/", vistas.entrar, name="entrar"),
    path("api/interpretacion", vistas.interpretacion, name="interpretacion"),
    path("api/consulta", vistas.preguntar),
    path("api/preferencias/voz", preferencias.cambiar_voz),
    path("api/preferencias/video", preferencias.cambiar_video),
    path("api/preferencias/temperatura", preferencias.cambiar_temperatura),
    path("api/preferencias/imagen", preferencias.imagen),
    path("api/voz", vistas.voz),
    path("api/animo", animo.animo),
    path("api/animo/cara-seria", animo.cara_seria),
    path("api/codigo/<slug:nombre>", vistas.codigo),
    path("api/historial", vistas.historial),
    path("api/estado", vistas.estado, name="estado"),
    path("api/<tema:tema>/ejemplos", calibracion.ejemplos),
    path("api/<tema:tema>/ejemplos/<int:id>", calibracion.ejemplo),
    path("api/<tema:tema>/metricas/<slug:conjunto>", calibracion.metricas),
    path("api/<tema:tema>/comparar", calibracion.comparar),
    path("api/<tema:tema>/configuraciones", calibracion.configuraciones),
    path("api/<tema:tema>/configuraciones/<int:id>", calibracion.configuracion),
    path("api/<tema:tema>/configuraciones/<int:id>/activar", calibracion.activar),
    path("api/<tema:tema>/exportar.<formato:formato>", calibracion.exportar, name="exportar"),
    path("api/<tema:tema>/estados", aprendizaje.estados),
    path("api/<tema:tema>/estados/<int:id>", aprendizaje.estado),
    path("api/<tema:tema>/estados/<int:id>/muestras", aprendizaje.muestras),
    path("api/<tema:tema>/contraejemplos", aprendizaje.contraejemplos),
    path("api/<tema:tema>/muestras/<int:id>", aprendizaje.muestra),
    path("health", vistas.salud, name="salud"),
]

if settings.POC_ROSTROS:
    urlpatterns.append(path("", include("panel.experimental.rutas")))
