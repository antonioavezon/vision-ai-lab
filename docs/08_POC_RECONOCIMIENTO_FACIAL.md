# 08 · Prueba de concepto: reconocimiento facial

Diciembre de 2026. Estrategia secundaria y experimental, **apagada por defecto**. No sustituye a MediaPipe ni cambia las manos, las expresiones, el
entrenamiento o la voz. Es la única excepción autorizada a la regla de no identificar personas (`AGENTS.md`).

## 1. Usarla y quitarla

| Orden | Qué hace |
|---|---|
| `scripts/poc_rostros.sh iniciar` | Descarga lo que falte, activa, reinicia y comprueba |
| `scripts/poc_rostros.sh parar` | Desactiva y reinicia: sin rutas, enlaces ni modelos cargados |
| `scripts/poc_rostros.sh estado` | Dice si está activa y si hay caras guardadas |
| `scripts/poc_rostros.sh borrar-datos` | Borra solo el registro de caras guardado |

En el menú, **Identificación** tiene tres pantallas: «Reconóceme» (captura con nombre y saludo), «Registro» (tomas una a una) y «Laboratorio»
(modos, estrategias, límites, medidas y ensayos). En «Cómo funciona» es el tercer tema, con nueve lecciones.

## 2. Arquitectura

`vision_app/experimental/` recibe los fotogramas que ya captura el motor: no abre otra vez la cámara. Tiene su propio hilo, usa siempre la imagen
más reciente y carga los modelos solo mientras alguien mira. En `web`, `panel/experimental/` deja pasar una lista cerrada de operaciones y responde
únicamente en el propio equipo, también con la clave de red.

Camino de una cara: YuNet la encuentra → se vuelve a situar sus cinco puntos sobre el recorte → se alinea a 112 × 112 → se mide la calidad → SFace la
convierte en 128 números → similitud coseno → límites, margen y votos.

## 3. Modelos y dependencias

| Modelo | Archivo | Tamaño | Licencia |
|---|---|---|---|
| YuNet, detector | `face_detection_yunet_2026may.onnx` | 229.738 bytes | MIT |
| SFace, extractor | `face_recognition_sface_2021dec.onnx` | 38.696.353 bytes | Apache 2.0 |

