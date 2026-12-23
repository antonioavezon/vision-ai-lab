# 09 · Mejora de «Cómo funciona»: diagnóstico y plan

Diagnóstico del 23-12-2026, sobre el código y con las 18 pantallas recorridas en un navegador con una cámara simulada. El documento `08` queda
reservado para la prueba de concepto de reconocimiento facial, que está en otra rama.

## 1. Qué hay hoy

Una sola página, con dos temas (Manos y Cara) y diez etapas. La 1, la 2, la 8 y la 10 son comunes, y la 9 tiene página propia.

| Etapa | Palabras, manos / cara | Lienzos dentro de la etapa, manos / cara | Qué puede cambiar la persona |
|---|---|---|---|
| 1 Captura | 86 / 86 | 0 / 0 | Nada |
| 2 Preprocesamiento | 190 / 190 | 5 / 5 | Nada |
| 3 Detección | 125 / 126 | 0 / 1 | Nada |
| 4 Puntos | 319 / 341 | 1 / 1 | Elegir un punto |
| 5 Geometría, o gestos | 245 / 329 | 0 / 0 | Manos: elegir una articulación. Cara: nada |
| 6 Clasificación | 289 / 384 | 0 / 0 | Manos: nada. Cara: guardar la cara seria |
| 7 Estabilización | 147 / 131 | 1 / 1 | Las ventanas de tiempo |
| 8 Interpretación | 150 / 107 | 0 / 0 | La voz |
| 10 Entrenamiento | 207 / 207 | 0 / 0 | Nada |

**Lo que ya funciona bien y se conserva:** los datos son reales y en vivo; hay cálculos paso a paso (ángulo y boca), medidores con sus límites,
líneas de tiempo con y sin estabilizar, y explicación de cómo se entrenó cada red.

**Lo que falta:**

1. Primero se lee y después se mira: cada etapa abre con tres párrafos y la demostración queda debajo.
2. El cálculo del ángulo está en el panel y no se dibuja sobre la mano: no hay arco ni se destacan los dos huesos.
3. Las capas son fijas en cada etapa. Solo «Cámara» permite elegirlas.
4. No hay niveles: una persona sin conocimientos y un programador ven lo mismo.
5. La voz lee el resultado, pero no explica la etapa ni señala nada.
6. Ninguna etapa muestra qué hace una red por dentro.

### Correcciones de rigor

| Dónde | Hoy | Corrección |
|---|---|---|
| Etapa 6 | Marcada «Cálculo» | Comparar con límites elegidos por personas es **interpretación** |
| Etapa 8 y Consulta | «Te ves serio» aparece como «Cálculo» | Es una regla sobre gestos: **interpretación** |
| Etapa 5 de la cara | Toda marcada «IA» | Mezcla IA (gestos) y cálculo (medidas): se marca cada bloque |
| Etapa 10 | «Aprendizaje» | Es un modelo entrenado, pero con los ejemplos del usuario: **IA**, indicando cuál |
| Etapas 5 y 6 de las manos | Parece que el ángulo decide si un dedo está doblado | **No decide.** Deciden el alejamiento y la rectitud. Hay que mostrar el ángulo y, al lado, la medida que sí decide |

## 2. Lo que no se puede mostrar tal como se pidió

| Petición | Realidad | Propuesta |
|---|---|---|
| Posición detectada y posición estabilizada | La aplicación usa las posiciones de MediaPipe sin filtrarlas. Estabiliza **estados** (votación por dedo) y **gestos** (mediana) | Mostrar la estabilización real y, aparte, un filtro de posición que solo dibuja, marcado «Representación educativa». No cambia ningún resultado |
| Ángulo como criterio del dedo doblado | El criterio es otro (tabla anterior) | Enseñar ambos y dejar que la persona compruebe que se mueven juntos |
| Comisuras como criterio de la sonrisa | Las reglas usan el gesto que entrega la red; las medidas solo acompañan | Dibujar el desplazamiento junto al gesto y decir cuál decide |
| Capas y activaciones de la red | MediaPipe no las entrega. En SFace se intentó: OpenCV 5.1 da error al pedir cualquier capa posterior a la entrada | Un ejemplo pequeño, con filtros conocidos sobre la imagen real. El cálculo es real; el filtro no es el de la red, y se dice |
| Comparar con la foto de referencia | Del registro solo quedan 128 números, a propósito | Comparar los números. No se guardará la foto |
| Comparar tu sonrisa con tu cara neutral | De la cara seria se guardan once gestos, no los puntos | Tomar los puntos neutrales en la memoria del navegador, sin guardarlos |

## 3. Tabla de trabajo

Datos: **ya llegan** significa que el navegador los recibe hoy, sin cambios en `vision`.

### Manos, cara y etapas comunes

