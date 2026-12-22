"""Cámara falsa para las pruebas. La aplicación nunca la usa."""

import itertools
import threading
import time

import pytest

from vision_app.contratos import Analisis, ErrorCamara, Fotograma, Seleccion

SELECCION = Seleccion("/dev/video0", 1280, 720)


class CamaraFalsa:
    """Registra aperturas y cierres, y falla cuando la prueba lo pide."""

    def __init__(self):
        self.abiertas = 0
        self.maximo_abiertas = 0
        self.falla_al_abrir = False
        self.falla_al_leer = threading.Event()
        self._ids = itertools.count(1)

    def __call__(self, seleccion):
        self.seleccion = seleccion
        return _Fuente(self)


class _Fuente:
    def __init__(self, camara):
        self._c = camara
        self._abierta = False

    def abrir(self):
        if self._c.falla_al_abrir:
            raise ErrorCamara("ocupada")
        self._abierta = True
        self._c.abiertas += 1
        self._c.maximo_abiertas = max(self._c.maximo_abiertas, self._c.abiertas)

    def leer(self):
        time.sleep(0.005)
        if self._c.falla_al_leer.is_set():
            raise ErrorCamara("desconectada")
        s = self._c.seleccion
        return Fotograma(next(self._c._ids), time.monotonic(), b"\xff\xd8jpeg", s.ancho, s.alto)

    def cerrar(self):
        if self._abierta:
            self._abierta = False
            self._c.abiertas -= 1


class ProcesadorFalso:
    """Devuelve las manos que indique la prueba y registra su cierre."""

    def __init__(self):
        self.manos = ()
        self.demora = 0
        self.falla_al_crear = False
        self.falla_al_analizar = False
        self.abiertos = 0

    def __call__(self):
        if self.falla_al_crear:
            raise RuntimeError("no se pudo cargar")
        self.abiertos += 1
        return self

    def analizar(self, fotograma):
        time.sleep(self.demora)
        if self.falla_al_analizar:
            raise RuntimeError("falló")
        return Analisis(self.manos, 1.0, 2.0, 0.1)

    def cerrar(self):
        self.abiertos -= 1


@pytest.fixture
def procesador():
    return ProcesadorFalso()


@pytest.fixture
def camara():
    return CamaraFalsa()


def esperar(condicion, segundos=3):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if condicion():
            return
        time.sleep(0.005)
    raise AssertionError("La condición no se cumplió a tiempo")
