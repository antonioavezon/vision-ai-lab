# 06 · Plan de pruebas

## 1. Tipos de prueba

| Tipo | Cómo | Cuándo |
|---|---|---|
| Unitarias e integración | `scripts/probar.sh` | Antes de cada commit |
| Con la cámara real | `scripts/probar.sh --camara` (la enciende unos segundos, no guarda imágenes) | Al cambiar la captura |
| En navegador | Manejo automático de la aplicación real | Al cerrar cada fase |
| Manual | Una persona ante la cámara | Al cerrar cada fase; sección 3 |

Las pruebas usan una cámara falsa y datos sintéticos. **La aplicación nunca los usa.**

## 2. Escenarios del encargo

«Automático» son fotografías, manos construidas o degradaciones simuladas; «persona», alguien ante la cámara.

| Escenario | Automático | Con una persona |
|---|---|---|
| Sin manos frente a la cámara | Superado | Superado en mediciones de 8 a 20 s |
| Una cara sin manos visibles | Superado | M6, sin confirmar |
| Una mano junto al rostro | Superado | M7, sin confirmar |
| Puño cerrado | Superado | Fallo del pulgar con los límites iniciales; duda con los ajustados |
| Un dedo extendido | Superado | Superado, mano izquierda |
| Dos dedos | Superado | Superado, mano izquierda |
| Tres dedos | Superado con manos construidas | Superado con los límites ajustados, mano izquierda |
| Cuatro dedos | Superado con manos construidas | Superado con los límites ajustados, mano izquierda |
| Cinco dedos | Superado | Superado, mano izquierda |
| Mano izquierda | Superado | Superado, 7 de 7 |
| Mano derecha | Superado | Sin confirmar |
| Ambas manos | Superado | Sin confirmar |
| Mano parcialmente visible | Superado: baja la detección y responde «indeterminado», no lo contrario | M10, pendiente |
| Mano rotada | Superado | M16, pendiente |
| Movimientos rápidos | Superado hasta 70 px de desenfoque por imagen | M18, pendiente |
| Pérdida temporal del seguimiento | Superado | M18, pendiente |
| Iluminación insuficiente | Superado hasta un octavo de la luz | M24, pendiente |
| Desconexión de la webcam | Superado con cámara falsa | Pendiente: requiere una cámara USB |
| Detención y reinicio | Superado, también con la cámara real | M4 y M5, sin confirmar |

Objetivo de rendimiento: 30 FPS a 720p. Conseguido: 30 FPS con 24 a 45 ms de retardo. Los resultados están en [`07`](07_RESULTADOS_PRUEBAS.md).

## 3. Validación manual

