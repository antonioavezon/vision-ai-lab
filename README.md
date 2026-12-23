# Vision AI Lab

Aplicación web **local** para aprender, paso a paso, cómo una inteligencia artificial reconoce **las manos y la cara** ante la cámara.

**Autor:** Antonio Avezon, ingeniero especializado en desarrollo informático, tecnologías asistidas con inteligencia artificial.

> **Estado: todo lo previsto está construido.** Falta parte de la validación con personas. El detalle está en [PROGRESS.md](PROGRESS.md).

## Qué enseña

| | Manos | Cara |
|---|---|---|
| Qué localiza | Hasta dos manos, con 21 puntos cada una | Un rostro, con 478 puntos |
| Qué mide | Ángulos, distancias y rectitud de cada dedo | 52 gestos y ocho proporciones |
| Qué responde | Qué dedos están extendidos o doblados, y hacia dónde apuntan | La expresión: feliz, serio, triste, sorprendido… |
| Cómo se aprende | Diez etapas, casi todas en vivo, y cómo se entrenó cada red | Lo mismo |
| Qué le puedes enseñar | Posturas propias, como «cuernos» | Estados propios, como «burla» |
| Cómo se comprueba | Tus ejemplos, métricas y límites ajustables | Lo mismo |
| Qué se le puede preguntar | «¿Cuántos dedos tengo extendidos?» | «¿Estoy sonriendo?», «¿Cómo me siento?» |

En **Entrenamiento** creas un estado, lo capturas, confirmas si está bien y la aplicación aprende de él, en tu equipo.

Todo se puede leer en voz alta, con seis voces en español. Incluye un **test de manejar** de demostración: si cierras los ojos demasiado tiempo, dice
«No te duermas». No es un dispositivo de seguridad y no debe usarse conduciendo.

## Propósito

La mayoría de las aplicaciones de visión artificial solo entregan un resultado. Esta muestra **cómo se llega a él**: qué entrega la
cámara, qué aporta el modelo de IA y qué es simple cálculo matemático.

- **Todo ocurre en tu equipo.** Ninguna imagen se guarda ni se envía a internet. Si lo activas, puedes verla desde otro equipo de tu red.
- **No inventa.** Si falta información, lo dice.
- **Es un laboratorio.** Cada etapa se puede observar, medir y calibrar.
- **No identifica a nadie, salvo que tú lo enciendas.** Describe la expresión que se ve, no lo que sientes. Reconocer a una persona por su nombre es una función experimental y apagada, solo para voluntarios y solo en tu equipo.

## Componentes

La aplicación son tres servicios que se comunican entre sí:

| Servicio | Qué hace | Tecnología | Puerto |
|---|---|---|---:|
| `web` | Interfaz que abres en el navegador; única puerta de entrada | Django | 8010 |
| `vision` | Lee la cámara y reconoce las manos y la cara | FastAPI, OpenCV, MediaPipe | 8011 |
| `voz` | Lee los resultados en voz alta | Piper | 8012 |

```text
servicios/   código de cada servicio
scripts/     instalar, ejecutar, cerrar, verificar y probar
datos/       tus ejemplos y la clave de acceso (solo en tu equipo, no están en Git)
modelos/     modelos de IA (se descargan, no están en Git)
docs/        documentación de cada fase
```

## Cómo instalarla

Solo se hace una vez. Necesitas **Linux de 64 bits**, una **webcam**, conexión a internet y unos **2 GB** libres. Está probada en
Fedora 45.

**1. Instala las herramientas del sistema** (pide tu contraseña):

```bash
sudo dnf install git curl iproute psmisc v4l-utils uv
```

No hace falta instalar Python: `uv` descarga la versión correcta si no la tienes, sin tocar la del sistema.

**2. Descarga el proyecto.** Si ya tienes la carpeta, salta al paso 3.

```bash
git clone https://github.com/antonioavezon/vision-ai-lab.git ~/projects/visionartificial
```

**3. Entra en la carpeta del proyecto:**

```bash
cd ~/projects/visionartificial
```

**4. Instala las bibliotecas y descarga los modelos:**

```bash
scripts/instalar_dependencias.sh
scripts/descargar_modelos.sh
```

**5. Comprueba que todo esté listo:**

```bash
scripts/verificar_entorno.sh
```

Debe terminar con `Resultado: el entorno está listo.` Los `AVISO` no impiden usarla; el de Docker es normal, porque es opcional.

## Cómo ejecutarla

