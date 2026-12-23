# 04 · Arquitectura

Actualizado en la Fase 14.

## 1. Componentes

```mermaid
flowchart LR
    N[Navegador, en este equipo o en la red] <-- "páginas y WebSocket, puerto 8010" --> W["<b>web</b><br/>Django + puente"]
    subgraph interno [Solo accesible desde este equipo]
        V["<b>vision</b> :8011<br/>FastAPI"]
        T["<b>voz</b> :8012<br/>Piper"]
    end
    W <-- "video, datos y órdenes" --> V
    W -- "HTTP" --> T
    CAM[Cámara] --> V
```

`web` es la única puerta de entrada. El puente (`panel/puente.py`) retransmite el WebSocket de `vision` sin modificarlo.

| Servicio | Responsabilidad | Por qué es independiente |
|---|---|---|
| `vision` | Cámara, modelo, geometría, estabilización y métricas | Único dueño de la cámara; dependencias pesadas |
| `web` | Interfaz, consultas, calibración e historial | Debe seguir respondiendo si otro servicio cae |
| `voz` | Convertir texto en audio | Es opcional |

**¿Por qué no un servicio por módulo?** Cada fotograma cruza ocho etapas, 30 veces por segundo. Enviarlo por red entre
contenedores en cada paso añadiría retardo y complejidad sin ninguna ventaja. Los módulos van separados **en el código**.

## 2. Flujo de información

```mermaid
flowchart LR
    A[Captura] -- Fotograma --> B[Preproceso] --> C[Detección y puntos]
    C -- "Mano" --> D[Geometría] -- "distancias, ángulos" --> E[Clasificación]
    E -- "EstadoDedo" --> F[Estabilización] --> G[Interpretación] --> H[Texto y voz]
    subgraph IA [Modelo de IA]
        C
    end
    subgraph CALC [Cálculo determinístico]
        D
        E
        F
    end
```

El modelo de IA solo produce `Mano`. Todo lo posterior es cálculo reproducible: con los mismos puntos, siempre el
mismo resultado. Por eso podrá probarse sin cámara ni modelo.

## 3. Módulos

| N.º | Módulo del encargo | Servicio | Fase |
|---:|---|---|---:|
| 1 | Captura de imágenes | vision | 4 |
| 2 | Preprocesamiento | vision | 5 |
| 3 | Detección | vision | 5 |
| 4 | Reconocimiento anatómico | vision | 6 |
| 5 | Seguimiento de manos | vision | 9 |
| 6 | Procesamiento geométrico | vision | 7 |
| 7 | Clasificación de dedos | vision | 8 |
| 8 | Estabilización temporal | vision | 9 |
| 9 | Interpretación semántica | web | 10 |
| 10 | Visualización | web (navegador) | 4 |
| 11 | Gestión de consultas | web | 12 |
| 12 | Síntesis de voz | voz | 13 |
| 13 | Monitorización de recursos | vision | 4 |
| 14 | Registro de eventos | vision | 12 |
| 15 | Configuración y calibración | web | 11 |
| 16 | Evaluación de resultados | web | 11 |

No se han creado archivos vacíos para los módulos futuros: cada uno aparecerá con su implementación y sus pruebas.

### Cómo funciona `vision` por dentro