| Sección actual | Concepto | Representación existente | Oportunidad | Nueva representación | Interacción | Datos reales | Reutiliza |
|---|---|---|---|---|---|---|---|
| 1 Captura | Una imagen son números; un video, muchas imágenes | Imagen y cuatro cifras | Nada que tocar | Lupa sobre el video hasta ver los píxeles; tira con las últimas imágenes y su hora | Mover la lupa y elegir el aumento | Imagen y hora: ya llegan | `visor.js` |
| 2 Preprocesamiento | Color, resolución, brillo | Tres canales, orden confundido, copia de 192 × 192 | El píxel es siempre el central | Píxel elegido con sus tres barras de color; matriz de 8 × 8 con números; antes y después de reducir | Tocar un píxel; deslizar la resolución | Imagen, `entrada`, `ganancia`: ya llegan | Miniaturas actuales y lupa de la etapa 1 |
| 3 Detección, manos | Localizar no es reconocer | Recuadro y tamaño | No se ve por qué falla de lejos | Recuadro con ancho, alto y esquinas acotados; la mano al tamaño en que la ve la red | Acercarse y alejarse | `recuadro`: ya llega | `capas.js`, `recortar` |
| 3 Detección, cara | Lo mismo | Recuadro y copia de 128 × 128 | Falta ver los tres cuadrados que se prueban | Los tres cuadrados sobre la imagen, con el que contiene la cara | Moverse a los lados | Ya llegan | Igual que las manos |
| 4 Puntos, manos | 21 lugares con nombre y profundidad | Números sobre la mano y tabla | Aparecen todos a la vez | Construcción por pasos: muñeca, nudillos, dedos; la mano en 3D, girable | Avanzar por pasos, elegir dedo y capas, girar | `puntos_metros`, `huesos`: ya llegan | `capas.js`, `puntos.js`, visor 3D nuevo |
| 4 Puntos, cara | Malla de 478 puntos | Malla sobre la cara y tabla de 26 | No se ve cómo se forma ni su volumen | Original, puntos, zonas, triángulos, malla sin imagen y malla 3D | Las mismas, con botones por vista | Puntos y uniones: ya llegan. Los 854 triángulos se deducen de las 1322 uniones | Igual que las manos |
| 5 Geometría, manos | Ángulo, longitud, proporción | Tabla y cálculo en seis pasos | El cálculo no se ve en la mano | Articulación destacada, sus dos huesos como flechas, arco y grados; al tocar un paso se dibuja lo que calcula | Doblar el dedo; ver el gráfico del ángulo en el tiempo | `angulos`, `puntos_metros`: ya llegan | `geometria.js`, `linea.js` |
| 5 Gestos y medidas, cara | Gesto (IA) frente a medida (cálculo) | Barras, tabla y un cálculo | Solo se explica la boca, y no se dibuja | Cada medida dibujada sobre la cara; comisuras con flechas desde la posición neutral | Elegir la medida; «esta es mi cara neutral» | `medidas`, `gestos_modelo`, puntos: ya llegan | `cara.js`, `gestos.js` |
| 6 Clasificación, manos | Un límite convierte una medida en un estado | Medidores con dos límites | «Alejamiento» no se ve | Las dos distancias que lo forman, desde la muñeca, y su división; camino de la decisión | Doblar un dedo; mover un límite de prueba sin guardarlo | `alejamiento`, `rectitud`, `motivo`: ya llegan. Los límites, en el estado | `medidores.js`, `capas.js` |
| 6 Clasificación, cara | Reglas en orden | Once medidores y motivo | No se ve cuál regla ganó ni cuáles se probaron | Lista de reglas en orden, con la que se cumplió destacada; neutral y sonrisa lado a lado | Sonreír; guardar la cara seria | Gestos y límites: ya llegan. **Falta** qué reglas se probaron | `cara_reglas.html`, `cara.js` |
| 7 Seguimiento, manos | Varias imágenes valen más que una | Línea de tiempo y ventanas | La votación no se ve | Las últimas imágenes como votos de colores y el recuento; trayectoria de la punta del dedo | Ventana de votación; filtro de posición educativo | `estado_imagen`, `estado`, puntos: ya llegan | `linea.js`, `ajustes.js` |
| 7 Estabilización, cara | Mediana | Línea de tiempo y ventana | La mediana no se explica | Los valores ordenados y el central marcado; un parpadeo real tachado como extremo | Parpadear; cambiar la ventana | `gestos_imagen`, `gestos`: ya llegan | `linea_cara.js` |
| 8 Interpretación | De datos a frase, sin modelo de lenguaje | Frase y origen de cada parte | No se ve qué dato produjo cada palabra | Al tocar una frase se destacan en la imagen los datos que usó | Tocar o escuchar cada frase | Frases: ya llegan. **Falta** a qué dedo o gesto se refiere cada una | `interprete.py`, `narrador.js` |
| 9 Calibración | Medir aciertos sin hacerse trampa | Tablas y comparación de límites | Es la parte más abstracta | Puntos de los ejemplos sobre una recta con el límite; matriz de aciertos en color | Mover el límite y ver qué ejemplos cambian | Ejemplos guardados y métricas: ya se calculan | `calibracion.js` |
| 10 Entrenamiento propio | Parecido como distancia | Barras de distancia y pesos | Falta la idea de «cerca» | Los dos rasgos que más pesan como mapa, con los ejemplos y tu posición ahora | Moverse y ver el punto cruzar el radio | Pesos, radios y distancias: ya llegan. **Faltan** los rasgos de cada ejemplo | `distancias.js` |
| Cómo aprendieron los modelos | Entrenar, pesos, evaluar | Texto en cinco pasos y una tabla | Sin ninguna imagen | Un filtro de 3 × 3 recorriendo píxeles reales; una neurona con tres entradas; un error que baja al corregir el peso | Cambiar filtro y pesos; avanzar paso a paso | Imagen: ya llega. Lo demás, **ilustración** rotulada | Matriz de la etapa 2 |
| Test de manejar y «¿Cómo me siento?» | Tiempo con los ojos cerrados | Aviso y estado | No se enlaza con las etapas | Enlace a las etapas 6 y 7, con la línea de los ojos | Cerrar los ojos | `vigilancia`: ya llega | `linea_cara.js` |
| Consulta | Pregunta, datos y respuesta | Respuesta y origen | Rótulos por corregir | Los cuatro rótulos y un enlace a la etapa que explica cada respuesta | Tocar el enlace | Ya llegan | Rótulos comunes |

