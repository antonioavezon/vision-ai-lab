# 02 · Evaluación tecnológica (Fase 1)

- **Fecha:** 22-12-2026.
- **Método:** documentación oficial y mediciones en este equipo, en un entorno desechable fuera del proyecto.
- **Etiquetas:** **[medido]** en este equipo · **[oficial]** según la documentación enlazada en la sección 9.

## 1. Decisiones

| Tema | Decisión | Razón principal |
|---|---|---|
| Modelo de manos | MediaPipe Hand Landmarker | Entrega los 21 puntos y funciona sin red |
| Procesador | **CPU con 4 hilos** | Más rápida que la GPU en este equipo: 5,7-6,3 ms frente a 9,4-9,6 ms |
| Modo | `VIDEO` | Aprovecha el seguimiento entre fotogramas |
| Captura | OpenCV en el servicio `vision`, MJPG 720p | Control real del formato; un solo dueño de la cámara |
| Servicio `vision` | FastAPI + Uvicorn + WebSocket | Transmite directo al navegador |
| Servicio `web` | Django 6.1, sin Channels | No retransmite video, así que no necesita WebSocket |
| Servicio `voz` | Servidor HTTP que ya incluye Piper | Evita escribir y mantener uno propio |
| Python | 3.13 | Compatible con todos los componentes |
| Ollama | Aplazado | Las consultas se responden con reglas y datos reales |

## 2. Reconocimiento de manos

### 2.1 Cómo trabaja el modelo [oficial]

Son dos redes neuronales encadenadas:

1. **Detector de palma:** busca manos en toda la imagen. Es la parte costosa.
2. **Modelo de puntos:** sitúa 21 puntos dentro de la región encontrada.

En modo `VIDEO`, la región del fotograma siguiente se deduce de los puntos actuales. El detector de palma solo se
repite cuando se pierde una mano o faltan manos por encontrar. A eso se le llama **seguimiento**.

| Salida | Contenido |
|---|---|
| `hand_landmarks` | 21 puntos; `x` e `y` entre 0 y 1 respecto de la imagen, `z` relativa a la muñeca |
| `hand_world_landmarks` | 21 puntos en **metros**, con origen en el centro de la mano |
| `handedness` | `Left` o `Right`, con una puntuación entre 0 y 1 |

Los ángulos de la Fase 7 se calcularán con las coordenadas en metros, porque no dependen de la proporción de la imagen.
El modelo **no** informa una confianza por dedo ni por punto: la interfaz no deberá mostrarla como si existiera.

### 2.2 Hand Landmarker o Gesture Recognizer

| | Hand Landmarker | Gesture Recognizer |
|---|---|---|
| 21 puntos y mano izquierda/derecha | Sí | Sí |
| Gestos | No | 7 predefinidos: puño, palma, índice arriba, pulgar arriba y abajo, victoria, «te quiero» |
| Estado de cada dedo | No | No |
| Latencia con 4 hilos [medido] | 5,7-6,3 ms | 6,0 ms |

Ninguno indica qué dedos están extendidos; eso lo calculará el proyecto, y es justo lo que se quiere aprender. Se usa
**Hand Landmarker**. El otro podría añadirse después para comparar, con un coste casi nulo.

### 2.3 ¿CPU o GPU? [medido]

Imagen oficial de prueba con **dos manos y un rostro**, en un lienzo de 1280×720, 150 fotogramas por configuración.
*p50* es la mediana; *p95*, el valor que no supera el 95 % de los fotogramas. Donde hay dos valores, son dos tandas.

| Configuración | p50 (ms) | p95 (ms) | CPU por fotograma (ms) |
|---|---:|---:|---:|
| CPU, 1 hilo (por defecto) | 16,9 / 17,1 | 20,7 / 23,7 | 23 |
| CPU, 2 hilos | 10,8 | 13,7 | 27 |
| **CPU, 4 hilos** | **6,3 / 5,7** | **8,3 / 6,8** | 25-27 |
| CPU, 8 hilos | 4,7 | 5,7 | 33 |
| GPU (tres tandas) | 9,6 / 9,4 / 9,5 | 13,7 / 13,6 / 13,2 | **13** |
| CPU, 4 hilos, sin seguimiento | 9,5 | 11,0 | 38 |
| CPU, 4 hilos, sin manos en escena | 3,9 | 5,0 | 18 |

