"""Conversación con un navegador a través de un WebSocket.

Del servicio al navegador:
  - texto JSON con la anatomía de la mano, una vez, al conectar;
  - texto JSON con el estado, al cambiar o una vez por segundo;
  - binario con un fotograma: 4 bytes con la longitud del JSON, el JSON y el JPEG.
    Imagen y datos viajan juntos para que nunca se muestren desfasados.

Del navegador al servicio, texto JSON:
  - {"orden": "iniciar", "camara": "/dev/video0", "ancho": 1280, "alto": 720}
  - {"orden": "pausar"}, {"orden": "reanudar"}, {"orden": "detener"}
  - {"orden": "buscar_camaras"}, {"orden": "limite", "grados": 95}
  - {"orden": "estabilizacion", "ventana_ms": 300, "memoria_lado_ms": 2000}
  - {"mostrado": 123}: confirma que dibujó el fotograma 123. Hasta entonces no se
    envía otro, y así un navegador lento no acumula retraso.
"""

import asyncio
import json
import time
from dataclasses import asdict

import anyio
from fastapi import WebSocket, WebSocketDisconnect

from .analisis.anatomia import HUESOS, PUNTOS
from .analisis.clasificacion import INICIALES
from .analisis.geometria import ARTICULACIONES
from .contratos import (
    ClasificacionDedo,
    EstadoDedo,
    GeometriaDedo,
    ManoAnalizada,
    Punto,
    Resultado,
    Seleccion,
)
from .servicio import Servicio

PERIODO_ESTADO_S = 1.0
ESPERA_CONFIRMACION_S = 2.0  # por si una confirmación se pierde
MAXIMO_SIN_CONFIRMAR_S = 10.0  # una página congelada no cuenta como espectador


def _redondear(punto: Punto, decimales: int) -> list[float]:
    return [round(v, decimales) for v in (punto.x, punto.y, punto.z)]


def _describir_dedo(
    dedo: GeometriaDedo, clasificacion: ClasificacionDedo, estable: EstadoDedo
) -> dict:
    return {
        "estado": estable,
        "estado_imagen": clasificacion.estado,  # solo con esta imagen
        "motivo": clasificacion.motivo,
        "orientacion": clasificacion.orientacion,
        "angulos": {id: a if a is None else round(a, 1) for id, a in dedo.angulos.items()},
        "huesos_cm": [round(h, 2) for h in dedo.huesos_cm],
        "rectitud": None if dedo.rectitud is None else round(dedo.rectitud, 3),
        "alejamiento": None if dedo.alejamiento is None else round(dedo.alejamiento, 3),
    }


def describir_mano(analizada: ManoAnalizada) -> dict:
    mano, geometria, seguida = analizada.mano, analizada.geometria, analizada.seguimiento
    return {
        "id": seguida.id,
        "segundos": round(seguida.segundos, 1),
        "lado": seguida.lado,
        "lado_modelo": mano.lado,  # lo que dice la IA en esta imagen
        "confianza_lado": round(mano.confianza_lado, 3),
        "recuadro": asdict(analizada.recuadro),
        "puntos_imagen": [_redondear(p, 4) for p in mano.puntos_imagen],
        # Más decimales: la interfaz repite el cálculo de los ángulos para explicarlo.
        "puntos_metros": [_redondear(p, 6) for p in mano.puntos_metros],
        "palma_cm": round(geometria.palma_cm, 2),
        "dedos": {
            dedo: _describir_dedo(medidas, analizada.dedos[dedo], seguida.estados[dedo])
            for dedo, medidas in geometria.dedos.items()
        },
    }


def describir_anatomia() -> dict:
    """Se envía una sola vez, al conectar: no cambia de un fotograma a otro."""
    return {
        "tipo": "anatomia",
        "puntos": [asdict(p) for p in PUNTOS],
        "huesos": HUESOS,
        "articulaciones": ARTICULACIONES,
        "umbrales": asdict(INICIALES),
    }


def describir_resultado(resultado: Resultado) -> dict:
    """«manos» vale null si no hubo análisis, y [] si se analizó y no había ninguna."""
    fotograma, analisis = resultado.fotograma, resultado.analisis
    return {
        "id": fotograma.id,
        "ancho": fotograma.ancho,
        "alto": fotograma.alto,
        "manos": [describir_mano(m) for m in analisis.manos] if analisis else None,
    }


def empaquetar(resultado: Resultado) -> bytes:
    cabecera = json.dumps(describir_resultado(resultado)).encode()
    return len(cabecera).to_bytes(4, "little") + cabecera + resultado.fotograma.jpeg


class OrdenInvalida(Exception):
    pass


