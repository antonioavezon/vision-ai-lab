# 07 · Resultados de pruebas

Mediciones hechas en el equipo descrito en [`docs/01`](01_DIAGNOSTICO_ENTORNO.md). Se amplía en cada fase.

## 1. Detección de manos (Fase 5)

Fotografías oficiales de MediaPipe, cuyo contenido se revisó a la vista:

| Fotografía | Contenido | Resultado | |
|---|---|---|:-:|
| `manos_izquierdas` | Dos manos izquierdas, una invertida | 2 izquierdas | ✔ |
| `manos_derechas` | Dos manos derechas, una invertida | 2 derechas | ✔ |
| `dos_manos` | Ambas manos junto al rostro | 1 derecha y 1 izquierda | ✔ |
| `rostro_y_mano` | Persona con el pulgar arriba | 1 derecha | ✔ |
| `retrato`, mitad superior | Rostro sin manos | Ninguna | ✔ |
| `retrato`, completo | Persona de brazos cruzados | **Ninguna: no ve sus manos** | ✘ |
| Imagen lisa y ruido | Sin manos | Ninguna | ✔ |

Las que tienen resultado correcto se comprueban en cada ejecución de `scripts/probar.sh`; las de manos, tanto en la primera imagen
como con seguimiento.

**Prueba con una persona ante la cámara (22-12-2026).** Se informó un único error: con la **mano empuñada, el pulgar hacia la persona y
el meñique hacia la cámara**, confunde la izquierda con la derecha. Ocurre en una posición muy precisa y dura poco. En esa postura
los demás dedos quedan ocultos y hay pocas pistas del lado. Tratado en la Fase 9 (sección 8);
falta que la misma persona lo confirme.

**Alcance.** Son pocas imágenes, y MediaPipe las usa en sus propias pruebas: demuestran que la integración es correcta, no
permiten estimar la exactitud general. Esa medición corresponde a la Fase 11, con ejemplos propios.

## 2. Los 21 puntos (Fase 6)

Posición de las puntas, comparada con la estimada a ojo **antes** de ejecutar el modelo:

| Fotografía | Dedo | Estimada | Modelo | Diferencia |
|---|---|---:|---:|---:|
| `manos_izquierdas` (720×382) | Pulgar | 325, 205 | 323, 207 | 3 px |
| | Índice | 258, 58 | 258, 52 | 6 px |
| | Medio | 185, 22 | 187, 20 | 3 px |
| | Anular | 124, 45 | 120, 40 | 6 px |
| | Meñique | 72, 92 | 70, 88 | 4 px |
| `indice` (358×376) | Índice | 171, 75 | 171, 73 | 2 px |

Los 63 puntos de esas tres manos se revisaron además dibujados sobre las fotografías: todos están en su articulación. En el puño con
el índice extendido, los dedos ocultos reciben posiciones verosímiles, pero no se pueden verificar.

## 3. Ángulos (Fase 7)

### Por qué se calculan en tres dimensiones

Ángulo en la articulación media de cada dedo, en grados:

| Fotografía | Dedos | En la imagen (2D) | En el espacio (3D) |
|---|---|---:|---:|
| `manos_izquierdas` | Cuatro extendidos | 173-179 | 146-176 |
| Señal de victoria | Índice y medio extendidos | 175-180 | 159-172 |
| Puño | Cuatro doblados | 22-53 | 75-96 |
| Pulgar hacia abajo | Cuatro doblados | **122-163** | 88-106 |

Con el pulgar hacia abajo, los dedos doblados se ven casi rectos en la imagen: con ángulos en 2D se confundirían con extendidos. En 3D,
los extendidos de estas fotografías superan los 145°, y los doblados no llegan a 110°. En `dos_manos`, con los dedos extendidos pero
relajados, el mínimo baja a 143°.

El precio es que en 3D un dedo totalmente recto no llega a 180°, porque la profundidad es una estimación. La Fase 8 deberá elegir sus
umbrales con estos valores y no con los teóricos.

