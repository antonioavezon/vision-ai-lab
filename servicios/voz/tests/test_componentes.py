"""Comprueba que Piper genera audio con las voces descargadas."""

import io
import wave
from pathlib import Path

import pytest
from piper_tts import PiperVoice

VOCES = Path(__file__).resolve().parents[3] / "modelos" / "voces"


@pytest.mark.parametrize("nombre", ["es_MX-ald-medium", "es_ES-davefx-medium"])
def test_la_voz_genera_un_wav_con_sonido(nombre):
    voz = PiperVoice.load(VOCES / f"{nombre}.onnx")
    archivo = io.BytesIO()
    with wave.open(archivo, "wb") as salida:
        voz.synthesize_wav("He detectado una mano con tres dedos extendidos.", salida)

    archivo.seek(0)
    with wave.open(archivo, "rb") as audio:
        assert audio.getframerate() == 22050
        assert 1 < audio.getnframes() / audio.getframerate() < 10
        assert any(audio.readframes(audio.getnframes()))  # no es silencio
