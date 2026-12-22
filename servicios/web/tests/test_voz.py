"""Síntesis de voz a través de un servidor que imita a Piper."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from django.test import Client, override_settings
from test_interprete import mano

from panel import preferencias, servicios
from panel.interprete import narrar_manos
from panel.preferencias import FRASE_DE_PRUEBA, VOCES

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("manos", "esperado"),
    [
        ([mano("DEEED")], "He detectado una mano derecha con tres dedos extendidos."),
        ([mano("DDEDD")], "He detectado una mano derecha con un dedo extendido."),
        ([mano("DDDDD")], "He detectado una mano derecha sin ningún dedo extendido."),
        ([mano("IIIII")], "He detectado una mano derecha, pero no distingo sus dedos."),
        (
            [mano("IEEDD")],
            (
                "He detectado una mano derecha con dos dedos extendidos. "
                "Algún dedo no se distingue bien."
            ),
        ),
        (
            [mano("DDDDD", "izquierda", id=2), mano("EEEEE")],
            (
                "He detectado dos manos: en la derecha, cinco dedos extendidos y "
                "en la izquierda, ningún dedo extendido."
            ),
        ),
        ([], "No veo ninguna mano."),
    ],
)
def test_frase_corta(manos, esperado):
    assert narrar_manos(manos) == esperado


@pytest.fixture
def piper():
    recibidos = []

    class Piper(BaseHTTPRequestHandler):
        def do_POST(self):
            recibidos.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"RIFF")

        def log_message(self, *_):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Piper)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    servicios._sintetizar.cache_clear()
    with override_settings(URL_VOZ=f"http://127.0.0.1:{servidor.server_port}"):
        yield recibidos
    servidor.shutdown()
    servidor.server_close()
    servicios._sintetizar.cache_clear()


def pedir(datos):
    cliente = Client(headers={"host": "127.0.0.1"})
    return cliente.post("/api/voz", json.dumps(datos), content_type="application/json")


def test_devuelve_audio_y_recuerda_las_frases_repetidas(piper):
    for _ in range(3):
        r = pedir({"texto": " Hola. ", "voz": "sharvard-f", "velocidad": 2})
        assert (r.status_code, r["Content-Type"], r.content) == (200, "audio/wav", b"RIFF")
    assert piper == [
        {"text": "Hola.", "voice": "es_ES-sharvard-medium", "speaker_id": 1, "length_scale": 0.5}
    ]


def test_sin_indicar_voz_usa_la_configurada(piper):
    pedir({"texto": "Uno."})
    preferencias.guardar("voz", {"id": "daniela", "velocidad": 0.8})
    pedir({"texto": "Dos."})
    assert [(p["voice"], p["length_scale"]) for p in piper] == [
        ("es_MX-ald-medium", 1.0),
        ("es_AR-daniela-high", 1.25),
    ]


def test_hay_varias_voces_y_la_frase_es_la_que_pidio_el_autor():
    assert len({(v.archivo, v.locutor) for v in VOCES.values()}) == len(VOCES) >= 3
    esperada = "Antonio, no me cambies la voz, por favor... elige la mía"
    assert esperada == FRASE_DE_PRUEBA


@pytest.mark.parametrize(
    "datos",
    [
        {"texto": ""},
        {"texto": "  "},
        {"texto": "a" * 801},
        {"texto": 5},
        {},
        {"texto": "Hola.", "voz": "../../otra"},
        {"texto": "Hola.", "voz": "es_MX-ald-medium"},
        {"texto": "Hola.", "voz": None},
        {"texto": "Hola.", "velocidad": 5},
        {"texto": "Hola.", "velocidad": "1"},
    ],
)
def test_peticiones_invalidas_no_llegan_a_piper(piper, datos):
    assert pedir(datos).status_code == 400
    assert piper == []


def test_sin_piper_se_avisa_y_se_recupera_despues(piper):
    with override_settings(URL_VOZ="http://127.0.0.1:1"):
        r = pedir({"texto": "Hola."})
    assert r.status_code == 503
    assert "El texto sigue funcionando" in r.json()["error"]
    assert pedir({"texto": "Hola."}).status_code == 200
