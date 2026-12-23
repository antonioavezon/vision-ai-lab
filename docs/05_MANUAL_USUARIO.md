# 05 · Manual de usuario

Describe la aplicación completa (Fase 14).

## 1. Abrir la aplicación

```bash
scripts/ejecutar.sh
```

Abre <http://127.0.0.1:8010>. Para cerrarla por completo: `scripts/detener.sh`.

Para usarla desde el móvil u otro equipo, sigue los pasos del [README](../README.md).

## 2. Pantalla «Cámara»

En el móvil, la imagen queda fija arriba y el resto se desplaza por debajo. Las capas y la elección de cámara están en **Opciones de
imagen**.

### Panel izquierdo: la imagen

| Control | Qué hace |
|---|---|
| **Iniciar** | Enciende la cámara |
| **Pausar / Reanudar** | Congela la imagen para examinarla; **la cámara sigue encendida** |
| **Detener** | Apaga la cámara, la libera para otros programas y borra la imagen |
| **Cámara / Resolución** | Se pueden cambiar con la cámara en marcha |
| **Buscar cámaras** | Actualiza la lista tras conectar otra |
| **Imagen espejo** | Solo cambia cómo la ves; el análisis usará siempre la original |

**Manos y cara / Manos / Cara** elige qué reconocer y mostrar. Con «Manos», la cara no se analiza.

Las casillas **Mostrar sobre las manos** y **Mostrar sobre la cara** activan cada capa por separado, también con la imagen en pausa:

- **Recuadro:** rodea cada mano. Naranja para la izquierda y celeste para la derecha.
- **Izquierda o derecha:** el nombre de la mano.
- **Huesos** y **Puntos:** el esqueleto, con un color por dedo y la palma en blanco.
- **Números:** el identificador de cada punto, del 0 al 20.
- **Nombres de los dedos** y **Coordenadas de las puntas.**
- **Ángulos** y **Largo de los huesos:** si la mano se ve pequeña, se omiten los textos que no caben junto a su hueso; acércala.


En la cara:

- **Recuadro**, **Expresión** y **Rasgos:** contorno, cejas, ojos, nariz y boca, cada zona con su color.
- **Malla** y **Puntos:** los 478 puntos y cómo se unen.
- **Números:** los de 26 puntos con nombre. Con la cara lejos se omiten los que se taparían.
- **Gestos que destacan:** los que superan su límite, con su valor.

Solo aparecen las cámaras y resoluciones que entregan imágenes en formato MJPG.

### ¿Cómo me siento?

Está en «Cámara» y en «Consulta», donde también puedes escribir la pregunta. Pulsa el botón y mira a la cámara: si está apagada, se enciende.
Tras una cuenta atrás responde y, con la voz encendida, lo lee.

| Respuesta | Qué se ve |
|---|---|
| Te ves feliz / contento | Sonrisa clara / leve |
| Te ves triste | Comisuras bajas, labio inferior alto o centro de las cejas alto |
| Te ves serio | El punto intermedio: ni alegre, ni triste, ni enojado |
| Te ves enojado | Ceño muy fruncido, o fruncido y con los dientes a la vista o la boca abierta |
| Te ves sorprendido | Boca abierta y cejas u ojos muy abiertos |
| Me estás guiñando un ojo / Tienes los ojos cerrados | Lo que indica |
| Te veo de lado, mírame a la cámara | Estás girado más de unos 45°. A medio lado sí responde |
| No puedo verte, mírame a la cámara | No hay rostro, está de perfil completo o muy lejos (más de un metro y medio, aproximadamente) |

**Describe tu expresión, no lo que sientes.** La sonrisa se reconoce bien. «Triste» y «enojado» son difíciles, porque cada cara en reposo es
distinta: sin una referencia, casi siempre responderá «serio». Para mejorarlo, abre **Cómo se decide**, ponte serio, mira de frente y pulsa **Guardar mi cara
seria**. Es de una sola persona; con otra, bórrala o guárdala de nuevo.

**Enojado o feliz.** Ambos pueden enseñar los dientes, así que por sí solos no cuentan: para «enojado» se exige además el ceño fruncido. Una sonrisa
muy marcada es siempre «feliz». La red mide dónde están las cejas, no las arrugas de la frente, y a veces no nota un ceño evidente.

### Test de manejar

> **Es una demostración para hacer sentado frente al equipo. Nunca la uses conduciendo**: no detecta el sueño ni sustituye el descanso.

