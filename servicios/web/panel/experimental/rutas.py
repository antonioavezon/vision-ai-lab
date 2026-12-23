from django.urls import path

from . import vistas

urlpatterns = [
    path("experimental/", vistas.rostros, name="experimental"),
    path("experimental/registro/", vistas.registro, name="experimental_registro"),
    path("experimental/ensayos.<formato:formato>", vistas.exportar, name="experimental_exportar"),
    path("api/experimental/<path:ruta>", vistas.api),
]
