"""Reúne las piezas del servicio y las mantiene mientras está en marcha."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import asdict

from .analisis.analizador import Criterio
from .analisis.aprendizaje import Aprendizaje
from .analisis.expresion import exigencias
from .analisis.modo_rostro import ModoRostro
from .analisis.seguimiento import Ajustes, Fluctuacion
from .analisis.seguimiento_rostro import CriterioRostro
from .analisis.vigilia import Vigilia
from .captura.camaras import Camara
from .descripcion import hora_de, resumir_mano, resumir_rostro
from .monitor.proteccion import Proteccion
from .monitor.recursos import Recursos
from .motor import Motor
from .registro import Registro

registro = logging.getLogger(__name__)
PERIODO_MEDICION_S = 1.0
GRACIA_SIN_ESPECTADORES_S = 5.0  # permite recargar la página sin cortar la cámara


class Servicio:
    def __init__(
        self,
        motor: Motor,
        proteccion: Proteccion,
        ajustes: Ajustes,
        fluctuacion: Fluctuacion,
        criterio: Criterio,
        modo_rostro: ModoRostro,
        criterio_rostro: CriterioRostro,
        fluctuacion_rostro: Fluctuacion,
        vigilia: Vigilia,
        aprendizaje: Aprendizaje,
        medir: Callable[[], Recursos],
        listar_camaras: Callable[[], tuple[Camara, ...]],
        gracia_s: float = GRACIA_SIN_ESPECTADORES_S,
    ):
        self.motor = motor
        self.proteccion = proteccion
        self.ajustes = ajustes
        self.fluctuacion = fluctuacion
        self.criterio = criterio
        self.modo_rostro = modo_rostro
        self.criterio_rostro = criterio_rostro
        self.fluctuacion_rostro = fluctuacion_rostro
        self.vigilia = vigilia
        self.aprendizaje = aprendizaje
        self.camaras: tuple[Camara, ...] = ()
        self.recursos = Recursos()
        self.registro = Registro()
        motor.suscribir(self._registrar)
        self._medir = medir
        self._listar_camaras = listar_camaras
        self._gracia_s = gracia_s
        self._espectadores = 0
        self._apagado: asyncio.Task | None = None

    def _registrar(self) -> None:
        """Lo llama el motor, desde sus hilos, con cada imagen o cambio de estado."""
        ultimo = self.motor.ultimo
        hora = hora_de(ultimo.fotograma) if ultimo else 0.0
        self.registro.observar(ultimo, resumir_mano, resumir_rostro, hora)

    async def vigilar(self) -> None:
        """Mide el equipo una vez por segundo y aplica la protección térmica."""
        while True:
            try:
                self.recursos = await asyncio.to_thread(self._medir)
            except Exception:  # noqa: BLE001 - la vigilancia no puede detenerse por un fallo
                registro.exception("No se pudieron medir los recursos")
                self.recursos = Recursos()
            self.proteccion.actualizar(self.recursos.cpu_c)
            await asyncio.sleep(PERIODO_MEDICION_S)

    async def buscar_camaras(self) -> None:
        self.camaras = await asyncio.to_thread(self._listar_camaras)

    def llega_espectador(self) -> None:
        self._espectadores += 1
        if self._apagado:
            self._apagado.cancel()
            self._apagado = None

    def se_va_espectador(self) -> None:
        self._espectadores -= 1
        if self._espectadores == 0:
            self._apagado = asyncio.create_task(self._apagar_camara())

    async def _apagar_camara(self) -> None:
        """Si nadie mira, la cámara no debe seguir encendida."""
        await asyncio.sleep(self._gracia_s)
        await asyncio.to_thread(self.motor.detener)

    def describir(self) -> dict:
        motor = self.motor
        return {
            "tipo": "estado",
            "camara": {
                "estado": motor.estado,
                "mensaje": motor.mensaje,
                "seleccion": asdict(motor.seleccion) if motor.seleccion else None,
            },
            "modelo": motor.modelo,
            "camaras": [asdict(c) for c in self.camaras],
            "ritmo": {
                "capturados_fps": motor.capturados.fps(),
                "procesados_fps": motor.procesados.fps(),
                "preproceso_ms": motor.preproceso.mediana_ms(),
                "inferencia_ms": motor.inferencia.mediana_ms(),
                "rostro_ms": motor.rostro.mediana_ms(),
                "calculo_ms": motor.calculo.mediana_ms(),
                "retardo_ms": motor.retardo.mediana_ms(),
            },
            "recursos": asdict(self.recursos),
            "ultimo_evento": self.registro.ultimo_id,
            "umbrales": asdict(self.criterio.umbrales),
            "rostro": {
                "disponible": not self.modo_rostro.fallido,
                "limites": asdict(self.criterio_rostro.limites),
                "exigencias": exigencias(self.criterio_rostro.base, self.criterio_rostro.limites),
                "cara_seria": self.criterio_rostro.base,
                **self.fluctuacion_rostro.describir(),
            },
            "aprendido": self.aprendizaje.describir(),
            "estabilizacion": asdict(self.ajustes) | self.fluctuacion.describir(),
            "proteccion": {"nivel": self.proteccion.nivel, "limite_c": self.proteccion.limite_c},
        }
