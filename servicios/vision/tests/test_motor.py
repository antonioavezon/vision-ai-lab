import itertools

import pytest
from conftest import SELECCION, esperar

from vision_app import motor as modulo
from vision_app.contratos import Seleccion
from vision_app.monitor.proteccion import Nivel, Proteccion
from vision_app.motor import EstadoCamara, EstadoModelo, Motor


@pytest.fixture
def proteccion():
    return Proteccion()


@pytest.fixture
def motor(camara, procesador, proteccion, monkeypatch):
    monkeypatch.setattr(modulo, "ESPERA_RECONEXION_S", 0.02)
    m = Motor(camara, procesador, proteccion)
    yield m
    m.detener()


def iniciar(motor):
    motor.iniciar(SELECCION)
    esperar(lambda: motor.estado is EstadoCamara.ACTIVA)


def avanza(motor):
    """Indica si siguen llegando fotogramas nuevos."""
    anterior = motor.ultimo
    try:
        esperar(lambda: motor.ultimo is not anterior, 0.15)
    except AssertionError:
        return False
    return True


def test_iniciar_y_detener_liberan_la_camara(motor, camara):
    iniciar(motor)
    assert avanza(motor)
    assert camara.abiertas == 1
    motor.detener()
    assert camara.abiertas == 0
    assert motor.estado is EstadoCamara.DETENIDA
    assert motor.ultimo is None  # no queda ninguna imagen en memoria


def test_pausar_y_reanudar(motor, camara):
    iniciar(motor)
    motor.pausar(True)
    assert motor.estado is EstadoCamara.PAUSADA
    avanza(motor)  # deja pasar el que estuviera en curso
    assert not avanza(motor)
    motor.pausar(False)
    assert avanza(motor)


def test_cambiar_de_resolucion_nunca_abre_la_camara_dos_veces(motor, camara):
    iniciar(motor)
    for ancho, alto in [(640, 480), (1280, 720), (640, 360)]:
        motor.iniciar(Seleccion("/dev/video0", ancho, alto))
    esperar(lambda: motor.ultimo is not None)
    assert (motor.ultimo.fotograma.ancho, motor.ultimo.fotograma.alto) == (640, 360)
    assert camara.maximo_abiertas == 1


def test_camara_ocupada_explica_el_error_y_no_insiste(motor, camara):
    camara.falla_al_abrir = True
    motor.iniciar(SELECCION)
    esperar(lambda: motor.estado is EstadoCamara.ERROR)
    assert motor.mensaje == "ocupada"
    camara.falla_al_abrir = False
    iniciar(motor)  # el usuario puede volver a intentarlo


def test_desconexion_y_recuperacion(motor, camara):
    iniciar(motor)
    camara.falla_al_leer.set()
    esperar(lambda: motor.estado is EstadoCamara.RECONECTANDO)
    assert motor.mensaje == "desconectada"
    esperar(lambda: camara.abiertas == 0)
    camara.falla_al_leer.clear()
    esperar(lambda: motor.estado is EstadoCamara.ACTIVA)
    assert avanza(motor)


def test_detener_mientras_reconecta(motor, camara):
    iniciar(motor)
    camara.falla_al_leer.set()
    esperar(lambda: motor.estado is EstadoCamara.RECONECTANDO)
    motor.detener()
    assert motor.estado is EstadoCamara.DETENIDA
    assert camara.abiertas == 0


def test_un_fallo_inesperado_no_deja_la_camara_abierta(motor, camara, monkeypatch):
    iniciar(motor)
    monkeypatch.setattr(motor, "_recibir", lambda *_: 1 / 0)
    esperar(lambda: motor.estado is EstadoCamara.ERROR)
    esperar(lambda: camara.abiertas == 0)


def test_la_proteccion_termica_detiene_el_procesamiento(motor, proteccion):
    iniciar(motor)
    proteccion.nivel = Nivel.PAUSA
    avanza(motor)
    assert not avanza(motor)
    proteccion.nivel = Nivel.NORMAL
    assert avanza(motor)


def test_la_reduccion_procesa_uno_de_cada_dos(motor, proteccion):
    proteccion.nivel = Nivel.REDUCCION
    iniciar(motor)
    esperar(lambda: motor.ultimo is not None)  # el primero puede ser de los omitidos
    vistos = set()
    esperar(lambda: vistos.add(motor.ultimo.fotograma.id) or len(vistos) >= 10)
    assert all(i % 2 == 0 for i in vistos)


def test_retardo_solo_cuenta_fotogramas_conocidos(motor):
    iniciar(motor)
    esperar(lambda: motor.ultimo is not None)
    f = motor.ultimo.fotograma
    motor.anotar_mostrado(999_999, f.instante + 5)
    assert motor.retardo.mediana_ms() is None
    motor.anotar_mostrado(f.id, f.instante + 0.02)
    assert motor.retardo.mediana_ms() == 20.0


def test_detener_libera_el_modelo(motor, procesador):
    iniciar(motor)
    esperar(lambda: motor.modelo is EstadoModelo.ACTIVO)
    motor.detener()
    assert procesador.abiertos == 0
    assert motor.modelo is EstadoModelo.SIN_CARGAR


def test_un_modelo_lento_se_salta_fotogramas(motor, procesador):
    procesador.demora = 0.05  # diez veces más lento que la cámara falsa
    iniciar(motor)
    ids = []
    motor.suscribir(lambda: motor.ultimo and ids.append(motor.ultimo.fotograma.id))
    esperar(lambda: len(set(ids)) >= 4)
    unicos = sorted(set(ids))
    assert all(b - a >= 5 for a, b in itertools.pairwise(unicos))


@pytest.mark.parametrize("fallo", ["falla_al_crear", "falla_al_analizar"])
def test_si_el_modelo_falla_el_video_continua_sin_analisis(motor, procesador, fallo):
    setattr(procesador, fallo, True)
    iniciar(motor)
    esperar(lambda: motor.modelo is EstadoModelo.ERROR)
    assert avanza(motor)
    assert avanza(motor)
    assert motor.ultimo.analisis is None
    motor.detener()
    assert procesador.abiertos == 0
