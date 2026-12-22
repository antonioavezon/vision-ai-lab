"""Enciende el análisis del rostro solo cuando se pide.

Normalmente está apagado: así no se analiza la cara de nadie sin que lo haya pedido, y no
se gasta CPU. Se enciende de dos formas:
  - observar(): durante un instante, para responder una pregunta;
  - mostrar(): mientras alguna página quiera ver el recuadro sobre la imagen.
"""

import threading

from ..contratos import Rostro

IMAGENES = 24  # algo menos de un segundo a 30 FPS


class RostroNoDisponible(Exception):
    pass


class ModoRostro:
    def __init__(self):
        self._mostrando: set[object] = set()  # páginas que quieren ver el recuadro
        self._cambio = threading.Condition()
        self._muestras: list[Rostro | None] | None = None  # None: nadie está observando
        self._turno = threading.Lock()  # una observación a la vez
        self._fallido = False

    @property
    def activo(self) -> bool:
        return not self._fallido and (bool(self._mostrando) or self._muestras is not None)

    def mostrar(self, pagina: object, si: bool) -> None:
        """Cada página decide por sí misma: que una lo oculte no afecta a las demás."""
        if si:
            self._mostrando.add(pagina)
        else:
            self._mostrando.discard(pagina)

    def anotar(self, rostro: Rostro | None) -> None:
        """Lo llama el hilo de análisis con cada imagen, haya rostro o no."""
        with self._cambio:
            if self._muestras is not None:
                self._muestras.append(rostro)
                self._cambio.notify_all()

    def marcar_fallido(self, fallido: bool) -> None:
        """Si el modelo falla, se deja de usar hasta que la cámara vuelva a encenderse."""
        with self._cambio:
            self._fallido = fallido
            self._cambio.notify_all()

    def observar(self, espera_s: float, imagenes: int = IMAGENES) -> list[Rostro | None]:
        """Reúne varias imágenes seguidas. Devuelve menos si no llegan a tiempo."""
        with self._turno, self._cambio:
            self._muestras = []
            try:
                self._cambio.wait_for(
                    lambda: self._fallido or len(self._muestras) >= imagenes, espera_s
                )
                if self._fallido:
                    raise RostroNoDisponible
                return self._muestras
            finally:
                self._muestras = None
