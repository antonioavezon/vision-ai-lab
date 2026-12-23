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

CAPTURA = Leccion(
    viendo="Una imagen parece continua, pero está hecha de cuadraditos de un solo color. Se llaman "
    "píxeles, y para la máquina son lo único que existe.",
    como="La cámara mide la luz que llega a cada punto de su sensor y entrega una fotografía unas 30 "
    "veces por segundo. Un video es eso: muchas fotos seguidas.",
    informacion="Una cuadrícula de colores y el momento en que se tomó. Nada más: ni manos, ni caras, "
    "ni objetos.",
    cambia="Al ampliar no aparece más detalle, solo cuadrados más grandes. Si mueves la mano deprisa, "
    "cambia mucho de una imagen a la siguiente.",
    resultado="La cámara comprime cada foto en formato JPEG para que quepa por el cable USB. El "
    "programa guarda las últimas en memoria un instante y las descarta.",
    guia=(
        Escena("Esta es la imagen tal como llega de la cámara, sin espejar ni retocar.", "zona"),
        Escena(
            "Mira dentro del cuadro. Aquí está ampliado: lo que parecía liso son cuadrados, y cada uno "
            "tiene un solo color.",
            "zona lupa",
        ),
        Escena(
            "Mueve el aumento. Ampliar no añade información: la cámara no vio más de lo que hay.",
            "zona lupa aumento",
        ),
        Escena(
            "Y estas son las últimas imágenes, una detrás de otra. Mueve la mano delante de la cámara "
            "y verás un paso en cada una.",
            "tira",
        ),
    ),
    tecnica=(
        (
            "Con 1280 × 720 hay 921.600 píxeles. Sin comprimir, cada imagen ocuparía 2,6 MiB, y 30 por "
            "segundo no cabrían por una conexión USB 2.0."
        ),
        (
            "JPEG ahorra espacio descartando diferencias que el ojo apenas nota. Al ampliar mucho se ven "
            "bloques de 8 × 8 píxeles: son la huella de esa compresión, no de la cámara."
        ),
        (
            "Cada imagen lleva el instante en que se leyó. Con él se calculan los retrasos y se sigue una "
            "mano de una imagen a la siguiente."
        ),
    ),
    formulas=(
        Formula("píxeles = ancho × alto", "1280 × 720 = 921.600."),
        Formula("bytes = ancho × alto × 3", "Tres números por píxel: rojo, verde y azul."),
        Formula("tiempo entre imágenes = 1 / FPS", "A 30 FPS, 33 milisegundos."),
    ),
    codigo=(
        Fragmento(
            "leer-camara",
            "Pide una imagen, anota el instante y comprueba que el JPEG no llegó dañado.",
        ),
    ),
)

PREPROCESO = Leccion(
    viendo="Cada píxel son tres números, de 0 a 255: cuánto rojo, cuánto verde y cuánto azul.",
    como="Descomprime la foto, la reduce si es grande y la aclara si está oscura. Después la entrega a "
    "las redes como una tabla de números.",
    informacion="Una tabla con tantas filas como la altura, tantas columnas como el ancho y tres "
    "números en cada casilla.",
    cambia="Al bajar la resolución varios píxeles se convierten en uno. El detalle que se pierde no "
    "vuelve, aunque amplíes la imagen después.",
    resultado="Para reducir se promedian los píxeles vecinos. Para aclarar se multiplican todos los "
    "números por la misma cantidad.",
    guia=(
        Escena("Toca cualquier punto de la imagen. Ese es el píxel que examinamos.", "zona"),
        Escena(
            "Tiene tres números. Mezclando esas cantidades de luz roja, verde y azul, la pantalla forma "
            "su color.",
            "zona pixel",
        ),
        Escena(
            "Esta tabla son sus vecinos en un solo color. Así ve la imagen un ordenador: no ve una mano, "
            "ve números.",
            "zona tabla",
        ),
        Escena(
            "Baja la resolución. De cada grupo de píxeles queda uno, con el promedio. Primero se pierden "
            "los bordes finos y después las formas.",
            "reducir",
        ),
        Escena(
            "Las redes trabajan con imágenes muy pequeñas, de 128 a 256 píxeles. Por eso una mano "
            "lejana es difícil: apenas le quedan unos pocos.",
            "reducir",
        ),
    ),
    tecnica=(
        (
            "Desde 1280 píxeles de ancho, la imagen se reduce a la mitad al descomprimirla. Es más rápido y "
            "el promedio elimina parte del ruido."
        ),
        (
            "Si la imagen está oscura se aclara hasta cinco veces y se suaviza, porque aclarar también "
            "amplifica el ruido."
        ),
        (
            "OpenCV entrega los colores en orden azul, verde y rojo; los modelos esperan rojo, verde y azul. "
            "Confundirlos no da ningún error: solo empeora el resultado sin avisar."
        ),
        (
            "Los números de esta página se leen en tu navegador, de la misma foto. Pueden diferir un poco de "
            "los que recibe la red, que ya está reducida."
        ),
    ),
    formulas=(
        Formula(
            "color = (R, G, B)     0 ≤ valor ≤ 255", "Un byte por color: 256 valores posibles."
        ),
        Formula(
            "promedio = (a + b + c + d) / 4", "Al reducir a la mitad, de cuatro píxeles queda uno."
        ),
        Formula("aclarado = mínimo(255, valor × ganancia)", "Lo que pasa de 255 se queda en 255."),
    ),
    codigo=(
        Fragmento("preparar", "Descomprime, reduce, aclara y ordena los colores."),
        Fragmento("aclarar", "Calcula cuánto hay que aclarar y suaviza el resultado."),
    ),
)

