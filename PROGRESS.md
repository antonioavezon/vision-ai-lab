# Progreso

El repositorio público comienza con las fases 0 a 7 en un solo commit. Las etiquetas `fase-0` a `fase-7` pertenecen al historial
local del autor; desde `fase-8` se publican con cada etapa.

| Fase | Estado |
|---:|---|
| 0 · Diagnóstico | Aprobada (etiqueta `fase-0`) |
| 1 · Evaluación tecnológica | Aprobada (etiqueta `fase-1`) |
| 2 · Preparación del entorno | Aprobada (etiqueta `fase-2`) |
| 3 · Estructura base | Aprobada (etiqueta `fase-3`); **prueba con Docker pendiente** |
| 4 · Captura y visualización | Aprobada (etiqueta `fase-4`); **validación manual pendiente** |
| 5 · Detección de manos | Aprobada (etiqueta `fase-5`), con una limitación conocida |
| 6 · Puntos anatómicos | Aprobada (etiqueta `fase-6`); validación manual pendiente |
| 7 · Ángulos y distancias | Aprobada (etiqueta `fase-7`); validación manual pendiente |
| Acceso por red y móvil | Terminado; falta probar con un móvil real |
| 8 · Clasificación y conteo | Aprobada (etiqueta `fase-8`); validación manual pendiente |
| 9 · Seguimiento y estabilización | Aprobada (etiqueta `fase-9`); validación manual pendiente |
| 10 · Dashboard de entrenamiento | Aprobada (etiqueta `fase-10`); validación manual pendiente |
| 11 · Calibración y evaluación | Aprobada (etiqueta `fase-11`) |
| 12 · Dashboard de consulta | Aprobada (etiqueta `fase-12`); validación manual pendiente |
| 13 · Voz con Piper | Aprobada (etiqueta `fase-13`) |
| Sección «Configurar» | Aprobada |
| 14 · Optimización y pruebas finales | Terminada en lo automático; **faltan validación con personas y Docker** |
| Rostro y «¿Cómo me siento?» | Terminado; **falta medirlo con personas** (M32 a M35) |
| Manos y cara por igual | Terminado; **falta validarlo con personas** (M36 a M40) |
| Enojo y test de manejar | Terminado; **falta validarlo con personas** (M41 a M44) |
| Entrenamiento con ejemplos propios | Terminado; **falta validarlo con personas** (M45 a M49) |

## Fase 0 · 22-12-2026

**Hecho:** inspección no destructiva, medición real de la cámara y consulta de versiones publicadas.

**Segunda comprobación:**

| Dato | Primera fuente | Segunda fuente |
|---|---|---|
| Temperatura de CPU | `sensors` (96 °C) | `/sys/class/thermal` (97 °C) |
| 30 FPS a 720p | Modos declarados por la cámara | Captura de 120 fotogramas |
| Modelo de manos | Tamaño igual al oficial (7 819 105 bytes) | MD5 igual al oficial |
| GPU | `lspci` | `nvidia-smi` |

**Sin comprobar:** ver la sección 11 del [diagnóstico](docs/01_DIAGNOSTICO_ENTORNO.md).

## Fase 1 · 22-12-2026

**Hecho:** consulta de documentación oficial y mediciones en un entorno desechable. Resultados en
[`docs/02`](docs/02_EVALUACION_TECNOLOGICA.md).

**Segunda comprobación:**

| Dato | Primera | Segunda |
|---|---|---|
| CPU con 4 hilos | 6,25 ms | 5,73 ms, y 5,77 ms sin red |
| GPU | 9,60 y 9,42 ms | 9,53 ms |
| Izquierda y derecha | Documentación oficial | Imagen original y espejada |
| Un solo dueño de la cámara | Conocimiento previo | Segundo proceso rechazado |

**Errores corregidos:** la Fase 0 atribuía a OpenGL ES la aceleración GPU de MediaPipe; es WebGPU sobre Vulkan.

**Pendiente de validación manual:** calidad de las voces y rendimiento con manos reales ante la cámara.

## Fase 2 · 22-12-2026

**Hecho:** tres entornos con versiones fijadas, seis modelos y archivos de prueba verificados, y siete scripts.

**Pruebas (`scripts/probar.sh`):** 15 superadas: 4 de visión, 1 de web, 2 de voz y 8 de los scripts.

**Segunda comprobación, aparte de las pruebas:**

