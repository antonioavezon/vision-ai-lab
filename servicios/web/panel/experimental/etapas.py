"""Tercer tema de «Cómo funciona»: cómo se compara un rostro con otros.

Usa las mismas piezas que las manos y la cara. Solo se añade con POC_ROSTROS=si y en el propio
equipo; sin eso, la página queda como estaba.
"""

from dataclasses import replace

from ..etapas import Enlace, Etapa, Red
from ..lecciones import Escena, Formula, Fragmento, Leccion

TEMA = "identidad"
CATALOGO = "OpenCV Zoo"


def _etapa(numero: int, nombre: str, origen: str, leccion: Leccion, **resto) -> Etapa:
    return Etapa(numero, nombre, origen, "", "", "", "", TEMA, leccion=leccion, **resto)


ETAPAS = (
    _etapa(
        1,
        "Encontrar la cara",
        "IA",
        Leccion(
            viendo="Antes de saber quién es alguien hay que saber dónde está su cara. Son dos "
            "preguntas distintas, y las responden dos redes distintas.",
            como="Una red neuronal, YuNet, recorre la imagen entera y devuelve un rectángulo por cada "
            "cara. No sabe de quién es ninguna.",
            informacion="La esquina del rectángulo, su ancho, su alto y una confianza de 0 a 1.",
            cambia="Al acercarte, el rectángulo crece. Al moverte de lado cambia su posición y no su "
            "tamaño.",
            resultado="La red propone muchos rectángulos. Se descartan los poco fiables y, de los que "
            "se pisan, queda el mejor.",
            guia=(
                Escena("Este rectángulo es lo primero que se obtiene: aquí hay una cara.", "cajas"),
                Escena(
                    "Se mide en píxeles, los puntos de color que forman la imagen. Este es su ancho y "
                    "este, su alto.",
                    "cajas medidas",
                ),
                Escena(
                    "Su posición se cuenta desde la esquina superior izquierda de la imagen original.",
                    "cajas coordenadas",
                ),
                Escena(
                    "Acércate y aléjate. La línea del gráfico es el ancho de tu cara: cuantos menos "
                    "píxeles tenga, menos detalle habrá para reconocerte.",
                    "cajas medidas grafico",
                ),
            ),
            tecnica=(
                (
                    "MediaPipe, el modelo habitual de la aplicación, sigue un solo rostro. Aquí se usa "
                    "YuNet porque encuentra varios y también caras pequeñas."
                ),
                "La confianza se refiere a que sea una cara. Un 0,95 no dice nada sobre la identidad.",
            ),
            formulas=(
                Formula(
                    "IoU = área común / área total", "Cuánto se pisan dos rectángulos, de 0 a 1."
                ),
                Formula(
                    "se elimina el menos fiable  si  IoU > 0,3",
                    "Así una misma cara no se cuenta dos veces.",
                ),
            ),
            codigo=(
                Fragmento(
                    "detectar-rostros",
                    "Pasa la imagen por la red y convierte cada fila en un rectángulo con cinco puntos.",
                ),
            ),
        ),
        red=Red(
            "YuNet",
            "La imagen en color, al tamaño que se elija.",
            "Un rectángulo, una confianza y cinco puntos por cada cara.",
            "WIDER FACE, una colección pública de fotografías con caras de muchos tamaños.",
            "Saber de quién es una cara. Según su ficha, detecta caras de unos 10 a 300 píxeles.",
            autor=CATALOGO,
        ),
        enlaces=(
            Enlace("cara", 3, "Cómo la busca el modelo habitual"),
            Enlace("manos", 3, "Lo mismo, con una mano"),
        ),
    ),
    _etapa(
        2,
        "Puntos de referencia",
        "IA",
        Leccion(
            viendo="Ojos, nariz y las dos comisuras de la boca: cinco puntos bastan para saber cómo "
            "está colocada una cara.",
            como="Los entrega la misma red que encontró la cara. Después se repite sobre el recorte, "
            "siempre al mismo tamaño, para situarlos mejor.",
            informacion="Cinco posiciones, en píxeles.",
            cambia="Al girar o inclinar la cabeza se mueven juntos. Si te tapas la boca, la red los "
            "coloca igualmente donde cree que están.",
            resultado="No se calculan: la red aprendió a señalarlos viendo ejemplos.",
            guia=(
                Escena("Dos puntos en los ojos.", "p0 p1 nombres"),
                Escena("Uno en la punta de la nariz.", "p2 nombres"),
                Escena("Y dos en las comisuras de la boca.", "p3 p4 nombres"),
                Escena(
                    "Compáralos con los 478 puntos de MediaPipe. Aquella red describe la forma de la "
                    "cara y sus gestos; a esta le bastan cinco para enderezarla.",
                    "puntos5 puntos478",
                ),
            ),
            tecnica=(
                "Derecho e izquierdo son los tuyos, no los de la imagen.",
                (
                    "Los puntos varían un poco según el tamaño de la cara. Como de ellos depende la "
                    "alineación, se vuelven a buscar con la cara a 60 píxeles de ancho."
                ),
            ),
            formulas=(
                Formula(
                    "x = x' × escala + x₀",
                    "Devuelve un punto del recorte a su sitio en la imagen. Igual para y.",
                ),
            ),
            codigo=(Fragmento("afinar-puntos", "La segunda búsqueda, solo sobre el recorte."),),
        ),
        enlaces=(
            Enlace("cara", 4, "Los 478 puntos, y qué se hace con ellos"),
            Enlace("manos", 4, "Los 21 puntos de una mano"),
        ),
    ),
    _etapa(
        3,
        "Geometría",
        "Cálculo",
        Leccion(
            viendo="Al unir los puntos aparecen figuras, y una figura se puede medir.",
            como="Calcula distancias entre puntos y un ángulo. Son operaciones de regla y compás.",
            informacion="La separación entre los ojos, el ancho de la boca, la distancia de la nariz a "
            "la boca, el triángulo que forman ojos y nariz, y la inclinación.",
            cambia="Al acercarte crecen todas las distancias. En cambio, divididas por la separación "
            "entre los ojos casi no cambian: son proporciones.",
            resultado="Con el teorema de Pitágoras y una división.",
            guia=(
                Escena("Esta línea es la distancia entre los ojos. Será nuestra regla.", "ojos"),
                Escena("Ojos y nariz forman un triángulo.", "triangulo"),
                Escena("El ancho de la boca, que crece al sonreír.", "boca"),
                Escena("Y la distancia de la nariz a la boca.", "narizboca"),
                Escena(
                    "Si la línea de los ojos no está horizontal, la cabeza está inclinada. Ese ángulo "
                    "hará falta en la etapa cinco.",
                    "ojos inclinacion",
                ),
                Escena(
                    "Atención: estas medidas ayudan a entender la cara, pero nadie te reconoce con "
                    "ellas. La red que compara recibe una imagen, no estas distancias.",
                    "ojos triangulo boca",
                ),
            ),
            tecnica=(
                (
                    "Antiguamente se intentó reconocer personas con medidas como estas. Cambian con la "
                    "expresión, el giro y la cámara, así que aquí solo sirven para enderezar la cara y "
                    "para saber si está de lado."
                ),
            ),
            formulas=(
                Formula("d = √((x₂ − x₁)² + (y₂ − y₁)²)", "Distancia entre dos puntos: Pitágoras."),
                Formula(
                    "inclinación = atan2(y₂ − y₁, x₂ − x₁)",
                    "Ángulo de la línea de los ojos respecto de la horizontal.",
                ),
                Formula(
                    "proporción = d / distancia entre los ojos", "No depende de lo cerca que estés."
                ),
            ),
            codigo=(
                Fragmento(
                    "medir-calidad", "Donde se usan de verdad: giro, inclinación, nitidez y luz."
                ),
            ),
        ),
        enlaces=(
            Enlace("manos", 5, "El ángulo de un dedo, paso a paso"),
            Enlace("cara", 5, "Otras medidas de la cara, frente a sus gestos"),
        ),
    ),
    _etapa(
        4,
        "Malla facial",
        "IA",
        Leccion(
            viendo="Con suficientes puntos, una cara se convierte en una superficie hecha de triángulos.",
            como="Reutiliza los 478 puntos de MediaPipe, los mismos del tema «Cara». Cada uno se une "
            "con sus vecinos.",
            informacion="854 triángulos que siguen tu cara, con una profundidad estimada.",
            cambia="Sonríe, abre la boca o cierra los ojos: los triángulos se estiran y se encogen.",
            resultado="Los puntos los da la red. Unirlos es dibujar siempre las mismas líneas.",
            guia=(
                Escena("Esta es la malla sobre tu cara, en vivo.", "malla"),
                Escena(
                    "Mueve el control de los triángulos para ver cómo se construye, de cero a 854.",
                    "malla constructor",
                ),
                Escena(
                    "En la vista en tres dimensiones puedes girarla. La nariz sobresale porque cada "
                    "punto tiene profundidad.",
                    "constructor",
                ),
                Escena(
                    "Es una buena forma de entender un rostro, pero no es lo que usa el reconocimiento. "
                    "SFace no recibe la malla ni los 478 puntos.",
                    "malla",
                ),
            ),
            tecnica=(
                (
                    "MediaPipe sigue un solo rostro, el mayor. Por eso aquí la malla puede estar en una "
                    "persona distinta de la que elegiste."
                ),
                (
                    "La malla describe forma y gestos. La identidad la calcula otra red, a partir de "
                    "píxeles, en la etapa 6."
                ),
            ),
            formulas=(
                Formula(
                    "triángulo = a–b, b–c y c–a unidos",
                    "Tres puntos unidos entre sí. En la malla hay 1322 uniones y salen 854.",
                ),
            ),
            codigo=(),
        ),
        ademas="Representación educativa",
        enlaces=(
            Enlace("cara", 4, "Cada punto con su nombre"),
            Enlace("cara", 5, "Cómo se leen los gestos en la malla"),
        ),
    ),
    _etapa(
        5,
        "Alineación",
        "Cálculo",
        Leccion(
            viendo="Para comparar dos fotos hay que ponerlas igual, como dos hojas al trasluz.",
            como="Gira, cambia de tamaño y recorta la cara hasta que los cinco puntos caen donde "
            "siempre.",
            informacion="Una imagen de 112 × 112 píxeles. Es lo único que recibe la red que compara.",
            cambia="Inclina la cabeza: la imagen de la izquierda se tuerce y la de la derecha sigue "
            "recta.",
            resultado="Busca el giro, la escala y el desplazamiento que menos separan tus cinco puntos "
            "de los de una plantilla. No deforma la cara.",
            guia=(
                Escena("Primero se localiza: esta es tu cara con sus cinco puntos.", "paso0"),
                Escena("Después se gira hasta que los ojos quedan horizontales.", "paso1"),
                Escena(
                    "Se cambia de tamaño y se desplaza. Los círculos vacíos son la plantilla: el sitio "
                    "donde deben caer los puntos.",
                    "paso2",
                ),
                Escena("Se recorta lo que sobra.", "paso3"),
                Escena(
                    "Y esta es la imagen real que recibe la red: 112 por 112 píxeles. Todo lo que no "
                    "está aquí no existe para ella.",
                    "paso3 alineado",
                ),
            ),
            tecnica=(
                (
                    "La animación de los pasos es una representación educativa: el programa hace el giro, "
                    "la escala y el recorte de una sola vez. La imagen final sí es la que se usó."
                ),
                (
                    "Se parte siempre de la imagen original de la cámara, sin espejar ni reducir, para "
                    "conservar el detalle."
                ),
                (
                    "La normalización ocurre dentro del modelo: sus dos primeras operaciones restan 127,5 "
                    "y dividen por 128, y dejan cada color entre −1 y 1."
                ),
            ),
            formulas=(
                Formula(
                    "x' = a·x − b·y + tₓ      y' = b·x + a·y + t_y",
                    "Giro, escala y traslado en una sola operación.",
                ),
                Formula(
                    "giro = atan2(b, a)      escala = √(a² + b²)", "Se leen en la misma matriz."
                ),
                Formula(
                    "valor = (color − 127,5) / 128", "Normalización de cada número de la imagen."
                ),
            ),
            codigo=(
                Fragmento("alinear", "La llamada a OpenCV que produce la imagen de 112 × 112."),
                Fragmento(
                    "semejanza",
                    "El mismo cálculo, escrito para poder enseñarlo. Una prueba comprueba que coinciden.",
                ),
            ),
        ),
        enlaces=(Enlace("manos", 2, "Qué le pasa a una imagen al reducirla"),),
    ),
    _etapa(
        6,
        "La cara en números",
        "IA",
        Leccion(
            viendo="Tu cara, resumida en 128 números. Se llama embedding, o vector de características.",
            como="Una segunda red, SFace, recibe la imagen alineada y la transforma, capa tras capa, en "
            "una lista de 128 números.",
            informacion="Siempre 128 números, positivos o negativos, para cualquier cara.",
            cambia="Muévete, sonríe o cambia la luz: los números varían un poco. Los de otra persona "
            "varían mucho más.",
            resultado="La red se entrenó para que dos fotos de la misma persona den listas parecidas y "
            "las de personas distintas, listas diferentes.",
            guia=(
                Escena("Entra una imagen de 112 por 112 píxeles.", "alineado"),
                Escena(
                    "Salen 128 números. Aquí están en una cuadrícula de 8 filas por 16 columnas: un "
                    "color para los positivos y otro para los negativos.",
                    "matriz",
                ),
                Escena(
                    "Ninguno significa por separado la nariz o los ojos. Solo tienen sentido todos "
                    "juntos, al compararlos con otra lista.",
                    "matriz",
                ),
                Escena(
                    "Este valor compara tu lista con la de hace un momento. Cerca de uno quiere decir "
                    "que casi no cambió.",
                    "previo",
                ),
            ),
            tecnica=(
                (
                    "SFace es una red MobileFaceNet entrenada con un método que también se llama SFace. No "
                    "recibe puntos, distancias ni mallas: solo los píxeles de la imagen alineada."
                ),
                (
                    "Lo que ocurre en sus capas intermedias no se puede observar aquí: OpenCV no entrega "
                    "esos valores. Solo se muestran la entrada y la salida, que son reales."
                ),
                (
                    "Estos números son un dato biométrico. Se enseñan solo en este equipo, no se guardan al "
                    "mirar esta página y no se pueden exportar."
                ),
            ),
            formulas=(
                Formula(
                    "v = red(imagen)      v = (v₁, v₂, …, v₁₂₈)",
                    "Una imagen se convierte en un vector.",
                ),
                Formula(
                    "v ← v / |v|", "Se deja con longitud 1, para que solo importe su dirección."
                ),
            ),
            codigo=(Fragmento("extraer", "Ejecuta la red y ajusta la longitud del vector a 1."),),
        ),
        red=Red(
            "SFace",
            "La cara alineada, a 112 × 112 píxeles.",
            "128 números.",
            "Su ficha no indica con qué fotografías se entrenó esta versión. Sí publica el método y "
            "su acierto: 0,994.",
            "Decidir por sí sola quién es alguien. Entrega números; el resto son cálculos y límites.",
            autor=CATALOGO,
        ),
        enlaces=(
            Enlace("manos", 10, "Otra lista de rasgos, la que aprende de ti"),
            Enlace("manos", 2, "Una imagen también es una tabla de números"),
        ),
    ),
    _etapa(
        7,
        "Comparación",
        "Cálculo",
        Leccion(
            viendo="Dos listas de números son dos flechas. Si apuntan casi igual, las caras se parecen.",
            como="Calcula el coseno del ángulo entre tu vector y el de cada referencia registrada.",
            informacion="Una similitud entre −1 y 1. No es un porcentaje ni una probabilidad.",
            cambia="Elige otra persona registrada y verás abrirse el ángulo. También cambia si te "
            "alejas o te giras.",
            resultado="Multiplica los números de ambas listas por parejas y los suma. Con cada persona se "
            "promedian sus tres referencias más parecidas.",
            guia=(
                Escena("Arriba, tus 128 números de ahora.", "matriz-tuya"),
                Escena(
                    "Debajo, los de una referencia que alguien registró voluntariamente.",
                    "matriz-referencia",
                ),
                Escena(
                    "Es el mismo ángulo que se midió en tu dedo, pero entre dos listas de 128 números. "
                    "Cuanto más cerrado, más se parecen.",
                    "angulo",
                ),
                Escena(
                    "Verificar es una sola pregunta: ¿es esta persona? Se compara uno contra uno.",
                    "verificar",
                ),
                Escena(
                    "Identificar es buscar entre todas las registradas. Es más difícil: cuantas más haya, "
                    "más fácil es confundirse.",
                    "identificar",
                ),
            ),
            tecnica=(
                (
                    "El dibujo de las flechas es plano y el espacio real tiene 128 dimensiones, que no se "
                    "pueden dibujar. El ángulo que ves sí es el verdadero."
                ),
                (
                    "Las caras de personas distintas suelen quedar cerca de 90°, es decir, similitud cero: no "
                    "son opuestas, simplemente no tienen relación."
                ),
                "La referencia que se enseña es solo su vector. La foto no se conserva al registrarse.",
            ),
            formulas=(
                Formula(
                    "similitud = cos θ = u · v = u₁v₁ + u₂v₂ + … + u₁₂₈v₁₂₈",
                    "Ambos miden 1, y no hace falta dividir.",
                ),
                Formula("θ = arccos(similitud)", "1 son 0°; 0,5 son 60°; 0 son 90°."),
            ),
            codigo=(
                Fragmento(
                    "comparar",
                    "Una similitud por referencia, la media de las tres mejores y el orden.",
                ),
            ),
        ),
        enlaces=(
            Enlace("manos", 5, "El mismo ángulo, en un dedo y con tres dimensiones"),
            Enlace("cara", 10, "Otra forma de medir un parecido: la distancia a tus ejemplos"),
        ),
    ),
    _etapa(
        8,
        "Decisión",
        "Interpretación",
        Leccion(
            viendo="Un número no dice un nombre. Hay que decidir cuánto parecido es suficiente, y cuándo "
            "es mejor no contestar.",
            como="Sigue unas preguntas en orden: si se ve bien, si se parece lo bastante, si aventaja a "
            "la segunda persona y si varias imágenes coinciden.",
            informacion="Una respuesta: conocido, sin coincidencia, identidad ambigua, calidad "
            "insuficiente o todavía analizando.",
            cambia="Aléjate, gírate o tápate parte de la cara. Verás en qué pregunta se detiene.",
            resultado="No basta con una imagen: tienen que coincidir varias, separadas en el tiempo.",
            guia=(
                Escena(
                    "Primero, la calidad. Si la imagen es pequeña, borrosa u oscura no se opina.",
                    "calidad camino",
                ),
                Escena("Después se comprueba si la similitud llega al límite.", "camino"),
                Escena(
                    "Si llega, debe aventajar con claridad a la segunda persona. Si no, la identidad es "
                    "ambigua.",
                    "camino",
                ),
                Escena(
                    "Entre los dos límites hay una zona de duda, en la que esa imagen no vota.",
                    "camino",
                ),
                Escena(
                    "Por último, tienen que coincidir varias observaciones. No verte bien nunca "
                    "significa que seas un desconocido.",
                    "camino",
                ),
            ),
            tecnica=(
                (
                    "Hay dos errores posibles: confundirte con otra persona y no reconocerte. Subir el límite "
                    "reduce el primero y aumenta el segundo. No existe un valor sin errores."
                ),
                (
                    "Para decir «sin coincidencia» se exige una imagen mejor que para reconocer, porque con "
                    "poco detalle nadie se parece ni a sí mismo."
                ),
                "Es una prueba de concepto. No sirve para decidir quién entra en un sitio ni para vigilar.",
            ),
            formulas=(
                Formula(
                    "vota por la persona  si  s₁ ≥ conocido  y  s₁ − s₂ ≥ margen",
                    "s₁ y s₂ son las dos mejores similitudes.",
                ),
                Formula(
                    "vota «sin coincidencia»  si  s₁ < descartado",
                    "Y solo si la cara se ve con bastante detalle.",
                ),
            ),
            codigo=(Fragmento("votar", "Lo que dice cada imagen por separado."),),
        ),
        enlaces=(
            Enlace("manos", 6, "El mismo tipo de camino, para un dedo"),
            Enlace("manos", 7, "Por qué se espera a varias imágenes"),
        ),
    ),
    _etapa(
        9,
        "Distancia y varias caras",
        "Interpretación",
        Leccion(
            viendo="Se puede ver que hay alguien y no saber quién es. Encontrar una cara necesita menos "
            "detalle que reconocerla.",
            como="Examina cada cara por separado: cada una tiene su recorte, sus números, sus votos y su "
            "respuesta. La cercanía entre dos imágenes seguidas dice cuál es cuál.",
            informacion="El ancho de cada cara en píxeles, que es lo que limita el resultado.",
            cambia="Aléjate, cambia la resolución de la cámara o la forma de buscar.",
            resultado="Si dos caras se cruzan y no está claro cuál es cuál, se borran sus votos y se "
            "empieza de nuevo. Es mejor preguntar otra vez que cambiar los nombres.",
            guia=(
                Escena("Cada cara tiene su propio número y su propio análisis.", "cajas"),
                Escena("Este es el ancho de cada una en píxeles.", "cajas medidas"),
                Escena(
                    "Aquí está tu cara reducida a distintos tamaños. Con 20 píxeles todavía se nota que "
                    "es una cara; reconocerla ya es otra cosa.",
                    "tamanos",
                ),
                Escena(
                    "Una cámara con más resolución da más píxeles a la misma distancia. Pruébalo con "
                    "este control.",
                    "ajustes",
                ),
            ),
            tecnica=(
                (
                    "Los porcentajes de la tabla se midieron en laboratorio, con 100 personas de una "
                    "colección pública y fotos reducidas por ordenador. No son de tu cámara ni garantizan "
                    "nada con ella."
                ),
                (
                    "Aquí no se convierte el tamaño en metros: haría falta calibrar la cámara. Para medir "
                    "distancias reales están los ensayos de «Identificación», en «Laboratorio»."
                ),
            ),
            formulas=(
                Formula(
                    "ancho en píxeles ≈ constante / distancia",
                    "Al doble de distancia, la mitad de píxeles.",
                ),
            ),
            codigo=(Fragmento("seguir-rostros", "Asocia cada cara con la de la imagen anterior."),),
        ),
        enlaces=(Enlace("cara", 3, "Por qué una cara lejana se deja de ver"),),
    ),
)

