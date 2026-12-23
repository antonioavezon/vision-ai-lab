import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from django.test import Client, override_settings

from panel.autor import AUTOR
from panel.etapas import APRENDIZAJE, ETAPAS, POR_TEMA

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


def test_como_funciona_reune_servicios_etapas_y_aprendizaje():
    respuesta = cliente.get("/como-funciona/")
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert '<html lang="es">' in html
    assert 'id="servicios"' in html
    assert all(p.nombre in html for p in APRENDIZAJE)
    assert html.count("<br><small>") == 5  # las redes neuronales
    assert html.count(">9</a>") == 2  # la calibración de cada tema


@pytest.mark.parametrize(
    ("antigua", "nueva"),
    [
        ("/recorrido/", "/como-funciona/"),
        ("/entrenamiento/calibracion/", "/como-funciona/calibracion/manos/"),
        ("/entrenamiento/calibracion/cara/", "/como-funciona/calibracion/cara/"),
    ],
)
def test_las_direcciones_antiguas_siguen_sirviendo(antigua, nueva):
    r = cliente.get(antigua)
    assert (r.status_code, r["Location"]) == (302, nueva)
    assert cliente.get(nueva).status_code == 200


def test_las_manos_y_la_cara_tienen_las_mismas_etapas():
    assert [e.numero for e in POR_TEMA["manos"]] == [*range(1, 9), 10]
    assert [e.numero for e in POR_TEMA["cara"]] == [*range(1, 9), 10]
    for etapas in POR_TEMA.values():
        # La 10 entrena un clasificador propio: no tiene ficha de Google.
        assert [e.numero for e in etapas if e.origen == "IA" and not e.red] == [10]
        assert not any(e.red for e in etapas if e.origen != "IA")


def test_los_origenes_son_los_rotulos_acordados():
    origenes = {o for e in ETAPAS for o in (e.origen, e.ademas) if o}
    assert origenes == {"Cámara", "IA", "Cálculo", "Interpretación"}


def test_las_lecciones_responden_las_preguntas_y_ofrecen_los_tres_niveles():
    html = cliente.get("/como-funciona/").content.decode()
    lecciones = [e.leccion for e in ETAPAS if e.leccion]
    assert lecciones
    for leccion in lecciones:
        assert all(texto for _, texto in leccion.preguntas)
        assert leccion.guia and leccion.tecnica and leccion.formulas and leccion.codigo
        # Un paso largo sonaría partido y no coincidiría con lo que se señala.
        assert all(len(e.texto) <= 400 and e.senal for e in leccion.guia)
    assert html.count('class="guia"') == len(lecciones)


def test_los_enlaces_entre_etapas_llevan_a_una_que_existe():
    html = cliente.get("/como-funciona/").content.decode()
    enlaces = [x for e in ETAPAS for x in e.enlaces]
    assert enlaces
    for x in enlaces:
        assert x.numero in [e.numero for e in POR_TEMA[x.tema]]
        assert f'href="#{x.ancla}"' in html


def test_el_codigo_no_responde_si_vision_no_esta():
    with override_settings(URL_VISION="http://127.0.0.1:1"):
        assert cliente.get("/api/codigo/angulo").status_code == 503


def test_como_funciona_solo_muestra_la_primera_etapa():
    html = cliente.get("/como-funciona/").content.decode()
    secciones = re.findall(r'<section class="etapa"[^>]*>', html)
    assert len(secciones) == 14  # cuatro comunes y cinco de cada tema
    assert [i for i, s in enumerate(secciones) if "hidden" not in s] == [0]


@pytest.mark.parametrize(
    "ruta",
    [
        "/",
        "/entrenamiento/",
        "/como-funciona/",
        "/como-funciona/calibracion/manos/",
        "/como-funciona/calibracion/cara/",
        "/acerca/",
        "/consulta/",
        "/configurar/",
    ],
)
def test_ningun_identificador_se_repite(ruta):
    """Las páginas comparten bloques; un identificador repetido rompería la interfaz."""
    ids = re.findall(r'\bid="([^"]+)"', cliente.get(ruta).content.decode())
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    ("ruta", "menu"),
    [
        ("/", "Cámara"),
        ("/como-funciona/", "Cómo funciona"),
        ("/como-funciona/calibracion/cara/", "Cómo funciona"),
        ("/entrenamiento/", "Entrenamiento"),
        ("/acerca/", "Acerca de"),
    ],
)
def test_el_menu_indica_la_seccion(ruta, menu):
    html = cliente.get(ruta).content.decode()
    assert re.findall(r'aria-current="page">([^<]+)<', html) == [menu]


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


def test_una_pagina_abierta_puede_saber_que_la_aplicacion_se_reinicio():
    en_marcha = cliente.get("/health").json()["inicio"]
    for ruta in ("/", "/consulta/", "/entrar/"):
        html = cliente.get(ruta).content.decode()
        assert f'<meta name="inicio" content="{en_marcha}">' in html
        assert "panel/al_dia.js" in html
    with override_settings(INICIO="otro"):  # otro arranque
        assert cliente.get("/health").json()["inicio"] != en_marcha


def test_el_navegador_no_guarda_codigo_antiguo():
    assert "max-age=0" in cliente.get("/static/panel/visor.js")["Cache-Control"]