class Canal:
    def __init__(self, ws: WebSocket, servicio: Servicio):
        self._ws = ws
        self._servicio = servicio
        self._novedad = asyncio.Event()
        self._enviado = 0  # último fotograma enviado
        self._pendiente_desde: float | None = None
        self._sin_confirmar_desde: float | None = None

    async def atender(self) -> None:
        bucle = asyncio.get_running_loop()

        def avisar():  # llega desde el hilo de la cámara
            bucle.call_soon_threadsafe(self._novedad.set)

        self._servicio.motor.suscribir(avisar)
        try:
            async with anyio.create_task_group() as tareas:

                async def hasta_el_final(tarea) -> None:
                    await tarea()
                    tareas.cancel_scope.cancel()  # al terminar una, sobra la otra

                tareas.start_soon(hasta_el_final, self._recibir)
                tareas.start_soon(hasta_el_final, self._enviar)
        except* WebSocketDisconnect:
            pass
        finally:
            self._servicio.motor.desuscribir(avisar)

    # --- Hacia el navegador ---------------------------------------------------

    async def _enviar(self) -> None:
        await self._ws.send_text(json.dumps(describir_anatomia()))
        anterior, enviado_en = None, 0.0
        while True:
            motor = self._servicio.motor
            ahora = time.monotonic()
            visible = (motor.estado, motor.mensaje, motor.modelo)
            if visible != anterior or ahora - enviado_en >= PERIODO_ESTADO_S:
                anterior, enviado_en = visible, ahora
                await self._ws.send_text(json.dumps(self._servicio.describir()))

            if (
                self._sin_confirmar_desde is not None
                and ahora - self._sin_confirmar_desde > MAXIMO_SIN_CONFIRMAR_S
            ):
                await self._ws.close()
                return

            resultado = motor.ultimo
            esperando = (
                self._pendiente_desde is not None
                and ahora - self._pendiente_desde < ESPERA_CONFIRMACION_S
            )
            if resultado and resultado.fotograma.id != self._enviado and not esperando:
                self._enviado, self._pendiente_desde = resultado.fotograma.id, ahora
                self._sin_confirmar_desde = self._sin_confirmar_desde or ahora
                await self._ws.send_bytes(empaquetar(resultado))

            with anyio.move_on_after(PERIODO_ESTADO_S):
                await self._novedad.wait()
            self._novedad.clear()

    # --- Desde el navegador ---------------------------------------------------

    async def _recibir(self) -> None:
        while True:
            texto = await self._ws.receive_text()
            try:
                await self._procesar(texto)
            except OrdenInvalida as error:
                await self._ws.send_text(json.dumps({"tipo": "aviso", "texto": str(error)}))

    async def _procesar(self, texto: str) -> None:
        try:
            datos = json.loads(texto)
        except ValueError:
            datos = None
        if not isinstance(datos, dict):
            raise OrdenInvalida("Mensaje no reconocido.")

        if "mostrado" in datos:
            if datos["mostrado"] == self._enviado:
                self._pendiente_desde = self._sin_confirmar_desde = None
                self._servicio.motor.anotar_mostrado(self._enviado, time.monotonic())
                self._novedad.set()
            return

        motor = self._servicio.motor
        # Las órdenes pueden tardar (abrir o cerrar la cámara), así que van en otro hilo.
        match datos.get("orden"):
            case "iniciar":
                await asyncio.to_thread(motor.iniciar, self._validar_seleccion(datos))
            case "pausar":
                await asyncio.to_thread(motor.pausar, True)
            case "reanudar":
                await asyncio.to_thread(motor.pausar, False)
            case "detener":
                await asyncio.to_thread(motor.detener)
            case "buscar_camaras":
                await self._servicio.buscar_camaras()
                await self._ws.send_text(json.dumps(self._servicio.describir()))
            case "limite":
                grados = datos.get("grados")
                if type(grados) is not int:
                    raise OrdenInvalida("El límite debe ser un número entero de grados.")
                try:
                    self._servicio.proteccion.fijar_limite(grados)
                except ValueError as error:
                    raise OrdenInvalida(str(error)) from None
            case "estabilizacion":
                try:
                    self._servicio.ajustes.fijar(
                        datos.get("ventana_ms"), datos.get("memoria_lado_ms")
                    )
                except ValueError as error:
                    raise OrdenInvalida(str(error)) from None
            case _:
                raise OrdenInvalida("Orden desconocida.")

    def _validar_seleccion(self, datos: dict) -> Seleccion:
        """Solo acepta cámaras y resoluciones detectadas: nunca una ruta cualquiera."""
        pedido = (datos.get("camara"), datos.get("ancho"), datos.get("alto"))
        for camara in self._servicio.camaras:
            for modo in camara.modos:
                if pedido == (camara.ruta, modo.ancho, modo.alto):
                    return Seleccion(*pedido)
        raise OrdenInvalida("Esa cámara o resolución no está disponible.")