### Exactitud del cálculo

- Se construyeron manos con dobleces conocidos: el cálculo los recupera con un error menor de 0,001°.
- Girar, mover, reflejar o agrandar la mano no cambia los ángulos.
- Esto valida la **matemática**. El error total depende de los puntos que estima el modelo, y no se ha medido con una referencia física.
- Coste: 0,3 ms por imagen.

## 4. Rendimiento con la cámara real

Aplicación completa en un navegador. La tabla se midió sin manos en escena:

| | Fase 4, sin IA | Fase 5, con IA | Fase 5, con IA |
|---|---:|---:|---:|
| Resolución | 1280×720 | 1280×720 | 1920×1080 |
| Mostrados por segundo | 30,0 | **30,1** | 29,5 |
| Preparar la imagen | — | 6,4 ms | 10,0 ms |
| Inferencia | — | 5,3 ms | 5,3 ms |
| Retardo hasta la pantalla | 27 ms | **32 ms** | 67 ms |

- Se cumple el objetivo de 30 FPS a 720p.
- **Con una mano real en escena y el esqueleto dibujado (Fase 6):** 30,0 FPS, 5,4 ms de inferencia y 45 ms de retardo.
- La inferencia tarda lo mismo a 1080p, porque el modelo siempre reduce la imagen. Lo que crece es descomprimirla y dibujarla:
  más resolución aumenta el retardo sin acelerar ni frenar la IA.
- En 20 segundos ante la cámara, 50 de 50 lecturas indicaron «ninguna mano».

## 5. Memoria

| Prueba | Resultado |
|---|---|
| Cargar y cerrar el modelo 120 veces | Entre 153 y 189 MiB, sin crecimiento sostenido |
| Encender y apagar la cámara 8 veces en la aplicación | Entre 223 y 257 MiB |

## 6. Red y móvil

Medido con una fotografía de dos manos como fuente, entrando por la dirección de red:

| Tamaño de pantalla | Desplazamiento horizontal | Cámara fija arriba al bajar |
|---|:-:|:-:|
| 320×568, 360×640, 390×844, 430×932 | Ninguno | Sí |
| 768×1024 (tableta) | Ninguno | Sí |
| 844×390 (móvil en horizontal) | Ninguno | No, a propósito: taparía la pantalla |

Con todas las capas activas y las tablas desplegadas. Las demás páginas tampoco tienen desplazamiento horizontal a 320 y 390 px.
Se comprobó con Chromium ajustado a esos tamaños; **falta un móvil real** (M14). Firefox carga la página y abre el video.

| Conexión | Mostrados por segundo | Retardo |
|---|---:|---:|
| Mismo equipo, por su dirección de red | 29,9 | 19 ms |
| Limitada a 10 Mbit/s | 11,2 | 122 ms |

Con una conexión lenta bajan las imágenes por segundo, pero el retardo no crece: se saltan las atrasadas.

## 7. Clasificación de los dedos (Fase 8)

### Datos

Conjunto «piedra, papel y tijera» de Google: 375 imágenes de una mano, en ángulos difíciles. Los dedos extendidos se conocen por la
clase: ninguno, los cinco, o índice y medio. Se detectó la mano en 359. Con la mitad se eligieron las medidas y los umbrales; con la
otra mitad, apartada, se evaluó.

### Qué medida usar

AUC: probabilidad de que un dedo extendido puntúe más que uno doblado. 1 es una separación perfecta y 0,5, el azar.

| Medida (dedos largos) | AUC |
|---|---:|
| Ángulo en el nudillo | 0,944 |
| Ángulo en la articulación media | 0,979 |
| Rectitud | 0,994 |
| **Alejamiento de la punta** | **1,000** |

Para el pulgar ninguna basta: la mejor alcanza 0,975. Por eso se exige que coincidan dos, alejamiento (0,975) y rectitud (0,965).

### Resultado con las 180 manos apartadas