**Interpretación.**

- **La GPU no es necesaria.** El modelo es tan pequeño que coordinar la GPU cuesta más que calcular en CPU.
- La GPU sí reduce a la mitad el trabajo de la CPU, y con ello posiblemente el calor. A cambio duplica la RAM
  (unos 400 MiB frente a 200). Quedará como opción configurable, no como opción inicial.
- 8 hilos ahorran 1 ms, pero gastan alrededor de un 25 % más de CPU: no compensa.
- El seguimiento reduce la latencia de 9,5 a unos 6 ms.

> **Corrección a la Fase 0.** Allí se dijo que MediaPipe acelera por GPU en Linux con OpenGL ES. Es incorrecto: usa
> **WebGPU sobre Vulkan** [oficial]. Aquí funcionó y se ejecutó en la RTX 4060. Si la GPU falla, MediaPipe no cambia
> a CPU por sí solo; el programa debe hacerlo.

### 2.4 Izquierda, derecha y espejo [medido]

| Entrada | Mano derecha de la persona | Mano izquierda de la persona |
|---|---|---|
| Imagen original | `Right` 0,96 ✔ | `Left` 0,94 ✔ |
| Imagen espejada | `Left` 0,94 ✘ | `Right` 0,98 ✘ |

Dos reglas de diseño:

1. **Analizar siempre la imagen original.** El espejo se aplica solo al dibujar en el navegador.
2. **No identificar una mano por su posición en la lista.** El orden cambió entre configuraciones con la misma imagen.
   El seguimiento propio (Fase 9) deberá emparejarlas por cercanía y lateralidad.

### 2.5 Rostro y expresión

**MediaPipe Face Landmarker** (3,7 MB, Apache 2.0) sitúa 478 puntos y mide 52 gestos entre 0 y 1, como «sonrisa» o «ceja baja». Se eligió porque
usa la misma biblioteca, corre en CPU y **no reconoce emociones ni identidades**: entrega gestos, y las reglas para nombrarlos son del proyecto.

| Opción | Resultado [medido] | Decisión |
|---|---|---|
| Reglas sobre los gestos | Prudentes: ante la duda, «serio» | **Elegida** |
| Clasificador entrenado con FER2013 a partir de los gestos | 61,5 % con esas fotos, pero 6 a 8 aciertos de 14 en rostros nítidos: confundía a personas serias | Descartada |

Las cifras de las reglas están en [`07`](07_RESULTADOS_PRUEBAS.md), sección 12.

## 3. Captura de la cámara

Cadena real durante 240 fotogramas a 1280×720, **sin manos en escena** y sin guardar imágenes [medido]:

| Paso | p50 (ms) | p95 (ms) |
|---|---:|---:|
| Descomprimir el JPEG de la cámara | 9,2 | 12,4 |
| Convertir color e inferir | 5,5 | 8,0 |
| **Total por fotograma** | **14,6** | **19,4** |
| Volver a comprimir a JPEG (evitable) | 2,1 | 4,2 |

- Resultado: **29,93 FPS**, sin fotogramas perdidos, usando un núcleo de CPU. A 30 FPS hay 33,3 ms por fotograma, así
  que queda margen. Falta medir la transmisión y el dibujo en el navegador.
- **El paso más lento es descomprimir el JPEG, no la IA.** Ahí habrá que optimizar si hiciera falta.
- Se puede reenviar al navegador el **JPEG original de la cámara**, sin recomprimir (unos 305 KiB por fotograma).
- Al intentar abrir la cámara desde un segundo proceso, el sistema respondió `Device or resource busy`: solo admite un
  dueño a la vez.

| Criterio | OpenCV en `vision` | Navegador (`getUserMedia`) |
|---|---|---|
| Formato y FPS reales | Se eligen y se miden | Los negocia el navegador |
| Recompresión antes de analizar | No | Sí |
| Docker | Requiere pasar el dispositivo | No requiere nada |
| Selector de cámara y resolución | Se obtiene del sistema | Integrado |

**Decisión:** OpenCV en `vision`. El navegador nunca pide acceso a la cámara. La captura será un módulo sustituible
por si el acceso desde Docker diera problemas en la Fase 3.