Pulsa **Test de manejar**. Enciende la cámara si hace falta y vigila tus ojos hasta que pulses **Terminar el test**.

| Situación | Qué ocurre |
|---|---|
| Parpadeo normal, de hasta medio segundo | Nada; solo se cuenta |
| Ojos cerrados más del límite (0,7 s; se puede cambiar) | Dos tonos y «No te duermas», con la imagen en rojo. Se repite cada 2,5 s hasta que los abras |
| No se te ve durante 2 segundos | «No puedo verte, mírame a la cámara» |

Suena **aunque la voz esté apagada**, con el volumen de «Configurar». El panel muestra además PERCLOS, la parte del último minuto con los ojos
cerrados. Responde «somnoliento» desde el 15 % o con dos parpadeos largos. Mirar hacia abajo baja los párpados y puede provocar un aviso.

### Examinar la mano

Bajo la imagen hay tres tablas desplegables. Elige un punto en ellas, o pulsando sobre la imagen, para resaltarlo; púlsalo otra vez
para quitarlo. Con dos manos, el selector **Mano** indica cuál se muestra.

**Por qué se clasificó así:** el estado de cada dedo y el motivo, con sus medidas y los límites aplicados.

**Ángulos y distancias**

| Medida | Significado |
|---|---|
| Ángulo | 180° es una articulación recta; cuanto menor, más doblada. La 1.ª es la más cercana a la palma |
| Largo | Suma de los huesos del dedo |
| Rectitud | Distancia directa entre los extremos dividida por la que sigue el dedo. 1 es recto |

Al elegir una articulación, el cuadro **Cálculo en…** muestra los pasos con los números de tu mano.

**Coordenadas de los 21 puntos**

| Coordenadas | Qué significan |
|---|---|
| En la imagen, en píxeles | x e y desde la esquina superior izquierda de la imagen **sin espejar**. z es la profundidad respecto de la muñeca: negativa si está más cerca de la cámara |
| En el espacio, en centímetros | Posición estimada en tres dimensiones, desde el centro de la mano |

**Los puntos ocultos también tienen coordenadas**, porque el modelo las estima. Pueden ser menos precisas, y el modelo no avisa de
cuáles son.

### Examinar la cara

- **Por qué se clasificó así:** once gestos, de 0 a 1, y el límite desde el que cuenta cada uno. Se mueven si guardas tu cara seria.
- **Gestos y medidas:** los ocho gestos más altos de los 52 que entrega la red, junto a proporciones calculadas con los puntos.
- **Coordenadas de 26 puntos:** pulsa uno para resaltarlo en la imagen.

### Panel derecho: resultado y explicación

- **Resultado:** cuántas manos hay (hasta dos), cuáles son, cuántos dedos tienen extendidos y el estado de cada uno.

| Estado | Significado |
|---|---|
| Extendido | La punta se aleja de la mano y el dedo está recto |
| Doblado | La punta vuelve hacia la muñeca; en el pulgar, hacia la palma |
| Parcialmente doblado | Está entre ambos |
| Indeterminado | No hay información suficiente: la mano es muy pequeña, el dedo sale de la imagen o sus medidas se contradicen |

**Extendido no es lo mismo que «hacia arriba».** Un dedo puede estar extendido y apuntar hacia abajo; por eso la orientación se indica
aparte.

- **Cómo se obtuvo:** cada paso, con su origen: cámara, cálculo o IA.

La **confianza** es la que da el modelo sobre si la mano es izquierda o derecha. No indica cuán seguro está de que haya una mano.

**Limitaciones conocidas.** Las manos pequeñas o muy tapadas pueden no detectarse: en una foto de prueba con los brazos cruzados no
encuentra ninguna. Acercar la mano y mostrarla completa ayuda.

### En voz alta

Aparece en «Cámara», en «Consulta» y en la etapa 8 de «Cómo funciona».

| Modo | Qué hace |
|---|---|
| Al pulsar «Escuchar» | Lee la descripción completa |
| Automáticamente | En «Cámara», dice una frase corta cuando el resultado se mantiene el tiempo que elijas |

En «Consulta» no hay modos: con la voz encendida se lee cada respuesta, y «Escuchar» repite la última.

El interruptor **Voz encendida** la apaga del todo; el texto sigue visible. La voz, el volumen y la velocidad se eligen en «Configurar».
**Silenciar** detiene la lectura en curso. El sonido sale del equipo donde tienes abierta la
página, también si es el móvil. La elección se recuerda en cada navegador.