| | Exactos | Dudas | Errores graves |
|---|---:|---:|---:|
| Dedos largos (720) | **95,1 %** | 4,4 % | 0,4 % (3) |
| Pulgar (180) | **73,3 %** | 23,9 % | 2,8 % (5) |

- *Duda*: responde «parcialmente doblado» o «indeterminado». *Error grave*: afirma lo contrario de lo correcto.
- Los cinco dedos a la vez son exactos en el 67,8 % de las manos. **El pulgar es el punto débil.**
- El método ingenuo, «la punta está más arriba en la pantalla», acierta solo el 61,6 % en los dedos largos del conjunto completo.

**Alcance.** Todas las manos parecen de pocas personas y en un mismo lugar, y no hay ejemplos de uno, tres o cuatro dedos ni de dedos a
medio doblar. La evaluación con tus propios ejemplos es la Fase 11.

### Desde qué tamaño se puede opinar

| Palma mediana en la imagen | Manos detectadas | Exactos (dedos largos) | Errores graves |
|---:|---:|---:|---:|
| 198 px | 124 de 126 | 97,6 % | 0,2 % |
| 121 px | 112 de 126 | 96,9 % | 1,1 % |
| 80 px | 78 de 126 | 92,9 % | 3,2 % |
| 47 px | 16 de 126 | 82,8 % | 6,2 % |

Por debajo de 60 píxeles de palma, todos los dedos se declaran indeterminados.

Para repetirlo: `experimentos/fase8/evaluar_clasificacion.py`. Mide el conjunto completo, así que da valores algo mejores.

## 8. Seguimiento y estabilización (Fase 9)

### Cuánto dura la votación

Doce secuencias de dos segundos analizadas con el modelo real: un puño que se convierte en mano abierta, con temblor, cambios de brillo
y ruido fuertes. La mano está quieta salvo en ese momento, así que cualquier otro cambio es parpadeo.

| Ventana | Cambios por segundo con la mano quieta | Retraso mediano | Retraso p95 |
|---:|---:|---:|---:|
| Sin estabilizar | 3,85 | 0 ms | 0 ms |
| 100 ms | 0 | 33 ms | 62 ms |
| **200 ms** (valor inicial) | 0 | **83 ms** | 128 ms |
| 300 ms | 0 | 150 ms | 195 ms |
| 500 ms | 0 | 233 ms | 318 ms |
| 800 ms | 0 | 400 ms | 485 ms |

Bastarían 100 ms en esta prueba, pero su ruido es independiente en cada imagen, y el de una mano real suele durar algo más. Se eligió
200 ms como margen. Para repetirlo: `experimentos/fase9/medir_estabilizacion.py`.

### El lado de la mano

Con la memoria inicial de 2 segundos, si una mano se vio bien durante tres, un error de un segundo no cambia el resultado. Si el
modelo insiste más, el lado sí cambia: así se corrige un comienzo equivocado. **Limitación:** si la mano aparece ya en la postura
difícil, no hay nada anterior en qué apoyarse.

### Seguimiento

Comprobado con manos construidas: conservan su identidad si cambia el orden en que las entrega el modelo, al moverse a unos 2 m/s, al
cruzarse y al perderse durante 0,3 segundos. Mientras una mano no se ve, no se muestra nada: nunca se inventa su posición.

## 9. Calibración y evaluación (Fase 11)

### Primera sesión real (22-12-2026)

Siete posturas de calibración, una persona, mano izquierda:

| | Límites iniciales | «Pulgar ajustado» |
|---|---:|---:|
| Posturas correctas | 4 de 7 | 6 de 7 |
| Dedos largos correctos | 28 de 28 | 28 de 28 |
| Lado correcto | 7 de 7 | 7 de 7 |

Los tres fallos fueron del pulgar: cruzaba la palma casi recto y el límite de rectitud era demasiado permisivo. Se propusieron otros límites
y se comprobaron también con las 359 manos de la sección 7:

| Pulgar, 359 manos | Exactos | Dudas | Al revés |
|---|---:|---:|---:|
| Iniciales: alejamiento 1,05-1,10; rectitud 0,92-0,95 | 256 (71 %) | 93 | 10 |
| Ajustados: alejamiento 1,05-1,25; rectitud 0,96-0,97 | 288 (80 %) | 62 | 9 |

**Cautela.** Los límites se eligieron mirando estos mismos datos, así que la mejora puede estar inflada. Falta confirmarla con ejemplos de
evaluación (M23). Hasta entonces, los valores iniciales de la aplicación no cambian.

### Comprobación de la herramienta

El funcionamiento se comprobó con fotografías conocidas en lugar de la cámara: la postura correcta se registra como acierto, otra distinta
como fallo del dedo que corresponde, y la ausencia de mano como «no detectada». Las métricas se verificaron con casos calculados a mano y
con valores de referencia del intervalo de Wilson.

## 10. Voz (Fase 13)

Comprobado en un navegador con Piper real, registrando cada audio iniciado:

| Situación | Resultado |
|---|---|
| Postura mantenida 8 segundos en automático | Una sola lectura |
| Interrupción de 0,6 segundos y vuelta a la misma postura | No repite |
| Dos posturas nuevas seguidas | Una lectura cada una, sin superponerse |
| Sin manos | Silencio |
| Pulsar «Escuchar» durante una lectura | Corta la anterior y empieza de nuevo |

Preparar una frase corta tarda entre 0,1 y 0,4 segundos; si se repite, es inmediato. **La calidad de las voces la debe juzgar una persona**
(M1).

## 11. Optimización y pruebas finales (Fase 14)

### Poca luz

El modelo resiste la oscuridad, pero no el **ruido** que la acompaña. Ahora la imagen se descomprime a la mitad, lo que promedia el ruido, y
si está oscura se aclara y se suaviza. Aclararla sin suavizar empeoraba la detección.

63 manos en un cuadro de 1280×720, con degradaciones simuladas. Dedos largos, sobre las manos detectadas:

| Condición | Detectadas antes | Detectadas ahora | Exactos ahora | Al revés ahora |
|---|---:|---:|---:|---:|
| Sin degradar | 100 % | 100 % | 94,4 % | 0,8 % |
| Luz al 50 % | 83 % | **100 %** | 93,7 % | 1,2 % |
| Luz al 25 % | 37 % | **98 %** | 94,0 % | 0,8 % |
| Luz al 12 % | 3 % | **81 %** | 93,1 % | 0,5 % |
| Luz al 6 % | 0 % | 32 % | 83,8 % | 0,0 % |

### Movimiento, recortes y dedos tapados

| Condición | Detectadas | Exactos | Dudas | Al revés |
|---|---:|---:|---:|---:|
| Movimiento de 35 px por imagen | 100 % | 94,4 % | 4,0 % | 1,6 % |
| Movimiento de 70 px por imagen | 94 % | 94,9 % | 3,4 % | 1,7 % |
| Mano cortada un 20 % | 95 % | 72,5 % | 27,1 % | 0,4 % |
| Mano cortada un 40 % | 63 % | 42,5 % | 55,6 % | 1,9 % |
| Mano tapada un 25 % | 98 % | 94,0 % | 4,0 % | 2,0 % |
| Mano tapada un 45 % | 92 % | 87,9 % | 5,6 % | **6,5 %** |

Cuando la mano sale de la imagen, la aplicación duda, que es lo correcto. **Su punto débil son los dedos tapados**: el modelo inventa una
posición verosímil y no avisa. Para repetirlo: `experimentos/fase14/medir_robustez.py`.

### Consumo de la voz

La prueba de resistencia descubrió que el servicio de voz usaba más de tres núcleos de forma continua y llevó la CPU a 98 °C. La
biblioteca que ejecuta las voces empleaba todos los núcleos y, tras cada frase, los dejaba girando en espera.

