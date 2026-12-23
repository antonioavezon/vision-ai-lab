"""Prueba de concepto de reconocimiento facial: acceso, paso de peticiones y exportación."""

import copy
import csv
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client, override_settings

from panel.experimental import etapas, vistas
from panel.experimental.acceso import es_este_equipo
from panel.servicios import ErrorVision

pytestmark = pytest.mark.django_db
PAGINAS = ("/experimental/", "/experimental/registro/", "/experimental/laboratorio/")
SERVIDOR = "192.168.1.10:8010"
ENSAYO = {
    "id": 1,
    "distancia_m": 2.0,
    "condiciones": ["luz natural", "de frente"],
    "nota": "=1+1",
    "por_persona": {"P1": 0.9},
    "estrategias": {"completa": {"rostros": 2, "ms": 30.1}},
}


@pytest.fixture(autouse=True)
def activada():
    plantillas = copy.deepcopy(settings.TEMPLATES)
    plantillas[0]["OPTIONS"]["context_processors"].append("panel.experimental.acceso.contexto")
    with override_settings(ROOT_URLCONF="urls_poc", TEMPLATES=plantillas, POC_ROSTROS=True):
        yield


@pytest.fixture(autouse=True)
def vision(monkeypatch):
    recibido = []

    def enviar(metodo, ruta, datos=None):
        recibido.append((metodo, ruta, datos))
        if ruta.endswith("/ajustes"):
            raise ErrorVision("Valor no admitido.", 400)
        return {"ensayos": {"terminados": [ENSAYO, {"id": 2, "distancia_m": None}]}}

    monkeypatch.setattr(vistas, "_enviar", enviar)
    return recibido


@pytest.fixture
def cliente():
    return Client(headers={"host": "127.0.0.1"})


@pytest.mark.parametrize("ruta", PAGINAS)
def test_las_paginas_se_ven_en_este_equipo(cliente, ruta):
    html = cliente.get(ruta).content.decode()
    menu = re.search(r'<nav aria-label="Principal">.*?</nav>', html, re.DOTALL).group()
    assert re.findall(r">([^<>\s][^<>]*)</a>", menu)[2:5] == [
        "Entrenamiento",
        "Identificación",
        "Consulta",
    ]
    assert html.count('aria-current="page"') == 1
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(ids) == len(set(ids))


@override_settings(CLAVE_ACCESO="abcd-2345")
def test_desde_la_red_no_se_ofrece_ni_con_la_clave():
    movil = Client(REMOTE_ADDR="192.168.1.50", headers={"host": SERVIDOR})
    movil.post("/entrar/", {"clave": "abcd-2345"})
    inicio = movil.get("/")
    assert inicio.status_code == 200
    assert "experimental" not in inicio.content.decode()
    for ruta in (*PAGINAS, "/api/experimental/estado", "/experimental/ensayos.csv"):
        assert movil.get(ruta).status_code == 403, ruta
    assert movil.delete("/api/experimental/galeria").status_code == 403


def test_solo_pasan_las_operaciones_previstas(cliente, vision):
    assert cliente.get("/api/experimental/estado").status_code == 200
    assert cliente.delete("/api/experimental/personas/7").status_code == 200
    assert vision == [
        ("GET", "/experimental/estado", None),
        ("DELETE", "/experimental/personas/7", None),
    ]
    for ruta in ("otra", "personas/7/x", "../umbrales", "personas/x"):
        assert cliente.delete(f"/api/experimental/{ruta}").status_code == 404
    assert cliente.get("/api/experimental/galeria").status_code == 404
    assert len(vision) == 2


@pytest.mark.parametrize("cuerpo", ["", "[]", "{", '{"a": "' + "x" * 20_000 + '"}'])
def test_cuerpos_invalidos(cliente, vision, cuerpo):
    r = cliente.post("/api/experimental/muestras", cuerpo, content_type="application/json")
    assert r.status_code == 400
    assert vision == []


def test_los_errores_se_explican(cliente):
    r = cliente.put("/api/experimental/ajustes", "{}", content_type="application/json")
    assert (r.status_code, r.json()) == (400, {"error": "Valor no admitido."})


def test_una_web_ajena_no_puede_registrar_ni_borrar():
    estricto = Client(enforce_csrf_checks=True, headers={"host": "127.0.0.1"})
    assert estricto.delete("/api/experimental/galeria").status_code == 403
    r = estricto.post("/api/experimental/muestras", "{}", content_type="application/json")
    assert r.status_code == 403


def test_exportar(cliente):
    texto = cliente.get("/experimental/ensayos.csv").content.decode("utf-8-sig")
    primera, segunda = csv.DictReader(io.StringIO(texto))
    assert primera["condiciones"] == "luz natural; de frente"
    assert primera["por_persona.P1"] == "0.9"
    assert primera["estrategias.completa.ms"] == "30.1"
    assert primera["nota"] == "'=1+1"  # no se ejecuta como fórmula
    assert segunda["id"] == "2"
    datos = json.loads(cliente.get("/experimental/ensayos.json").content)
    assert datos["ensayos"][0] == ENSAYO


