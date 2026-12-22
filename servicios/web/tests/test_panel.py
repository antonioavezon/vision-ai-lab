import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.test import Client, override_settings

from panel.autor import AUTOR
from panel.etapas import APRENDIZAJE, POR_TEMA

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


def test_recorrido_con_las_etapas_de_ambos_y_como_se_entrenaron():
    respuesta = cliente.get("/recorrido/")
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert '<html lang="es">' in html
    for clave in ("manos", "cara"):
        assert html.count(f' de {clave}"') == 9  # ocho etapas y la calibración
    assert all(p.nombre in html for p in APRENDIZAJE)
    assert html.count("<br><small>") == 5  # las redes neuronales


def test_las_manos_y_la_cara_tienen_las_mismas_etapas():
    assert [e.numero for e in POR_TEMA["manos"]] == list(range(1, 9))
    assert [e.numero for e in POR_TEMA["cara"]] == list(range(1, 9))
    for etapas in POR_TEMA.values():
        assert all(e.red for e in etapas if e.origen == "IA")
        assert not any(e.red for e in etapas if e.origen != "IA")


def test_entrenamiento_solo_muestra_la_primera_etapa():
    html = cliente.get("/entrenamiento/").content.decode()
    secciones = re.findall(r'<section class="etapa"[^>]*>', html)
    assert len(secciones) == 13  # tres comunes y cinco de cada tema
    assert [i for i, s in enumerate(secciones) if "hidden" not in s] == [0]


@pytest.mark.parametrize(
    "ruta",
    [
        "/",
        "/entrenamiento/",
        "/entrenamiento/calibracion/",
        "/entrenamiento/calibracion/cara/",
        "/consulta/",
        "/configurar/",
    ],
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