| Voz | CPU por frase, antes | CPU por frase, ahora | Tiempo de preparación, antes y ahora |
|---|---:|---:|---:|
| Sharvard | 10,8 s | **0,3 s** | 69 y 89 ms |
| Daniela, la más pesada | 17,1 s | **1,9 s** | 392 y 512 ms |

### Resistencia

Diez minutos con una mano que cambia de postura, dos espectadores (uno muy lento, que se reconecta 24 veces), 266 consultas y 88 lecturas con
las seis voces:

| | Minuto 1 | Minuto 8 |
|---|---:|---:|
| Memoria de `vision` | 311 MiB | 317 MiB |
| Memoria de `voz` | 455 MiB | 513 MiB; oscila entre 455 y 597 según las voces cargadas |
| Memoria de `web` | 62 MiB | 75 MiB; guarda las últimas 32 frases |
| CPU de `vision` | 1,2 núcleos | 1,2 núcleos |

Se mostraron 17 890 imágenes, 29,8 por segundo, con 29 ms de retardo (p95: 31 ms). El espectador lento no afectó al otro. No hubo errores en
los registros; la primera consulta se rechazó, porque aún no había imágenes.

### Seguridad

| Comprobación | Resultado |
|---|---|
| 15 páginas y rutas de lectura, desde la red y sin clave | Todas piden la clave |
| 5 rutas de escritura, desde la red y sin clave | Todas piden la clave |
| Fingir ser este equipo con cabeceras falsas | No funciona |
| Dominio ajeno que apunta a este equipo | Rechazado |
| Leer archivos fuera de la carpeta pública | No funciona |
| Servicios internos desde la red | Inaccesibles |
| Vulnerabilidades conocidas en 59 paquetes | Una, que no afecta |

**CVE-2026-137940 (Pillow 13.0.0).** Llega como dependencia de MediaPipe. Exige aplicar una operación de `ImageMath` a un TIFF manipulado, y
la aplicación nunca abre imágenes con Pillow. Aún no hay versión corregida; habrá que actualizar cuando exista.

**Limitación conocida:** en la red local los datos viajan sin cifrar.

### Contenedores

Versión actual construida y ejecutada con **Podman**: entrada por red con clave, voz, 13 ajustes de imagen y cámara a 30,0 FPS. `vision` y `voz` no
tienen salida a internet. Con **Docker no se ha probado**, porque el servicio estaba detenido; queda por comprobar allí si `web` pierde la salida y si
la cámara necesita desactivar el etiquetado de SELinux, como en Podman.

## 12. Rostro y expresión

### Desde qué distancia se ve un rostro

El modelo busca rostros en una copia de 128 × 128 píxeles. Al entregarle la imagen completa de 1280×720 no veía los más pequeños; ahora recibe
un cuadrado, primero el del centro y después los lados. Ancho del rostro en la imagen de 1280:

| Rostro | Imagen completa | Por zonas |
|---|---|---|
| 140 px, unos 85 cm | 0 de 12 imágenes en una foto; 12 de 12 en otra | 12 de 12 en ambas |
| 90 a 110 px, algo más de un metro | De 0 a 12 de 12, según la foto y el ruido | 12 de 12 en dos fotos; de 0 a 10 de 12 en la tercera |
| 60 px, unos dos metros | No se ve | Solo a veces |

La distancia es aproximada, para una cámara de 78° de ángulo. Con un cuarto de la luz, los resultados son parecidos.

### Cuánto acierta

Con 3219 fotografías públicas de FER2013 (48 × 48 píxeles, etiquetas dudosas), **sin cara seria de referencia**:

| Etiqueta de la foto | Lo que responde |
|---|---|
| Feliz (678) | **63 % feliz**, 10 % contento, 22 % serio |
| Neutral (670) | **87 % serio**, 7 % triste, 3 % feliz o contento |
| Sorpresa (659) | **46 % sorprendido**, 44 % serio |
| Triste (605) | 77 % serio, **7 % triste** |
| Enojo (607) | 66 % serio, **1 % enojado** |

