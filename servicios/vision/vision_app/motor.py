"""Motor: lee la cámara, analiza las imágenes y reparte los resultados.

Usa dos hilos. Uno lee la cámara sin pausa y deja cada fotograma en un buzón donde
solo cabe el último. El otro toma lo que haya en el buzón y lo analiza. Si el análisis
va lento, se salta fotogramas en vez de acumular retraso.
"""

import logging
import threading
from collections import OrderedDict
from collections.abc import Callable
from enum import StrEnum
from typing import Protocol

from .analisis.preproceso import ImagenDanada
from .contratos import (
    Analisis,
    ErrorCamara,
    Fotograma,
    FuenteImagenes,
    Resultado,
    Seleccion,
)
from .monitor.proteccion import Nivel, Proteccion
from .monitor.ritmo import Retardo, Ritmo

registro = logging.getLogger(__name__)
ESPERA_RECONEXION_S = 1.0
FOTOGRAMAS_RECORDADOS = 120


class EstadoCamara(StrEnum):
    DETENIDA = "detenida"
    INICIANDO = "iniciando"
    ACTIVA = "activa"
    PAUSADA = "pausada"
    RECONECTANDO = "reconectando"
    ERROR = "error"


class EstadoModelo(StrEnum):
    SIN_CARGAR = "sin cargar"
    ACTIVO = "activo"
    ERROR = "error"


class ProcesadorImagenes(Protocol):
    def analizar(self, fotograma: Fotograma) -> Analisis: ...
    def cerrar(self) -> None: ...


class _Buzon:
    """Guarda solo el fotograma más reciente."""

    def __init__(self):
        self._hay = threading.Condition()
        self._fotograma: Fotograma | None = None
        self._cerrado = False

    def dejar(self, fotograma: Fotograma) -> None:
        with self._hay:
            self._fotograma = fotograma
            self._hay.notify()

    def tomar(self) -> Fotograma | None:
        """Espera un fotograma. Devuelve None cuando se cierra el buzón."""
        with self._hay:
            self._hay.wait_for(lambda: self._cerrado or self._fotograma is not None)
            fotograma, self._fotograma = self._fotograma, None
            return None if self._cerrado else fotograma

    def cerrar(self) -> None:
        with self._hay:
            self._cerrado = True
            self._hay.notify_all()


class _Sesion:
    """Lo que ocurre entre «iniciar» y «detener»."""

    def __init__(self, seleccion: Seleccion):
        self.seleccion = seleccion
        self.fin = threading.Event()
        self.pausa = False
        self.buzon = _Buzon()
        self.hilos: tuple[threading.Thread, ...] = ()