## 4. Servicios web

### 4.1 Por qué se retira Django Channels

> **Actualización (22-12-2026).** Al pedirse acceso por red, `web` pasó a retransmitir el WebSocket. Así basta con un puerto y la
> clave se comprueba en un solo lugar. Sigue sin necesitar Channels ni Redis: es un puente de unas 70 líneas, y no aumentó de forma
> apreciable el retardo. Ver [`docs/04`](04_ARQUITECTURA.md).

Pasar el video por Django añadiría un salto sin aportar nada. El navegador se conectará directamente a `vision` para
el video y los datos en vivo; `web` pedirá los resultados estructurados por HTTP. Así sobran Channels, Daphne y Redis.

```mermaid
flowchart LR
    CAM[Cámara] --> V["vision :8011<br/>FastAPI"]
    V -- "WebSocket: JPEG + datos" --> N[Navegador]
    N <-- "páginas y consultas" --> W["web :8010<br/>Django + SQLite"]
    W -- "HTTP: resultados" --> V
    W -- "HTTP: texto a WAV" --> T["voz :8012<br/>Piper"]
```

Video y puntos llevarán el **mismo identificador de fotograma**, para que las capas no se dibujen desfasadas.

### 4.2 Seguridad: escuchar en localhost no basta

Cualquier página web abierta en el navegador podría intentar conectarse a `ws://127.0.0.1:8011` y ver la cámara. Se
conoce como *Cross-Site WebSocket Hijacking*. OWASP recomienda validar la cabecera `Origin` en cada conexión con una
lista de permitidos. La documentación de FastAPI no lo menciona, así que **habrá que implementarlo y probarlo** (Fase 4).

### 4.3 Versión de Django [oficial]

| Versión | Fin del soporte de seguridad | Python 3.13 |
|---|---|:-:|
| **6.1.4** | Diciembre de 2027 | Sí |
| 5.2 LTS | Abril de 2028 | Sí |

Se elige 6.1 porque el salto a la próxima LTS (6.2, prevista para abril de 2027) será menor.

## 5. Voz con Piper [medido]

Piper 1.9.2 cargó las voces existentes, creadas para una versión anterior. Texto de prueba: el ejemplo de tres frases.

| Voz | Carga | Síntesis | Duración del audio |
|---|---:|---:|---:|
| `es_MX-ald-medium` | 0,34 s | 0,19-0,20 s | 8,8 s |
| `es_ES-davefx-medium` | 0,31 s | 0,18-0,20 s | 7,6 s |

- Genera el audio unas 40 veces más rápido de lo que dura: **no necesita GPU**.
- El servidor incluido respondió en `/health` y `/synthesize` con un WAV válido. También ofrece `/download`, que
  descarga voces de internet: solo debe quedar accesible para `web`.
- Desde la versión 1.9, el paquete se importa como `piper_tts`; el nombre `piper` está obsoleto.
- No se reprodujo el sonido. **La calidad de las voces queda pendiente de validación manual.**

### Voces disponibles

> **Actualización (22-12-2026).** `voz` ya no usa el servidor incluido en Piper, sino uno propio de unas 100 líneas
> (`servicios/voz/servidor.py`). Aquel conserva en memoria todas las voces usadas, emplea otra sin avisar si la pedida no existe y permite
> descargar archivos. El propio mantiene dos voces cargadas.

