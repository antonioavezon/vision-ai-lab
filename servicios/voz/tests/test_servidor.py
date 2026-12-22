"""Síntesis con las voces reales."""

import io
import os
import time
import wave
from pathlib import Path

import pytest

from servidor import VOCES_EN_MEMORIA, Voces, crear_app

CARPETA = Path(__file__).resolve().parents[3] / "modelos" / "voces"
FRASE = "He detectado una mano con tres dedos extendidos."
TODAS = [
    ("es_MX-ald-medium", 0),
    ("es_ES-davefx-medium", 0),
    ("es_AR-daniela-high", 0),
    ("es_MX-claude-high", 0),
    ("es_ES-sharvard-medium", 0),
    ("es_ES-sharvard-medium", 1),
]


@pytest.fixture(scope="module")
def voces():
    return Voces(CARPETA)


@pytest.fixture(scope="module")
def cliente(voces):
    return crear_app(voces).test_client()


def pedir(cliente, **datos):
    return cliente.post("/synthesize", json={"text": FRASE, "voice": TODAS[0][0]} | datos)


def segundos(respuesta):
    assert respuesta.status_code == 200, respuesta.json
    with wave.open(io.BytesIO(respuesta.data)) as audio:
        assert any(audio.readframes(audio.getnframes()))  # no es silencio
        return audio.getnframes() / audio.getframerate()


@pytest.mark.parametrize(("nombre", "locutor"), TODAS)
def test_todas_las_voces_hablan(cliente, nombre, locutor):
    assert 1 < segundos(pedir(cliente, voice=nombre, speaker_id=locutor)) < 10


def test_solo_quedan_en_memoria_las_ultimas(cliente, voces):
    for nombre, _ in TODAS:
        pedir(cliente, voice=nombre)
    assert voces.cargadas == ["es_MX-claude-high", "es_ES-sharvard-medium"][-VOCES_EN_MEMORIA:]


def test_hablar_no_acapara_la_cpu(cliente):
    """Sin limitar los hilos, cada frase gastaba más de 10 segundos de CPU."""
    pedir(cliente)
    antes = sum(os.times()[:2])
    for _ in range(3):
        pedir(cliente)
        time.sleep(0.3)  # aquí se notaría la espera activa
    assert sum(os.times()[:2]) - antes < 3


def test_los_dos_locutores_suenan_distinto(cliente):
    uno, otro = (pedir(cliente, voice="es_ES-sharvard-medium", speaker_id=i).data for i in (0, 1))
    assert uno != otro


def test_la_velocidad_cambia_la_duracion(cliente):
    lenta, rapida = (segundos(pedir(cliente, length_scale=d)) for d in (1.5, 0.6))
    assert lenta > rapida * 1.8


@pytest.mark.parametrize(
    ("datos", "codigo"),
    [
        ({"text": ""}, 400),
        ({"text": "a" * 1001}, 400),
        ({"text": None}, 400),
        ({"voice": "otra"}, 404),
        ({"voice": "../voces/es_MX-ald-medium"}, 404),
        ({"voice": None}, 404),
        ({"length_scale": 0}, 400),
        ({"length_scale": "1"}, 400),
        ({"speaker_id": -1}, 400),
        ({"speaker_id": True}, 400),
    ],
)
def test_peticiones_invalidas(cliente, datos, codigo):
    assert pedir(cliente, **datos).status_code == codigo


def test_no_se_puede_descargar_nada(cliente):
    assert cliente.post("/download", json={"voice": "en_US-lessac-medium"}).status_code == 404
