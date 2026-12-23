"""Redacción en español a partir de resultados conocidos."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from django.test import Client, override_settings

from panel.interprete import interpretar

DEDOS = ("pulgar", "índice", "medio", "anular", "meñique")
LETRAS = {"E": "extendido", "D": "doblado", "P": "parcialmente doblado", "I": "indeterminado"}


def mano(estados, lado="derecha", id=1):
    dedos = {d: {"estado": LETRAS[e]} for d, e in zip(DEDOS, estados, strict=True)}
    return {"id": id, "lado": lado, "dedos": dedos}


def respuesta(manos, camara="activa"):
    return {"camara": camara, "modelo": "activo", "resultado": {"id": 7, "manos": manos}}


def texto(*manos):
    return " ".join(f.texto for f in interpretar(respuesta(list(manos))))


@pytest.mark.parametrize(
    ("estados", "esperado"),
    [
        (  # el ejemplo del encargo
            "DEEED",
            (
                "Se ha detectado una mano derecha. Los dedos índice, medio y anular están extendidos. "
                "El pulgar y el meñique están doblados. El resultado indica tres dedos extendidos."
            ),
        ),
        (
            "DDDDD",
            (
                "Se ha detectado una mano derecha. Los cinco dedos están doblados. "
                "No hay ningún dedo extendido."
            ),
        ),
        (
            "EEEEE",
            (
                "Se ha detectado una mano derecha. Los cinco dedos están extendidos. "
                "El resultado indica cinco dedos extendidos."
            ),
        ),
        (
            "IEPDD",
            (
                "Se ha detectado una mano derecha. El índice está extendido. "
                "El dedo medio está parcialmente doblado. El anular y el meñique están doblados. "
                "No se puede determinar el estado del pulgar. El resultado indica un dedo extendido."
            ),
        ),
    ],
)
def test_una_mano(estados, esperado):
    assert texto(mano(estados)) == esperado


def test_dos_manos_en_orden_de_aparicion():
    t = texto(mano("DEDDD", "izquierda", id=2), mano("EEEEE", "derecha", id=1))
    assert t == (
        "Se han detectado dos manos, la derecha y la izquierda. "
        "En la derecha, los cinco dedos están extendidos. "
        "En la izquierda, el índice está extendido. "
        "Los dedos pulgar, medio, anular y meñique están doblados. "
        "Entre ambas suman seis dedos extendidos."
    )


def test_dos_manos_del_mismo_lado():
    t = texto(mano("IIIII", id=1), mano("DDDDD", id=2))
    assert "dos manos, y ambas parecen derechas" in t
    assert "En la primera, no se puede determinar el estado de los cinco dedos." in t
    assert "En la segunda, los cinco dedos están doblados." in t
    assert t.endswith("No hay ningún dedo extendido.")


@pytest.mark.parametrize(
    ("datos", "esperado"),
    [
        (respuesta([]), "No se detecta ninguna mano."),
        (respuesta(None), "La imagen no se ha analizado: el modelo no está disponible."),
        ({"camara": "detenida", "resultado": None}, "La cámara está apagada."),
        ({"camara": "activa", "resultado": None}, "Todavía no hay imágenes."),
    ],
)
def test_sin_datos_no_inventa(datos, esperado):
    (frase,) = interpretar(datos)
    assert frase.texto == esperado


def test_cada_frase_dice_si_es_ia_interpretacion_o_calculo():
    assert [f.origen for f in interpretar(respuesta([mano("DEEDD")]))] == [
        "IA",
        "Interpretación",  # los límites los eligieron personas
        "Interpretación",
        "Cálculo",
    ]


def test_api_con_un_servicio_real():
    cuerpo = json.dumps(respuesta([mano("DEEDD")])).encode()

    class Vision(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *_):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Vision)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    cliente = Client(headers={"host": "127.0.0.1"})
    with override_settings(URL_VISION=f"http://127.0.0.1:{servidor.server_port}"):
        datos = cliente.get("/api/interpretacion").json()
    servidor.shutdown()
    servidor.server_close()
    assert datos["fotograma"] == 7
    assert datos["texto"].endswith("El resultado indica dos dedos extendidos.")

    with override_settings(URL_VISION="http://127.0.0.1:1"):
        assert cliente.get("/api/interpretacion").status_code == 503
