from django.urls import path

from panel import vistas

urlpatterns = [
    path("", vistas.camara, name="camara"),
    path("recorrido/", vistas.recorrido, name="recorrido"),
    path("acerca/", vistas.acerca, name="acerca"),
    path("entrar/", vistas.entrar, name="entrar"),
    path("api/estado", vistas.estado, name="estado"),
    path("health", vistas.salud, name="salud"),
]