Los navegadores no permiten sonido hasta que tocas la página. Si el modo automático no suena al volver a entrar, toca cualquier parte.

### Cambios en el tiempo

El gráfico muestra los últimos 10 segundos de la mano elegida, con una línea por dedo: arriba, extendido; al centro, parcialmente
doblado; abajo, doblado. Si se interrumpe, el dedo estaba indeterminado. Pasa el ratón o el dedo por encima para leer un instante.

- **Sin estabilizar** (naranja): lo que se deduce de cada imagen por separado.
- **Estabilizado** (verde): lo que muestra la aplicación.

| Ajuste | Efecto |
|---|---|
| Ventana de votación | Se muestra el estado más repetido en ese tiempo. Más larga parpadea menos y reacciona más tarde |
| Ventana de la cara | Tiempo del que se toma el valor central de cada gesto. Con menos de 0,8 s, un parpadeo largo puede notarse |
| Memoria del lado | Cuánto debe insistir el modelo para cambiar una mano de izquierda a derecha |

Los ajustes duran hasta reiniciar los servicios y son comunes a todos los que estén conectados. El **historial** anota los cambios que
duran al menos 0,4 segundos. Es común a todos los equipos y se borra al reiniciar la aplicación.

### Mediciones

| Medida | Significado |
|---|---|
| Capturados por segundo | Imágenes que entrega la cámara |
| Procesados por segundo | Imágenes que el servicio deja pasar. Baja si se pausa o si la CPU se calienta |
| Preparar la imagen | Tiempo en descomprimirla |
| Inferencia, manos | Tiempo que tarda la IA en buscar manos y sus puntos |
| Inferencia y reglas, cara | Lo mismo con el rostro, sus gestos y la expresión |
| Mostrados por segundo | Imágenes que dibuja el navegador |
| Retardo hasta la pantalla | Desde que el programa recibe la imagen hasta que el navegador la dibuja. No incluye lo que tarda la propia cámara |

«No disponible» significa que esa medida no existe en este momento o en este equipo; nunca se inventa un valor.

## 3. Cómo funciona

Arriba eliges **Manos** o **Cara**. Ambas tienen diez etapas: la 1, la 2, la 8 y la 10 son comunes. Al cambiar de tema sigues en la misma etapa, para
poder compararlas. En las etapas de IA, «Cómo se entrenó esta red» cuenta con qué ejemplos aprendió y para qué no sirve.

Recorre las etapas del reconocimiento con tu propia mano y tu propia cara, en el orden que quieras. Cada una indica qué entra, qué ocurre, qué sale
y si interviene la IA o es cálculo. En pausa, puedes recorrerlas todas sobre la misma imagen.

| Etapa | Manos | Cara |
|---|---|---|
| 1. Captura | La imagen original y su tamaño | Igual |
| 2. Preprocesamiento | Los tres canales de color por separado y qué pasaría si se confundiera su orden | Igual |
| 3. Detección | La región de cada mano | La región del rostro y el cuadrado de 128 × 128 que recibe la red |
| 4. Puntos anatómicos | La mano recortada como la recibe el modelo y sus 21 puntos | La cara recortada, la malla de 478 puntos y 26 con nombre |
| 5. Geometría; en la cara, gestos y medidas | Los ángulos y su cálculo paso a paso | Los gestos que más se notan y ocho medidas, con un cálculo paso a paso |
| 6. Clasificación | La medida de cada dedo frente a los límites que deciden su estado | Once gestos frente a sus límites, «¿Cómo me siento?» y tu cara seria |
| 7. Seguimiento o estabilización | El resultado con y sin estabilizar, y sus ajustes | Lo mismo, con la expresión y siete gestos |
| 8. Interpretación | La descripción en español y el origen de cada frase | Igual, sobre la cara |
| 9. Calibración | Cuánto acierta con tus manos, y sus límites | Lo mismo |
| 10. Entrenamiento | A qué distancia está tu mano de cada postura que enseñaste | Lo mismo, con tus estados |

Los modelos ya vienen entrenados y nada de lo que hagas los modifica. Al final de la página se cuenta cómo aprendieron.

La cámara y la resolución se eligen en la página «Cámara»; aquí se usa la misma selección.

### Las lecciones: la imagen

