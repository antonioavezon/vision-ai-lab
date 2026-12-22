"""Ajustes de «Configurar»: se guardan en el servidor y se recuerdan a «vision»."""

import json

import pytest
from django.test import Client

from panel import preferencias
from panel.servicios import ErrorVision

pytestmark = pytest.mark.django_db
CAMARA = "/dev/video0"


@pytest.fixture
def cliente():
    return Client(headers={"host": "127.0.0.1"})


@pytest.fixture(autouse=True)
def camara(monkeypatch):
    """Cámara simulada con dos ajustes."""
    valores = {"brightness": 140, "contrast": 32}
    iniciales = {"brightness": 128, "contrast": 32}

    def controles():
        return {
            "controles": [
                {"id": k, "valor": v, "inicial": iniciales[k]} for k, v in valores.items()
            ]
        }

    def ajustar(ruta, nuevos):
        if ruta != CAMARA:
            raise ErrorVision("Esa cámara no está disponible.", 400)
        if any(v > 255 for v in nuevos.values()):
            raise ErrorVision("Valor no admitido para «Brillo».", 400)
        valores.update(nuevos)
        return controles()

    limites = []

    def limitar(grados):
        if type(grados) is not int or not 60 <= grados <= 98:
            raise ErrorVision("El límite debe estar entre 60 y 98 °C.", 400)
        limites.append(grados)

    monkeypatch.setattr(preferencias, "leer_imagen", lambda _: controles())
    monkeypatch.setattr(preferencias, "ajustar_imagen", ajustar)
    monkeypatch.setattr(preferencias, "cambiar_limite", limitar)
    valores_y_limites = {"valores": valores, "limites": limites}
    return valores_y_limites


def enviar(cliente, ruta, datos, metodo="post"):
    return getattr(cliente, metodo)(
        f"/api/preferencias/{ruta}", json.dumps(datos), content_type="application/json"
    )


def test_la_voz_elegida_vale_para_todos_los_equipos(cliente):
    assert enviar(cliente, "voz", {"id": "claude"}).json() == {"id": "claude", "velocidad": 1.0}
    assert enviar(cliente, "voz", {"velocidad": 1.3}).json() == {"id": "claude", "velocidad": 1.3}
    html = Client(headers={"host": "127.0.0.1"}).get("/consulta/").content.decode()
    assert '"voz": {"id": "claude", "velocidad": 1.3}' in html


@pytest.mark.parametrize(
    "datos", [{"id": "otra"}, {"velocidad": 0.1}, {"velocidad": "1"}, {"id": None}]
)
def test_voces_invalidas(cliente, datos):
    assert enviar(cliente, "voz", datos).status_code == 400
    assert preferencias.leer()["voz"] == {"id": "ald", "velocidad": 1.0}


def test_si_la_voz_guardada_deja_de_existir_se_usa_la_inicial():
    preferencias.guardar("voz", {"id": "retirada", "velocidad": 1.2})
    assert preferencias.leer()["voz"] == {"id": "ald", "velocidad": 1.2}


def test_video(cliente):
    elegido = {"camara": CAMARA, "ancho": 640, "alto": 480}
    assert enviar(cliente, "video", elegido).json() == elegido
    for malo in ({"camara": "/etc/passwd"}, {"ancho": 0}, {"alto": "480"}, {"ancho": True}):
        assert enviar(cliente, "video", elegido | malo).status_code == 400
    assert preferencias.leer()["video"] == elegido


def test_temperatura(cliente, camara):
    assert enviar(cliente, "temperatura", {"grados": 85}).status_code == 200
    assert enviar(cliente, "temperatura", {"grados": 200}).status_code == 400
    assert (preferencias.leer()["limite_c"], camara["limites"]) == (85, [85])


def test_ajustar_la_imagen_y_restablecerla(cliente, camara):
    r = enviar(cliente, "imagen", {"camara": CAMARA, "valores": {"brightness": 90}})
    assert r.json()["controles"][0]["valor"] == 90
    assert preferencias.leer()["imagen"] == {CAMARA: {"brightness": 90}}
    enviar(cliente, "imagen", {"camara": CAMARA}, "delete")
    assert camara["valores"] == {"brightness": 128, "contrast": 32}
    assert preferencias.leer()["imagen"] == {}


@pytest.mark.parametrize(
    "datos",
    [
        {"camara": CAMARA, "valores": {"brightness": 999}},
        {"camara": "/dev/video9", "valores": {"brightness": 9}},
        {"camara": CAMARA, "valores": {}},
        {"camara": CAMARA},
        {"valores": {"brightness": 9}},
    ],
)
def test_ajustes_de_imagen_invalidos_no_se_guardan(cliente, camara, datos):
    assert enviar(cliente, "imagen", datos).status_code == 400
    assert preferencias.leer()["imagen"] == {}
    assert camara["valores"]["brightness"] == 140


def test_al_conectar_se_recuerdan_los_ajustes_aunque_falte_una_camara(camara):
    preferencias.guardar("limite_c", 80)
    preferencias.guardar("imagen", {"/dev/video9": {"brightness": 5}, CAMARA: {"contrast": 50}})
    preferencias.aplicar_en_vision()
    assert camara["limites"] == [80]
    assert camara["valores"] == {"brightness": 140, "contrast": 50}


def test_configurar_muestra_la_frase_y_todas_las_voces(cliente):
    html = cliente.get("/configurar/").content.decode()
    assert preferencias.FRASE_DE_PRUEBA in html
    assert html.count("data-probar=") == len(preferencias.VOCES)


def test_quien_no_ha_entrado_no_ve_los_ajustes():
    desde_fuera = Client(REMOTE_ADDR="192.168.1.50", headers={"host": "192.168.1.10:8010"})
    assert "preferencias" not in desde_fuera.get("/entrar/").content.decode()