| Archivo | Responsabilidad |
|---|---|
| `captura/camaras.py` | Listar cámaras y resoluciones |
| `captura/imagen.py` | Brillo, contraste, exposición… con los controles de la propia cámara |
| `captura/webcam.py` | Leer una webcam (cumple `FuenteImagenes`) |
| `analisis/preproceso.py` | Descomprimir, reducir, aclarar si está oscura y ordenar los colores |
| `analisis/mediapipe_manos.py` | Detectar manos (cumple `DetectorManos`) |
| `analisis/mediapipe_rostro.py` | Localizar un rostro y medir sus gestos (cumple `DetectorRostro`). Solo estos dos archivos conocen MediaPipe |
| `analisis/anatomia_rostro.py` | Nombre de los puntos del rostro, rasgos y malla |
| `analisis/geometria_rostro.py` | Proporciones de ojos, boca y cejas, e inclinación; sin IA |
| `analisis/seguimiento_rostro.py` | Estabilizar la expresión con la mediana de cada gesto |
| `analisis/apariencia.py` | Color y textura de la cara que el modelo no mide: lengua, dientes y arrugas |
| `analisis/aprendizaje.py` | Entrenar y usar el clasificador con los ejemplos del usuario |
| `analisis/vigilia.py` | Ojos cerrados, parpadeos y PERCLOS del último minuto |
| `analisis/modo_rostro.py` | Encender el análisis del rostro solo mientras se pide |
| `analisis/expresion.py` | Nombrar la expresión a partir de los gestos; reglas y límites, sin IA |
| `analisis/anatomia.py` | Nombre y dedo de cada punto, y huesos que los unen |
| `analisis/geometria.py` | Ángulos, longitudes, rectitud y recuadro; sin IA |
| `analisis/clasificacion.py` | Estado de cada dedo, motivo y orientación; umbrales en un solo lugar |
| `analisis/seguimiento.py` | Identidad de cada mano, votación en el tiempo y memoria del lado |
| `analisis/analizador.py` | Encadenar las etapas y medir cada una |
| `motor.py` | Encender, pausar, reconectar y apagar; reparte el último resultado |
| `monitor/recursos.py` | Medir CPU, RAM, GPU, VRAM y temperaturas |
| `monitor/proteccion.py` | Decidir cuánto procesar según la temperatura |
| `monitor/ritmo.py` | Calcular FPS y retardo |
| `canal.py` | Conversar con un navegador; describe el protocolo |
| `descripcion.py` | Convertir los resultados en JSON |
| `registro.py` | Recordar los últimos 50 cambios, sin imágenes ni puntos |
| `servicio.py` | Unir las piezas y apagar la cámara si nadie mira |
| `app.py` | Rutas, seguridad y elección de tecnologías concretas |

### Cómo funciona `web` por dentro

| Archivo | Responsabilidad |
|---|---|
| `panel/interprete.py` | Redactar en español a partir de los datos, con reglas y sin IA. Servirá también a las consultas y a la voz |
| `panel/preferencias.py` | Ajustes de «Configurar» y catálogo de voces |
| `panel/consultas.py` | Entender preguntas y responder con los datos |
| `panel/animo.py` | «¿Cómo me siento?»: redactar la respuesta y guardar o borrar la cara seria |
| `panel/etapas.py`, `panel/lecciones.py` | Textos de las etapas y contenido de cada lección |
| `panel/models.py` | Ejemplos y configuraciones, en SQLite |
| `panel/evaluacion.py` | Métricas: funciones puras, sin base de datos ni red |
| `panel/calibracion.py` | Guardar, comparar y exportar; vale para manos y cara |
| `panel/aprendizaje.py` | Estados enseñados: guardar ejemplos confirmados, corregir y olvidar |
| `panel/temas.py` | Lo que distingue a las manos de la cara: qué se guarda, cómo se evalúa y qué límites tienen |
| `panel/evaluacion_cara.py` | Métricas de las expresiones y matriz de confusión |
| `panel/acceso.py`, `panel/puente.py` | Clave de acceso y retransmisión del WebSocket |
| `panel/servicios.py` | Hablar con `vision` y `voz` |
| `static/panel/visor.js` | Imagen en vivo, conexión y botones, comunes a todas las páginas |
| `static/panel/camara.js`, `como_funciona.js`, `entrenar.js` | Lo propio de cada página |
| `static/panel/guia.js`, `senales.js` | Explicación guiada: leer cada paso y dibujar a la vez aquello de lo que habla |
| `static/panel/leccion_dedo.js`, `decision.js`, `retos.js` | Lección del dedo: medidas, camino de la decisión y comprobaciones |
| `static/panel/angulo.js`, `trazo.js`, `malla3d.js`, `vectores.js` | Piezas para cualquier etapa: ángulo, medida en el tiempo, malla en 3D y operaciones con vectores |
| `static/panel/temporizador.js` | Cuenta atrás antes de responder o capturar |
| `static/panel/cara.js`, `linea_cara.js` | Paneles de la cara; los de la mano están en `estados.js`, `geometria.js`, `medidores.js`, `puntos.js` y `linea.js` |
| `static/panel/manejo.js`, `alarma.js` | «Test de manejar»: la pantalla y, aparte, cuándo debe sonar |
| `static/panel/tema_manos.js`, `tema_cara.js` | Lo propio de cada tema en la calibración |
| `templates/panel/partes/` | Bloques que comparten las páginas |

