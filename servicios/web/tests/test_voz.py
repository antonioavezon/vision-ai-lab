"""Síntesis de voz a través de un servidor que imita a Piper."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from django.test import Client, override_settings
from test_interprete import mano

from panel import servicios
from panel.interprete import narrar


@pytest.mark.parametrize(
    ("manos", "esperado"),
    [
        ([mano("DEEED")], "He detectado una mano derecha con tres dedos extendidos."),
        ([mano("DDEDD")], "He detectado una mano derecha con un dedo extendido."),
        ([mano("DDDDD")], "He detectado una mano derecha sin ningún dedo extendido."),
        ([mano("IIIII")], "He detectado una mano derecha, pero no distingo sus dedos."),
        (
            [mano("IEEDD")],
            ("He detectado una mano derecha con dos dedos extendidos. "
            "Algún dedo no se distingue bien."),
        ),
        (
            [mano("DDDDD", "izquierda", id=2), mano("EEEEE")],
            ("He detectado dos manos: en la derecha, cinco dedos extendidos y "
            "en la izquierda, ningún dedo extendido."),
        ),
        ([], "No veo ninguna mano."),
    ],
)
def test_frase_corta(manos, esperado):
    assert narrar(manos) == esperado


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
        r = pedir({"texto": " Hola. ", "voz": "es_ES-davefx-medium"})
        assert (r.status_code, r["Content-Type"], r.content) == (200, "audio/wav", b"RIFF")
    assert piper == [{"text": "Hola.", "voice": "es_ES-davefx-medium"}]


def test_sin_elegir_voz_usa_la_inicial(piper):
    pedir({"texto": "Hola."})
    assert piper[0]["voice"] == "es_MX-ald-medium"


@pytest.mark.parametrize(
    "datos",
    [
        {"texto": ""},
        {"texto": "  "},
        {"texto": "a" * 801},
        {"texto": 5},
        {},
        {"texto": "Hola.", "voz": "../../otra"},
        {"texto": "Hola.", "voz": "en_US-lessac-medium"},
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