| Comprobación | Resultado |
|---|---|
| Verificar antes de instalar | Falla, como debe |
| Descarga oficial completa en una carpeta vacía, con espacios en la ruta | Los 6 archivos verificados |
| Servicio de voz real: iniciar, sintetizar, detener | WAV recibido; puerto y procesos liberados |
| Modelo alterado en un byte | Detectado y restaurado |
| Django cambiado a otra versión | Detectado y corregido |
| Debilitar a propósito la marca de los procesos | La prueba correspondiente falla, como debe |

**Pendiente de validación manual:** escuchar la voz (sección 6 de [`docs/03`](docs/03_INSTALACION_Y_CONFIGURACION.md)).

## Fase 3 · 22-12-2026

**Hecho:** servicios `vision` y `web`, página de inicio, contratos, contenedores y [`docs/04`](docs/04_ARQUITECTURA.md).

**Pruebas (`scripts/probar.sh`):** 26 superadas: 9 de visión, 6 de web, 2 de voz, 8 de los scripts y 1 de integración.

**Segunda comprobación:**

| Comprobación | Resultado |
|---|---|
| Página en un navegador real: escritorio, móvil, claro y oscuro | Correcta, sin desbordes |
| Detener `voz` y después `web` con la página abierta | Lo refleja correctamente |
| Tres contenedores con Podman | Sanos; el modelo reconoce ambas manos |
| Cámara dentro de un contenedor (Podman) | 29,9 FPS a 720p |

**Error encontrado y corregido:** `vision` no arrancaba en el contenedor, porque calculaba una ruta que allí no existe.

**Pendiente:** repetir la validación con Docker, incluido el bloqueo de salida a internet de `web` y `vision`.

## Fase 4 · 22-12-2026

**Hecho:** cámara en vivo por WebSocket, controles, selectores, espejo, mediciones, protección térmica y manual de usuario.

**Pruebas (`scripts/probar.sh --camara`):** 68 superadas: 47 de visión, 3 con la cámara real, 7 de web, 2 de voz, 8 de los
scripts y 1 de integración.

**Segunda comprobación, con la aplicación y la webcam reales en un navegador (sin guardar imágenes):**

| Comprobación | Resultado |
|---|---|
| 1280×720 | 30,0 FPS capturados, procesados y mostrados; 27 ms de retardo |
| Pausar, reanudar, cambiar a 640×480 y detener | Correcto; al detener, la cámara queda libre |
| Límite térmico por debajo de la temperatura real | Se pausa y luego se reanuda |
| Cámara usada por otro programa | Mensaje claro; funciona al reintentar |
| Página de otro origen | Rechazada |

**Errores encontrados y corregidos:**

- La cámara seguía encendida al salir de la página, porque el navegador la conservaba congelada con la conexión abierta.
- Las pruebas de origen pasaban por un motivo equivocado. Ahora fallan si se quita la protección.

**Pendiente:** validación manual M1 a M5 ([`docs/06`](docs/06_PLAN_DE_PRUEBAS.md)), desconexión con una cámara USB y Docker.

## Fase 5 · 22-12-2026

**Hecho:** detección de hasta dos manos con MediaPipe, lado, recuadro, capas activables y explicación de cada paso.

**Pruebas (`scripts/probar.sh --camara`):** 88 superadas: 67 de visión, 3 con la cámara real, 7 de web, 2 de voz, 8 de los scripts
y 1 de integración.

**Segunda comprobación:** aplicación en un navegador con la cámara real (rendimiento y memoria) y con una fotografía conocida
(posición de recuadros y etiquetas, con y sin espejo). El análisis también funciona en un contenedor sin red. Resultados en
[`docs/07`](docs/07_RESULTADOS_PRUEBAS.md).

**Error encontrado y corregido:** al cerrarse una conexión en mal momento, una cancelación podía aparecer como error. Fallaba en 2
de 24 repeticiones; tras el cambio, en ninguna de 40.

**Validación manual:** el usuario probó la detección con sus manos e informó un solo error, descrito en `docs/07`. No informó
incidencias en las demás pruebas, que siguen sin confirmación expresa. Docker continúa pendiente.

## Fase 6 · 22-12-2026

**Hecho:** 21 puntos con nombre y coordenadas en píxeles y centímetros, esqueleto por dedo, siete capas activables y selección de
puntos. Además, un README con los pasos de uso.

**Pruebas (`scripts/probar.sh --camara`):** 96 superadas: 75 de visión, 3 con la cámara real, 7 de web, 2 de voz, 8 de los scripts
y 1 de integración.