DETECCION_MANOS = Leccion(
    viendo="Antes de contar dedos hay que saber dónde está la mano. Encontrar algo y entenderlo son dos "
    "pasos distintos.",
    como="Una red neuronal busca palmas en la imagen entera, reducida a 192 × 192. Busca palmas y no "
    "manos, porque una palma cambia menos de forma que unos dedos.",
    informacion="Una región por mano, hasta un máximo de dos. Todavía no sabe nada de los dedos.",
    cambia="Al alejarte, la mano ocupa menos píxeles hasta que la red deja de verla.",
    resultado="La red aprendió qué zonas parecen una palma viendo muchas fotografías. Mientras sigue la "
    "mano, usa el sitio donde estaba y no vuelve a buscar en toda la imagen.",
    guia=(
        Escena("Este recuadro dice dónde está tu mano.", "recuadro"),
        Escena("Se mide en píxeles: este es su ancho y este, su alto.", "recuadro medidas"),
        Escena(
            "Aquí está la imagen como la recibe la red, mucho más pequeña. Fíjate en lo que queda de tu "
            "mano.",
            "recuadro entrada",
        ),
        Escena(
            "Aléjate despacio. La línea baja, la mano se hace diminuta y llega un momento en que se "
            "pierde.",
            "recuadro medidas grafico",
        ),
    ),
    tecnica=(
        (
            "El recuadro que ves no es el que usa la red por dentro, que no lo entrega. Se calcula después: "
            "es el menor rectángulo que contiene los 21 puntos, con un margen del 12 %."
        ),
        (
            "Buscar en toda la imagen es lo más costoso. Por eso solo se hace al principio o cuando la mano "
            "se pierde."
        ),
        "La reducción a 192 × 192 ocurre dentro del modelo. Aquí se reproduce de forma aproximada.",
    ),
    formulas=(
        Formula(
            "píxeles en la red = ancho de la mano × 192 / ancho de la imagen",
            "Una mano de 200 píxeles en una imagen de 1280 queda en 30.",
        ),
        Formula(
            "x₀ = mínimo(x) − margen     x₁ = máximo(x) + margen", "Así se obtiene el recuadro."
        ),
    ),
    codigo=(
        Fragmento(
            "detectar-manos", "Entrega la imagen a MediaPipe y recoge las manos encontradas."
        ),
        Fragmento("recuadro", "Calcula el rectángulo a partir de los puntos."),
    ),
)

DETECCION_CARA = Leccion(
    viendo="La red no ve tu cara como tú: ve un cuadrado muy pequeño, y en él tiene que encontrarla.",
    como="Recibe un cuadrado de la imagen reducido a 128 × 128. Prueba primero el centro y, si no hay "
    "nadie, un lado y después el otro.",
    informacion="Dónde hay una cara. No de quién es, ni qué expresión tiene.",
    cambia="Si te mueves a un lado, te encuentra otro de los tres cuadrados. Si te alejas, tu cara se "
    "queda en unos pocos píxeles y deja de verla.",
    resultado="La red aprendió con fotografías qué aspecto tiene una cara. Si encuentra varias, la "
    "aplicación se queda con la más grande.",
    guia=(
        Escena("Este recuadro dice dónde está tu cara.", "caraRecuadro"),
        Escena(
            "La imagen es alargada y la red necesita un cuadrado. Hay tres posibles, que se pisan para "
            "no cortar una cara por la mitad.",
            "cuadrados",
        ),
        Escena(
            "Esto es lo que recibe la red: 128 por 128 píxeles. Todo lo demás no existe para ella.",
            "caraRecuadro entrada",
        ),
        Escena(
            "Muévete a un lado y mira cómo cambia el cuadrado que te contiene. Después aléjate y "
            "observa la línea.",
            "caraRecuadro cuadrados grafico",
        ),
    ),
    tecnica=(
        (
            "Si se redujera la imagen entera, una cara a un metro quedaría en unos 12 píxeles y no se vería. "
            "Con un cuadrado, le quedan casi el doble."
        ),
        (
            "Se destaca el primer cuadrado que contiene la cara entera. El servicio no informa de cuál usó, "
            "así que en las zonas que se pisan podría ser otro."
        ),
        "Al encontrarla, una segunda red la recorta y sitúa sus puntos: es la etapa 4.",
    ),
    formulas=(
        Formula(
            "píxeles en la red = ancho de la cara × 128 / lado del cuadrado",
            "Con menos de 16, más o menos, deja de encontrarla.",
        ),
    ),
    codigo=(
        Fragmento(
            "detectar-cara", "Elige el cuadrado, busca y, si no hay nadie, pasa al siguiente."
        ),
    ),
)