class Motor:
    def __init__(
        self,
        crear_fuente: Callable[[Seleccion], FuenteImagenes],
        crear_procesador: Callable[[], ProcesadorImagenes],
        proteccion: Proteccion,
    ):
        self._crear_fuente = crear_fuente
        self._crear_procesador = crear_procesador
        self._proteccion = proteccion
        self._ordenes = threading.Lock()  # una orden a la vez
        self._sesion: _Sesion | None = None
        self._oyentes: set[Callable[[], None]] = set()
        # Otros destinos para los fotogramas; no deben bloquear. Vacío salvo con POC_ROSTROS=si.
        self.consumidores: tuple[Callable[[Fotograma], None], ...] = ()
        self._reiniciar_datos()
        self.estado = EstadoCamara.DETENIDA
        self.mensaje = ""
        self.modelo = EstadoModelo.SIN_CARGAR

    def _reiniciar_datos(self) -> None:
        self.ultimo: Resultado | None = None
        self.capturados, self.procesados = Ritmo(), Ritmo()
        self.preproceso, self.inferencia, self.calculo = Retardo(), Retardo(), Retardo()
        self.rostro, self.retardo = Retardo(), Retardo()
        self._instantes: OrderedDict[int, float] = OrderedDict()

    # --- Avisos ---------------------------------------------------------------

    def suscribir(self, oyente: Callable[[], None]) -> None:
        """«oyente» se llama desde los hilos del motor y no debe bloquear."""
        self._oyentes.add(oyente)

    def desuscribir(self, oyente: Callable[[], None]) -> None:
        self._oyentes.discard(oyente)

    def _avisar(self) -> None:
        for oyente in tuple(self._oyentes):
            oyente()

    def _cambiar(self, estado: EstadoCamara, mensaje: str = "") -> None:
        self.estado, self.mensaje = estado, mensaje
        self._avisar()

    def _cambiar_modelo(self, estado: EstadoModelo) -> None:
        self.modelo = estado
        self._avisar()

    # --- Órdenes --------------------------------------------------------------

    @property
    def seleccion(self) -> Seleccion | None:
        return self._sesion.seleccion if self._sesion else None

    def iniciar(self, seleccion: Seleccion) -> None:
        with self._ordenes:
            self._terminar_sesion()
            self._reiniciar_datos()
            sesion = self._sesion = _Sesion(seleccion)
            self._cambiar(EstadoCamara.INICIANDO)
            sesion.hilos = tuple(
                threading.Thread(target=tarea, args=(sesion,), name=nombre, daemon=True)
                for nombre, tarea in (("camara", self._capturar), ("analisis", self._procesar))
            )
            for hilo in sesion.hilos:
                hilo.start()

    def pausar(self, pausa: bool) -> None:
        """La cámara sigue abierta, pero sus imágenes se descartan."""
        with self._ordenes:
            if self.estado not in (EstadoCamara.ACTIVA, EstadoCamara.PAUSADA):
                return
            self._sesion.pausa = pausa
            self._cambiar(EstadoCamara.PAUSADA if pausa else EstadoCamara.ACTIVA)

    def detener(self) -> None:
        """Al volver, la cámara y el modelo ya están liberados."""
        with self._ordenes:
            self._terminar_sesion()
            self._reiniciar_datos()
            self._cambiar(EstadoCamara.DETENIDA)

    def _terminar_sesion(self) -> None:
        if self._sesion is not None:
            self._sesion.fin.set()
            self._sesion.buzon.cerrar()
            for hilo in self._sesion.hilos:
                hilo.join()
            self._sesion = None

    # --- Hilo de la cámara ----------------------------------------------------

    def _capturar(self, sesion: _Sesion) -> None:
        funciono = False
        while not sesion.fin.is_set():
            fuente = self._crear_fuente(sesion.seleccion)
            try:
                fuente.abrir()
                self._recibir(fuente.leer(), sesion)
                funciono = True
                self._cambiar(EstadoCamara.PAUSADA if sesion.pausa else EstadoCamara.ACTIVA)
                while not sesion.fin.is_set():
                    self._recibir(fuente.leer(), sesion)
            except ErrorCamara as error:
                # Si nunca funcionó, insistir no sirve: es mejor explicarlo.
                if not funciono:
                    self._cambiar(EstadoCamara.ERROR, str(error))
                    return
                self._cambiar(EstadoCamara.RECONECTANDO, str(error))
            except Exception:  # noqa: BLE001 - el hilo debe informar, no morir en silencio
                registro.exception("Fallo inesperado en la cámara")
                self._cambiar(EstadoCamara.ERROR, "Fallo inesperado. Revisa el registro.")
                return
            finally:
                fuente.cerrar()
            sesion.fin.wait(ESPERA_RECONEXION_S)

    def _recibir(self, fotograma: Fotograma, sesion: _Sesion) -> None:
        self.capturados.marcar()
        nivel = self._proteccion.nivel
        if sesion.pausa or nivel is Nivel.PAUSA:
            return
        if nivel is Nivel.REDUCCION and fotograma.id % 2:
            return
        sesion.buzon.dejar(fotograma)
        for entregar in self.consumidores:
            entregar(fotograma)

    # --- Hilo del análisis ----------------------------------------------------

    def _procesar(self, sesion: _Sesion) -> None:
        """Si el modelo falla, el video continúa sin análisis en lugar de cortarse."""
        procesador = None
        try:
            procesador = self._crear_procesador()
            self._cambiar_modelo(EstadoModelo.ACTIVO)
        except Exception:  # noqa: BLE001 - cada modelo tiene sus propios errores
            registro.exception("No se pudo cargar el modelo")
            self._cambiar_modelo(EstadoModelo.ERROR)
        try:
            while (fotograma := sesion.buzon.tomar()) is not None:
                analisis = None
                if self.modelo is EstadoModelo.ACTIVO:
                    try:
                        analisis = procesador.analizar(fotograma)
                    except ImagenDanada:
                        continue
                    except Exception:  # noqa: BLE001
                        registro.exception("El modelo falló al analizar una imagen")
                        self._cambiar_modelo(EstadoModelo.ERROR)
                if not sesion.pausa:  # pudo pausarse durante el análisis
                    self._publicar(Resultado(fotograma, analisis))
        finally:
            if procesador is not None:
                procesador.cerrar()
            self._cambiar_modelo(EstadoModelo.SIN_CARGAR)

    def _publicar(self, resultado: Resultado) -> None:
        fotograma, analisis = resultado.fotograma, resultado.analisis
        self._instantes[fotograma.id] = fotograma.instante
        if len(self._instantes) > FOTOGRAMAS_RECORDADOS:
            self._instantes.popitem(last=False)
        if analisis:
            self.preproceso.anotar(analisis.preproceso_ms)
            self.inferencia.anotar(analisis.inferencia_ms)
            self.calculo.anotar(analisis.calculo_ms)
            if analisis.rostro_ms is not None:
                self.rostro.anotar(analisis.rostro_ms)
        self.ultimo = resultado
        self.procesados.marcar()
        self._avisar()

    def anotar_mostrado(self, id_fotograma: int, ahora: float) -> None:
        """El navegador confirma que dibujó un fotograma: permite medir el retardo."""
        instante = self._instantes.get(id_fotograma)
        if instante is not None:
            self.retardo.anotar((ahora - instante) * 1000)