**Segunda comprobación:** puntos dibujados y revisados a la vista en tres manos; interfaz probada en un navegador con fotografías
conocidas; rendimiento con una mano real. Los pasos del README se siguieron en una copia limpia del proyecto.

**Pendiente:** validación manual M9 a M11 ([`docs/06`](docs/06_PLAN_DE_PRUEBAS.md)) y Docker.

## Fase 7 · 22-12-2026

**Hecho:** ángulos de las 15 articulaciones, longitud de los huesos y rectitud de cada dedo, con el cálculo explicado con los números
de la mano del usuario. Página «Acerca de».

**Pruebas (`scripts/probar.sh --camara`):** 117 superadas: 95 de visión, 3 con la cámara real, 8 de web, 2 de voz, 8 de los scripts
y 1 de integración.

**Segunda comprobación:** en un navegador, los 15 ángulos mostrados coinciden con los que se obtienen del coseno que explica la
interfaz. La comparación entre 2D y 3D está en [`docs/07`](docs/07_RESULTADOS_PRUEBAS.md).

**Pendiente:** validación manual M9 a M13, datos del autor en «Acerca de» y Docker.

## Acceso por red y Fase 8 · 22-12-2026

**Hecho:** acceso por `ip:puerto` con clave, diseño para móvil, publicación en GitHub y clasificación de los dedos con su motivo.

**Pruebas (`scripts/probar.sh --camara`):** 186 superadas: 127 de visión, 3 con la cámara real, 44 de web, 2 de voz, 8 de los scripts
y 2 de integración.

**Segunda comprobación:** 180 manos etiquetadas que no se usaron para elegir los umbrales. Resultados y límites en
[`docs/07`](docs/07_RESULTADOS_PRUEBAS.md).

**Errores encontrados y corregidos:** las pruebas heredaban la configuración personal del `.env`; un dedo curvado contaba como extendido.

**Pendiente:** validación manual M9 a M17 y Docker.

## Fase 9 · 22-12-2026

**Hecho:** seguimiento de cada mano, votación en el tiempo, memoria del lado, línea de tiempo, ajustes e historial de cambios.

**Pruebas (`scripts/probar.sh --camara`):** 208 superadas: 149 de visión, 3 con la cámara real, 44 de web, 2 de voz, 8 de los scripts
y 2 de integración.

**Segunda comprobación:** secuencias analizadas con el modelo real, con y sin estabilizar, y la interfaz en un navegador con una mano
que cambia de postura. Resultados en [`docs/07`](docs/07_RESULTADOS_PRUEBAS.md), sección 8.

**Error de medición corregido:** la primera prueba de retraso daba siempre casi cero, porque la mano saltaba de sitio y se tomaba por otra.

**Pendiente:** validación manual M9 a M19 y Docker.

## Fase 10 · 22-12-2026

**Hecho:** sección «Entrenamiento» con las etapas 1 a 8, motor de interpretación en español y código común entre páginas.

**Pruebas (`scripts/probar.sh --camara`):** 224 superadas: 150 de visión, 3 con la cámara real, 59 de web, 2 de voz, 8 de los scripts
y 2 de integración.

**Segunda comprobación:** recorrido de las ocho etapas en un navegador, en tres tamaños de pantalla y sin desplazamiento horizontal;
repaso completo de la página «Cámara», que se reorganizó por dentro; y tres etapas con la cámara real.

**Pendiente:** validación manual M9 a M21 y Docker.

## Fase 11 · 22-12-2026

**Hecho:** registro de ejemplos con autorización, sesión guiada, métricas con margen de incertidumbre, comparación de límites,
configuraciones con nombre y exportación.

**Pruebas (`scripts/probar.sh --camara`):** 273 superadas: 158 de visión, 3 con la cámara real, 99 de web, 2 de voz, 8 de los scripts
y 3 de integración.

**Segunda comprobación:** una sesión guiada completa en un navegador, con posturas correctas, equivocadas y sin mano.

**Errores encontrados y corregidos:**

- Una ruta relativa habría permitido que las pruebas de integración escribieran en los ejemplos del usuario.
- En escritorio, la cuenta atrás quedaba fuera de la pantalla al bajar hasta el formulario.

**Pendiente:** ejemplos reales (M22 a M24), el resto de la validación manual y Docker.

## Fase 12 · 22-12-2026

**Hecho:** sección «Consulta», motor de preguntas por reglas, registro de cambios en el servicio y contrato para otros motores.

