# 03 · Instalación y configuración (Fase 2)

Prepara el proyecto sin `sudo` y sin tocar el Python del sistema. Todo queda dentro de la carpeta del proyecto.

## 1. Instalación rápida

```bash
scripts/instalar_dependencias.sh   # entornos virtuales con versiones exactas
scripts/descargar_modelos.sh       # modelos verificados (unos 370 MB)
scripts/verificar_entorno.sh       # comprueba que todo esté listo
scripts/probar.sh                  # ejecuta las pruebas
```

**Requisitos:** Linux x86_64, [`uv`](https://docs.astral.sh/uv/), Git, curl, `ss`, `fuser` y `v4l2-ctl`. En Fedora, los tres
últimos vienen en `iproute`, `psmisc` y `v4l-utils`. Si falta Python 3.13, `uv` lo descarga en tu carpeta personal.

## 2. Conceptos

### Entorno virtual

Es una carpeta (`.venv`) con su propio conjunto de bibliotecas. Hay **uno por servicio**, para que actualizar una biblioteca de
`voz` no pueda romper `vision`. Es la misma separación que después tendrán los contenedores.

```text
servicios/
├── vision/   MediaPipe, OpenCV, NumPy, FastAPI
├── web/      Django
└── voz/      Piper
```

### Versiones exactas: `pyproject.toml` y `uv.lock`

| Archivo | Qué contiene | Quién lo escribe |
|---|---|---|
| `pyproject.toml` | Las bibliotecas elegidas | Una persona |
| `uv.lock` | Esas y **todas** sus dependencias, con versión y huella | `uv` |

El instalador usa `--locked`: si ambos archivos no coinciden, falla en lugar de instalar otra cosa.

### Huella SHA-256

Es un número que identifica el contenido de un archivo: si cambia un solo byte, cambia la huella.
`modelos/manifiesto.tsv` guarda la de cada modelo. Un archivo que no coincide se descarta.

## 3. Scripts

| Script | Función |
|---|---|
| `verificar_entorno.sh` | Diagnóstico de solo lectura. `FALLO` impide continuar; `AVISO` no |
| `instalar_dependencias.sh [servicio…]` | Crea o repara los entornos |
| `descargar_modelos.sh [--origen-local CARPETA]…` | Obtiene y verifica los modelos |
| `ejecutar.sh [servicio…]` | Inicia y espera a que cada servicio responda |
| `detener.sh [servicio…]` | Detiene solo los servicios de este proyecto |
| `liberar_recursos.sh` | Detiene todo, borra temporales y comprueba puertos y cámara |
| `contenedores.sh iniciar\|detener\|estado` | Lo mismo, con Docker |
| `probar.sh [--camara]` | Revisión de estilo y pruebas; con `--camara`, también las de la cámara real. Si está Node, incluye las del navegador |

Los que admiten `[servicio…]` actúan sobre los tres si no se indica ninguno. Todos devuelven 0 si terminan bien.

Con `scripts/ejecutar.sh`, la interfaz queda en <http://127.0.0.1:8010>.

### Reutilizar modelos ya descargados

`--origen-local` busca primero en la carpeta indicada, copia el archivo si su huella es correcta y nunca modifica el original:

```bash
scripts/descargar_modelos.sh --origen-local /ruta/a/mis/voces
```

### Cómo se evita detener programas ajenos

Buscar por nombre (`python`) o por puerto podría cerrar otro proyecto. Aquí, `ejecutar.sh` inicia cada servicio con una
**marca**: una variable de entorno que contiene la ruta de este proyecto y el nombre del servicio. `detener.sh` solo actúa
sobre los procesos que la tienen.

1. Pide el cierre con `SIGTERM`, para que el servicio libere la cámara y la memoria.
2. Espera hasta 10 segundos.
3. Solo entonces fuerza el cierre con `SIGKILL`, comprobando la marca otra vez.

## 4. Configuración

Es opcional. Copia la plantilla y edita los valores:

```bash
cp .env.example .env
```

| Variable | Valor inicial | Uso |
|---|---|---|
| `PUERTO_WEB` | 8010 | Interfaz |
| `PUERTO_VISION` | 8011 | Cámara y reconocimiento |
| `PUERTO_VOZ` | 8012 | Piper |
| `RED` | no | Con `si`, permite entrar desde otros equipos |
| `CLAVE_ACCESO` | Se genera | Clave para esos equipos. Se guarda en `datos/clave_acceso` |
| `TEMPERATURA_MAXIMA` | 95 | Pausa el procesamiento al llegar a esos °C |
| `CAMARA`, `GRUPO_VIDEO` | `/dev/video0`, 39 | Solo para los contenedores |
| `VOZ_MODELO` | `es_MX-ald-medium` | Voz que se usa hasta elegir otra en «Configurar» |

`.env` y `datos/` no se suben a Git. Los servicios escuchan solo en `127.0.0.1`, salvo `web` cuando `RED=si`. Los pasos para usarla
desde el móvil están en el [README](../README.md).

Para cambiar la clave, borra `datos/clave_acceso` y reinicia: todos los equipos tendrán que escribirla de nuevo.

## 5. Con Docker

```bash
sudo systemctl start docker        # solo si está detenido
scripts/contenedores.sh iniciar    # construye las imágenes la primera vez (unos 1,6 GB)
scripts/contenedores.sh detener
```

Usa los mismos puertos que `ejecutar.sh`, así que solo puede estar activo uno de los dos modos.

## 6. Probar la voz

```bash
scripts/ejecutar.sh voz
curl -H 'Content-Type: application/json' \
     -d '{"text":"He detectado una mano con tres dedos extendidos.", "voice":"es_MX-ald-medium"}' \
     -o /tmp/prueba.wav http://127.0.0.1:8012/synthesize
pw-play /tmp/prueba.wav
scripts/detener.sh voz
```

## 7. Cambiar una versión

```bash
# 1. Editar servicios/vision/pyproject.toml
uv lock --project servicios/vision       # 2. Recalcular uv.lock
scripts/instalar_dependencias.sh vision  # 3. Instalar
scripts/probar.sh                        # 4. Comprobar antes del commit
```

## 8. Problemas frecuentes

| Mensaje | Solución |
|---|---|
| `no coincide con uv.lock` | `scripts/instalar_dependencias.sh` |
| `huella incorrecta` | `scripts/descargar_modelos.sh` lo sustituye |
| `el puerto … lo usa otro programa` | Cambiar el puerto en `.env` |
| `/dev/video0 está en uso` | Cerrar la videollamada o pestaña que use la cámara |
| `no respondió` al ejecutar | Leer `.run/<servicio>.log` |

## 9. Desinstalar

Primero `scripts/liberar_recursos.sh`; luego se puede borrar la carpeta del proyecto. No queda nada instalado en el sistema,
salvo la caché compartida de `uv`.