**Las reglas están en un solo lugar.** `web` guarda los puntos de cada ejemplo, no su clasificación. Para evaluarlos se los envía a
`vision`, que aplica las mismas reglas que a la cámara. Así, un ejemplo antiguo se puede volver a evaluar si las reglas mejoran.

**Cómo se añade una lección.** Se escribe un objeto `Leccion` en `panel/lecciones.py` y se asigna a su etapa. La plantilla muestra la idea, la
explicación guiada, las preguntas y los niveles. Cada paso lleva una `senal`: las partes que se dibujan o se destacan mientras se lee. El código
que se enseña no se copia: `vision` lo lee de sí mismo en `/codigo/<nombre>`, desde la lista cerrada de `vision_app/codigo.py`.

**Lo que se explica no decide.** `decision.js` repite en el navegador las preguntas de `clasificacion.py` para poder mostrarlas. El resultado que
se enseña es siempre el de `vision`; si difieren, se muestra el motivo que da el servicio.

**Cómo se responde una pregunta.**

```mermaid
flowchart LR
    P[Pregunta] --> C["Comprender<br/>palabras clave"]
    M["Momento<br/>actual, congelado o anterior"] --> R
    C --> R["Regla que coincide"] --> T["Respuesta + origen + hora + datos"]
    C -- "ninguna coincide" --> N["«No sé responder a eso»"]
```

**Preparado para un modelo de lenguaje.** `consultas.py` define el contrato `Motor`: recibe una pregunta y un `Momento`, y devuelve una
`Respuesta`. `MotorReglas` es el único que existe. Uno con Ollama recibiría el mismo `Momento`, que es inmutable, y la página seguiría
mostrando los datos originales junto a la respuesta: podría redactar de otra forma, pero no cambiar lo que vio la cámara.

**Cuándo habla la lectura automática.** Lo decide `static/panel/narrador.js`, sin conocer el audio ni la página:

1. El resultado debe mantenerse el tiempo elegido. Lo que solo está de paso se ignora.
2. Cada resultado se lee una vez, y nunca se repite la misma frase dos veces seguidas.
3. Si la mano cambia mientras se prepara el audio, se descarta.
4. Sin manos calla, y la siguiente se anuncia aunque sea igual a la anterior.

`voz.js` garantiza que solo suene una lectura a la vez: empezar otra detiene la anterior. El audio se reproduce en el navegador, así que
suena en el equipo o móvil desde el que se mira.

**Quién recuerda los ajustes.** `vision` no guarda nada, y la cámara olvida los suyos al apagar el equipo. Cada vez que alguien abre la
página, `web` les comunica los límites, la temperatura y los ajustes de imagen guardados. La voz, su velocidad, la cámara y la resolución
valen para todos los equipos; encender la voz, el volumen y el espejo dependen de cada uno.

**«¿Cómo me siento?».** El modelo de rostros solo trabaja mientras alguna página muestra la cara, o durante el segundo que dura esta pregunta.

```mermaid
flowchart LR
    B["Botón"] --> C["Encender la cámara<br/>si hace falta"] --> O["Observar 24 imágenes<br/>(0,8 s)"]
    O --> G["IA: 52 gestos"] --> M["Mediana de cada gesto<br/>un parpadeo no influye"] --> R["Reglas"]
    S["Tu cara seria<br/>(opcional)"] --> R --> T["Texto y voz"]
```

Si ese modelo falla, se desactiva solo y las manos se siguen reconociendo.

**Manos y cara, dos caminos iguales.** Cada una tiene su modelo, sus medidas, sus reglas y su estabilización, y ninguna depende de la otra.

| | Manos | Cara |
|---|---|---|
| Estabilización | Votación del estado de cada dedo, 0,2 s | Mediana de cada gesto, 0,8 s: un parpadeo suele durar de 0,1 a 0,5 |
| Se guarda de un ejemplo | 21 puntos | Once gestos y el giro; ningún punto |

**Cómo aprende de los ejemplos.** `web` guarda los ejemplos y `vision` entrena con todos cada vez que cambia algo; tarda milisegundos.

