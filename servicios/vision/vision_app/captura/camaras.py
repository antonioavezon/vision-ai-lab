"""Lista las cámaras y sus resoluciones, según el propio sistema (V4L2)."""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

DISPOSITIVOS = Path("/dev")
NOMBRES = Path("/sys/class/video4linux")


@dataclass(frozen=True, slots=True)
class Modo:
    ancho: int
    alto: int
    fps: int


@dataclass(frozen=True, slots=True)
class Camara:
    ruta: str
    nombre: str
    modos: tuple[Modo, ...]


def interpretar_modos(texto: str) -> tuple[Modo, ...]:
    """Extrae los modos MJPG de la salida de «v4l2-ctl --list-formats-ext».

    Solo interesa MJPG: sin comprimir, muchas cámaras USB no llegan a 30 FPS en 720p.
    """
    bloque = re.search(r"'MJPG'.*?(?=\[\d+\]: '|\Z)", texto, re.DOTALL)
    if not bloque:
        return ()
    mejores: dict[tuple[int, int], int] = {}
    tamano = None
    for linea in bloque[0].splitlines():
        if m := re.search(r"Size: Discrete (\d+)x(\d+)", linea):
            tamano = (int(m[1]), int(m[2]))
        elif tamano and (m := re.search(r"\((\d+)\.\d+ fps\)", linea)):
            mejores[tamano] = max(mejores.get(tamano, 0), int(m[1]))
    ordenados = sorted(mejores.items(), key=lambda e: e[0][0] * e[0][1], reverse=True)
    return tuple(Modo(ancho, alto, fps) for (ancho, alto), fps in ordenados)


def _nombre(dispositivo: str) -> str:
    try:
        completo = (NOMBRES / dispositivo / "name").read_text().strip()
    except OSError:
        return dispositivo
    # El controlador suele repetir el nombre: «Integrated Camera: Integrated C».
    return completo.split(":")[0]


def listar_camaras() -> tuple[Camara, ...]:
    """Devuelve las cámaras utilizables. Funciona aunque otra aplicación las use."""
    camaras = []
    for ruta in sorted(DISPOSITIVOS.glob("video*")):
        try:
            r = subprocess.run(
                ["v4l2-ctl", "-d", str(ruta), "--list-formats-ext"],
                capture_output=True,
                check=False,  # un dispositivo que falla se descarta más abajo
                text=True,
                timeout=3,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        # Se descartan los dispositivos sin modos: solo entregan metadatos.
        if modos := interpretar_modos(r.stdout):
            camaras.append(Camara(str(ruta), _nombre(ruta.name), modos))
    return tuple(camaras)