**1. Abre una terminal.** Da igual en qué carpeta estés. Ve a la del proyecto:

```bash
cd ~/projects/visionartificial
```

**2. Inicia la aplicación:**

```bash
scripts/ejecutar.sh
```

Espera a ver los tres `OK`:

```text
  OK     vision: http://127.0.0.1:8011
  OK     web: http://127.0.0.1:8010
  OK     voz: http://127.0.0.1:8012
```

**3. Abre en el navegador <http://127.0.0.1:8010>** y pulsa **Iniciar** para encender la cámara.

Ya puedes cerrar la terminal: la aplicación sigue funcionando.

## Que te reconozca y te salude (experimental)

```bash
scripts/poc_rostros.sh iniciar
```

Abre **Identificación** en el menú, escribe tu nombre, captura tu cara y te saludará cuando te vea. Para quitarlo: `scripts/poc_rostros.sh parar`.
Puede equivocarse: no la uses para decidir quién entra. [Cómo funciona, resultados y límites](docs/08_POC_RECONOCIMIENTO_FACIAL.md).

## Cómo usarla desde el móvil u otro equipo

Muestra la cámara **del equipo donde está instalada**, no la del móvil. Ambos deben estar en la misma red.

**1. Activa el acceso por red** (solo una vez). Desde la carpeta del proyecto:

```bash
echo 'RED=si' >> .env
```

**2. Reinicia la aplicación:**

```bash
scripts/reiniciar.sh
```

Al final verás las direcciones y la clave, por ejemplo:

```text
Desde otro equipo de la red:
  http://192.168.1.10:8010
  Clave de acceso: k7mp-3xqa
```

**3. En el móvil, abre una de esas direcciones** en el navegador y escribe la clave. La recordará durante 30 días.

Actívalo solo en redes de confianza: quien tenga la clave puede encender y ver tu cámara, y los datos viajan sin cifrar (HTTP). Para
volver a cerrarlo, cambia a `RED=no` en `.env` y reinicia.

## Cómo cerrarla

**1. Pulsa «Detener»** en la aplicación y cierra la pestaña. Eso apaga la cámara, pero los servicios siguen en marcha.

**2. Detén los servicios** desde cualquier terminal:

```bash
cd ~/projects/visionartificial
scripts/detener.sh
```

Verás `detenido` en cada servicio. Solo se cierran los de este proyecto, nunca otros programas.

Si además quieres borrar los registros y comprobar que la cámara y los puertos quedaron libres, usa `scripts/liberar_recursos.sh`.

## Si algo no funciona

| Qué ves | Qué hacer |
|---|---|
| `el puerto … lo usa otro programa` | Copia `.env.example` como `.env` y cambia el puerto |
| «No se pudo abrir la cámara…» | Cierra la videollamada o el programa que la esté usando |
| «Sin conexión con el servicio de visión» | Ejecuta `scripts/ejecutar.sh` |
| El móvil no carga la página | Comprueba que use la misma red y que el cortafuegos permita el puerto: `sudo firewall-cmd --add-port=8010/tcp` |
| No aparece «Identificación» en el menú | Ejecuta `scripts/poc_rostros.sh iniciar`. Solo se ve en el propio equipo, no desde el móvil |
| Cualquier otra cosa | Ejecuta `scripts/verificar_entorno.sh`: indica qué falta y cómo resolverlo |

## Documentación

| Documento | Contenido |
|---|---|
| [Manual de usuario](docs/05_MANUAL_USUARIO.md) | Cada control y cada medida de la pantalla |
| [Instalación y configuración](docs/03_INSTALACION_Y_CONFIGURACION.md) | Detalle de los scripts, puertos y uso con Docker |
| [Arquitectura](docs/04_ARQUITECTURA.md) | Servicios, módulos, contratos y seguridad |
| [Evaluación tecnológica](docs/02_EVALUACION_TECNOLOGICA.md) | Por qué se eligió cada tecnología |
| [Diagnóstico del entorno](docs/01_DIAGNOSTICO_ENTORNO.md) | Equipo donde se desarrolla |
| [Plan de pruebas](docs/06_PLAN_DE_PRUEBAS.md) y [resultados](docs/07_RESULTADOS_PRUEBAS.md) | Qué se comprueba, aciertos y límites |
| [Plan](PLAN.md), [progreso](PROGRESS.md) y [cambios](CHANGELOG.md) | Fases, estado e historial |
| [Guía para agentes](AGENTS.md) | Reglas para quien modifique el código |