```mermaid
flowchart LR
    C["Capturar<br/>1 segundo"] --> R{"¿Está ok?"}
    R -- "Sí" --> G["Guardar medidas<br/>nunca la imagen"] --> E["Entrenar<br/>peso de cada rasgo"]
    R -- "No" --> X["Descartar o corregir"]
    E --> V["En vivo: distancia<br/>al ejemplo más parecido"]
    V -- "cerca" --> A["Estado aprendido"]
    V -- "lejos o dudoso" --> L["Reglas de siempre"]
```

Lo aprendido manda sobre las reglas, pero no las sustituye: `expresion_reglas` conserva lo que habrían dicho.

**Nunca se acumula retraso.** Un hilo lee la cámara y otro analiza. Entre ambos hay un buzón donde solo cabe el último fotograma: si
el análisis va lento, se salta imágenes. El navegador confirma cada imagen dibujada y solo entonces
recibe otra, siempre la más reciente. Esa confirmación sirve además para medir el retardo real.

```mermaid
stateDiagram-v2
    [*] --> detenida
    detenida --> iniciando: iniciar
    iniciando --> activa: primera imagen
    iniciando --> error: no se pudo abrir
    error --> iniciando: iniciar
    activa --> pausada: pausar
    pausada --> activa: reanudar
    activa --> reconectando: deja de entregar imágenes
    reconectando --> activa: vuelve
    activa --> detenida: detener
```

«Detener» funciona desde cualquier estado.

## 4. Contratos

Están en [`contratos.py`](../servicios/vision/vision_app/contratos.py). Son los únicos tipos con los que se comunican los módulos
de `vision`:

| Contrato | Qué representa |
|---|---|
| `Fotograma` | Imagen JPEG original, sin espejar, con identificador e instante |
| `Seleccion` | Cámara y resolución elegidas |
| `Mano` | Lado, confianza del lado y 21 puntos en imagen y en metros |
| `ManoAnalizada` | Lo que afirma la IA (`Mano`) junto a lo calculado (recuadro, geometría y dedos) |
| `Seguimiento` | Identificador, lado y estados estables, con el tiempo en seguimiento |
| `ClasificacionDedo` | Estado, motivo con las medidas reales y orientación |
| `Analisis`, `Resultado` | Manos halladas, tiempo de cada etapa y el fotograma al que corresponden |
| `EstadoDedo` | Extendido, parcialmente doblado, doblado o indeterminado |
| `FuenteImagenes` | Lo que debe saber hacer cualquier cámara: abrir, leer y cerrar |
| `DetectorManos`, `DetectorRostro` | Lo que debe saber hacer cualquier modelo: detectar y cerrar |
| `Rostro` | Recuadro, gestos y giro de la cabeza; nada que permita identificar a la persona |

**Cambiar de modelo** consistirá en escribir otra clase que cumpla `DetectorManos`. Una prueba automática impide que los
contratos dependan de OpenCV, MediaPipe o FastAPI.

### Entre servicios

| Ruta | Servicio | Respuesta |
|---|---|---|
| `GET /health` | los tres | `{"status": "healthy"}`: el proceso responde |
| `GET /estado` | vision | Cámara, FPS, recursos, protección y modelo |
| `WS /ws` | vision, a través de `web` | Video, estado y órdenes; protocolo en `canal.py` |
| `POST /clasificar`, `/clasificar_rostros` | vision | Reclasifican ejemplos guardados con los límites que se indiquen |
| `PUT /aprendizaje` | vision | Entrena con todos los ejemplos de un tema y prueba cada uno sin haberlo visto |
| `/api/<tema>/estados`, `/muestras`, `/contraejemplos` | web | Lo que enseña el usuario |
| `PUT /rostro` | vision | Límites de la cara y cara seria |
| `/api/manos/…`, `/api/cara/…` | web | Ejemplos, métricas, configuraciones, comparación y exportación de cada tema |
| `PUT /umbrales`, `/limite`, `/imagen` | vision | Límites de clasificación, de temperatura y ajustes de imagen |
| `POST /expresion` | vision | Analiza el rostro un instante: expresión, motivo y gestos |
| `POST /api/animo` | web | Lo anterior, redactado en español |
| `POST` y `DELETE /api/animo/cara-seria` | web | Guarda o borra la referencia: once números |
| `GET /resultado` | vision | Último resultado y cambios recientes, sin imágenes |
| `POST /api/voz` | web | Audio WAV de un texto, con una de las voces instaladas |
| `POST /api/consulta` | web | Respuesta, su origen, el momento y los datos usados |
| `GET /api/historial` | web | Cambios recientes, en español |
| `GET /api/interpretacion` | web | Descripción en español, con el origen de cada frase |
| `GET /api/estado` | web | Qué servicios responden y cuánto tardan |
| `POST /synthesize` | voz | Audio WAV; admite voz, locutor y velocidad |