Proceden de [OpenCV Zoo](https://github.com/opencv/opencv_zoo) y su huella está en `modelos/manifiesto_experimental.tsv`. No se añadió ninguna
dependencia: los ejecuta el OpenCV que ya se usaba.

- YuNet se entrenó con WIDER FACE ([repositorio](https://github.com/ShiqiYu/libfacedetection.train)) y detecta caras de unos 10 a 300 píxeles
  ([ficha](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)).
- SFace es una MobileFaceNet ([ficha](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface),
  [artículo](https://arxiv.org/abs/2205.12010)). Publica 0,9940 de acierto. **No consta con qué fotografías se entrenó esta versión.**
- El límite de similitud de 0,363 es el publicado
  [en la documentación de OpenCV](https://docs.opencv.org/5.0/tutorials/dnn/dnn_face/dnn_face.html).
- **Número de parámetros: sin verificar.** Las fuentes consultadas que se pudieron abrir no lo indican.

## 4. Resultados medidos

Todo es de laboratorio, con fotografías. **Nada se ha medido todavía con una persona ante la cámara.** Se repite con `experimentos/poc_rostros/`.

### Identificación según el tamaño de la cara

100 personas de LFW con seis referencias y 1500 ajenas, con una sola imagen. «Falsas», por comparación.

| Ancho de la cara | Acierta, desde 0,363 | Falsas | Acierta, desde 0,45 | Falsas |
|---|---:|---:|---:|---:|
| Natural | 100 % | 0,097 % | 99 % | 0,003 % |
| 40 px | 99 % | 0,091 % | 98 % | 0,003 % |
| 30 px | 99 % | 0,075 % | 95 % | 0,002 % |
| 20 px | 90 % | 0,053 % | 70 % | 0,001 % |

- Encontrar la cara funcionó en al menos el 99 % en todos los tamaños: **detectar pide menos píxeles que identificar.**
- Similitud típica con uno mismo: 0,70 natural, 0,67 a 40 px, 0,61 a 30 y 0,50 a 20.
- La nitidez importa: por debajo de 25, solo se acierta el 67–70 %; de 25 a 40, el 83 %; de 40 a 80, el 94 %; por encima, el 98 %.
- Con la cabeza girada hasta 0,8 se mantiene el 95 % o más.

LFW es de personas famosas, puede tener etiquetas equivocadas, y reducir una foto no equivale a alejarse de una cámara.

### Estrategias de detección a 1920 × 1080

Cuatro caras por escena, doce escenas por tamaño, cuatro hilos.

| Estrategia | 15 px | 25 px | 40 px | 65 px | 100 px o más | Mediana | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Imagen completa | 75 % | 100 % | 100 % | 100 % | 100 % | 29,9 ms | 34,3 ms |
| Reducida a 640 | 0 % | 0 % | 54 % | 100 % | 100 % | 4,4 ms | 4,6 ms |
| Regiones 2 × 2 | 75 % | 100 % | 100 % | 100 % | 100 % | 36,3 ms | 38,0 ms |
| Regiones 3 × 3 | 77 % | 100 % | 100 % | 100 % | 100 % | 39,6 ms | 44,8 ms |
| Híbrida | 75 % | 100 % | 100 % | 100 % | 100 % | 40,2 ms | 43,4 ms |
| MediaPipe | 0 % | 0 % | 0 % | 0 % | 100 % | 6,1 ms | 13,5 ms |

**A 1080p, dividir en regiones no aporta nada:** la imagen completa ve lo mismo y cuesta menos. La reducida basta desde unos 65 píxeles.
MediaPipe sigue un solo rostro, así que su 100 % no equivale a encontrar los cuatro a la vez.

### Coste en CPU

| Operación | 1 hilo | 2 | 4 | 8 |
|---|---:|---:|---:|---:|
| YuNet, 320 × 180 | 2,26 ms | 1,39 | 0,97 | 0,87 |
| YuNet, 640 × 360 | 8,9 ms | 5,2 | 3,3 | 2,65 |
| YuNet, 1280 × 720 | 36,5 ms | 21 | 12,7 | 9,9 |
| YuNet, 1920 × 1080 | 82,9 ms | 45,9 | 30,9 | 25,1 |
| SFace, por cara | 13,8 ms | 7,3 | 3,9 | 2,7 |

Con cuatro caras, cámara simulada a 1080p y cinco análisis por segundo: captura a 29,7 FPS, 55 ms por análisis, latencia de 78 ms (p95, 97), 0,87
núcleos y 664 MiB. Cada cara añade unos 6 ms cuando se examina (1,45 de afinar y alinear, y 4,6 de SFace); las ya reconocidas se repasan cada 2 s.

### GPU

**No se usa y no hace falta.** OpenCV 5.1 acepta que se le pida, pero la ignora: la memoria de la tarjeta no cambió, los tiempos fueron iguales y los
resultados, idénticos. Usarla exigiría otro entorno. La versión reducida de SFace (int8) no se mezcla con la normal: su similitud es 0,967.

## 5. Decisión

| Estado | Cuándo |
|---|---|
| Conocido | Similitud de 0,45 o más, 0,10 de ventaja sobre la segunda persona y tres observaciones que coinciden |
| Sin coincidencia | Por debajo de 0,363, y vista con detalle: 60 px o más y nitidez de 40 o más |
| Identidad ambigua | Se parece, pero sin la claridad o la ventaja necesarias |
| Calidad insuficiente | Pequeña, borrosa, oscura o de lado. No significa que sea desconocida |
| Analizando · Sin referencias | Faltan observaciones · No hay nadie registrado |

La similitud va de −1 a 1 y **no es una probabilidad**. Si dos caras se cruzan y hay dudas, ambas pierden el nombre y se vuelve a confirmar.

**Error corregido durante el desarrollo:** una misma foto a dos tamaños solo se parecía 0,37 a sí misma, porque los puntos de YuNet varían con la
escala. Situarlos otra vez a 60 px subió la mediana de esos casos de 0,63 a 0,82.

## 6. Privacidad

- Hace falta autorización de cada persona, y revisar las tomas antes de aceptarlas. Las fotos se borran al responder.
- Las referencias viven en memoria. Solo si se marca «Recordar» pasan a `datos/experimental_rostros/galeria.json`, legible únicamente por su dueño,
  sin cifrar y fuera de Git.
- Nada sale del equipo. Los ensayos exportados llevan cifras: ni imágenes, ni vectores, ni nombres.

## 7. Pendiente

| Prueba | Estado |
|---|---|
| Automáticas y con fotografías en un navegador | Hechas |
| Reconocerte ante la cámara, a varias distancias y otro día; confusión con voluntarios | **Pendiente**: M55 a M59 en `docs/06` |
| Distancia máxima, en metros, de detección y de identificación | **Pendiente**: ensayos del «Laboratorio», con cinta métrica |
| Coste con ocho caras y rendimiento con la cámara real | **Pendiente** |

**Límites conocidos.** El ruido de la imagen infla la medida de nitidez. No detecta engaños: una foto de alguien puede pasar por esa persona. Se
prueba con pocas personas; cuantas más haya registradas, más fácil es confundirse.

**Para un futuro sistema doméstico:** medir primero con la cámara definitiva, añadir detección de presencia real, cifrar las referencias y no
usarlo nunca como única llave de una puerta.