@pytest.mark.parametrize(
    ("valor", "activa"), [("si", True), ("no", False), ("", False), ("1", False)]
)
def test_la_bandera_decide_si_existe(valor, activa):
    """En un proceso nuevo, como al arrancar de verdad."""
    codigo = (
        "import configuracion.asgi, sys; from django.test import Client;"
        "c = Client(headers={'host': '127.0.0.1'});"
        "print(c.get('/experimental/').status_code, 'Identificación' in c.get('/acerca/').content.decode(),"
        "any('experimental' in m for m in sys.modules))"
    )
    entorno = os.environ | {"POC_ROSTROS": valor, "DATOS": "/nonexistent"}
    codigo = codigo.replace(
        "import configuracion.asgi",
        "import configuracion.asgi, panel.preferencias as p; p.leer = lambda: {'video': None, 'voz': {}, 'cara_seria': False}; import configuracion.asgi",
    )
    r = subprocess.run(
        [sys.executable, "-c", codigo],
        env=entorno,
        capture_output=True,
        text=True,
        check=True,
        cwd=Path(__file__).parents[1],
    )
    assert r.stdout.split() == (["200", "True", "True"] if activa else ["404", "False", "False"])


def test_reconoceme_pide_nombre_y_permiso_antes_de_capturar(cliente):
    html = cliente.get("/experimental/").content.decode()
    assert re.search(r'<input id="nombre"[^>]*required', html)
    assert 'id="autorizo"' in html and "checked" not in html
    assert re.search(r'id="capturar"[^>]*disabled', html)
    assert re.findall(r'aria-current="page">([^<]+)<', html) == ["Identificación"]


# --- Tema «Identificación» de «Cómo funciona» -----------------------------------------------


def como_funciona(cliente, **extra):
    respuesta = cliente.get("/como-funciona/", **extra)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def test_la_identificacion_es_un_tema_mas_de_como_funciona(cliente):
    html = como_funciona(cliente)
    assert re.findall(r'data-tema="(\w+)"', html) == ["manos", "cara", "identidad"]
    assert html.count('id="etapa-identidad-') == len(etapas.ETAPAS) == 9
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    # Cada enlace a otra etapa, desde cualquier tema, lleva a una que está en la página.
    destinos = set(re.findall(r'data-numero="(\d+)" data-tema-etapa="(\w+)"', html))
    for tema, numero in re.findall(r'<li><a href="#(?:(\w+)-)?(\d+)">', html):
        assert {(numero, tema or "manos"), (numero, "ambos")} & destinos


def test_las_demas_etapas_enlazan_con_la_identificacion(cliente):
    html = como_funciona(cliente)
    for enlace in etapas.ENLACES.values():
        assert f'<li><a href="#{enlace.ancla}">{enlace.texto}</a></li>' in html


@pytest.mark.parametrize("etapa", etapas.ETAPAS, ids=lambda e: e.nombre)
def test_cada_leccion_esta_completa(etapa):
    leccion = etapa.leccion
    assert leccion.viendo
    assert all(texto for _, texto in leccion.preguntas)
    assert leccion.guia and leccion.tecnica and leccion.formulas
    assert all(len(e.texto) <= 400 and e.senal for e in leccion.guia)


def test_no_se_atribuye_a_sface_lo_que_no_hace():
    malla, numeros = etapas.ETAPAS[3].leccion, etapas.ETAPAS[5].leccion
    assert "SFace no recibe la malla ni los 478 puntos" in " ".join(e.texto for e in malla.guia)
    assert "solo los píxeles de la imagen alineada" in " ".join(numeros.tecnica)


@override_settings(CLAVE_ACCESO="abcd-2345")
def test_desde_otro_equipo_no_aparece_la_identificacion():
    movil = Client(REMOTE_ADDR="192.168.1.50", headers={"host": SERVIDOR})
    movil.post("/entrar/", {"clave": "abcd-2345"})
    html = como_funciona(movil)
    assert 'id="etapa-manos-5"' in html
    assert "identidad" not in html


def test_sin_la_bandera_la_pagina_queda_igual(cliente):
    with override_settings(POC_ROSTROS=False):
        html = como_funciona(cliente)
    assert "identidad" not in html
    assert "SFace" not in html


def test_el_detalle_de_un_rostro_solo_se_pide_por_su_numero(cliente, vision):
    assert cliente.get("/api/experimental/detalle/3/0").status_code == 200
    assert vision[-1][:2] == ("GET", "/experimental/detalle/3/0")
    for ruta in ("detalle", "detalle/3", "detalle/3/x", "detalle/3/0/vector"):
        assert cliente.get(f"/api/experimental/{ruta}").status_code == 404


@pytest.mark.parametrize(
    ("cliente", "servidor", "esperado"),
    [
        ("127.0.0.1", "127.0.0.1", True),
        ("::1", "::1", True),
        ("192.168.1.10", "192.168.1.10", True),  # el mismo equipo, por su dirección de red
        ("192.168.1.50", "192.168.1.10", False),
        ("", "", False),
        ("testclient", "testserver", False),
    ],
)
def test_solo_cuenta_como_este_equipo_quien_lo_es(cliente, servidor, esperado):
    assert es_este_equipo({"client": (cliente, 5000), "server": (servidor, 8010)}) is esperado


def test_sin_direcciones_no_se_supone_nada():
    assert not es_este_equipo({})
    assert not es_este_equipo({"client": None, "server": ("127.0.0.1", 8010)})
    assert not es_este_equipo({"client": ("192.168.1.50", 1), "server": None})