En 17 rostros nítidos: los tres enojados no se reconocieron, las dos sonrisas claras sí, y de los nueve neutrales solo uno, un niño con la boca
abierta, recibió otra respuesta que «serio» o «contento».

**Conclusiones.** «Feliz» y «serio» son utilizables. **«Triste» y «enojado» no lo son sin referencia**: «triste» aparece tanto en caras tristes como
en neutrales. Se prefirió fallar hacia «serio» antes que atribuir una emoción a quien no la muestra. Comparar con la cara seria propia debería
ayudar, pero **no está medido**: esas fotografías no indican qué imágenes son de la misma persona. Es la prueba M33.

Las fotografías solo se usaron para medir. No están en el repositorio ni en la aplicación.

### De medio lado y de perfil

15 personas fotografiadas dos veces, de frente a perfil y hacia ambos lados: base de datos Pointing'04 (N. Gourier, D. Hall y J. L. Crowley,
*Estimating Face Orientation from Robust Detection of Salient Facial Features*, 2004). El ángulo es el del punto al que debían mirar. Casi todas
están serias, así que cualquier otra respuesta suele ser un error.

| Giro | Encuentra el rostro | Respondía antes | Responde ahora | «Triste» o «enojado» por error, sin cara seria | Con cara seria |
|---:|---:|---:|---:|---:|---:|
| 0° | 100 % | 100 % | 100 % | 3 de 30 | 0 de 30 |
| 15° | 100 % | 100 % | 100 % | 5 de 60 | 1 de 60 |
| 30° | 100 % | 60 % | **100 %** | 6 de 60 | 3 de 60 |
| 45° | 100 % | 0 % | **75 %** | 2 de 45 | 2 de 45 |
| 60° | 98 % | 0 % | 12 % | 0 de 7 | 0 de 7 |
| 75° | 88 % | 0 % | 2 % | 0 de 1 | 0 de 1 |
| 90° | 63 % | 0 % | 0 % | | |

Cuando encuentra el rostro y no responde, dice «Te veo de lado». Si se quitara el límite, a 60° y con cara seria habría 8 errores de 57.

El primer límite era una estimación hecha con una sola foto. Se creía que admitía 40° y rechazaba parte de las caras a 30°. A 45° las dos
personas que sonreían levemente se distinguieron de las serias (sonrisa de 0,54 y 0,65 frente a 0,00 a 0,09). Son muy pocos casos: **falta
medir las demás expresiones de lado**. Desde 60° aumentan los errores, y por eso pide mirar a la cámara.

Agachar la cabeza unos 30° no empeora el resultado. Levantarla sí: sin cara seria, los falsos «triste» pasan del 9 % al 33 %. Otra razón para guardar la cara seria. Para repetirlo: `experimentos/rostro/medir_giro.py`.

### Rendimiento

| 1280×720, con una mano y un rostro | Solo manos | Manos y rostro |
|---|---:|---:|
| Inferencia, reglas incluidas | 9 ms | 16 ms |
| Imágenes por segundo | 29,8 | 30,0 |
| Retardo hasta la pantalla | Entre 24 y 45 ms | 42 ms |

La respuesta tarda unos 0,9 s con la cámara en marcha. El tiempo de encenderla depende de cada cámara.

### Enojado, feliz y serio

El criterio, definido por el autor: **serio** es el punto intermedio, ni alegre ni triste; **enojado** frunce el ceño, y puede enseñar los dientes
o no; **alegre** abre más la boca. El riesgo es confundir los dientes del enojo con una sonrisa.

La mitad de las fotografías de FER2013 sirvió para elegir los límites y la otra, para comprobarlos. En esta segunda mitad:

| Etiqueta de la foto | Responde «enojado», antes | Ahora | Efecto en lo demás |
|---|---:|---:|---|
| Enojo (419) | Menos de 4 % | **11 %** | Los tomados por «feliz» bajan del 9,5 % al 8,1 % |
| Feliz (859) | — | 0,8 % | «Feliz» se mantiene: 63,6 % antes, 63,4 % ahora |
| Neutral (591) | — | 0 % | «Serio» se mantiene en 86,5 % |