| Etapa | Qué puedes hacer |
|---|---|
| 1. Captura | Tocar la imagen y ampliar esa zona hasta ver sus píxeles; ver las últimas seis imágenes seguidas |
| 2. Preprocesamiento | Elegir un píxel, leer sus tres números y los de sus vecinos, y bajar la resolución para ver qué se pierde |
| 3. Detección | Ver la imagen diminuta que recibe la red y a partir de qué distancia deja de encontrarte; en la cara, los tres cuadrados donde busca |

En las etapas 1 y 2 la imagen se ve sin espejar. Las copias que se muestran viven en la página y no se guardan.

### Las lecciones: el dedo doblado

En las etapas 5 y 6 de las manos, elige un dedo bajo la imagen y después:

1. Pulsa **Explícamelo paso a paso**. Cada paso se lee en voz alta mientras se dibuja sobre tu mano aquello de lo que habla. Puedes pausar,
   repetir, avanzar o cerrar. Con la voz apagada, avanza al ritmo de lectura.
2. Mueve el dedo. El ángulo, el gráfico y las distancias son los tuyos.
3. Completa los retos de **Compruébalo tú**: se marcan solos cuando los datos los cumplen.
4. En la etapa 6, mueve el límite de prueba y mira cómo cambia la respuesta sin que cambie tu dedo. No modifica la aplicación.
5. Abre **Para profundizar** si quieres la explicación técnica, las fórmulas o el código que se está ejecutando.

El ángulo describe el dedo, pero no decide si está doblado: eso lo hacen el **alejamiento** y la **rectitud**.

**Mostrar sobre la imagen** permite elegir en cada etapa qué se dibuja. En la etapa 4 de la cara, seis botones van de la foto a la malla en 3D,
que se gira arrastrando.

| Rótulo | Significa |
|---|---|
| IA | Lo entrega un modelo entrenado |
| Cálculo | Una operación: con los mismos datos siempre da lo mismo |
| Interpretación | Reglas y límites que eligieron personas |
| Representación educativa | Un dibujo o una simplificación para entenderlo |

### Reconóceme (experimental)

Se enciende con `scripts/poc_rostros.sh iniciar`, que descarga lo que falte, reinicia la aplicación y comprueba que funciona. Aparece en el menú como
**Identificación**, entre «Entrenamiento» y «Consulta», y solo en el propio equipo. Para quitarlo: `scripts/poc_rostros.sh parar`.

1. Pulsa **Iniciar**, escribe tu nombre y marca la autorización.
2. Pulsa **Capturar** y sigue las indicaciones: de frente, sonriendo, un poco a cada lado y de frente otra vez. Debes estar solo ante la cámara.
3. Revisa las cinco tomas. Con **Sí, soy yo** se aprende tu cara; con **No, descartar** no se guarda nada.

Desde entonces, cuando te vea, una flecha señalará tu cara con tu nombre y dirá «¡Hola, Antonio!». Saluda una vez al llegar, y otra si vuelves
después de 30 segundos sin verte. A quien no conoce le muestra «¿Quién eres?».

**Olvidar** borra a una persona. Al cerrar la aplicación se olvida a todas, salvo que marques «Recordar estas caras». «Registro» permite añadir
tomas una a una, y «Laboratorio» reúne los modos, las medidas y los ensayos.

### Las lecciones de «Identificación» en «Cómo funciona»

Tercer tema, junto a Manos y Cara. Aparece solo con `POC_ROSTROS=si` y en el propio equipo, nunca por la red. Tiene nueve etapas con las mismas
piezas que las demás lecciones:

| Etapa | Qué se ve |
|---|---|
| 1. Encontrar la cara | El recuadro, sus coordenadas y su ancho en el tiempo |
| 2. Puntos de referencia | Los cinco puntos de YuNet frente a los 478 de MediaPipe |
| 3. Geometría | Distancias, triángulo, inclinación y proporciones, con tus números |
| 4. Malla facial | Las mismas seis vistas que en la etapa 4 de la cara |
| 5. Alineación | Localizar, girar, escalar y recortar, junto a la imagen que recibe la red |
| 6. La cara en números | Tus 128 números, en cuadrícula, barras o lista |
| 7. Comparación | Tu vector y el de una referencia, su ángulo real, y verificar frente a identificar |
| 8. Decisión | Las preguntas que se siguen y dónde se detiene la tuya |
| 9. Distancia y varias caras | Cada rostro por separado, y tu cara con cada vez menos píxeles |

Las etapas 7 y 8 necesitan que alguien haya capturado su cara en «Reconóceme». El recorte y los 128 números se muestran solo del
rostro elegido y no se guardan ni se exportan.

