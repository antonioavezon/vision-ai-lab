# 01 · Diagnóstico del entorno (Fase 0)

- **Fecha de las mediciones:** 22-12-2026, entre las 10:30 y las 10:33 (hora local).
- **Método:** comandos de solo lectura. No se instaló, configuró ni detuvo nada.
- **Estado:** aprobado por el usuario el 22-12-2026. Las notas «Actualización» recogen lo averiguado en la Fase 1.

> **Cómo leer este documento.** Cada sección muestra el resultado, el comando para repetirlo y lo que
> significa para el proyecto. Se distingue entre:
> **[medido]** observado en este equipo; **[publicado]** declarado por el proveedor (PyPI, cabeceras HTTP);
> **[preliminar]** conocimiento general o deducción que se debe confirmar en la fase indicada.

## 1. Resumen

El equipo es apto para el proyecto. La cámara entrega 30 FPS a 720p y hay versiones publicadas compatibles
de todas las bibliotecas principales. Hay cuatro puntos que atender:

| # | Hallazgo | Consecuencia |
|---|---|---|
| 1 | Con carga ajena, la CPU llegó a 96-97 °C | Supera el límite de 95 °C: la aplicación se habría pausado sola |
| 2 | El servicio Docker está detenido y deshabilitado | Se necesita autorización para iniciarlo |
| 3 | Python 3.15 (el del sistema) no tiene rueda de `onnxruntime` | Usar Python 3.13, ya instalado |
| 4 | A 720p la cámara solo da 30 FPS en MJPG; en YUYV declara 8 | Hay que pedir MJPG explícitamente |

## 2. Hardware

### 2.1 Sistema, CPU y memoria [medido]

| Elemento | Valor |
|---|---|
| Equipo | Lenovo 83DV, BIOS NECN40WW (15-10-2024) |
| Sistema | Fedora Linux 45 Workstation, KDE sobre Wayland |
| Kernel | 7.3.9-300.fc45.x86_64 |
| CPU | Intel Core i7-14700HX, x86_64, 20 núcleos, 28 hilos, máx. 5,5 GHz |
| Instrucciones útiles | AVX2, FMA, AVX-VNNI (sin AVX-512) |
| RAM | 15 GiB |
| SWAP | 8 GiB en zram (comprimida **dentro de la propia RAM**) |
| Disco | NVMe Samsung de 953,9 GiB, Btrfs: 816 GiB usados, 111 GiB libres (89 %) |
| SELinux / cortafuegos | Enforcing / activo |

Uso de memoria en dos momentos:

| Momento | RAM disponible | SWAP usada |
|---|---:|---:|
| Con un trabajo de cálculo ajeno en marcha | 3,7 GiB | 4,2 GiB |
| Al terminar dicho trabajo | 7,1 GiB | 6,8 GiB |

**Qué significa.** La RAM es el recurso más ajustado. Alcanza para el reconocimiento de manos, pero no conviene
cargar a la vez un LLM grande.

```bash
cat /etc/os-release; uname -r; lscpu; free -h; swapon --show; df -hT
```

### 2.2 GPU [medido]

| GPU | Controlador | Detalle |
|---|---|---|
| Intel UHD (Raptor Lake-S) | `i915` | Integrada |
| NVIDIA RTX 4060 Laptop (AD107M) | `nvidia` 620.85.02 | 8188 MiB de VRAM, 132 MiB en uso, 48 °C en reposo |

- El controlador admite CUDA hasta 13.5. El *toolkit* (`nvcc`) no está instalado, y no hace falta para este proyecto.
- `nvidia-container-toolkit` 1.20.3 está instalado.

**¿Se necesita GPU? [preliminar, Fase 1]** Probablemente no. El modelo de manos pesa 7,8 MB y está pensado para
ejecutarse en tiempo real en CPU. Se medirá antes de decidir.

> **Actualización (Fase 1).** Confirmado: la CPU con 4 hilos es más rápida. La aceleración GPU de MediaPipe en Linux usa
> WebGPU sobre Vulkan; la versión original de este documento decía, por error, OpenGL ES.

```bash
lspci -nnk | grep -A3 -Ei 'vga|3d'; nvidia-smi
```

### 2.3 Temperaturas [medido]

