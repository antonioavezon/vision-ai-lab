# Guía para agentes y colaboradores

## Reglas

- Avanzar una fase a la vez; no iniciar la siguiente sin la aprobación del usuario.
- No inventar resultados ni usar datos simulados en el modo operativo. Los datos sintéticos solo van en pruebas.
- Pedir autorización antes de usar `sudo`, tocar servicios del sistema o guardar imágenes de la cámara.
- No detener procesos ajenos al proyecto ni modificar modelos de otras carpetas.
- No llamar «reentrenamiento» a un ajuste de umbrales. En «Entrenamiento» sí se entrena un clasificador, pero solo el del usuario: las redes de Google no cambian.
- No guardar ningún ejemplo sin que el usuario lo vea y lo confirme.
- No usar los ejemplos de evaluación para ajustar límites.
- Las pruebas nunca deben escribir en `datos/`: contiene los ejemplos del usuario.
- No enviar peticiones que borren o cambien datos a la aplicación del usuario: usar otra instancia, con `DATOS` en una carpeta temporal.
- Mantener separados IA, cálculo determinístico e interpretación.
- Manos y cara tienen el mismo peso: lo que se añada a una, se ofrece también para la otra.
- El test de manejar es una demostración: no presentarlo nunca como un sistema de seguridad.
- No identificar personas ni deducir su edad, género o estado de ánimo real a partir del rostro. **Única excepción**, autorizada por el propietario: la prueba de concepto de reconocimiento facial, con participantes voluntarios registrados en el propio equipo. Se limita a los módulos `experimental` y al tema «Identificación», y solo existe con `POC_ROSTROS=si`.
- Decir siempre que SFace recibe una imagen de 112 × 112 y nada más: ni la malla, ni los 478 puntos, ni medidas de la cara.

## Convenciones

- Interfaz, documentación y mensajes en español.
- Solo `web` puede escuchar en la red, con `RED=si` y clave de acceso. `vision` y `voz`, siempre en `127.0.0.1`.
- Márgenes de la aplicación: 2 cm a cada lado en el PC y 4 mm en el móvil (`--margen`).
- En pantallas estrechas no debe haber desplazamiento horizontal (desde 320 px) y la cámara va arriba.
- Un entorno virtual por servicio, con versiones exactas.
- Instalar solo `opencv-contrib-python`; no mezclarlo con otras variantes de OpenCV.
- Ejecutar `scripts/probar.sh` antes de cada commit.
- Iniciar los servicios con `scripts/ejecutar.sh`, para que lleven la marca que usa `detener.sh`.
- Al cerrar una fase: pruebas, `PROGRESS.md`, `CHANGELOG.md`, commit y etiqueta `fase-N`.

## Privacidad del repositorio

No subir imágenes o videos personales, credenciales, modelos, direcciones IP, números de serie ni rutas de otros proyectos.