### Etapa 9: calibración y evaluación

Mide cuánto acierta la aplicación **con tus manos**.

1. Enciende la cámara y marca la autorización. Sin ella no se guarda nada.
2. Elige para qué usarás los ejemplos: **calibrar** o **evaluar**.
3. Pulsa **Ambas manos** en la sesión guiada. Sobre la imagen verás cada postura y una cuenta atrás. Quédate quieto cuando lo indique.
4. Mira los **Resultados**. Si te equivocaste de postura, borra ese ejemplo: contaría como un fallo de la aplicación.

Cuando no se ve la mano, se repite una vez. Si vuelve a ocurrir, se anota como fallo: no detectar una mano también es un error.

| Resultado | Significado |
|---|---|
| Posturas correctas | Aciertan los cinco dedos a la vez |
| Duda | Respondió «parcialmente doblado» o «indeterminado», o no vio la mano |
| Al revés | Afirmó lo contrario de lo correcto |
| Estabilidad | Cuánto se mantuvo el resultado durante el segundo registrado |
| «Podría estar entre…» | Con pocas pruebas la exactitud es incierta. El margen se estrecha al registrar más |

**Ajustar los límites.** En «Probar otros límites» cambia los valores y compáralos con los que se usan. Si mejoran, guárdalos con un
nombre y pulsa «Usar». Esto **no reentrena el modelo**: cambia cómo se interpretan sus puntos.

**Por qué dos conjuntos.** Calibra con unos ejemplos y evalúa con otros. Si ajustas los límites hasta acertar unos ejemplos, acertarlos ya
no demuestra nada. Por eso la comparación solo usa los de calibración.

**Tus datos.** Se guardan los puntos y medidas de la mano, nunca la imagen, en `datos/ejemplos.sqlite3`. Puedes borrarlos uno a uno o todos,
y exportarlos en CSV o JSON.

**Con la cara** funciona igual, con siete expresiones en lugar de posturas. Conviene guardar antes tu cara seria, en la etapa 6. La tabla «Con qué
se confunde cada una» muestra qué respondió ante cada expresión. De cada ejemplo se guardan once gestos y el giro de la cabeza, en números.

## 4. Entrenamiento

Aquí le enseñas a la aplicación estados propios, o le corriges los que ya conoce.

1. Elige **Manos** o **Cara**, y un estado. Si no está, escríbelo en **Estado nuevo** (por ejemplo, «burla») y pulsa **Crear**.
2. Pulsa **Capturar** y colócate antes de que acabe la cuenta atrás. Quédate quieto un segundo.
3. Mira la imagen y responde **¿Está ok?** Con **Sí, guardar y entrenar** aprende de ella. Con **No, repetir** no se guarda nada.

Con **tres ejemplos** empieza a usarlo en «Cámara», «Consulta» y la voz. Con más, y algo distintos entre sí, acierta mejor.

| Consejo | Por qué |
|---|---|
| Enseña también «serio», tu cara normal | Sin ella, el 17 % de las caras serias pasaron por «burla» en las pruebas |
| Exagera un poco el gesto | Lo que apenas se nota se confunde |
| Si la misma palabra ya existe, como «enojado», tu versión sustituye a la regla | Cuando se parece a tus ejemplos; si no, decide la regla |

**Revisar si acierto** captura sin decirle qué es. Si se equivoca, pulsa **No** e indica qué era. Con «ninguno de estos» aprende a no verlo donde no está.

En **Lo que he aprendido** ves cuántos ejemplos tiene cada estado y su nota: aparta cada ejemplo, entrena sin él y comprueba si lo reconoce. Desde ahí
puedes borrar un ejemplo, olvidar un estado o todo.

La imagen solo se muestra para que la revises. Se guardan medidas: 21 puntos de la mano, o los gestos, proporciones y colores de la cara.

## 5. Consulta

Escribe una pregunta, o pulsa una de las sugeridas para copiarla en el campo, y luego **Preguntar**. Con la voz encendida, la respuesta también
se lee. En **Sobre** eliges el momento:

| Momento | Cuándo usarlo |
|---|---|
| La imagen actual | Lo que se ve al preguntar |
| La imagen congelada | Tras pulsar «Pausar» |
| Un resultado anterior | Uno de los últimos 50 cambios |

**Hay una cuenta atrás antes de cada respuesta**, para que te dé tiempo a colocarte si estás solo. Suena un pitido por segundo. En «Tiempo para
prepararte» eliges 0, 3, 5 o 10 segundos, y «Cancelar» la interrumpe. Con la imagen congelada o un resultado anterior no hace falta esperar.