## 5. Qué pasa cuando algo falla

| Falla | Comportamiento |
|---|---|
| `voz` o `vision` se detiene | La interfaz sigue y muestra «Sin respuesta» |
| El modelo no carga o falla | El video continúa sin análisis y la interfaz lo dice; nunca muestra «ninguna mano» |
| El modelo de rostros falta o falla | El botón lo explica; las manos se siguen reconociendo |
| Un servicio se queda colgado | Se deja de esperar a los 1,5 s; se consultan en paralelo |
| `web` se detiene | La página abierta muestra «Sin respuesta» y vuelve a intentarlo cada 5 s |

## 6. Seguridad

| Riesgo | Medida | Estado |
|---|---|---|
| Acceso desde otro equipo | Desactivado por defecto. Con `RED=si`, solo `web` y con clave; `vision` y `voz` nunca se exponen | Probado por la dirección de red |
| Adivinar la clave | 8 caracteres al azar: 31⁸ combinaciones, casi un billón | — |
| Alguien en la red intercepta los datos | **Sin resolver:** HTTP no cifra. Usar solo en redes de confianza | Limitación conocida |
| Otra web usa un dominio que apunta a este equipo | `web` solo acepta direcciones IP y `localhost` | Probado |
| La página carga algo de internet | Política CSP: solo recursos propios | Probado |
| Otra web abre el WebSocket de la cámara | `web` exige que el origen sea ella misma; `vision` solo acepta a `web` | Probado |
| Una orden pide abrir otro archivo como cámara | Solo se aceptan cámaras y resoluciones detectadas | Probado |
| La cámara queda encendida sin nadie mirando | Se apaga a los 5 s; una página congelada se desconecta a los 10 s | Probado |
| Un contenedor modifica el equipo | Usuario sin privilegios, solo lectura y límites de memoria | Comprobado |
| Un contenedor envía datos a internet | Redes sin salida | `voz` y `vision` están en una red interna. `web`: **pendiente con Docker** |

`voz` no filtra nombres de equipo. En contenedores no se publica; sin contenedores escucha en `127.0.0.1:8012`. No permite descargar nada.

## 7. Dos formas de ejecutar

| | `scripts/ejecutar.sh` | `scripts/contenedores.sh` |
|---|---|---|
| Uso recomendado | Desarrollo diario | Comprobar que funciona en un equipo limpio |
| Aislamiento | Entorno virtual | Sistema completo |
| Requiere | `uv` | Docker en marcha |

Ambas usan el mismo `uv.lock` y el mismo `arrancar.sh` por servicio, para que no se comporten distinto.

| Imagen | Tamaño | Memoria en reposo |
|---|---:|---:|
| `vision` | 982 MB | 41 MB (sin cargar el modelo) |
| `voz` | 373 MB | 130 MB; unos 520 MB tras usar las dos voces |
| `web` | 206 MB | 66 MB |

### Validación de los contenedores

El servicio Docker estaba detenido, así que las imágenes se construyeron y ejecutaron con **Podman**, usando los mismos
`Dockerfile` y `compose.yml`. Funcionó todo salvo un punto: Podman no aplica la opción que deja sin internet la red `local`,
por lo que `web` conservó la salida. Es una opción propia de Docker y **falta comprobarla allí**.

### Cámara en contenedores

> La validación más reciente está en [`docs/07`](07_RESULTADOS_PRUEBAS.md), sección 11.

Prueba anticipada con Podman: 60 fotogramas a 1280×720 y **29,9 FPS** dentro del contenedor. SELinux bloqueó el acceso hasta
desactivar su etiquetado para ese contenedor (`--security-opt label=disable`). La cámara ya
está en `compose.yml`; **falta comprobar con Docker** si necesita lo mismo. Sin cámara conectada, el contenedor no arrancará.

En la Fase 4 se repitió con el servicio completo en Podman: 30,0 FPS. Dentro del contenedor, las medidas de la GPU aparecen como
«No disponible», porque no se le da acceso a ella: el reconocimiento usa solo la CPU.
