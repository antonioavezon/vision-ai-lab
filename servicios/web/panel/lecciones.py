"""Contenido de las lecciones de «Cómo funciona».

Cada lección responde cinco preguntas, se puede escuchar paso a paso y permite profundizar.
«senal» indica qué se dibuja o destaca mientras se explica un paso (static/panel/senales.js).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Escena:
    """Un paso de la explicación guiada: lo que se dice y lo que se señala a la vez."""

    texto: str
    senal: str


@dataclass(frozen=True)
class Formula:
    formula: str
    significado: str


@dataclass(frozen=True)
class Fragmento:
    """«id» es el nombre de la función en codigo.py, de «vision»."""

    id: str
    explicacion: str


@dataclass(frozen=True)
class Leccion:
    viendo: str
    como: str
    informacion: str
    cambia: str
    resultado: str
    guia: tuple[Escena, ...]
    tecnica: tuple[str, ...]
    formulas: tuple[Formula, ...]
    codigo: tuple[Fragmento, ...]

    @property
    def preguntas(self) -> tuple[tuple[str, str], ...]:
        """La primera, «¿Qué estamos viendo?», encabeza la lección."""
        return (
            ("¿Cómo lo hace la aplicación?", self.como),
            ("¿Qué información obtiene?", self.informacion),
            ("¿Qué sucede si cambias algo?", self.cambia),
            ("¿Cómo llega al resultado?", self.resultado),
        )


GEOMETRIA_MANOS = Leccion(
    viendo="Un dedo se dobla como una puerta: gira sobre una bisagra. Tus dedos tienen varias, y "
    "aquí se mide cuánto está abierta cada una.",
    como="Une los puntos de la etapa anterior con flechas y calcula el ángulo que forman. No "
    "interviene ninguna red neuronal: con los mismos puntos sale siempre el mismo número.",
    informacion="Tres ángulos por dedo, el largo de sus huesos y lo recto que está.",
    cambia="Al doblar el dedo, el ángulo baja. Si giras o alejas la mano sin doblarlo, debería "
    "quedarse casi igual, porque solo importa hacia dónde apuntan los dos huesos.",
    resultado="Con las dos flechas que salen de la articulación y una operación, el producto "
    "escalar. Abajo la tienes paso a paso, con tus números.",
    guia=(
        Escena("Este es el dedo elegido. Puedes cambiarlo con los botones de colores.", "dedo"),
        Escena(
            "Estos puntos son sus articulaciones: los sitios por los que se dobla. Los situó la "
            "red neuronal de la etapa cuatro.",
            "dedo articulaciones",
        ),
        Escena(
            "Desde la articulación salen dos flechas, una hacia cada hueso vecino. En matemáticas "
            "se llaman vectores.",
            "dedo vectores",
        ),
        Escena(
            "El ángulo es la abertura entre las dos flechas. Ciento ochenta grados es un dedo "
            "recto; noventa, una esquina.",
            "dedo vectores arco",
        ),
        Escena(
            "Dobla el dedo despacio. El arco se cierra, el número baja y la línea del gráfico cae.",
            "dedo arco grafico",
        ),
        Escena(
            "Un detalle importante: el ángulo describe el dedo, pero no decide si está doblado. "
            "Eso ocurre en la etapa seis, con otra medida.",
            "dedo arco",
        ),
    ),
    tecnica=(
        (
            "Los puntos llegan en metros y con tres coordenadas, x, y, z. Se usan esos, y no los de la "
            "pantalla, porque en una imagen plana un dedo doblado hacia la cámara parece recto."
        ),
        (
            "El arco se dibuja sobre la imagen, que es plana, y el número se calcula en el espacio. Si "
            "el dedo apunta hacia la cámara, pueden no coincidir a la vista: vale el número."
        ),
        (
            "La profundidad la estima la red a partir de una sola cámara. Por eso los centímetros son "
            "aproximados. Los ángulos y las proporciones no dependen de esa escala."
        ),
    ),
    formulas=(
        Formula("u = A − B      v = C − B", "Dos vectores que salen de la articulación B."),
        Formula("u · v = u₁v₁ + u₂v₂ + u₃v₃", "Producto escalar: multiplicar por parejas y sumar."),
        Formula("|u| = √(u · u)", "Longitud de un vector."),
        Formula(
            "cos θ = (u · v) / (|u| × |v|)",
            "Al dividir por las longitudes solo queda la dirección. θ es el ángulo.",
        ),
    ),
    codigo=(
        Fragmento(
            "angulo",
            "Recibe los tres puntos y devuelve los grados. Si dos puntos coinciden no hay "
            "dirección, y responde que no lo sabe.",
        ),
        Fragmento("medir-dedo", "Reúne las medidas de un dedo: ángulos, huesos y rectitud."),
    ),
)

CLASIFICACION_MANOS = Leccion(
    viendo="Una medida se convierte en una palabra: extendido, doblado o a medias.",
    como="Compara dos distancias. Al estirar el índice, la punta queda más lejos de la muñeca que "
    "la articulación del medio. Al doblarlo, la punta vuelve.",
    informacion="El estado de cada dedo y el motivo, con los números que lo justifican.",
    cambia="Al mover el límite, el mismo dedo pasa a llamarse de otra forma. La medida no cambia: "
    "cambia el criterio.",
    resultado="Se divide una distancia por la otra y se siguen unas preguntas en orden. Los límites "
    "los eligieron personas, probando con 179 manos y comprobando después con otras 180.",
    guia=(
        Escena(
            "Esta línea va desde la muñeca hasta la punta del dedo.",
            "dedo punta",
        ),
        Escena(
            "Y esta otra, desde la muñeca hasta la articulación del medio.",
            "dedo punta media",
        ),
        Escena(
            "Se divide la primera por la segunda. El resultado se llama alejamiento: si es mayor "
            "que uno, la punta está más lejos.",
            "dedo punta media fraccion",
        ),
        Escena(
            "Para no confundir un gancho con un dedo estirado, también se mide si está recto: la "
            "línea directa comparada con el camino que sigue el dedo.",
            "dedo recta",
        ),
        Escena(
            "Con esas dos medidas se responden estas preguntas, de arriba abajo. La respuesta "
            "destacada es la de tu dedo ahora.",
            "dedo punta media decision",
        ),
        Escena(
            "Dobla el dedo y mira cómo cambia el camino. El pulgar es distinto: se mide respecto "
            "del nudillo del meñique, porque se dobla cruzando la palma.",
            "dedo punta media decision",
        ),
    ),
    tecnica=(
        (
            "Se usan dos límites en lugar de uno. Entre ambos queda una zona intermedia, «parcialmente "
            "doblado», para no saltar de una respuesta a otra con un movimiento mínimo."
        ),
        (
            "El ángulo de la etapa 5 baja a la vez que el alejamiento, y por eso parece que decide. No "
            "se usa: el alejamiento resume el dedo entero en un solo número."
        ),
        (
            "Al ser una división, el resultado no depende del tamaño de tu mano ni de su distancia a la "
            "cámara. Con la mano muy pequeña en la imagen no se responde, porque los puntos fallan más."
        ),
        (
            "Esto es una interpretación, no una medida: otras personas podrían haber elegido otros "
            "límites. Puedes ajustarlos con tus propios ejemplos en la etapa 9."
        ),
    ),
    formulas=(
        Formula(
            "alejamiento = |punta − muñeca| / |media − muñeca|",
            "En el pulgar, la referencia es el nudillo del meñique.",
        ),
        Formula(
            "rectitud = |punta − nudillo| / suma de los huesos",
            "Vale 1 si el dedo es una línea recta.",
        ),
        Formula(
            "extendido  si  alejamiento ≥ alto  y  rectitud ≥ mínima",
            "Doblado si alejamiento ≤ bajo. En cualquier otro caso, parcialmente doblado.",
        ),
    ),
    codigo=(
        Fragmento("alejamiento", "Calcula la división de las dos distancias."),
        Fragmento("clasificar-largo", "Las preguntas, en orden, para los cuatro dedos largos."),
        Fragmento("clasificar-pulgar", "El pulgar exige que sus dos medidas estén de acuerdo."),
    ),
)