# La misma idea, vista desde las etapas que ya existían.
ENLACES = {
    ("ambos", 2): Enlace(TEMA, 5, "La imagen exacta que recibe la red que compara caras"),
    ("manos", 5): Enlace(TEMA, 7, "El mismo ángulo sirve para comparar dos caras"),
    ("manos", 6): Enlace(TEMA, 8, "Un camino parecido decide si alguien es conocido"),
    ("manos", 7): Enlace(TEMA, 8, "También hacen falta varias imágenes para reconocer a alguien"),
    ("cara", 3): Enlace(TEMA, 1, "Encontrar una cara no es saber de quién es"),
    ("cara", 4): Enlace(TEMA, 2, "Cinco puntos bastan para enderezar una cara"),
    ("cara", 5): Enlace(TEMA, 3, "Medidas que describen una cara, pero no dicen de quién es"),
    ("cara", 7): Enlace(TEMA, 8, "También hacen falta varias imágenes para reconocer a alguien"),
    ("ambos", 10): Enlace(TEMA, 7, "Reconocer por parecido sin entrenar nada"),
}
APRENDIZAJE = (
    (
        "YuNet aprendió con WIDER FACE, una colección pública de fotografías. De SFace se conoce el "
        "método, pero su ficha no indica con qué fotografías se entrenó esta versión."
    ),
    (
        "Para encontrar caras se marca dónde está cada una. Para compararlas se indica qué fotos son de "
        "la misma persona."
    ),
    (
        "Dos redes: YuNet encuentra las caras y SFace convierte cada una en 128 números, parecidos si la "
        "persona es la misma."
    ),
    (
        "SFace publica un acierto de 0,994. Su límite de similitud, 0,363, se obtuvo con otra colección "
        "pública, LFW."
    ),
    "Registrarte no entrena nada: solo guarda ejemplos con los que comparar.",
)


def ampliar(contexto: dict) -> dict:
    """Añade el tema, sus enlaces desde las demás etapas y cómo aprendieron sus redes."""

    def enlazar(e: Etapa) -> Etapa:
        nuevo = ENLACES.get((e.tema, e.numero))
        return replace(e, enlaces=(*e.enlaces, nuevo)) if nuevo else e

    return contexto | {
        "etapas": (*map(enlazar, contexto["etapas"]), *ETAPAS),
        "temas": contexto["temas"] | {TEMA: ETAPAS},
        "pasos": [
            replace(p, identidad=texto)
            for p, texto in zip(contexto["pasos"], APRENDIZAJE, strict=True)
        ],
        "con_identidad": True,
    }
