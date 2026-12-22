"""El puente entre el navegador y «vision», con servidores WebSocket reales."""

import threading
import time

import pytest
import uvicorn
from django.test import override_settings
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect
from websockets.sync.server import serve

from configuracion.asgi import application
from panel.puente import ORIGEN_INTERNO

pytestmark = pytest.mark.django_db(transaction=True)
IMAGEN = bytes(range(256)) * 2000  # 512 KB: más que un fotograma de la cámara


@pytest.fixture
def web():
    servidor = uvicorn.Server(
        uvicorn.Config(application, host="127.0.0.1", port=0, lifespan="off", log_level="error")
    )
    hilo = threading.Thread(target=servidor.run, daemon=True)
    hilo.start()
    while not servidor.started:
        time.sleep(0.01)
    yield f"127.0.0.1:{servidor.servers[0].sockets[0].getsockname()[1]}"
    servidor.should_exit = True
    hilo.join(5)


@pytest.fixture
def vision():
    """Devuelve lo que recibe; «imagen» y «adios» provocan una imagen y un cierre."""
    cerradas = threading.Event()

    def atender(ws):
        try:
            for mensaje in ws:
                if mensaje == "adios":
                    return
                ws.send(IMAGEN if mensaje == "imagen" else mensaje)
        finally:
            cerradas.set()

    with serve(atender, "127.0.0.1", 0, origins=[ORIGEN_INTERNO]) as servidor:
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{servidor.socket.getsockname()[1]}"
        with override_settings(URL_VISION=url):
            yield cerradas
        servidor.shutdown()


def navegador(web, ruta="/ws", origen=None):
    return connect(f"ws://{web}{ruta}", origin=origen or f"http://{web}", max_size=None)


def test_textos_e_imagenes_pasan_intactos(web, vision):
    with navegador(web) as ws:
        ws.send('{"orden": "ñ"}')
        assert ws.recv(5) == '{"orden": "ñ"}'
        ws.send("imagen")
        assert ws.recv(5) == IMAGEN


def test_al_irse_el_navegador_se_corta_con_vision(web, vision):
    """Si no, la cámara quedaría encendida."""
    with navegador(web) as ws:
        ws.send("hola")
        ws.recv(5)
    assert vision.wait(3)


def test_si_vision_cierra_el_navegador_se_entera(web, vision):
    with navegador(web) as ws:
        ws.send("adios")
        with pytest.raises(ConnectionClosed):
            ws.recv(5)


@override_settings(URL_VISION="http://127.0.0.1:1")
def test_sin_vision_se_rechaza_sin_romper_la_interfaz(web):
    with pytest.raises(InvalidStatus), navegador(web):
        pass


@pytest.mark.parametrize("cambios", [{"origen": "https://malicioso.example"}, {"ruta": "/otra"}])
def test_conexiones_no_permitidas(web, vision, cambios):
    with pytest.raises(InvalidStatus) as error, navegador(web, **cambios):
        pass
    assert error.value.response.status_code == 403
