"""Datos que se muestran en «Acerca de»."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Autor:
    nombre: str
    descripcion: str  # se lee a continuación del nombre


AUTOR = Autor(
    nombre="Antonio Avezon",
    descripcion=(
        "ingeniero especializado en desarrollo informático, "
        "tecnologías asistidas con inteligencia artificial."
    ),
)