**De las manos** puedes preguntar cuántas hay, si son la izquierda o la derecha, cómo está cada dedo, cuántos están extendidos o doblados, hacia dónde
apuntan, si tienes el puño cerrado, qué cambió o cuán seguro está el modelo. Con dos manos, añade «en la izquierda» o «en la derecha».

**De la cara**, si la ve, qué expresión tienes, si sonríes, cómo están los ojos, la boca y las cejas, hacia dónde giras la cabeza y qué cambió. Si
preguntas quién eres, tu edad o algo parecido, responderá que no lo deduce.

Cada respuesta indica **a qué hora corresponde** y si procede de la IA o de un cálculo. En «Datos usados» puedes comprobarla. Si la
pregunta no se puede responder con esos datos, lo dirá. No entiende todas las formas de preguntar: reconoce palabras clave.

## 6. Configurar

Enciende la cámara para ver los cambios al momento.

**Video.** Cámara, resolución y temperatura a la que se pausa el procesamiento.

**Imagen.** Los ajustes que ofrece tu cámara: brillo, contraste, saturación, nitidez, balance de blancos, exposición… Algunos aparecen
bloqueados mientras la cámara los decide sola; para cambiarlos, desactiva antes su modo automático. **También afectan a otros programas** que
usen la cámara. «Volver a los valores de fábrica» repone todos, incluidos los que no hayas tocado aquí.

**Voz.**

| Control | Qué hace |
|---|---|
| Voz encendida / apagada | Con la voz apagada no suena nada en este equipo |
| Volumen | Se aplica al instante, incluso durante una lectura |
| Velocidad | De la mitad al doble |
| Elige una voz | Seis voces en español. «Probar» lee siempre la misma frase, para compararlas. La marcada se usa en toda la aplicación |
| Escribe o pega un texto | Lo lee con la voz elegida, hasta 10 000 caracteres. No se guarda |

La aplicación ya aclara por su cuenta las imágenes oscuras antes de analizarlas, aunque en el video las veas igual. Estos ajustes sirven sobre
todo para que tú veas mejor.

## 7. «Acerca de»

Presenta al autor, cuyos datos están en `servicios/web/panel/autor.py`, y resume qué hace la aplicación, su privacidad y sus límites.

## 8. Protección por temperatura

Con el límite inicial de 95 °C:

| Temperatura de CPU | Efecto |
|---:|---|
| 85 °C | Aviso |
| 90 °C | Se procesa una de cada dos imágenes |
| 95 °C | El procesamiento se pausa |
| Menos de 85 °C | Se reanuda solo |

Actúa cuando la temperatura se mantiene tres segundos. Si cambias el límite, los demás valores se mueven con él. El cambio
se conserva al reiniciar.

**Para verlo en acción:** escribe un límite inferior a la temperatura actual, pulsa «Aplicar» y espera tres segundos.

## 9. Privacidad

- Ninguna imagen se guarda, tampoco al registrar ejemplos. Solo sale del equipo si activas el acceso por red, y únicamente hacia quien entre con la clave.
- El rostro solo se analiza con la cámara encendida y mientras una página lo muestra, y nunca se usa para saber quién eres. Tu cara seria son once números, que quedan en este equipo hasta que los borres.
- Todos los que entren ven y manejan la misma cámara.
- La cámara se apaga unos 5 segundos después de cerrar la página o cambiar de sección. Al recargar, continúa.
- Ninguna otra página web puede conectarse a la cámara.

## 10. Mensajes

| Mensaje | Qué hacer |
|---|---|
| «No se pudo abrir la cámara…» | Cierra la videollamada o el programa que la use y pulsa «Iniciar» |
| «La cámara dejó de entregar imágenes. Reintentando…» | Revisa la conexión; se recupera sola |
| «El modelo no está disponible…» | Ejecuta `scripts/verificar_entorno.sh` y reinicia |
| «El modelo de rostros no está disponible…» | Ejecuta `scripts/descargar_modelos.sh` y vuelve a iniciar la cámara |
| «La voz no está disponible…» | El resto funciona. Ejecuta `scripts/ejecutar.sh voz` |
| «Sin conexión con el servicio de visión» | Ejecuta `scripts/ejecutar.sh` |
| «No se encontró ninguna cámara compatible» | Conéctala y pulsa «Buscar cámaras» |
