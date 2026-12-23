"""Interfaz HTTP y WebSocket del servicio de visión."""

import asyncio
import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, WebSocket
from pydantic import BaseModel, Field, StrictInt
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import codigo
from .analisis.analizador import Analizador, Criterio
from .analisis.aprendizaje import Aprendizaje, rasgos_cara
from .analisis.clasificacion import Umbrales, clasificar_mano
from .analisis.expresion import LimitesRostro, leer, leer_base, leer_guardados
from .analisis.geometria import medir_mano
from .analisis.geometria_rostro import medir_rostro
from .analisis.mediapipe_manos import ManosMediaPipe
from .analisis.mediapipe_rostro import RostroMediaPipe
from .analisis.modo_rostro import ModoRostro, RostroNoDisponible
from .analisis.seguimiento import Ajustes, Fluctuacion, Rastreador
from .analisis.seguimiento_rostro import CriterioRostro, RastreadorRostro, datos_de
from .analisis.vigilia import Vigilia
from .canal import Canal
from .captura.camaras import listar_camaras
from .captura.imagen import aplicar_controles, leer_controles
from .captura.webcam import Webcam
from .contratos import Dedo, ErrorCamara, EstadoDedo, Lado, Mano, Punto
from .descripcion import describir_resultado
from .monitor.proteccion import Proteccion
from .monitor.recursos import Medidor
from .motor import EstadoCamara, Motor
from .servicio import Servicio

# arrancar.sh sitúa el proceso en servicios/vision; el contenedor define MODELOS.
MODELOS = Path(os.environ.get("MODELOS", "../../modelos"))
VIOLACION_DE_POLITICA = 1008
ESPERA_ROSTRO_S = 4.0  # incluye cargar el modelo la primera vez
ORIGEN_INTERNO = "http://web.vision-ai-lab.internal"  # el mismo que en panel/puente.py
# Prueba de concepto de reconocimiento facial (docs/08). Apagada, no se carga nada de ella.
POC_ROSTROS = os.environ.get("POC_ROSTROS", "") == "si"


def crear_servicio() -> Servicio:
    """Aquí se eligen las tecnologías concretas; el resto solo conoce los contratos."""
    proteccion = Proteccion(int(os.environ.get("TEMPERATURA_MAXIMA", "95")))

    ajustes = Ajustes()
    fluctuacion = Fluctuacion()
    criterio = Criterio()
    modo_rostro = ModoRostro()
    criterio_rostro = CriterioRostro()
    fluctuacion_rostro = Fluctuacion()
    vigilia = Vigilia()
    aprendizaje = Aprendizaje()

    def crear_procesador() -> Analizador:
        fluctuacion.reiniciar()
        fluctuacion_rostro.reiniciar()
        vigilia.reiniciar()
        return Analizador(
            lambda: ManosMediaPipe(MODELOS / "hand_landmarker.task"),
            Rastreador(ajustes, fluctuacion, aprendizaje),
            criterio,
            modo_rostro,
            lambda: RostroMediaPipe(MODELOS / "face_landmarker.task"),
            RastreadorRostro(ajustes, fluctuacion_rostro, criterio_rostro, vigilia, aprendizaje),
        )

    motor = Motor(Webcam, crear_procesador, proteccion)
    return Servicio(
        motor,
        proteccion,
        ajustes,
        fluctuacion,
        criterio,
        modo_rostro,
        criterio_rostro,
        fluctuacion_rostro,
        vigilia,
        aprendizaje,
        Medidor().medir,
        listar_camaras,
    )


def leer_umbrales(datos: dict) -> Umbrales:
    try:
        return Umbrales.desde(datos)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