| Situación | CPU (paquete) | GPU |
|---|---:|---:|
| 12 procesos ajenos al 100 % | 96-97 °C | 48 °C |
| Transición: 10 lecturas, 1 por segundo | 96, 94, 87, 75, 74, 74, 75, 81, 82, 82 °C | 47 °C |

- El límite del fabricante que informa el sensor (`crit`) es **100 °C**.
- Desde el arranque se acumulan más de 281 000 eventos de *throttling* del paquete, y hubo 23 más en los
  10 segundos medidos. *Throttling*: la CPU baja su frecuencia para no sobrecalentarse.
- No se obtuvo una lectura en reposo real: el equipo siguió en uso.

**Propuesta de protección**, siempre configurable:

| Nivel | Umbral | Acción |
|---|---:|---|
| Aviso | 85 °C | Mostrar advertencia |
| Reducción | 90 °C | Bajar los FPS procesados |
| Pausa | 95 °C | Detener la inferencia |
| Reanudación | 85 °C | Volver a procesar |

El umbral de 95 °C es razonable, porque deja 5 °C de margen. La reanudación a 85 °C crea **histéresis**: evita que
el sistema se pause y reanude sin parar. Conviene exigir que la temperatura se sostenga unos segundos, porque este
procesador tiene picos breves.

```bash
sensors; cat /sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count
```

### 2.4 Cámara [medido]

Cámara USB integrada (`uvcvideo`). `/dev/video0` captura video; `/dev/video1` solo entrega metadatos y **no debe
aparecer en el selector**. El usuario tiene permiso de lectura y escritura, y ningún proceso la estaba usando.

| Resolución | MJPG declarado | YUYV declarado |
|---|---:|---:|
| 1920×1080 | 30 | 5 |
| 1280×720 | 30 | 8 |
| 960×540 | 30 | 10 |
| 848×480 | 30 | 10 |
| 640×480, 640×360, 352×288, 320×240, 320×180 | 30 | 30 |

Captura real, con los fotogramas descartados en `/dev/null` (no se guardó ninguna imagen):

| Formato | Fotogramas | FPS medidos |
|---|---:|---:|
| MJPG 1280×720 | 120 | 30,00 |
| MJPG 1920×1080 | 90 | 30,00 |
| YUYV 640×480 | 90 | 30,00 |

**Qué significa.** YUYV va sin comprimir y satura el ancho de banda de USB 2.0; MJPG comprime cada fotograma como
JPEG. Estos 30 FPS son **solo de captura**: la inferencia y la visualización no se han medido. Además, el máximo de
la cámara es 30 FPS, así que el objetivo del proyecto no tiene holgura. El control `exposure_dynamic_framerate`
está activo y podría reducir los FPS con poca luz.

```bash
v4l2-ctl -d /dev/video0 --list-formats-ext
v4l2-ctl -d /dev/video0 --set-fmt-video=width=1280,height=720,pixelformat=MJPG \
  --stream-mmap --stream-count=120 --stream-to=/dev/null
```

### 2.5 Audio [medido]

PipeWire 1.6.12. La salida predeterminada es la analógica integrada (ALC257), sin silenciar; también hay salidas HDMI.
No se reprodujo ningún sonido de prueba.

## 3. Software [medido]

| Componente | Estado |
|---|---|
| Python | 3.15.2 (sistema), 3.12.16, **3.13.18** y 3.11.18 |
| Entornos virtuales | `venv` operativo; `uv` 0.13.12, pyenv, conda y pipx |
| Docker | 29.10.2 y Compose 5.8.1, **servicio detenido y deshabilitado**; el usuario pertenece al grupo `docker` |
| Podman | 6.2.1, sin privilegios, operativo |
| Git / GitHub CLI | 2.56.1 / 2.104.0 |
| Node / npm | 20.19.5 / 10.8.2 |
| FFmpeg, GStreamer, v4l-utils | Instalados |
| Chrome / Firefox | 157 / 162 |
| Ollama | 0.34.0, activo, 11 modelos, ninguno cargado |
| Piper | 1.8.0, dentro de los entornos de otro proyecto; no hay comando global |

**Modelos reutilizables:**