### Identificación facial (nueva, tercer tema junto a Manos y Cara)

Etapas 1 a 9 con la misma navegación. Solo aparece con `POC_ROSTROS=si` y en el propio equipo.

| Etapa | Concepto | Existe en la prueba de concepto | Nueva representación | Interacción | Datos reales | Reutiliza |
|---|---|---|---|---|---|---|
| A Detección | Localizar una cara | Recuadro y tamaño | Recuadro acotado con coordenadas | Moverse | Ya llegan | Etapa 3 |
| B Puntos | Cinco puntos de YuNet frente a 478 de MediaPipe | Capa de cinco puntos | Ambos, con colores y nombres | Activar cada uno | Ya llegan, por dos canales | Etapa 4 |
| C Geometría | Distancias, triángulo, inclinación, proporciones | No | Cada medida dibujada y calculada | Girar y sonreír | Se calculan con los puntos | Etapa 5 |
| D Malla | Representar un volumen | No | La vista de malla de la etapa 4 de la cara | La misma | Ya llegan | Etapa 4: el mismo componente |
| E Alineación | Que todas las caras lleguen iguales a la red | El recorte final, solo al registrar | Localizar, girar, escalar y recortar, animado; original junto a 112 × 112 | Inclinar la cabeza y ver que el recorte sigue recto | **Falta** enviar el recorte y la transformación | `sface.py` |
| F Embedding | Una cara convertida en 128 números | Se calcula, no se muestra | Matriz de 8 × 16, barras y lista; diferencia entre observaciones | Elegir un número; moverse | **Falta** enviarlo | Matriz de la etapa 2 |
| G Comparación | Similitud coseno, verificar e identificar | Similitud, límite y margen | Dos flechas con su **ángulo real** y ambas matrices; uno contra uno y uno contra todos | Elegir la referencia | **Falta** el vector de la referencia elegida | `explicar.js`, arco de la etapa 5 |
| H Decisión | De un número a una respuesta | Explicación escrita | Camino con el paso actual destacado: calidad, límite, margen, votos | Alejarse, taparse, girar | Ya llegan | Camino de la etapa 6 |
| I Distancia y varios rostros | Detectar pide menos píxeles que identificar | Selección, tramos, estrategias, ensayos | Tu cara a cada tamaño junto a lo que se puede hacer con ella | Elegir rostro, resolución y estrategia | Ya llegan | Módulo experimental |

En todas las etapas E a H se dirá que **SFace no usa los 478 puntos**: recibe una imagen de 112 × 112 y nada más. Los 128 números no tienen
significado por separado: ninguno es «la nariz».

## 4. Piezas comunes

Siete piezas para todas las etapas, sin bibliotecas nuevas.

