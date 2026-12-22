"""Recorrido de una imagen, desde la cámara hasta la explicación en español."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Etapa:
    numero: int
    nombre: str
    origen: str
    resumen: str
    entra: str
    ocurre: str
    sale: str


ETAPAS = (
    Etapa(
        1,
        "Captura",
        "Cámara",
        "La cámara entrega una imagen, sin modificar.",
        "La luz que llega al sensor.",
        "La cámara mide la luz, forma la imagen y la comprime como JPEG para que quepa por el "
        "cable USB. El programa la recibe tal cual, sin espejarla ni retocarla.",
        "Un archivo JPEG por cada imagen, unas 30 veces por segundo.",
    ),
    Etapa(
        2,
        "Preprocesamiento",
        "Cálculo",
        "Se descomprime la imagen, se reduce y se aclara si está oscura.",
        "El JPEG de la cámara.",
        "Se descomprime y se obtiene, para cada píxel, su cantidad de rojo, verde y azul, en ese "
        "orden. Si la imagen es grande, se reduce a la mitad: es más rápido y elimina ruido. Si "
        "está oscura, se aclara y se suaviza. Nada de esto cambia lo que ves en el "
        "video.",
        "Una matriz de alto × ancho × 3 números, entre 0 y 255.",
    ),
    Etapa(
        3,
        "Detección",
        "IA",
        "Una red neuronal busca dónde hay una mano.",
        "La matriz de colores.",
        "Una red neuronal entrenada con miles de fotografías busca palmas en toda la imagen, "
        "aunque haya un rostro u otros objetos. Es la parte más costosa: cuando ya sigue una "
        "mano, usa su posición anterior y no vuelve a buscar.",
        "La región donde está cada mano, hasta un máximo de dos.",
    ),
    Etapa(
        4,
        "Puntos anatómicos",
        "IA",
        "Otra red sitúa 21 puntos en cada mano.",
        "La región de cada mano.",
        "Otra red neuronal sitúa 21 puntos: la muñeca y cuatro por dedo. También estima su "
        "profundidad y si la mano es izquierda o derecha. Aquí termina la IA: todo lo que sigue "
        "son cálculos que se pueden repetir a mano.",
        "21 puntos por mano, en píxeles y en centímetros, y su lado con una confianza.",
    ),
    Etapa(
        5,
        "Geometría",
        "Cálculo",
        "Con esos puntos se miden distancias y ángulos entre huesos.",
        "Los puntos en centímetros, con sus tres dimensiones.",
        "Se trazan vectores entre articulaciones y se calcula el ángulo que forman. En tres "
        "dimensiones, porque en la imagen plana un dedo doblado hacia la cámara parece recto.",
        "Ángulos, longitudes y proporciones de cada dedo.",
    ),
    Etapa(
        6,
        "Clasificación",
        "Cálculo",
        "Las medidas indican si cada dedo está extendido o doblado, o si no se puede saber.",
        "Las proporciones de cada dedo.",
        "Se compara cada medida con dos límites. Por encima del mayor, el dedo está extendido; "
        "por debajo del menor, doblado; en medio, parcialmente doblado. El pulgar necesita dos "
        "medidas, porque se dobla cruzando la palma.",
        "El estado de cada dedo y el motivo.",
    ),
    Etapa(
        7,
        "Seguimiento temporal",
        "Cálculo",
        "Se comparan varias imágenes seguidas para que el resultado no parpadee.",
        "El estado de cada dedo en las últimas imágenes.",
        "Se reconoce que la mano es la misma que en la imagen anterior y cada dedo toma el estado "
        "que más se repitió durante un instante. Así, un error de una sola imagen no se nota.",
        "Un resultado estable, a cambio de un pequeño retraso.",
    ),
    Etapa(
        8,
        "Interpretación",
        "Reglas",
        "Los números se convierten en una frase en español.",
        "El resultado estable.",
        "Unas reglas gramaticales eligen las palabras según los datos. No hay ningún modelo de "
        "lenguaje: no puede añadir nada que no esté en ellos.",
        "Una descripción que se puede leer o escuchar.",
    ),
)
