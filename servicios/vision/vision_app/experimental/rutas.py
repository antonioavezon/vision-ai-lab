"""Rutas de la prueba de concepto. Solo existen con POC_ROSTROS=si."""

import asyncio
import base64
import json
import os
import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, StrictBool, StrictInt

from .. import codigo
from ..servicio import Servicio
from . import calidad, estrategias, identidad, leccion, seguimiento, sface, yunet
from .ensayos import CONDICIONES, CONJUNTOS, DURACIONES_S, Plan
from .modulo import AnalizadorConmutable, Modulo, NoDisponible

PERIODO_ESTADO_S = 1.0
# Código que se enseña en «Cómo funciona», además del habitual.
FRAGMENTOS = {
    "detectar-rostros": yunet.YuNet.detectar,
    "afinar-puntos": estrategias.afinar,
    "semejanza": leccion.semejanza,
    "alinear": sface.SFace.alinear,
    "extraer": sface.SFace.extraer,
    "comparar": identidad.comparar,
    "votar": identidad.votar,
    "medir-calidad": calidad.medir,
    "seguir-rostros": seguimiento.Rastreador.seguir,
}


class PeticionConfirmar(BaseModel):
    alias: str
    autorizo: StrictBool


class PeticionMuestra(BaseModel):
    etiqueta: str = ""


class PeticionGuardar(BaseModel):
    activar: StrictBool
    autorizo: StrictBool = False


class PeticionEnsayo(BaseModel):
    distancia_m: float | None = None
    personas: StrictInt
    esperadas: list[StrictInt] = []
    condiciones: list[str] = []
    conjunto: str
    duracion_s: StrictInt
    nota: str = ""


def crear_modulo(modelos: Path, leer_recursos) -> Modulo:
    datos = os.environ.get("DATOS")
    archivo = Path(datos) / "experimental_rostros" / "galeria.json" if datos else None
    return Modulo(modelos, archivo, leer_recursos)


def conectar(app: FastAPI, servicio: Servicio, modulo: Modulo) -> None:
    """Engancha el módulo al motor ya creado: comparte la cámara, no abre otra."""
    app.state.experimental = modulo
    motor = servicio.motor
    motor.consumidores = (modulo.entregar,)
    crear = motor._crear_procesador

    def solo_experimental() -> bool:
        # Cada página experimental abre dos conexiones: la del video y la de resultados. En
        # «Cómo funciona», algunas etapas piden además los puntos de MediaPipe.
        if servicio.modo_rostro.activo:
            return False
        return 0 < modulo.espectadores >= servicio._espectadores

    motor._crear_procesador = lambda: AnalizadorConmutable(crear(), solo_experimental)


def agregar_rutas(app: FastAPI, origen_interno: str) -> None:
    codigo.FRAGMENTOS.update(FRAGMENTOS)

    def modulo() -> Modulo:
        return app.state.experimental

    def intentar(accion) -> Any:
        try:
            return accion()
        except NoDisponible as error:
            raise HTTPException(409, str(error)) from error
        except ValueError as error:  # incluye ErrorGaleria
            raise HTTPException(422, str(error)) from error

    @app.get("/experimental/estado")
    def estado():
        opciones = {"condiciones": CONDICIONES, "conjuntos": CONJUNTOS, "duraciones": DURACIONES_S}
        return modulo().describir() | {"opciones": opciones}

    @app.put("/experimental/ajustes")
    def ajustar(cambios: dict):
        intentar(lambda: modulo().ajustar(cambios))
        return modulo().ajustes.describir()

    @app.post("/experimental/muestras")
    def capturar(peticion: PeticionMuestra):
        m = intentar(lambda: modulo().capturar_muestra(peticion.etiqueta))
        return m | {"vista": base64.b64encode(m["vista"]).decode()}

    @app.post("/experimental/muestras/{id}")
    def confirmar(id: int, peticion: PeticionConfirmar):
        if not peticion.autorizo:
            raise HTTPException(422, "Falta la autorización de la persona.")
        intentar(lambda: modulo().confirmar_muestra(id, peticion.alias))
        return modulo().galeria.describir()

    @app.delete("/experimental/muestras/{id}")
    def descartar(id: int):
        modulo().galeria.descartar(id)
        return modulo().galeria.describir()

    def tras_cambiar():
        modulo().olvidar_identidades()
        return modulo().galeria.describir()

    @app.delete("/experimental/personas/{id}")
    def borrar_persona(id: int):
        modulo().galeria.borrar_persona(id)
        return tras_cambiar()

    @app.delete("/experimental/referencias/{id}")
    def borrar_referencia(id: int):
        modulo().galeria.borrar_referencia(id)
        return tras_cambiar()

    @app.delete("/experimental/galeria")
    def vaciar():
        modulo().galeria.vaciar()
        return tras_cambiar()

    @app.put("/experimental/galeria/guardada")
    def guardar(peticion: PeticionGuardar):
        galeria = modulo().galeria
        if not peticion.activar:
            galeria.dejar_de_guardar()
        elif not peticion.autorizo:
            raise HTTPException(422, "Falta la autorización para guardar en este equipo.")
        else:
            intentar(galeria.guardar)
        return galeria.describir()

    @app.get("/experimental/detalle/{id}/{persona}")
    def detallar(id: int, persona: int):
        """«persona» 0 compara con la más parecida."""
        return intentar(lambda: modulo().detallar(id, persona or None))

    @app.post("/experimental/ensayos")
    def empezar(peticion: PeticionEnsayo):
        def accion():
            datos = peticion.model_dump()
            datos["esperadas"] = tuple(datos["esperadas"])
            datos["condiciones"] = tuple(datos["condiciones"])
            datos["nota"] = datos["nota"][:120]
            modulo().empezar_ensayo(Plan(**datos))

        intentar(accion)
        return {"empezado": True}

    @app.delete("/experimental/ensayos")
    def borrar_ensayos():
        modulo().ensayos.borrar()
        return {"borrados": True}

    @app.websocket("/experimental/ws")
    async def canal(ws: WebSocket):
        """Envía cada resultado y, una vez por segundo, el estado. No recibe órdenes."""
        if ws.headers.get("origin") != origen_interno:
            await ws.close(1008)
            return
        await ws.accept()
        m, bucle, novedad = modulo(), asyncio.get_running_loop(), asyncio.Event()

        def avisar():
            bucle.call_soon_threadsafe(novedad.set)

        async def enviar():
            enviado, siguiente = None, 0.0
            while True:
                if (ultimo := m.ultimo) is not None and ultimo is not enviado:
                    enviado = ultimo
                    await ws.send_text(json.dumps({"tipo": "resultado"} | ultimo))
                if bucle.time() >= siguiente:
                    siguiente = bucle.time() + PERIODO_ESTADO_S
                    estado = await asyncio.to_thread(m.describir)
                    await ws.send_text(json.dumps({"tipo": "estado"} | estado))
                try:
                    await asyncio.wait_for(novedad.wait(), max(0.01, siguiente - bucle.time()))
                except TimeoutError:
                    pass
                novedad.clear()

        await asyncio.to_thread(m.llega, ws)
        m.suscribir(avisar)
        tarea = asyncio.create_task(enviar())
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            m.desuscribir(avisar)
            tarea.cancel()
            # Sin «await»: si el servidor cancela esta conexión, el módulo debe apagarse igual.
            threading.Thread(target=m.se_va, args=(ws,), daemon=True).start()
