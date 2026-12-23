from django.urls import path

from . import vistas

urlpatterns = [
    path("experimental/", vistas.reconoceme, name="experimental"),
    path("experimental/laboratorio/", vistas.rostros, name="experimental_laboratorio"),
    path("experimental/registro/", vistas.registro, name="experimental_registro"),
    path("experimental/ensayos.<formato:formato>", vistas.exportar, name="experimental_exportar"),
    path("api/experimental/<path:ruta>", vistas.api),
]
