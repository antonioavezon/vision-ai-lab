"""Ejemplos etiquetados por el usuario y configuraciones de límites.

Nunca se guarda la imagen: de las manos, los puntos que estimó el modelo; del rostro, diez
gestos y el giro de la cabeza, que no permiten reconstruirlo ni reconocer a nadie.
"""

from django.db import models


class Ejemplo(models.Model):
    class Conjunto(models.TextChoices):
        CALIBRACION = "calibracion", "Calibración"
        EVALUACION = "evaluacion", "Evaluación"

    creado = models.DateTimeField(auto_now_add=True)
    conjunto = models.CharField(max_length=12, choices=Conjunto)
    lado = models.CharField(max_length=10)  # el esperado
    estados = models.JSONField()  # los esperados, del pulgar al meñique
    condiciones = models.JSONField(default=list)
    ancho = models.PositiveIntegerField()
    alto = models.PositiveIntegerField()
    # Puntos y lado en varias imágenes seguidas. Vacío si el modelo no vio ninguna mano.
    cuadros = models.JSONField(default=list)
    inferencia_ms = models.FloatField(null=True)
    retardo_ms = models.FloatField(null=True)

    class Meta:
        ordering = ["-id"]


class Configuracion(models.Model):
    nombre = models.CharField(max_length=40, unique=True)
    creada = models.DateTimeField(auto_now_add=True)
    umbrales = models.JSONField()
    activa = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["activa"], condition=models.Q(activa=True), name="una_sola_activa"
            )
        ]


class EjemploCara(models.Model):
    creado = models.DateTimeField(auto_now_add=True)
    conjunto = models.CharField(max_length=12, choices=Ejemplo.Conjunto)
    expresion = models.CharField(max_length=20)  # la esperada
    condiciones = models.JSONField(default=list)
    # Gestos y giro en varias imágenes seguidas. Vacío si el modelo no vio ningún rostro.
    cuadros = models.JSONField(default=list)
    inferencia_ms = models.FloatField(null=True)
    retardo_ms = models.FloatField(null=True)

    class Meta:
        ordering = ["-id"]


class ConfiguracionCara(models.Model):
    nombre = models.CharField(max_length=40, unique=True)
    creada = models.DateTimeField(auto_now_add=True)
    umbrales = models.JSONField()
    activa = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["activa"], condition=models.Q(activa=True), name="una_sola_activa_cara"
            )
        ]


class Estado(models.Model):
    """Un estado que enseña el usuario: «burla», «enojado», una postura de la mano…"""

    CONTRAEJEMPLOS = ""  # nombre reservado: lo que no es ninguno de los demás

    tema = models.CharField(max_length=10)  # manos o cara
    nombre = models.CharField(max_length=30, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["tema", "nombre"], name="estado_unico_por_tema")
        ]


class Muestra(models.Model):
    """Un ejemplo confirmado. Contiene medidas, nunca la imagen."""

    estado = models.ForeignKey(Estado, on_delete=models.CASCADE, related_name="muestras")
    creada = models.DateTimeField(auto_now_add=True)
    cuadros = models.JSONField()

    class Meta:
        ordering = ["id"]


class Preferencia(models.Model):
    """Ajustes elegidos en «Configurar». Valen para todos los equipos que se conecten."""

    clave = models.CharField(max_length=20, primary_key=True)
    valor = models.JSONField()
