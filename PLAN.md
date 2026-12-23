# Plan de implementación

Cada fase se cierra solo con evidencias. El estado actual está en [`PROGRESS.md`](PROGRESS.md).

| Fase | Contenido | Se considera terminada cuando… |
|---:|---|---|
| 0 | Diagnóstico del equipo | El usuario aprueba `docs/01_DIAGNOSTICO_ENTORNO.md` |
| 1 | Evaluación tecnológica | `docs/02` justifica con fuentes oficiales: versiones, CPU/GPU, captura y servidor WebSocket |
| 2 | Entornos, scripts y modelos | Cada componente se verifica por separado y las versiones quedan fijadas |
| 3 | Estructura base y contenedores | Los tres servicios responden a su prueba de salud, con y sin Docker |
| 4 | Captura, visualización y monitorización de recursos | FPS medidos a 720p; la cámara se libera al detener y se recupera al desconectarla; se rechazan conexiones WebSocket de otros orígenes |
| 5 | Detección de una mano | Detecta con rostro presente y no inventa manos cuando no hay |
| 6 | 21 puntos anatómicos | Puntos, nombres y coordenadas correctos; cada capa se activa por separado |
| 7 | Ángulos y distancias | Pruebas unitarias con geometrías de resultado conocido |
| 8 | Clasificación y conteo | Cuatro estados por dedo, criterio propio del pulgar, invariante a la rotación |
| 9 | Estabilización temporal | Menos fluctuaciones medidas y retardo conocido; el lado de una mano en seguimiento no cambia por un error breve |
| 10 | Dashboard de entrenamiento | Etapas 1 a 8 recorribles de forma independiente |
| 11 | Calibración y evaluación | Conjuntos separados, métricas y exportación CSV/JSON |
| 12 | Dashboard de consulta | Responde con datos reales, indica el momento y reconoce lo que no sabe |
| 13 | Voz con Piper | Tres modalidades, sin repetir ni superponer; la aplicación funciona sin Piper |
| 14 | Optimización y pruebas finales | Todos los escenarios de `docs/06_PLAN_DE_PRUEBAS.md` con resultado registrado |
| 15–21 | Mejora de «Cómo funciona» (propuesta, sin aprobar) | Detalle y criterios en [`docs/09`](docs/09_MEJORA_EDUCATIVA.md) |

Añadido después a petición del usuario: detección del rostro, «¿Cómo me siento?» y el mismo recorrido de aprendizaje para la cara que para las manos.

## Procedimiento al cerrar cada fase

1. Ejecutar las pruebas y revisar los resultados.
2. Hacer una segunda comprobación independiente.
3. Corregir, documentar y registrar evidencias.
4. Actualizar `PROGRESS.md` y `CHANGELOG.md`.
5. Crear un commit y la etiqueta `fase-N`, que permite volver a esa versión.

Las pruebas que requieren a una persona ante la cámara se marcan **pendiente de validación manual**.

## Decisiones pendientes del usuario

- Completar la validación manual (`docs/06`) y la sesión de evaluación.
- Elegir la licencia del proyecto: ya es público, y sin licencia nadie más puede reutilizarlo legalmente.
- Decidir si se validan los contenedores con Docker; con Podman ya funcionan.
- Actualizar Pillow cuando se publique una versión que corrija CVE-2026-137940.