- **Ceño y dientes, por separado, no sirven.** Un ceño moderado aparece en el 17 % de los enojos, pero también en el 8 % de las caras neutrales.
- **Achicar los ojos no distingue la alegría**: en las bocas abiertas de estas fotografías aparece igual en ambos casos.
- **La red no mide las arrugas de la frente**, solo la posición de las cejas. A una persona con el ceño claramente arrugado le dio 0,02 de 1. Por
  eso la mayoría de los enojos sigue saliendo como «serio». Medir las arrugas en la propia imagen sería el siguiente paso.

## 13. Test de manejar

**Definiciones.** Un parpadeo dura de 0,1 a 0,5 segundos y puede llegar a 2 o 3 al quedarse dormido ([revisión](https://pmc.ncbi.nlm.nih.gov/articles/PMC6760410)).
PERCLOS es la parte de un minuto con los ojos cerrados al menos un 80 %, y es la medida que mejor se relacionó con la pérdida de atención en los
[ensayos del Departamento de Transporte de EE. UU.](https://rosap.ntl.bts.gov/view/dot/113). No se encontró un límite aceptado por todos: los de
0,7 segundos, 15 % y dos parpadeos largos **los eligió este proyecto**. Aquí se considera cerrado desde 0,55 de 1, que no equivale exactamente al 80 %.

| Comprobación, con ojos cerrados simulados sobre una fotografía | Resultado |
|---|---|
| Tiempo hasta el aviso, con el límite en 0,7 s | 0,73 a 0,75 s, en cuatro repeticiones |
| Repetición con los ojos cerrados | Cada 2,5 s |
| Parpadeo de 0,3 s | No avisa |
| Sin rostro | Avisa a los 2 s |

**Error encontrado y corregido:** si el modelo perdía la cara en una sola imagen, la cuenta volvía a empezar y el aviso llegó a los 1,8 segundos.

**No se ha medido con ojos reales** (M42 a M44). Es una demostración, no un dispositivo de seguridad.

## 14. Aprender de los ejemplos del usuario

**Manos.** 482 fotografías de personas distintas con piedra, papel, tijera u otra postura. Se enseñan tres posturas al azar y se prueba con las demás:

| Ejemplos por postura | Acierta | No sabe | Confunde una con otra | Acepta posturas que no se enseñaron |
|---:|---:|---:|---:|---:|
| 3 | 91 % | 9 % | 0 % | 24 % |
| 5 | 95 % | 5 % | 0 % | 33 % |
| 10 | 98 % | 2 % | 0 % | 41 % |

Lo último es su punto débil: cuantos más ejemplos, más generoso. Se corrige con «Revisar» y «ninguno de estos».

**Cara.** 15 personas de Pointing'04, cada una comparada consigo misma, con hasta 15° de giro. La lengua fuera se **pintó por computador**, porque no
había fotografías libres de ese gesto por persona:

| Enseñado, con 3 ejemplos | «Burla» reconocida | Caras serias bien | Caras serias tomadas por «burla» |
|---|---:|---:|---:|
| Solo «burla» | 94 % | — | 17 % |
| «Burla» y «serio» | 95 % | 98 % | 0 % |

- **El límite de distancia** (0,09) queda entre lo que varía la misma cara seria (0,06; el 90 % de las veces, menos de 0,10) y pasar de seria a
  sonriente (0,14). Una sonrisa no enseñada se rechazó siempre.
- **La lengua no la mide el modelo de Google.** Se detecta por el color bajo el labio: de −0,15 a 1,0 con la lengua pintada.
- **Se probaron otras fórmulas de pesos** más atrevidas: aceptaban como conocida entre el 15 y el 85 % de las sonrisas no enseñadas. Se descartaron.

**Falta** comprobarlo con gestos reales de una persona, y si lo aprendido un día sirve otro (M45 a M49).