**Pruebas (`scripts/probar.sh --camara`):** 334 superadas: 163 de visión, 3 con la cámara real, 155 de web, 2 de voz, 8 de los scripts
y 3 de integración.

**Segunda comprobación:** en un navegador, las ocho preguntas del encargo sobre la imagen actual, y otras sobre una imagen congelada, un
resultado anterior y la cámara apagada.

**Pendiente:** validación manual M9 a M26 y Docker.

## Fase 13 · 22-12-2026

**Hecho:** lectura en voz alta en tres modos, dos voces, frase corta para la lectura automática y análisis de la primera sesión de
calibración real.

**Pruebas (`scripts/probar.sh --camara`):** 359 superadas: 163 de visión, 3 con la cámara real, 172 de web, 8 de navegador, 2 de voz, 8 de
los scripts y 3 de integración.

**Segunda comprobación:** audio real en un navegador, registrando qué suena, cuándo y si se superpone.

**Pendiente:** escuchar las voces (M1), validación manual M9 a M28 y Docker.

## Fase 14 · 22-12-2026

**Hecho:** detección con poca luz, consumo de la voz, prueba de resistencia, robustez ante movimiento y dedos tapados, revisión de seguridad,
contenedores actuales con Podman y documentación final.

**Pruebas (`scripts/probar.sh --camara`):** 433 superadas: 188 de visión, 4 con la cámara real, 194 de web, 15 de navegador, 21 de voz, 8 de
los scripts y 3 de integración. Resultados en [`docs/07`](docs/07_RESULTADOS_PRUEBAS.md), sección 11.

**Errores encontrados y corregidos:** el servicio de voz mantenía ocupados más de tres núcleos; con poca luz apenas se detectaban manos.

**La fase no se puede dar por aprobada todavía.** Faltan la sesión de evaluación (M23), varias pruebas manuales y la validación con Docker.

## Rostro y «¿Cómo me siento?» · 22-12-2026

**Hecho:** localización del rostro, nueve respuestas, comparación con la cara seria propia, botón en «Cámara» y «Consulta», y lectura en voz alta.

**Pruebas (`scripts/probar.sh --camara`):** 496 superadas: 227 de visión, 4 con la cámara real, 207 de web, 26 de navegador, 21 de voz, 8 de
los scripts y 3 de integración. Resultados en [`docs/07`](docs/07_RESULTADOS_PRUEBAS.md), sección 12.

**Segunda comprobación:** en un navegador con fotografías, con la cámara apagada, en marcha y en pausa, y en tres tamaños de pantalla.

**Errores encontrados y corregidos:** los rostros a un metro no se veían; un fallo del modelo de rostros habría detenido el de manos; y una prueba
antigua fallaba una de cada cuarenta veces, por comprobar el apagado de la cámara un instante antes de tiempo.

**Limitación:** sin la cara seria guardada, «triste» y «enojado» casi nunca se reconocen.

**Revisión de perfil y medio perfil (22-12-2026):** el límite de giro, estimado con una sola foto, rechazaba el 40 % de las caras a 30° y todas a
45°. Medido con 15 personas, ahora responde a todas a 30° y al 75 % a 45°; más allá pide mirar a la cámara. Pruebas: 500 superadas (228 de
visión, 4 con la cámara real, 210 de web, 26 de navegador, 21 de voz, 8 de los scripts y 3 de integración). Pendiente: M35.

## Manos y cara por igual · 22-12-2026

**Hecho:** las nueve etapas de la cara, cómo se entrenaron las cinco redes, 478 puntos con sus capas, medidas, reglas visibles, estabilización,
línea de tiempo, historial, ocho preguntas, y sesión guiada con métricas, límites y exportación. «Cámara» muestra ambas o la que se elija.

**Pruebas (`scripts/probar.sh --camara`):** 605 superadas: 260 de visión, 4 con la cámara real, 279 de web, 30 de navegador, 21 de voz, 8 de
los scripts y 3 de integración.

**Segunda comprobación:** en un navegador, las dieciséis preguntas sugeridas, las ocho etapas de la cara, el registro, la comparación y el cambio de
límites, y dieciséis vistas sin desplazamiento horizontal a 320 y 390 píxeles.

**Error antiguo corregido:** se escribía «pulgar y índice» en lugar de «pulgar e índice».

**Limitación:** la exactitud de la cara con personas reales aún no está medida (M37 y M38).

## Enojo, somnolencia y test de manejar · 22-12-2026