class ManoGuardada(BaseModel):
    """Puntos de una mano registrada como ejemplo. Nunca incluye la imagen."""

    ancho: int
    alto: int
    puntos_imagen: list[tuple[float, float, float]] = Field(min_length=21, max_length=21)
    puntos_metros: list[tuple[float, float, float]] = Field(min_length=21, max_length=21)

    def clasificar(self, umbrales: Umbrales) -> list[EstadoDedo]:
        en_imagen, en_metros = (
            tuple(Punto(*p) for p in puntos) for puntos in (self.puntos_imagen, self.puntos_metros)
        )
        mano = Mano(Lado.DERECHA, 1.0, en_imagen, en_metros)  # el lado no influye en los dedos
        dedos = clasificar_mano(mano, medir_mano(mano), self.ancho, self.alto, umbrales)
        return [dedos[d].estado for d in Dedo]


class PeticionClasificar(BaseModel):
    umbrales: dict
    manos: list[ManoGuardada]


class PeticionImagen(BaseModel):
    camara: str
    valores: dict[str, StrictInt]


class PeticionExpresion(BaseModel):
    base: dict[str, float] | None = None  # gestos de la persona cuando está seria
    solo_reglas: bool = False  # sin tener en cuenta lo aprendido


class PeticionCriterioRostro(BaseModel):
    limites: dict
    cara_seria: dict | None = None


class RostroGuardado(BaseModel):
    """Los once gestos medidos en una imagen, tal como los entregó «describir_rostro»."""

    gestos: dict[str, float]
    giro: float


class PeticionRostros(PeticionCriterioRostro):
    rostros: list[list[RostroGuardado]]  # varias imágenes por ejemplo


class EjemploAprendizaje(BaseModel):
    estado: str  # vacío si es un contraejemplo
    cuadros: list[dict]


class PeticionAprendizaje(BaseModel):
    tema: str
    ejemplos: list[EjemploAprendizaje]


class PeticionLimite(BaseModel):
    grados: StrictInt