- **Voces de Piper:** `es_MX-ald-medium` y `es_ES-davefx-medium` (63 MB cada una, 22 050 Hz).
- **`hand_landmarker.task`:** hay una copia local cuyo MD5 coincide con el publicado por Google.
- **Ollama con visión:** `translategemma` (4b y 12b) y `devstral-small-2`. Los dos primeros están orientados a
  traducción y el tercero ocupa 15 GB, más que la VRAM. Para la ampliación futura habrá que evaluar otro modelo.

Las voces y el modelo se **copiarán** al proyecto, sin depender de carpetas ajenas ni modificarlas.

## 4. Puertos y posibles conflictos [medido]

| Elemento | Situación | Tratamiento |
|---|---|---|
| 8010, 8011, 8012 | Libres | Propuestos para este proyecto |
| 8000 y 8080 | Libres ahora; asignados a contenedores detenidos | Evitarlos |
| 8788 | Ocupado por otra aplicación web | No tocar |
| 11434 | Ollama | Reutilizar en el futuro |
| Cálculos ajenos intensivos | 12 procesos al 100 % durante el diagnóstico | No medir rendimiento mientras se ejecuten |
| Navegador o videollamadas | Pueden abrir la cámara | Debe haber un único propietario de la cámara |

Todos los servicios del proyecto escucharán solo en `127.0.0.1`, porque transmiten video de la webcam.

## 5. Compatibilidad preliminar

Versiones más recientes en PyPI el 22-12-2026 [publicado]:

| Paquete | Versión | Python 3.13 | Python 3.15 | Observación |
|---|---|:-:|:-:|---|
| mediapipe | 1.5.0 | Sí | No oficial | Corregido en la Fase 1: la documentación indica Python 3.9 a 3.14 |
| opencv-contrib-python | 5.1.0.95 | Sí | Sí | Versión mayor nueva; MediaPipe la exige sin fijar versión |
| numpy | 2.5.5 | Sí | Sí | Requiere Python ≥ 3.12 |
| Django | 6.1.4 | Sí | Sí | Requiere Python ≥ 3.12 |
| channels / daphne | 4.3.2 / 4.2.3 | Sí | Sí | WebSocket en Django |
| onnxruntime | 1.32.0 | Sí | **No** | Dependencia de Piper; sin rueda para 3.15 |
| piper-tts | 1.9.2 | Sí | **No** | Por `onnxruntime` |

«Sí» significa que hay un paquete publicado instalable, **no** que se haya probado aquí.

**Elección propuesta: Python 3.13.** Python 3.11 queda descartado por NumPy y Django actuales, y 3.15 por
`onnxruntime`. La 3.12 es la alternativa.

**Precaución con OpenCV.** `opencv-python`, `opencv-python-headless` y `opencv-contrib-python` instalan el mismo módulo
`cv2` y se sobrescriben. Se instalará solo `opencv-contrib-python`, que es la que pide MediaPipe.

## 6. Dependencias faltantes

Ninguna se ha instalado.

- **En entornos aislados del proyecto:** MediaPipe, OpenCV, NumPy, Django, Channels, un servidor ASGI, Piper,
  psutil, nvidia-ml-py y pytest.
- **Modelos:** copia verificada de `hand_landmarker.task`. `gesture_recognizer.task` (8,4 MB) solo si la Fase 1 lo justifica.
- **Sistema:** nada nuevo. Solo iniciar Docker, lo que requiere `sudo`.

## 7. Propuesta de arquitectura

> **Actualización (Fase 1).** Se mantienen los tres servicios, pero se retira Django Channels.
> Ver [`02_EVALUACION_TECNOLOGICA.md`](02_EVALUACION_TECNOLOGICA.md).

### 7.1 Tres servicios, no dieciséis

El encargo pide microservicios con Docker cuando se pueda, y también evitar complejidad sin justificación. La
propuesta separa **solo donde hay una razón técnica**; los 16 módulos lógicos son paquetes de Python internos.

```mermaid
flowchart LR
    CAM["/dev/video0"] --> V
    subgraph V["vision :8011"]
        C[Captura] --> P[Preproceso] --> M[MediaPipe] --> G[Geometría] --> K[Clasificación] --> E[Estabilización]
    end
    V -- "video y datos (WebSocket)" --> N[Navegador]
    V -- "resultados estructurados" --> W
    subgraph W["web :8010 · Django"]
        U[Interfaz] ~~~ Q[Consultas] ~~~ B[(SQLite)]
    end
    W <--> N
    W -- texto --> T["voz :8012 · Piper"]
    T -- WAV --> W
```

