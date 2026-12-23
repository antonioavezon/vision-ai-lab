"""Recorrido de una imagen, desde la cámara hasta la explicación en español.

Las etapas 1, 2, 8 y 10 son comunes. Las demás existen dos veces: para las manos y para la cara.
Lo que se afirma sobre el entrenamiento de los modelos procede de las fichas que publica
Google (docs/02, secciones 2 y 9).
"""

from dataclasses import dataclass

from .lecciones import (
    CAPTURA,
    CLASIFICACION_MANOS,
    DETECCION_CARA,
    DETECCION_MANOS,
    GEOMETRIA_MANOS,
    PREPROCESO,
    Leccion,
)


@dataclass(frozen=True)
class Red:
    """Una red neuronal, y cómo la entrenó Google. Esta aplicación no la modifica."""

    nombre: str
    recibe: str
    entrega: str
    datos: str  # con qué se entrenó
    limites: str  # para qué no sirve, según su ficha
    autor: str = "Google"


@dataclass(frozen=True)
class Enlace:
    """Otra etapa donde aparece la misma idea."""

    tema: str
    numero: int
    texto: str

    @property
    def ancla(self) -> str:
        return ancla(self.tema, self.numero)


def ancla(tema: str, numero: int) -> str:
    """«3» es la etapa 3 de las manos; las de otros temas llevan su nombre delante."""
    return f"{numero}" if tema == "manos" else f"{tema}-{numero}"


@dataclass(frozen=True)
class Etapa:
    numero: int
    nombre: str
    origen: str  # IA, Cálculo, Interpretación o Cámara
    resumen: str
    entra: str
    ocurre: str
    sale: str
    tema: str = "ambos"  # manos, cara o ambos
    red: Red | None = None
    ademas: str = ""  # otro origen, si la etapa mezcla dos
    leccion: Leccion | None = None
    enlaces: tuple[Enlace, ...] = ()