**Hecho:** «enojado» exige ceño y dientes o boca abierta a la vez; «serio» se explica como punto intermedio; vigilancia de los ojos, estado despierto o
somnoliento, y «Test de manejar» con aviso hablado.

**Pruebas (`scripts/probar.sh`):** 647 superadas: 287 de visión, 4 con la cámara real, 288 de web, 36 de navegador, 21 de voz, 8 de los scripts y 3 de
integración. Resultados en [`docs/07`](docs/07_RESULTADOS_PRUEBAS.md), secciones 12 y 13.

**Limitación:** nada de esto se ha medido todavía con una persona ante la cámara.

## Entrenamiento con ejemplos propios · 22-12-2026

**Hecho:** «Cómo funciona» y «Entrenamiento» dejan de repetirse; estados propios con captura, confirmación, corrección y borrado; clasificador que
aprende en el equipo; etapa 10; cuenta atrás en las preguntas; «Acerca de» y márgenes.

**Pruebas (`scripts/probar.sh --camara`):** 714 superadas: 305 de visión, 4 con la cámara real, 337 de web, 36 de navegador, 21 de voz, 8 de
los scripts y 3 de integración. Resultados en [`docs/07`](docs/07_RESULTADOS_PRUEBAS.md), sección 14.

**Segunda comprobación:** en un navegador, crear «burla», enseñarla, reconocerla, corregirla y preguntar por ella; 42 vistas sin desplazamiento
horizontal, a 320, 390 y 768 píxeles.

**Errores encontrados y corregidos:** los «rasgos que más pesan» salían todos iguales; y cancelar entre dos ejemplos de una sesión podía perderse.

## Mejora de «Cómo funciona» · Fase 15 · 23-12-2026

**Hecho:** diagnóstico y plan en [`docs/09`](docs/09_MEJORA_EDUCATIVA.md); lección completa del dedo doblado (etapas 5 y 6 de las manos) con
explicación guiada por voz; rótulos de origen corregidos; capas elegibles en todas las etapas; enlaces entre etapas; y rostro en seis vistas.

**Pruebas (`scripts/probar.sh`):** 733 superadas: 317 de visión, 341 de web, 43 de navegador, 21 de voz, 8 de los scripts y 3 de integración.
No se repitieron las 4 de la cámara real: esta fase no cambia la captura.

**Segunda comprobación:** en un navegador con fotografías: la voz pasa de paso sola y respeta la pausa, el pulgar y el índice siguen caminos
distintos, y 12 vistas sin desplazamiento horizontal a 320, 390 y 768 píxeles.

**Corrección de rigor:** la página daba a entender que el ángulo decide si un dedo está doblado. Deciden el alejamiento y la rectitud, y ahora se dice.

**Limitación:** nadie ha seguido aún la lección ante la cámara. Pendientes: M50 a M54.

## Prueba de concepto de reconocimiento facial · 23-12-2026

**Hecho:** módulo experimental apagado por defecto, y «Identificación» como tercer tema de «Cómo funciona», con nueve lecciones enlazadas con las
de manos y cara.

**«Reconóceme»:** captura con nombre en cinco tomas revisadas por la persona, flecha con su nombre sobre la imagen y saludo en voz alta. Comprobado en
un navegador con fotografías: reconoce, distingue a otras tres personas, avisa si el nombre no cuadra, y recuerda u olvida según se elija.

**Error encontrado y corregido:** con dos personas delante, la captura insistía más de 16 segundos sin decir por qué.

**Pendiente para cerrarla:** M55 a M59, coste con ocho caras, medidas con la cámara real y pruebas con personas voluntarias.

**Primera prueba con una persona:** el 23-12-2026 el usuario se capturó con su nombre y la aplicación le reconoció. Aún sin medir tiempos ni distancias.

## Mejora de «Cómo funciona» · Fase 16 · 23-12-2026

**Hecho:** las etapas 1, 2 y 3, de manos y cara, son lecciones completas: píxeles, color, resolución y detección, con explicación por voz, retos y el
código que se ejecuta. Una prueba nueva impide subir datos personales al repositorio.

**Pruebas (`scripts/probar.sh`):** todas superadas, incluidas las nuevas de zona, movimiento, búsqueda de la cara y privacidad.

**Segunda comprobación:** en un navegador con fotografías, y 12 vistas sin desplazamiento horizontal a 320, 390 y 768 píxeles.

**Limitación:** nadie ha seguido estas lecciones ante la cámara. Pendientes: M60 y M61.
