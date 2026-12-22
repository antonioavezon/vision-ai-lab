"""Servidor de síntesis de voz con Piper.

Sustituye al que incluye Piper por tres motivos: aquel conserva en memoria todas las voces
que se usan, usa otra voz sin avisar si la pedida no existe y permite descargar archivos.
"""

import ctypes
import gc
import io
import os
import threading
import wave
from collections import OrderedDict
from pathlib import Path

from flask import Flask, Response, jsonify, request
from piper_tts import PiperVoice, SynthesisConfig

VOCES = Path(os.environ.get("MODELOS", "../../modelos")) / "voces"
VOCES_EN_MEMORIA = 2  # cada una ocupa unos 100 MB; cargar otra tarda 0,3 s
LARGO_MAXIMO = 1000


def _devolver_memoria() -> None:
    """Sin esto, Linux conserva la memoria de cada voz descartada: llegaba a 1,1 GB."""
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass  # otra biblioteca de C: solo se pierde la optimización


class Voces:
    """Mantiene cargadas solo las últimas voces usadas."""

    def __init__(self, carpeta: Path, maximo: int = VOCES_EN_MEMORIA):
        self._carpeta = carpeta
        self._maximo = maximo
        self._cargadas: OrderedDict[str, PiperVoice] = OrderedDict()
        self._cerrojo = threading.Lock()

    @property
    def cargadas(self) -> list[str]:
        return list(self._cargadas)

    def disponibles(self) -> set[str]:
        return {archivo.stem for archivo in self._carpeta.glob("*.onnx")}

    def sintetizar(self, texto: str, nombre: str, ajustes: SynthesisConfig) -> bytes:
        """Una síntesis a la vez: así una ráfaga de peticiones no satura la CPU."""
        with self._cerrojo:
            voz = self._cargadas.pop(nombre, None)
            if voz is None:
                while len(self._cargadas) >= self._maximo:
                    self._cargadas.popitem(last=False)
                _devolver_memoria()
                voz = PiperVoice.load(self._carpeta / f"{nombre}.onnx")
            self._cargadas[nombre] = voz
            salida = io.BytesIO()
            with wave.open(salida, "wb") as wav:
                voz.synthesize_wav(texto, wav, syn_config=ajustes)
            return salida.getvalue()


def _numero(valor, minimo, maximo) -> bool:
    return type(valor) in (int, float) and minimo <= valor <= maximo


def crear_app(voces: Voces) -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def salud():
        return jsonify(status="healthy")

    @app.post("/synthesize")
    def sintetizar():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify(error="La petición no es válida."), 400
        texto, nombre = datos.get("text"), datos.get("voice")
        locutor, duracion = datos.get("speaker_id", 0), datos.get("length_scale", 1.0)
        if not isinstance(texto, str) or not 0 < len(texto.strip()) <= LARGO_MAXIMO:
            return jsonify(error="El texto está vacío o es demasiado largo."), 400
        if nombre not in voces.disponibles():
            return jsonify(error="Esa voz no está instalada."), 404
        if type(locutor) is not int or not 0 <= locutor < 10 or not _numero(duracion, 0.4, 2.5):
            return jsonify(error="Los ajustes de la voz no son válidos."), 400
        ajustes = SynthesisConfig(speaker_id=locutor, length_scale=duracion)
        return Response(voces.sintetizar(texto, nombre, ajustes), mimetype="audio/wav")

    return app


if __name__ == "__main__":
    crear_app(Voces(VOCES)).run(
        host=os.environ.get("DIRECCION", "127.0.0.1"),
        port=int(os.environ["PUERTO_VOZ"]),
        threaded=True,
    )