ETAPAS = (
    Etapa(
        1,
        "Captura",
        "Cámara",
        "La cámara entrega una imagen, sin modificar.",
        "La luz que llega al sensor.",
        "La cámara mide la luz, forma la imagen y la comprime como JPEG para que quepa por el cable USB. El programa la recibe tal cual, sin espejarla ni retocarla. La misma imagen sirve para las manos y para la cara.",
        "Un archivo JPEG por cada imagen, unas 30 veces por segundo.",
        "ambos",
        leccion=CAPTURA,
        enlaces=(Enlace("manos", 7, "Por qué se comparan varias imágenes seguidas"),),
    ),
    Etapa(
        2,
        "Preprocesamiento",
        "Cálculo",
        "Se descomprime la imagen, se reduce y se aclara si está oscura.",
        "El JPEG de la cámara.",
        "Se descomprime y se obtiene, para cada píxel, su cantidad de rojo, verde y azul, en ese orden. Si la imagen es grande, se reduce a la mitad: es más rápido y elimina ruido. Si está oscura, se aclara y se suaviza. Nada de esto cambia lo que ves en el video.",
        "Una matriz de alto × ancho × 3 números, entre 0 y 255, que reciben ambos modelos.",
        "ambos",
        leccion=PREPROCESO,
        enlaces=(
            Enlace("manos", 3, "Qué queda de tu mano en la imagen reducida"),
            Enlace("cara", 3, "Qué queda de tu cara"),
        ),
    ),
    Etapa(
        3,
        "Detección",
        "IA",
        "Una red neuronal busca dónde hay una mano.",
        "La matriz de colores.",
        "Una red neuronal busca palmas en toda la imagen, aunque haya un rostro u otros objetos. Es la parte más costosa: cuando ya sigue una mano, usa su posición anterior y no vuelve a buscar.",
        "La región donde está cada mano, hasta un máximo de dos.",
        "manos",
        Red(
            "Detector de palmas",
            "La imagen entera, reducida a 192 × 192 píxeles.",
            "Dónde hay una palma y cómo está girada.",
            "Fotografías de manos tomadas con teléfonos, en lugares reales y con luz, ruido y movimiento variados, además de copias modificadas de ellas.",
            "Contar manos en una multitud, manos con guantes o tapadas por objetos, y cualquier forma de vigilancia o de reconocer a alguien.",
        ),
        leccion=DETECCION_MANOS,
        enlaces=(
            Enlace("cara", 3, "Cómo se busca una cara"),
            Enlace("manos", 4, "Qué hace la segunda red con esta región"),
        ),
    ),
    Etapa(
        4,
        "Puntos anatómicos",
        "IA",
        "Otra red sitúa 21 puntos en cada mano.",
        "La región de cada mano.",
        "Otra red neuronal sitúa 21 puntos: la muñeca y cuatro por dedo. También estima su profundidad y si la mano es izquierda o derecha. Aquí termina la IA: todo lo que sigue son cálculos que se pueden repetir a mano.",
        "21 puntos por mano, en píxeles y en centímetros, y su lado con una confianza.",
        "manos",
        Red(
            "Red de puntos de la mano",
            "La mano recortada, a 224 × 224 píxeles.",
            "21 puntos, el lado y si de verdad hay una mano.",
            "Las mismas fotografías, con los puntos marcados por personas. Nadie puede marcar la profundidad en una foto: se aprendió de manos sintéticas, dibujadas por computador a partir de un modelo tridimensional.",
            "Manos que sostienen objetos o llevan guantes. Un dedo tapado también recibe puntos, porque la red los imagina.",
        ),
    ),
    Etapa(
        5,
        "Geometría",
        "Cálculo",
        "Con esos puntos se miden distancias y ángulos entre huesos.",
        "Los puntos en centímetros, con sus tres dimensiones.",
        "Se trazan vectores entre articulaciones y se calcula el ángulo que forman. En tres dimensiones, porque en la imagen plana un dedo doblado hacia la cámara parece recto.",
        "Ángulos, longitudes y proporciones de cada dedo.",
        "manos",
        leccion=GEOMETRIA_MANOS,
        enlaces=(
            Enlace("cara", 5, "Las mismas operaciones, para medir una boca o un ojo"),
            Enlace("manos", 6, "Qué medida decide si el dedo está doblado"),
        ),
    ),
    Etapa(
        6,
        "Clasificación",
        "Interpretación",
        "Las medidas indican si cada dedo está extendido o doblado, o si no se puede saber.",
        "Las proporciones de cada dedo.",
        "Se compara cada medida con dos límites. Por encima del mayor, el dedo está extendido; por debajo del menor, doblado; en medio, parcialmente doblado. El pulgar necesita dos medidas, porque se dobla cruzando la palma.",
        "El estado de cada dedo y el motivo.",
        "manos",
        leccion=CLASIFICACION_MANOS,
        enlaces=(
            Enlace("cara", 6, "Otros límites, para decidir una expresión"),
            Enlace("manos", 7, "Por qué no basta con una sola imagen"),
        ),
    ),
    Etapa(
        7,
        "Seguimiento temporal",
        "Cálculo",
        "Se comparan varias imágenes seguidas para que el resultado no parpadee.",
        "El estado de cada dedo en las últimas imágenes.",
        "Se reconoce que la mano es la misma que en la imagen anterior y cada dedo toma el estado que más se repitió durante un instante. Así, un error de una sola imagen no se nota.",
        "Un resultado estable, a cambio de un pequeño retraso.",
        "manos",
    ),
    Etapa(
        3,
        "Detección",
        "IA",
        "Una red neuronal busca dónde hay un rostro.",
        "La matriz de colores.",
        "Una red neuronal pequeña busca rostros en un cuadrado de la imagen: primero el centro y, si no hay nadie, los lados. Así una cara lejana no queda diminuta. Encuentra que hay una cara, no de quién es.",
        "La región del rostro. Si hay varios, se usa el más grande.",
        "cara",
        Red(
            "BlazeFace",
            "Un cuadrado de la imagen, reducido a 128 × 128 píxeles.",
            "Dónde hay un rostro y seis puntos aproximados: ojos, nariz, boca y orejas.",
            "Fotografías de personas que dieron su consentimiento, tomadas con teléfonos en lugares reales y con luz, ruido y movimiento variados.",
            "Personas de espaldas, muy giradas o lejos, contar gente en una multitud, y cualquier forma de vigilancia o de reconocer a alguien.",
        ),
        leccion=DETECCION_CARA,
        enlaces=(
            Enlace("manos", 3, "Cómo se busca una mano"),
            Enlace("cara", 4, "Qué hace la segunda red con esta región"),
        ),
    ),
    Etapa(
        4,
        "Puntos del rostro",
        "IA",
        "Otra red sitúa 478 puntos en la cara.",
        "La región del rostro, con un margen del 25 %.",
        "Otra red neuronal cubre la cara con una malla de 478 puntos: contorno, cejas, ojos, iris, nariz y labios. Cada número es siempre el mismo lugar: el 1 es la punta de la nariz. También estima la profundidad.",
        "478 puntos con tres coordenadas.",
        "cara",
        Red(
            "Malla facial",
            "El rostro recortado, a 256 × 256 píxeles.",
            "478 puntos en tres dimensiones.",
            "Fotografías hechas con teléfonos, con los puntos marcados por personas. Dos personas tampoco los marcan igual: difieren un 2,56 % de la distancia entre los ojos, y la red se equivoca más o menos lo mismo. La profundidad se aprendió de caras sintéticas.",
            "Rostros tapados, muy girados o lejanos. La parte que no se ve también recibe puntos, porque la red los imagina.",
        ),
        enlaces=(
            Enlace("manos", 4, "La misma idea con 21 puntos en una mano"),
            Enlace("cara", 5, "Qué se lee en estos puntos"),
        ),
    ),
    Etapa(
        5,
        "Gestos y medidas",
        "IA",
        "Una tercera red convierte los puntos en gestos, y se comparan con medidas hechas a mano.",
        "146 de los 478 puntos. Ya no se usa la imagen.",
        "Una tercera red lee la posición de los puntos y dice cuánto se nota cada uno de 52 gestos, de 0 a 1: sonrisa, ceja baja, ojo cerrado… En paralelo, y sin IA, se miden distancias: cuánto se abre la boca respecto de su ancho, por ejemplo. Comparar ambas cosas ayuda a entender qué hay detrás de cada número.",
        "52 gestos entre 0 y 1, y ocho medidas.",
        "cara",
        Red(
            "Red de gestos",
            "146 puntos de la malla, sin ningún color ni píxel.",
            "52 gestos, entre 0 y 1.",
            "Personas grabadas en un laboratorio con varias cámaras mientras hacían expresiones de una lista. Con sus caras en tres dimensiones se generaron millones de ejemplos, que combinan rostros, gestos y giros. Los 52 gestos los definió un artista.",
            "Caras giradas más de 80° o de las que se ve menos de la mitad. Mide movimientos de la cara, no emociones.",
        ),
        ademas="Cálculo",
    ),
    Etapa(
        6,
        "Clasificación",
        "Interpretación",
        "Unas reglas comparan los gestos con límites y eligen la expresión.",
        "Once gestos, resumidos de los 52.",
        "Las reglas se prueban en orden y gana la primera que se cumple: ojos cerrados, guiño, enojo con dientes o boca abierta, sonrisa, sorpresa, enojo, tristeza… Si ninguna se cumple, la respuesta es «serio»: ni alegre, ni triste, ni enojado. Las cejas y las comisuras en reposo son distintas en cada persona, así que se comparan con tu cara seria, si la guardaste.",
        "La expresión visible y el motivo. No es lo que sientes: eso no se puede saber por la cara.",
        "cara",
    ),
    Etapa(
        7,
        "Estabilización",
        "Cálculo",
        "Se resumen varias imágenes seguidas para que un parpadeo no cambie el resultado.",
        "Los gestos de las últimas imágenes.",
        "De cada gesto se toma la mediana: el valor central, que ignora los extremos. Un parpadeo suele durar de 0,1 a 0,5 segundos: en una ventana de 0,8, casi todos quedan en minoría y no se notan.",
        "Una expresión estable, a cambio de reaccionar unos 0,4 segundos más tarde.",
        "cara",
    ),
    Etapa(
        8,
        "Interpretación",
        "Interpretación",
        "Los números se convierten en una frase en español.",
        "Los resultados estables de las manos y de la cara.",
        "Unas reglas gramaticales eligen las palabras según los datos. No hay ningún modelo de lenguaje: no puede añadir nada que no esté en ellos.",
        "Una descripción que se puede leer o escuchar.",
        "ambos",
    ),
    Etapa(
        10,
        "Entrenamiento con tus ejemplos",
        "IA",
        "Un clasificador pequeño aprende los estados que tú le enseñas.",
        "Los ejemplos que confirmaste en «Entrenamiento» y lo que se mide en cada imagen.",
        "Cada ejemplo se resume en una lista de rasgos: distancias entre dedos, o gestos, medidas "
        "y color de la cara. Entrenar es calcular cuánto fiarse de cada rasgo: pierde peso "
        "el que varía entre ejemplos de un mismo estado sin ayudar a distinguirlo de otro. Para reconocer, se mide "
        "la distancia de lo que se ve a cada ejemplo. Si está bastante cerca de uno, y claramente "
        "más que de los otros estados, se responde ese. Si no, deciden las reglas de la etapa 6.",
        "El estado que enseñaste, o nada. Las redes de Google no cambian: esto se entrena encima "
        "de ellas, en tu equipo.",
    ),
)
TEMAS = ("manos", "cara")
POR_TEMA = {t: tuple(e for e in ETAPAS if e.tema in (t, "ambos")) for t in TEMAS}


