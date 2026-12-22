from django.urls import path, re_path

from panel import animo, calibracion, preferencias, vistas

urlpatterns = [
    path("", vistas.camara, name="camara"),
    path("entrenamiento/", vistas.entrenamiento, name="entrenamiento"),
    path("entrenamiento/calibracion/", calibracion.pagina, name="calibracion"),
    path("configurar/", preferencias.pagina, name="configurar"),
    path("consulta/", vistas.consulta, name="consulta"),
    path("recorrido/", vistas.recorrido, name="recorrido"),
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
    path("api/historial", vistas.historial),
    path("api/estado", vistas.estado, name="estado"),
    path("api/ejemplos", calibracion.ejemplos),
    path("api/ejemplos/<int:id>", calibracion.ejemplo),
    path("api/metricas/<slug:conjunto>", calibracion.metricas),
    path("api/comparar", calibracion.comparar),
    path("api/configuraciones", calibracion.configuraciones),
    path("api/configuraciones/<int:id>", calibracion.configuracion),
    path("api/configuraciones/<int:id>/activar", calibracion.activar),
    re_path(r"^api/exportar\.(?P<formato>csv|json)$", calibracion.exportar, name="exportar"),
    path("health", vistas.salud, name="salud"),
]