| Servicio | Responsabilidad | Por qué va separado |
|---|---|---|
| `vision` | Cámara, modelo, geometría, estabilización, métricas | Único dueño de la cámara; dependencias pesadas; se puede sustituir el modelo |
| `web` | Interfaz, consultas, calibración, historial | Sigue respondiendo si la visión se detiene |
| `voz` | Texto a WAV | Opcional; su fallo no debe afectar al resto |

- El navegador reproduce el WAV, así que el contenedor `voz` no necesita acceso al audio del equipo.
- Cada servicio podrá ejecutarse en su entorno virtual (desarrollo) o con Docker Compose (integración).
- No se propone Redis ni colas: con un usuario y tres servicios no hacen falta.

### 7.2 Quién captura la cámara

| Criterio | OpenCV en `vision` | Navegador |
|---|---|---|
| Formato, resolución y FPS reales | Control directo | Limitado por el navegador |
| Recompresión antes de analizar | No | Sí |
| Permisos en Docker | Hay que pasar `/dev/video0` | No requiere |
| Valor didáctico de la etapa 1 | Alto | Medio |

**Recomendación preliminar:** captura en `vision`. El navegador solo muestra lo que recibe y nunca abre la cámara.
Se confirmará en la Fase 1.

### 7.3 Qué es IA y qué es matemática

| Origen | Produce |
|---|---|
| **Modelo de IA** (MediaPipe) | Presencia de la mano, 21 puntos, izquierda/derecha y su confianza |
| **Cálculo determinístico** | Distancias, ángulos, estado de cada dedo, estabilización |
| **Interpretación por reglas** | Texto en español y respuestas a consultas |

## 8. Plan de implementación

El detalle y los criterios de salida están en [`PLAN.md`](../PLAN.md).

## 9. Riesgos técnicos

| Riesgo | Prob. | Impacto | Mitigación |
|---|:-:|:-:|---|
| Sobrecalentamiento por cargas ajenas | Alta | Alto | Umbrales con histéresis; medir sin otras cargas |
| RAM insuficiente | Media | Alto | Límites de memoria por contenedor; no cargar LLM a la vez |
| MediaPipe 1.5.0 u OpenCV 5.1 demasiado recientes | Media | Alto | Probar en la Fase 1; fijar la última combinación que funcione |
| No sostener 30 FPS de extremo a extremo | Media | Medio | Procesar siempre el fotograma más reciente y descartar atrasados |
| Permisos de cámara en contenedor (SELinux, grupo `video`) | Media | Medio | Prueba temprana; alternativa: `vision` en entorno virtual |
| Izquierda/derecha invertidas por el modo espejo | Alta | Medio | Espejar solo la visualización; prueba específica |
| Clasificación errónea del pulgar o con oclusión | Alta | Medio | Criterios propios y estado «indeterminado» |
| Al iniciar Docker podrían arrancar contenedores antiguos | Media | Medio | Revisar `docker ps` justo después de iniciarlo |
| Disco al 89 % | Baja | Medio | Imágenes ligeras; vigilar el espacio |

## 10. Recomendaciones

1. Usar **Python 3.13** con `uv` y versiones fijadas.
2. Empezar **solo con CPU** y añadir GPU únicamente si las mediciones lo justifican.
3. Adoptar **tres servicios**, desarrollados en entornos virtuales e integrados con Docker Compose.
4. Capturar en **MJPG 1280×720** desde `vision`.
5. Aplicar los umbrales térmicos **85 / 90 / 95 °C**.
6. Iniciar Docker solo cuando se necesite, sin habilitarlo en el arranque.

## 11. Lo que no se comprobó

- Rendimiento de MediaPipe: exige instalar dependencias (Fase 1 o 2).
- Funcionamiento de la cámara dentro de un contenedor: Docker está detenido.
- Contenedores e imágenes de Docker existentes, y su política de reinicio, por el mismo motivo.
- Salida de audio audible y calidad de las voces: requiere validación manual.
- Temperatura en reposo real.