| Voz | País | Tono medido | Licencia de los datos |
|---|---|---:|---|
| Ald | México | 140 Hz | Unlicense |
| Claude | México | 197 Hz | Apache 2.0 |
| Daniela | Argentina | 184 Hz | CC BY-SA 4.0 ([OpenSLR 61](https://www.openslr.org/61/)) |
| Davefx | España | 116 Hz | CC0 |
| Sharvard, dos locutores | España | 111 y 197 Hz | CC BY 3.0 ([Universidad de Edimburgo](https://datashare.ed.ac.uk/handle/10283/574)) |

Los modelos no se incluyen en el repositorio: se descargan de [piper-voices](https://huggingface.co/rhasspy/piper-voices).

| Memoria del servicio tras usar todas las voces varias veces | |
|---|---:|
| Limitando a dos voces | 1,1 GB |
| Limitando a dos voces y devolviendo la memoria al sistema | 480-530 MB |

## 6. Privacidad [medido]

Tanto el modelo de manos como Piper funcionaron con el mismo rendimiento en un espacio **sin acceso a red**. Esto prueba
que no la necesitan. Para garantizar además que no la usen, en la Fase 3 se restringirá la salida de los contenedores.

## 7. Versiones y licencias

| Paquete | Versión | Licencia | Servicio |
|---|---|---|---|
| mediapipe | 1.5.0 | Apache 2.0 | vision |
| opencv-contrib-python | 5.1.0.95 | Apache 2.0 | vision |
| numpy | 2.5.5 | BSD-3-Clause y otras | vision |
| fastapi / uvicorn / websockets | 0.168.4 / 0.58.0 / 17.4 | MIT / BSD / BSD | vision |
| psutil / nvidia-ml-py | 7.2.2 / 13.620.70 | BSD | vision |
| Django | 6.1.4 | BSD-3-Clause | web |
| piper-tts | 1.9.2 | **GPL-3.0** | voz |

- MediaPipe 1.5.0 y OpenCV 5.1, que preocupaban por recientes, **funcionaron juntos** en Python 3.13.
- MediaPipe admite oficialmente Python 3.9 a 3.14; es otra razón para no usar el 3.15 del sistema.
- **Licencia.** Piper es GPL-3.0 y se ejecutará como proceso aparte, comunicado por HTTP. Antes de publicar en GitHub
  habrá que elegir la licencia del proyecto y revisar este punto.

## 8. Ampliación futura con Ollama

Ollama acepta imágenes en base64 junto al mensaje [oficial]. Un candidato es
[`qwen3-vl`](https://ollama.com/library/qwen3-vl): 1,9 GB (2b), 3,3 GB (4b) y 6,2 GB (8b). Los dos primeros dejarían
margen en los 8 GB de VRAM. No se descargó ni se probó. Un LLM solo podrá **explicar** los resultados, nunca modificarlos.

## 9. Fuentes

- [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker)
- [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker)
- Fichas de los modelos, de donde procede lo que la aplicación explica sobre su entrenamiento:
  [manos](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Hand%20Tracking%20(Lite_Full)%20with%20Fairness%20Oct%202021.pdf),
  [detección del rostro](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Short%20Range).pdf),
  [puntos del rostro](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20MediaPipe%20Face%20Mesh%20V2.pdf) y
  [gestos](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Blendshape%20V2.pdf)
- [MediaPipe Gesture Recognizer](https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer)
- [MediaPipe: configuración de Python](https://developers.google.com/edge/mediapipe/solutions/setup_python)
- [MediaPipe: versiones](https://github.com/google-ai-edge/mediapipe/releases)
- [Django: instalación](https://docs.djangoproject.com/en/6.1/faq/install/) y [soporte](https://www.djangoproject.com/download/)
- [Django Channels: capas](https://channels.readthedocs.io/en/latest/topics/channel_layers.html)
- [FastAPI: WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)
- [OWASP: seguridad en WebSocket](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
- [Piper](https://github.com/OHF-Voice/piper1-gpl), con su [API de Python](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/API_PYTHON.md) y su [servidor HTTP](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/API_HTTP.md)
- [MDN: getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
- [Ollama: visión](https://docs.ollama.com/capabilities/vision)

## 10. Límites de estas mediciones

- La prueba del modelo usa **una sola imagen** desplazada: sirve para comparar velocidad, no para medir precisión.
- La cadena con cámara se midió sin manos y con buena luz. Falta repetirla con manos reales.
- El equipo no estaba totalmente en reposo; al terminar, la CPU marcaba 83 °C.
- No se probó nada dentro de Docker, ni la sintaxis para pasarle la cámara (Fase 3).

Para repetir la comparación del modelo: `experimentos/fase1/medir_modelo.py`.

En la tabla 2.3, «CPU por fotograma» incluye preparar la imagen. El script cuenta solo la inferencia, por eso da valores
algo menores (21,9 ms con 4 hilos y 8,7 ms con GPU). Sus latencias coinciden: 5,8 ms y 9,7 ms de mediana.