def crear_app(crear: Callable[[], Servicio] = crear_servicio) -> FastAPI:
    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        servicio = app.state.servicio = crear()
        if POC_ROSTROS:
            from .experimental import rutas

            experimental = rutas.crear_modulo(MODELOS, lambda: servicio.recursos)
            rutas.conectar(app, servicio, experimental)
        await servicio.buscar_camaras()
        vigilancia = asyncio.create_task(servicio.vigilar())
        try:
            yield
        finally:
            vigilancia.cancel()
            await asyncio.to_thread(servicio.motor.detener)  # libera la cámara
            if POC_ROSTROS:
                await asyncio.to_thread(experimental.apagar)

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
            "eventos": [asdict(e) for e in app.state.servicio.registro.eventos()],
        }

    @app.get("/codigo/{nombre}")
    def leer_codigo(nombre: str):
        try:
            return codigo.leer(nombre)
        except KeyError:
            raise HTTPException(404, "Ese fragmento no existe.") from None

    @app.put("/umbrales")
    async def cambiar_umbrales(datos: dict):
        app.state.servicio.criterio.umbrales = leer_umbrales(datos)
        return datos

    def comprobar_camara(ruta: str) -> str:
        """Solo se aceptan cámaras detectadas: nunca una ruta cualquiera."""
        if ruta not in {c.ruta for c in app.state.servicio.camaras}:
            raise HTTPException(404, "Esa cámara no está disponible.")
        return ruta

    @app.get("/imagen")
    def leer_imagen(camara: str):
        try:
            return {"controles": [asdict(c) for c in leer_controles(comprobar_camara(camara))]}
        except ErrorCamara as error:
            raise HTTPException(503, str(error)) from error

    @app.put("/imagen")
    def ajustar_imagen(peticion: PeticionImagen):
        """Cambia brillo, contraste, exposición… también con la cámara en marcha."""
        try:
            controles = aplicar_controles(comprobar_camara(peticion.camara), peticion.valores)
        except ErrorCamara as error:
            raise HTTPException(503, str(error)) from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return {"controles": [asdict(c) for c in controles]}

    @app.put("/limite")
    async def cambiar_limite(peticion: PeticionLimite):
        try:
            app.state.servicio.proteccion.fijar_limite(peticion.grados)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return {"grados": peticion.grados}

    @app.post("/expresion")
    def leer_expresion(peticion: PeticionExpresion):
        """Activa el análisis del rostro un instante y dice qué expresión se ve."""
        servicio = app.state.servicio
        if servicio.motor.estado is not EstadoCamara.ACTIVA:
            raise HTTPException(409, "La cámara está apagada o en pausa.")
        try:
            muestras = servicio.modo_rostro.observar(ESPERA_ROSTRO_S)
        except RostroNoDisponible:
            raise HTTPException(
                503,
                "El modelo de rostros no está disponible. "
                "Ejecuta scripts/descargar_modelos.sh y vuelve a iniciar la cámara.",
            ) from None
        if not muestras:
            raise HTTPException(503, "No llegaron imágenes a tiempo para analizar el rostro.")
        lectura = leer(muestras, peticion.base, servicio.criterio_rostro.limites)
        respuesta = asdict(lectura) | {"aprendido": None}
        entrenado = servicio.aprendizaje.entrenado["cara"]
        if entrenado and lectura.gestos and not peticion.solo_reglas:
            fotograma = servicio.motor.ultimo.fotograma
            vistos = [m for m in muestras if m is not None]
            rasgos = [
                rasgos_cara(datos_de(r, medir_rostro(r, fotograma.ancho, fotograma.alto)))
                for r in vistos
            ]
            if visto := entrenado.reconocer(np.median(rasgos, axis=0)):
                respuesta |= {
                    "expresion": visto.nombre,
                    "aprendido": asdict(visto),
                    "motivo": f"Se parece a tus ejemplos de «{visto.nombre}».",
                }
        return respuesta

    def leer_criterio(peticion: PeticionCriterioRostro) -> CriterioRostro:
        try:
            limites = LimitesRostro.desde(peticion.limites)
            return CriterioRostro(limites, leer_base(peticion.cara_seria))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.put("/rostro")
    async def cambiar_criterio_rostro(peticion: PeticionCriterioRostro):
        nuevo, vigente = leer_criterio(peticion), app.state.servicio.criterio_rostro
        vigente.limites, vigente.base = nuevo.limites, nuevo.base
        return peticion

    @app.post("/clasificar_rostros")
    def clasificar_rostros(peticion: PeticionRostros):
        """Como «/clasificar», para rostros guardados. «final» es la expresión del conjunto."""
        criterio = leer_criterio(peticion)
        resultados = []
        for cuadros in peticion.rostros:
            pares = [(c.gestos, c.giro) for c in cuadros]
            try:
                imagenes, final = leer_guardados(pares, criterio.base, criterio.limites)
            except ValueError as error:
                raise HTTPException(422, str(error)) from error
            resultados.append({"imagenes": imagenes, "final": final})
        return {"expresiones": resultados}

    @app.put("/aprendizaje")
    def aprender(peticion: PeticionAprendizaje):
        """Entrena de nuevo con todos los ejemplos del usuario. «vision» no los guarda."""
        ejemplos = [(e.estado, e.cuadros) for e in peticion.ejemplos]
        try:
            return app.state.servicio.aprendizaje.aprender(peticion.tema, ejemplos)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    @app.post("/clasificar")
    def clasificar(peticion: PeticionClasificar):
        """Vuelve a clasificar manos guardadas, con los límites que se indiquen.

        Así los ejemplos se evalúan con las mismas reglas que la cámara en vivo.
        """
        umbrales = leer_umbrales(peticion.umbrales)
        return {"estados": [m.clasificar(umbrales) for m in peticion.manos]}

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

    if POC_ROSTROS:
        from .experimental.rutas import agregar_rutas

        agregar_rutas(app, ORIGEN_INTERNO)
    return app


app = crear_app()
