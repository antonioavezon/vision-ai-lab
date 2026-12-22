"""Recorrido de una imagen, desde la cámara hasta la explicación en español."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Etapa:
    nombre: str
    descripcion: str
    origen: str
    fase: int  # fase del plan en la que se construye


ETAPAS = (
    Etapa("Captura", "La cámara entrega una imagen, sin modificar.", "Cámara", 4),
    Etapa(
        "Preprocesamiento",
        "Se descomprime la imagen y se ordenan los colores como espera el modelo.",
        "Cálculo",
        5,
    ),
    Etapa("Detección", "Una red neuronal busca dónde hay una mano.", "IA", 5),
    Etapa("Puntos anatómicos", "Otra red sitúa 21 puntos en cada mano.", "IA", 6),
    Etapa("Geometría", "Con esos puntos se miden distancias y ángulos entre huesos.", "Cálculo", 7),
    Etapa(
        "Clasificación",
        "Los ángulos indican si cada dedo está extendido o doblado, o si no se puede saber.",
        "Cálculo",
        8,
    ),
    Etapa(
        "Estabilización",
        "Se comparan varias imágenes seguidas para que el resultado no parpadee.",
        "Cálculo",
        9,
    ),
    Etapa("Interpretación", "Los números se convierten en una frase en español.", "Reglas", 10),
)
