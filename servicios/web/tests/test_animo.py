"""«¿Cómo me siento?»: redacción de la respuesta y cara seria de referencia."""

import re
from pathlib import Path

import pytest
from django.test import Client

from panel import animo, temas
from panel.models import Preferencia
from panel.servicios import ErrorVision
from panel.temas import CARA

pytestmark = pytest.mark.django_db
GESTOS = dict.fromkeys(CARA.GESTOS, 0.1)


class Lista(list):
    aplicadas: list


@pytest.fixture
def cliente():
    return Client(headers={"host": "127.0.0.1"})


@pytest.fixture
def ver(monkeypatch):
    """Fija la expresión que «vision» dice ver y anota con qué referencia se le pidió."""
    pedidas, aplicadas = Lista(), []
    pedidas.aplicadas = aplicadas

    def fijar(expresion, gestos=GESTOS, giro=0.1):
        def leer(base, solo_reglas=False):
            pedidas.append(base)
            if isinstance(expresion, Exception):
                raise expresion
            return {"expresion": expresion, "motivo": "Porque sí.", "gestos": gestos, "giro": giro}

        monkeypatch.setattr(animo, "leer_expresion", leer)
        monkeypatch.setattr(temas, "aplicar_criterio_cara", lambda _, base: aplicadas.append(base))
        return pedidas

    return fijar


@pytest.mark.parametrize(
    ("expresion", "texto"),
    [
        ("feliz", "Te ves feliz."),
        ("triste", "Te ves triste."),
        ("serio", "Te ves serio."),
        ("no visible", "No puedo verte, mírame a la cámara."),
        ("de lado", "Te veo de lado, mírame a la cámara."),
    ],
)
def test_respuestas_pedidas(cliente, ver, expresion, texto):
    ver(expresion)
    assert cliente.post("/api/animo").json()["texto"] == texto


def test_muestra_los_gestos_en_que_se_basa(cliente, ver):
    ver("serio")
    gestos = cliente.post("/api/animo").json()["gestos"]
    assert gestos[0] == {"nombre": "Sonrisa", "valor": 0.1, "serio": None}
    assert len(gestos) == len(CARA.GESTOS)


def test_la_cara_seria_se_usa_para_comparar_y_se_puede_borrar(cliente, ver):
    pedidas = ver("serio")
    assert '"cara_seria": false' in cliente.get("/").content.decode()
    assert cliente.post("/api/animo/cara-seria").json() == {"guardada": True}
    assert '"cara_seria": true' in cliente.get("/consulta/").content.decode()
    assert cliente.post("/api/animo").json()["gestos"][0]["serio"] == 0.1
    assert pedidas == [None, GESTOS]  # la referencia nueva no se compara con la anterior
    assert cliente.delete("/api/animo/cara-seria").json() == {"guardada": False}
    assert not Preferencia.objects.exists()
    assert pedidas.aplicadas == [GESTOS, None]  # la cámara en vivo se entera al momento


@pytest.mark.parametrize("expresion", ["feliz", "no visible", "de lado", "ojos cerrados"])
def test_solo_se_guarda_una_cara_seria(cliente, ver, expresion):
    ver(expresion, GESTOS if expresion in animo.NO_SON_SERIAS else {})
    r = cliente.post("/api/animo/cara-seria")
    assert r.status_code == 409
    assert r.json()["error"].startswith(animo.EXPRESIONES[expresion])
    assert not Preferencia.objects.exists()


def test_la_cara_seria_debe_guardarse_de_frente(cliente, ver):
    ver("serio", giro=0.8)
    r = cliente.post("/api/animo/cara-seria")
    assert (r.status_code, "Mira de frente" in r.json()["error"]) == (409, True)
    assert not Preferencia.objects.exists()


def test_si_vision_no_puede_se_explica(cliente, ver):
    ver(ErrorVision("La cámara está apagada o en pausa.", 400))
    r = cliente.post("/api/animo")
    assert (r.status_code, r.json()) == (400, {"error": "La cámara está apagada o en pausa."})


def test_preguntar_no_guarda_nada(cliente, ver):
    ver("triste")
    cliente.post("/api/animo")
    assert not Preferencia.objects.exists()


def test_exige_post_y_csrf(ver):
    ver("feliz")
    estricto = Client(enforce_csrf_checks=True, headers={"host": "127.0.0.1"})
    assert estricto.get("/api/animo").status_code == 405
    assert estricto.post("/api/animo").status_code == 403
    assert estricto.post("/api/animo/cara-seria").status_code == 403


def test_hay_texto_para_todo_lo_que_puede_responder_vision():
    """Son servicios distintos: si «vision» añade una expresión, esta prueba lo recuerda."""
    vision = Path(__file__).parents[2] / "vision/vision_app"
    clase = (vision / "contratos.py").read_text().split("class Expresion(StrEnum):")[1]
    clase = clase.split("\n\n\n")[0]
    codigo = (vision / "analisis/expresion.py").read_text()
    assert set(re.findall(r'= "(.+)"', clase)) == set(animo.EXPRESIONES)
    gestos = codigo.split("\nGESTOS = {")[1].split("\n}")[0]
    assert set(re.findall(r'^    "(\w+)":', gestos, re.MULTILINE)) == set(CARA.GESTOS)