@dataclass(frozen=True)
class Paso:
    """Un paso del entrenamiento, que ocurrió antes y fuera de esta aplicación."""

    nombre: str
    explicacion: str
    manos: str
    cara: str
    identidad: str = ""  # solo con la prueba de concepto


APRENDIZAJE = (
    Paso(
        "Reunir ejemplos",
        "Una red no recibe instrucciones: recibe miles de ejemplos. Si faltan casos, fallará en ellos.",
        "Fotografías de teléfonos en lugares reales, y manos dibujadas por computador para aprender la profundidad.",
        "Fotografías de teléfonos, con consentimiento, para encontrar la cara y sus puntos. Para los gestos, personas grabadas en un laboratorio haciendo expresiones de una lista.",
    ),
    Paso(
        "Etiquetar",
        "Alguien indica la respuesta correcta de cada ejemplo. La red no puede ser mejor que sus etiquetas.",
        "Personas marcaron los puntos sobre cada foto.",
        "Once personas marcaron los puntos. Los gestos no se marcaron a mano: se calcularon a partir de la cara en tres dimensiones.",
    ),
    Paso(
        "Entrenar",
        "La red responde, se mide cuánto se equivocó y se corrigen un poco sus números internos. Se repite muchísimas veces, con copias giradas, oscurecidas o borrosas para que no memorice.",
        "Dos redes: una encuentra la palma y otra sitúa 21 puntos.",
        "Tres redes: una encuentra la cara, otra sitúa 478 puntos y la tercera los convierte en 52 gestos.",
    ),
    Paso(
        "Evaluar",
        "Se prueba con ejemplos que no se usaron para entrenar. Si solo se midiera con los conocidos, parecería mejor de lo que es.",
        "700 imágenes de 14 regiones del mundo, para comprobar que funciona parecido con todas las personas.",
        "1700 imágenes de 17 regiones. El error de los puntos fue de entre el 2 y el 3,3 % de la distancia entre los ojos.",
    ),
    Paso(
        "Usar",
        "El resultado es un archivo de números que ya no cambia. Aquí solo se consulta: tus imágenes no lo entrenan ni salen de tu equipo.",
        "Encima puedes ajustar los límites de cada dedo, en la etapa 9, y enseñar posturas propias, "
        "en la 10.",
        "Encima puedes ajustar los límites de cada expresión, en la etapa 9, y enseñar estados "
        "propios, en la 10.",
    ),
)
