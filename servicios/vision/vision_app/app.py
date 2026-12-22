"""Interfaz HTTP y WebSocket del servicio de visión."""

import asyncio
import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .analisis.analizador import Analizador
from .analisis.mediapipe_manos import ManosMediaPipe
from .analisis.seguimiento import Ajustes, Fluctuacion, Rastreador
from .canal import Canal, describir_resultado
from .captura.camaras import listar_camaras
from .captura.webcam import Webcam
from .monitor.proteccion import Proteccion
from .monitor.recursos import Medidor
from .motor import Motor
from .servicio import Servicio

# arrancar.sh sitúa el proceso en servicios/vision; el contenedor define MODELOS.
MODELOS = Path(os.environ.get("MODELOS", "../../modelos"))
VIOLACION_DE_POLITICA = 1008
ORIGEN_INTERNO = "http://web.vision-ai-lab.internal"  # el mismo que en panel/puente.py


def crear_servicio() -> Servicio:
    """Aquí se eligen las tecnologías concretas; el resto solo conoce los contratos."""
    proteccion = Proteccion(int(os.environ.get("TEMPERATURA_MAXIMA", "95")))

    ajustes = Ajustes()
    fluctuacion = Fluctuacion()

    def crear_procesador() -> Analizador:
        fluctuacion.reiniciar()
        return Analizador(
            lambda: ManosMediaPipe(MODELOS / "hand_landmarker.task"),
            Rastreador(ajustes, fluctuacion),
        )

    motor = Motor(Webcam, crear_procesador, proteccion)
    return Servicio(motor, proteccion, ajustes, fluctuacion, Medidor().medir, listar_camaras)


def crear_app(crear: Callable[[], Servicio] = crear_servicio) -> FastAPI:
    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        servicio = app.state.servicio = crear()
        await servicio.buscar_camaras()
        vigilancia = asyncio.create_task(servicio.vigilar())
        try:
            yield
        finally:
            vigilancia.cancel()
            await asyncio.to_thread(servicio.motor.detener)  # libera la cámara

    app = FastAPI(title="Vision AI Lab · visión", lifespan=ciclo_de_vida)

    # Rechaza peticiones dirigidas a otro nombre de equipo. Evita que una página web
    # externa alcance este servicio haciendo que su dominio apunte a 127.0.0.1.
    # «vision» es el nombre del servicio dentro de la red de contenedores.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "vision"])

    @app.get("/health")
    def salud():
        """Indica que el proceso responde, no que la cámara o el modelo funcionen."""
        return {"status": "healthy"}

    @app.get("/estado")
    async def estado():
        """Describe la situación del servicio en este momento."""
        return app.state.servicio.describir()

    @app.get("/resultado")
    async def resultado():
        """Último resultado, sin la imagen. Lo usa «web» para redactar y responder."""
        motor = app.state.servicio.motor
        ultimo = motor.ultimo
        return {
            "camara": motor.estado,
            "modelo": motor.modelo,
            "resultado": describir_resultado(ultimo) if ultimo else None,
        }

    @app.websocket("/ws")
    async def canal(ws: WebSocket):
        # Los navegadores permiten que cualquier web abra un WebSocket hacia este
        # equipo, pero siempre declaran su origen. Solo se acepta el servicio «web».
        if ws.headers.get("origin") != ORIGEN_INTERNO:
            await ws.close(VIOLACION_DE_POLITICA)
            return
        await ws.accept()
        servicio: Servicio = app.state.servicio
        servicio.llega_espectador()
        try:
            await Canal(ws, servicio).atender()
        finally:
            servicio.se_va_espectador()

    return app


app = crear_app()
