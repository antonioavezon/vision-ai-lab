import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.test import Client, override_settings

from panel.autor import AUTOR

pytestmark = pytest.mark.django_db
cliente = Client(headers={"host": "127.0.0.1"})


@pytest.fixture
def servidor():
    """Crea servidores HTTP reales con un código y una demora determinados."""
    abiertos = []

    def crear(codigo=200, demora=0):
        class Respuesta(BaseHTTPRequestHandler):
            def do_GET(self):
                time.sleep(demora)
                self.send_response(codigo)
                self.end_headers()

            def log_message(self, *_):
                pass

        s = ThreadingHTTPServer(("127.0.0.1", 0), Respuesta)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        abiertos.append(s)
        return f"http://127.0.0.1:{s.server_port}"

    yield crear
    for s in abiertos:
        s.shutdown()
        s.server_close()


def activos():
    return {s["nombre"]: s["activo"] for s in cliente.get("/api/estado").json()["servicios"]}


def test_la_camara_es_la_pantalla_principal():
    html = cliente.get("/").content.decode()
    assert 'id="imagen"' in html
    assert html.count('aria-current="page"') == 1


def test_recorrido_en_espanol_con_las_ocho_etapas():
    respuesta = cliente.get("/recorrido/")
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert '<html lang="es">' in html
    assert html.count("<h3>") == 8


def test_entrenamiento_tiene_las_ocho_etapas_y_solo_muestra_la_primera():
    html = cliente.get("/entrenamiento/").content.decode()
    assert html.count('<section class="etapa"') == 8
    assert html.count('aria-labelledby="t-etapa-') == 8
    assert html.count('class="etapa" id="etapa-1" aria-labelledby="t-etapa-1">') == 1


@pytest.mark.parametrize(
    "ruta", ["/", "/entrenamiento/", "/entrenamiento/calibracion/", "/consulta/", "/configurar/"]
)
def test_ningun_identificador_se_repite(ruta):
    """Las páginas comparten bloques; un identificador repetido rompería la interfaz."""
    ids = re.findall(r'\bid="([^"]+)"', cliente.get(ruta).content.decode())
    assert len(ids) == len(set(ids))


def test_acerca_de_presenta_al_autor():
    html = cliente.get("/acerca/").content.decode()
    assert f"<b>{AUTOR.nombre}</b>, {AUTOR.descripcion}" in html


def test_estado_distingue_activo_y_caido(servidor):
    with override_settings(URL_VISION=servidor(), URL_VOZ="http://127.0.0.1:1"):
        assert activos() == {"vision": True, "voz": False}


def test_un_error_http_no_cuenta_como_activo(servidor):
    with override_settings(URL_VISION=servidor(500), URL_VOZ=servidor()):
        assert activos() == {"vision": False, "voz": True}


def test_un_servicio_colgado_no_bloquea_la_interfaz(servidor):
    lento = servidor(demora=4)
    inicio = time.perf_counter()
    with override_settings(URL_VISION=lento, URL_VOZ=lento):
        assert activos() == {"vision": False, "voz": False}
    assert time.perf_counter() - inicio < 2.5


def test_rechaza_un_dominio_ajeno():
    assert cliente.get("/health", headers={"host": "malicioso.example"}).status_code == 400


def test_el_navegador_solo_puede_cargar_recursos_propios():
    politica = cliente.get("/").headers["Content-Security-Policy"]
    assert "default-src 'self'" in politica
