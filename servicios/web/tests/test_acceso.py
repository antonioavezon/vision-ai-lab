"""Quién puede entrar desde este equipo, desde la red y desde otras páginas web."""

import pytest
from django.test import Client, override_settings

from panel.acceso import COOKIE, equipo_permitido, websocket_permitido

pytestmark = pytest.mark.django_db
OTRO_EQUIPO = "192.168.1.50"
SERVIDOR = "192.168.1.10:8010"
RED = override_settings(CLAVE_ACCESO="abcd-2345")


def desde_la_red():
    return Client(REMOTE_ADDR=OTRO_EQUIPO, headers={"host": SERVIDOR})


@pytest.mark.parametrize(
    ("host", "permitido"),
    [
        ("127.0.0.1:8010", True),
        ("localhost:8010", True),
        ("192.168.1.10:8010", True),
        ("[::1]:8010", True),
        ("malicioso.example:8010", False),
        ("192.168.1.10.malicioso.example", False),
        ("", False),
    ],
)
def test_solo_direcciones_ip_o_localhost(host, permitido):
    assert equipo_permitido(host) is permitido


@pytest.mark.parametrize("ruta", ["/", "/como-funciona/", "/acerca/", "/api/estado", "/health"])
@pytest.mark.parametrize("clave", ["", "abcd-2345"])
def test_desde_la_red_nada_es_visible_sin_clave(ruta, clave):
    with override_settings(CLAVE_ACCESO=clave):
        r = desde_la_red().get(ruta)
    assert (r.status_code, r.headers["Location"]) == (302, "/entrar/")


@RED
@pytest.mark.parametrize("escrita", ["abcd-2345", " ABCD 2345 ", "abcd2345"])
def test_con_la_clave_se_entra_y_se_recuerda(escrita):
    cliente = desde_la_red()
    assert cliente.post("/entrar/", {"clave": escrita}).status_code == 302
    assert cliente.get("/").status_code == 200
    assert cliente.cookies[COOKIE]["httponly"]


@RED
def test_clave_incorrecta():
    cliente = desde_la_red()
    r = cliente.post("/entrar/", {"clave": "otra"})
    assert r.status_code == 403
    assert "no es correcta" in r.content.decode()
    assert cliente.get("/").status_code == 302


@pytest.mark.parametrize("escrita", ["", "abcd-2345"])
def test_sin_modo_red_ninguna_clave_sirve(escrita):
    cliente = desde_la_red()
    assert cliente.post("/entrar/", {"clave": escrita}).status_code == 403


def test_cambiar_la_clave_expulsa_a_todos():
    cliente = desde_la_red()
    with RED:
        cliente.post("/entrar/", {"clave": "abcd-2345"})
    with override_settings(CLAVE_ACCESO="nueva"):
        assert cliente.get("/").status_code == 302


@RED
def test_este_equipo_no_necesita_clave():
    assert Client(headers={"host": "127.0.0.1"}).get("/").status_code == 200


def conexion(direccion=OTRO_EQUIPO, host=SERVIDOR, origen=f"http://{SERVIDOR}", cookie=""):
    cabeceras = [(b"host", host.encode()), (b"cookie", cookie.encode())]
    if origen:
        cabeceras.append((b"origin", origen.encode()))
    return {"client": (direccion, 5000), "headers": cabeceras}


@RED
def test_el_video_exige_la_misma_clave():
    cliente = desde_la_red()
    cliente.post("/entrar/", {"clave": "abcd-2345"})
    cookie = f"{COOKIE}={cliente.cookies[COOKIE].value}"
    assert websocket_permitido(conexion(cookie=cookie))
    assert not websocket_permitido(conexion())
    assert not websocket_permitido(conexion(cookie=f"{COOKIE}=inventada"))


@pytest.mark.parametrize(
    "cambios",
    [
        {"origen": "https://malicioso.example"},
        {"origen": None},
        {"origen": "http://127.0.0.1:9999"},
        {"host": "malicioso.example", "origen": "http://malicioso.example"},
    ],
)
def test_otra_pagina_no_puede_ver_el_video_ni_desde_este_equipo(cambios):
    base = {"direccion": "127.0.0.1", "host": "127.0.0.1:8010", "origen": "http://127.0.0.1:8010"}
    assert websocket_permitido(conexion(**base))
    assert not websocket_permitido(conexion(**(base | cambios)))