| N.º | Prueba | Resultado esperado | Estado |
|---:|---|---|---|
| M1 | Escuchar ambas voces (`docs/03`, sección 6) | Se entienden y suenan naturales | Pendiente |
| M2 | Iniciar y moverse ante la cámara | Imagen fluida y sin retraso visible | Pendiente |
| M3 | Levantar la mano derecha con «Imagen espejo» activa | Aparece a la derecha, como en un espejo | Pendiente |
| M4 | Pulsar «Detener» | La luz de la cámara se apaga | Pendiente |
| M5 | Cerrar la pestaña con la cámara en marcha | La luz se apaga en unos 5 segundos | Pendiente |
| M6 | Mostrar solo el rostro durante 30 segundos | «No se detecta ninguna mano» todo el tiempo | Pendiente |
| M7 | Acercar una mano al rostro | El recuadro sigue la mano, no la cara | Pendiente |
| M8 | Mostrar la mano derecha, la izquierda y ambas, por la palma y por el dorso | Lado correcto, con y sin espejo | **Superada con una excepción** (22-12-2026): ver [`07`](07_RESULTADOS_PRUEBAS.md), sección 1 |
| M9 | Abrir la mano, cerrarla y girarla con «Huesos», «Puntos» y «Nombres de los dedos» | Cada color sigue a su dedo | Pendiente |
| M10 | Sacar parte de la mano de la imagen y tapar algunos dedos | Los puntos visibles siguen en su sitio; anotar qué ocurre con los ocultos | Pendiente |
| M11 | Pausar y elegir puntos en la tabla y sobre la imagen | Se resalta el punto elegido | Pendiente |
| M12 | Doblar y estirar lentamente un dedo con «Ángulos» activo | El ángulo baja al doblar y sube al estirar | Pendiente |
| M13 | Mantener la mano abierta y girarla, inclinarla y alejarla | Los ángulos cambian poco; anotar en qué postura cambian más | Pendiente |
| M14 | Entrar desde un móvil real por `ip:puerto` | Pide la clave, muestra la cámara arriba y solo se desplaza en vertical | Pendiente |
| M15 | Mostrar de 0 a 5 dedos, con cada mano, por la palma y por el dorso | El conteo es correcto. Anotar los fallos, sobre todo del pulgar | Pendiente |
| M16 | Repetir tres dedos con la mano hacia arriba, de lado y hacia abajo | El conteo no cambia; la orientación sí | Pendiente |
| M17 | Doblar un dedo a medias y alejar la mano hasta que se vea pequeña | «Parcialmente doblado» y luego «indeterminado» | Pendiente |
| M18 | Mover la mano deprisa y cruzar ambas manos | El conteo no parpadea y cada mano conserva su lado | Pendiente |
| M19 | Empuñar la mano con el meñique hacia la cámara, la postura que fallaba en M8 | Conserva el lado, si antes se vio bien | Pendiente |
| M20 | Recorrer las ocho etapas con la mano ante la cámara y en pausa | Cada explicación se entiende y coincide con lo que se ve | Pendiente |
| M21 | En la etapa 6, doblar un dedo despacio | La marca cruza los límites y el estado cambia en ese momento | Pendiente |
| M22 | Sesión guiada con ambas manos, para calibrar | Se completan las 14 posturas; anotar la exactitud | Parcial: mano izquierda, 4 de 7. Ver [`07`](07_RESULTADOS_PRUEBAS.md), sección 9 |
| M23 | Otra sesión con ambas manos, para evaluar, sin cambiar los límites después de verla | Anotar la exactitud y su margen | Pendiente |
| M24 | Sesiones con «poca luz», «por el dorso» y «lejos» | El desglose muestra qué condición empeora el resultado | Pendiente |
| M25 | Hacer las ocho preguntas sugeridas con distintas posturas | Las respuestas coinciden con lo que muestras | Pendiente |
| M26 | Preguntar con tus propias palabras y anotar las que no entienda | Responde bien o admite que no sabe; nunca responde otra cosa | Pendiente |
| M27 | Activar la lectura automática y mostrar varias posturas | Habla una vez por postura, sin repetir ni cortar frases a destiempo | Pendiente |
| M28 | Escuchar desde el móvil | Suena en el móvil, no en el computador | Pendiente |
| M29 | Probar las seis voces en «Configurar» y elegir una | Se distinguen bien y la elegida se usa en las demás secciones | Pendiente |
| M30 | Pegar un texto de varios párrafos | Lo lee completo, sin pausas extrañas | Pendiente |
| M31 | Cambiar brillo y exposición con la cámara encendida | La imagen cambia al momento y se conserva al reiniciar | Pendiente |
| M32 | Pulsar «¿Cómo me siento?» sonriendo, serio y tapándote la cara | «Feliz», «serio» y «no puedo verte» | Pendiente |
| M33 | Guardar tu cara seria y repetir con cara triste y enojada, cinco veces cada una | Anotar los aciertos: aún no hay ninguna medición con personas | Pendiente |
| M34 | Preguntar a un metro y a dos, y con poca luz | Responde bien a un metro; a dos puede no verte | Pendiente |
| M35 | Preguntar sonriendo de frente, a medio lado y de perfil | «Feliz» las dos primeras; de perfil, «Te veo de lado» o «No puedo verte» | Pendiente |
| M36 | Recorrer las nueve etapas de la cara, moviendo la boca, las cejas y los ojos | Cada explicación se entiende y los valores siguen tus gestos | Pendiente |
| M37 | Sesión guiada de la cara para calibrar, con tu cara seria guardada | Se completan las siete expresiones; anotar la exactitud | Pendiente |
| M38 | Otra sesión de la cara, para evaluar, sin cambiar los límites después de verla | Anotar la exactitud y su margen | Pendiente |
| M39 | Hacer las ocho preguntas sobre la cara con distintos gestos | Las respuestas coinciden con lo que haces | Pendiente |
| M40 | Parpadear con normalidad durante 30 segundos | La expresión estable no cambia; la línea «sin estabilizar» sí puede hacerlo | Pendiente |
| M41 | Enojarse con y sin enseñar los dientes, y reír a carcajadas, cinco veces cada una | Anotar los aciertos, con y sin cara seria guardada | Pendiente |
| M42 | Test de manejar: parpadear normal un minuto | Ningún aviso | Pendiente |
| M43 | Test de manejar: cerrar los ojos dos segundos, diez veces, con y sin gafas | Diez avisos, cada uno antes de un segundo | Pendiente |
| M44 | Test de manejar: mirar el teclado y agachar la cabeza | Anotar si avisa y cuándo | Pendiente |
| M45 | Entrenamiento: enseñar «serio» y «burla» con la lengua fuera, tres veces cada uno | Reconoce ambos en «Cámara»; anotar aciertos y fallos en diez intentos | Pendiente |
| M46 | Enseñar una postura propia con una mano y mostrarla con la otra | La reconoce con ambas | Pendiente |
| M47 | Enseñar «enojado» con tu cara y repetir M41 | Anotar cuánto mejora | Pendiente |
| M48 | Preguntar «¿Cuántas manos detectas?» estando solo y mostrar las dos | La cuenta atrás da tiempo; responde dos | Pendiente |
| M49 | Al día siguiente, comprobar los estados enseñados con otra luz y otra ropa | Anotar si siguen reconociéndose | Pendiente |
| M50 | Etapa 5: elegir el índice, doblarlo y estirarlo despacio, y girar la mano sin doblarlo | El arco sigue al dedo; se marcan los tres retos | Pendiente |
| M51 | Etapa 6: repetir con cada dedo, también el pulgar | El camino destacado coincide con lo que ves; anotar dónde no | Pendiente |
| M52 | «Explícamelo paso a paso» con la voz encendida, pausando y repitiendo | Lo que se dibuja corresponde a lo que se oye | Pendiente |
| M53 | Pedir a alguien sin conocimientos que siga la lección y cuente con sus palabras cómo se decide | Anotar qué no se entendió | Pendiente |
| M54 | Etapa 4 de la cara: las seis vistas, sonriendo y abriendo la boca; también en el teléfono | La malla sigue a la cara sin tirones | Pendiente |
| M55 | Reconóceme: capturarte a un metro, con luz normal, y volver a mirar a la cámara | Te señala y te saluda por tu nombre; anotar cuántos segundos tarda | Pendiente |
| M56 | Salir de la imagen 40 segundos y volver, cinco veces | Saluda en cada regreso, una sola vez | Pendiente |
| M57 | Con una persona voluntaria no registrada, por separado y a tu lado | A ti te nombra; a ella le pregunta quién es. Anotar cualquier confusión | Pendiente |
| M58 | Alejarte a 2, 3 y 4 metros medidos con cinta | Anotar hasta dónde te nombra | Pendiente |
| M59 | Al día siguiente, con otra luz y otra ropa, habiendo marcado «Recordar» | Anotar si te reconoce | Pendiente |
| M60 | Etapas 1 y 2: ampliar tu mano y tu ropa, elegir píxeles de varios colores y bajar la resolución | Los colores y los números corresponden; anotar con cuántos píxeles dejas de reconocerte | Pendiente |
| M61 | Etapa 3, manos y cara: alejarte despacio hasta que se pierda | Anotar los píxeles que quedaban y la distancia, con cinta | Pendiente |