| Pieza | Para qué | Parte de |
|---|---|---|
| Lección | Observar, experimentar, comprender, comprobar y profundizar. Responde las cinco preguntas | `etapas.py` y la plantilla de etapa |
| Rótulos | IA, cálculo, interpretación y representación educativa, con color, icono y texto | `.origen` |
| Capas elegibles | Casillas por etapa | `capas.js`, `puntos.js` |
| Señalar | Destacar un punto, una línea, un arco o una celda por su nombre. Lo usan los cálculos y la voz | `capas.js` |
| Explicación guiada | Una frase y su dibujo a la vez; pausar, continuar, repetir y detener | `voz.js` |
| Matriz | Números con color: píxeles, filtro y embedding | Nueva |
| Vista 3D | Mano y cara girables | Nueva, sobre lienzo 2D |

- **Vista 3D:** dibujar 854 triángulos ordenados por profundidad tarda 5 ms de mediana y 5,6 en el 95 % de los casos, en un navegador sin
  pantalla y con triángulos generados. Basta el lienzo 2D. En un teléfono está por medir.
- **Voz:** hoy se avisa cuando empieza cada fragmento, pero no cuando acaba el último, y no se puede pausar. Hay que añadir ambas cosas. Sin
  Piper, los pasos se recorren con botones.
- **Código:** se mostrará el que se está ejecutando, leído del propio programa y desde una lista cerrada de funciones. Así nunca queda anticuado.
- **Niveles:** «Explicación técnica», «Matemáticas» y «Código» son desplegables cerrados. Lo sencillo es lo que se ve al entrar.
- **Rendimiento:** solo se dibuja lo visible. Nada de esto pide análisis nuevos a los modelos, salvo el tema de identificación.

## 5. Privacidad de la identificación

- El recorte y los 128 números son datos biométricos. Se piden solo para el rostro elegido y mientras la etapa está abierta, únicamente en el
  propio equipo, y no se guardan ni se exportan.
- Solo se comparan referencias de personas que se registraron voluntariamente.
- Con la bandera apagada no hay tercer tema, ni rutas, ni modelos cargados.
- `AGENTS.md` prohíbe identificar personas: la excepción autorizada se escribirá solo en la rama experimental.

## 6. Plan por fases

Cada fase termina con sus pruebas, documentación y tu aprobación. Se revisa siempre en computador y a 320, 390 y 768 píxeles.

| Fase | Contenido | Se considera terminada cuando… |
|---:|---|---|
| 15 | Piezas comunes y **una lección completa de muestra**: el dedo doblado (etapas 5 y 6 de las manos), con arco, medida que decide, niveles, código y voz guiada. Correcciones de rigor | Apruebas el estilo antes de repetirlo |
| 16 | La imagen: etapas 1, 2 y 3 | Se puede elegir un píxel, leer sus números y ver qué se pierde al reducir |
| 17 | Puntos, 3D y seguimiento: etapa 4 de manos y cara, y 7 de ambas | Las seis vistas de la malla siguen a la cara sin bajar los FPS medidos hoy |
| 18 | Expresiones: etapas 5 y 6 de la cara | Se compara la cara neutral con la sonrisa y se ve qué regla decidió |
| 19 | Redes y aprendizaje: cómo aprendieron, etapas 8, 9 y 10, y Consulta | Toda ilustración está rotulada y sus cálculos comprobados con pruebas |
| 20 | Identificación facial: completar sus lecciones con lo aprendido en las demás. Requiere cerrar antes la prueba de concepto | Con la bandera apagada, la aplicación es idéntica a la de la fase 19 |
| 21 | Revisión final: regresión, móvil, accesibilidad, rendimiento y documentación | `scripts/probar.sh --camara` completo y manual actualizado |

**Ramas.** Las fases 15 a 19 no dependen de la identificación y van en `mejora/como-funciona`, que sale de `main`. La 20 va en la rama
experimental, después de incorporarle las anteriores. Así la prueba de concepto se puede retirar sin perder la mejora educativa.

**La identificación no va aparte.** Por decisión del usuario, no espera a la fase 20: es el tercer tema de «Cómo funciona», usa las mismas piezas
y crece con las demás fases. Las etapas de manos y cara enlazan con ella, y ella con las suyas.

| Fase | Estado |
|---:|---|
| 15 | Hecha el 23-12-2026. Falta que el usuario valide el estilo (M50 a M53). Se adelantó la malla en seis vistas de la fase 17 |
| 16 a 19 | Pendientes |
| 20 | Primera versión de sus nueve etapas, en la rama experimental |

**Pruebas de cada fase:** las existentes sin cambios; los cálculos dibujados deben coincidir con los de `vision`; navegación sin ratón; y
funcionamiento sin cámara, sin manos a la vista y sin voz.

## 7. Límites del diagnóstico

- Las pantallas se vieron con fotografías, no con una persona. Si las explicaciones se entienden solo puede decirlo quien las use.
- No se midió el rendimiento en un teléfono real.
- El recorrido en móvil solo comprobó una etapa a 390 píxeles, sin desplazamiento horizontal. Las demás se revisan en cada fase.
