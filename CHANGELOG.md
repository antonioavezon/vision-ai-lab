# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### Añadido

- Diagnóstico del entorno, plan por fases y documentación inicial (Fase 0).
- Evaluación tecnológica y script para medir el modelo (Fase 1).
- Entornos por servicio, modelos verificados, scripts de gestión y primeras pruebas (Fase 2).
- Servicios `vision` y `web`, página de inicio, contratos entre módulos y contenedores (Fase 3).
- Webcam en vivo, controles, mediciones del equipo y protección térmica (Fase 4).
- Detección de hasta dos manos con su lado, recuadro y explicación de cada paso (Fase 5).
- Los 21 puntos de cada mano, esqueleto por dedo, tabla de coordenadas y selección de puntos (Fase 6).
- README con instalación, ejecución y cierre paso a paso.
- Ángulos, longitudes y rectitud de cada dedo, con el cálculo explicado paso a paso (Fase 7).
- Página «Acerca de».
- Acceso desde otros equipos de la red por un solo puerto, con clave.
- Diseño para móvil con la cámara fija arriba.
- Estado de cada dedo, conteo, orientación y motivo de la decisión (Fase 8).
- Seguimiento de cada mano, estabilización configurable, línea de tiempo e historial (Fase 9).
- Sección «Entrenamiento» con las ocho etapas y motor de interpretación en español (Fase 10).
- Registro de ejemplos con sesión guiada, métricas, comparación de límites y exportación a CSV y JSON (Fase 11).
- Sección «Consulta» para preguntar en español por la imagen actual, congelada o un resultado anterior (Fase 12).
- Lectura en voz alta con Piper, manual o automática, y elección de voz (Fase 13).
- Sección «Configurar»: video, ajustes de imagen de la cámara, seis voces, volumen, velocidad y lectura de textos propios.
- En «Consulta», las preguntas sugeridas se copian en el campo y, con la voz encendida, cada respuesta se lee.
- Con poca luz, la imagen se aclara y se suaviza antes de analizarla (Fase 14).
- La voz usa 30 veces menos CPU (Fase 14).
- Detección del rostro y botón «¿Cómo me siento?», que describe la expresión y la lee en voz alta. Solo se analiza cuando se pide.
- La cara tiene las mismas etapas, demostraciones, calibración y preguntas que las manos.
- Explicación de cómo se entrenó cada red neuronal, según las fichas de Google.
- «Cómo funciona»: lección completa del dedo doblado (etapas 5 y 6), con explicación guiada por voz, dibujo del ángulo y de las distancias sobre la mano, retos que se marcan solos, límite de prueba y tres niveles para profundizar, incluido el código que se está ejecutando (Fase 15).
- Cuatro rótulos con color, signo y texto: IA, cálculo, interpretación y representación educativa (Fase 15).
- En cada etapa se elige qué se dibuja sobre la imagen, y se enlaza con las etapas donde aparece la misma idea (Fase 15).
- Rostro en seis vistas, de la foto a la malla en 3D (etapa 4 de la cara).
- Experimental, apagado por defecto: «Reconóceme» captura una cara con nombre, la señala al reconocerla y la saluda; e «Identificación», tercer tema de «Cómo funciona».
- `scripts/poc_rostros.sh iniciar` enciende la identificación en un solo paso, y `scripts/reiniciar.sh` aplica cambios. `ejecutar.sh` avisa si lo que está en marcha es anterior a los cambios.
- «Identificación» aparece en el menú, entre «Entrenamiento» y «Consulta».
- Las páginas abiertas se actualizan solas cuando la aplicación se reinicia; si hay algo escrito, avisan. El navegador ya no usa código antiguo durante un minuto.
- «Identificación» aparece también al entrar desde el propio equipo con su dirección de red, y el lanzador la abre en el navegador.
- «Cómo funciona», etapas 1, 2 y 3 como lecciones completas: lupa hasta ver los píxeles, últimas imágenes, un píxel y sus vecinos en números, qué se pierde al reducir, y qué queda de tu mano o tu cara en la imagen que recibe la red (Fase 16).
- Una prueba impide que Git incluya caras, imágenes, ejemplos, claves o modelos.
- «Entrenamiento»: enseñar estados propios de la cara o las manos, confirmar cada captura y corregir los fallos.
- Cuenta atrás en todas las preguntas y en «¿Cómo me siento?».
- «Cómo funciona» reúne las etapas, los servicios y cómo aprendieron los modelos.
- «Acerca de» ampliado, con el texto justificado, y márgenes de 2 cm en el PC y 4 mm en el móvil.
- «Test de manejar»: vigila los ojos y dice «No te duermas» si se cierran demasiado tiempo. Pregunta «¿Estoy despierto?».
- «Enojado» exige el ceño fruncido junto con los dientes o la boca abierta, para no confundirlo con la alegría.
- Responde también a medio lado, hasta unos 45°, y distingue «Te veo de lado» de «No puedo verte».
- Historial de cambios común a todos los equipos.

### Corregido

- Tecnología de aceleración GPU y versiones de Python de MediaPipe en el diagnóstico.

### Cambiado

- Se retira Django Channels: `vision` transmite directamente al navegador.
