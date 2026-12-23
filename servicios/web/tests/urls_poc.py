"""Las direcciones de la aplicación con la prueba de concepto activada."""

from django.urls import include, path

from configuracion.urls import urlpatterns as habituales

urlpatterns = [*habituales, path("", include("panel.experimental.rutas"))]
