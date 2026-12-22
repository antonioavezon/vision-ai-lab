"""Ajustes de imagen que ofrece la propia cámara: brillo, contraste, exposición…

Los aplica la cámara antes de enviar la imagen, así que no cuestan CPU. Cada modelo tiene
los suyos: solo se muestran los que existen. La cámara los conserva hasta desconectarse o
reiniciar el equipo, también para otros programas.
"""

import re
import subprocess
from dataclasses import dataclass, field

from ..contratos import ErrorCamara

NOMBRES = {
    "brightness": "Brillo",
    "contrast": "Contraste",
    "saturation": "Saturación",
    "hue": "Tono",
    "gamma": "Gamma",
    "sharpness": "Nitidez",
    "gain": "Ganancia",
    "backlight_compensation": "Compensación de contraluz",
    "power_line_frequency": "Evitar parpadeo de las luces",
    "white_balance_automatic": "Balance de blancos automático",
    "white_balance_temperature": "Temperatura de color",
    "auto_exposure": "Exposición",
    "exposure_time_absolute": "Tiempo de exposición",
    "exposure_dynamic_framerate": "Reducir los FPS si hay poca luz",
    "focus_automatic_continuous": "Enfoque automático",
    "focus_absolute": "Enfoque",
    "zoom_absolute": "Zoom",
}
OPCIONES = {
    "Disabled": "Desactivado",
    "Manual Mode": "Manual",
    "Aperture Priority Mode": "Automática",
    "Auto Mode": "Automática",
    "Shutter Priority Mode": "Prioridad al tiempo",
}
TIPOS = {"int": "numero", "bool": "si_no", "menu": "opciones"}
# Se aplican primero, porque habilitan o bloquean a los demás.
AUTOMATICOS = ("white_balance_automatic", "auto_exposure", "focus_automatic_continuous")
ESPERA_S = 3


@dataclass(frozen=True, slots=True)
class Control:
    id: str
    nombre: str
    tipo: str  # numero, si_no u opciones
    minimo: int
    maximo: int
    paso: int
    inicial: int
    valor: int
    activo: bool  # falso si lo decide la cámara, por ejemplo con la exposición automática
    opciones: dict[int, str] = field(default_factory=dict)

    def admite(self, valor: object) -> bool:
        if type(valor) is not int:
            return False
        if self.tipo == "opciones":
            return valor in self.opciones
        en_rango = self.minimo <= valor <= self.maximo
        return en_rango and (valor - self.minimo) % self.paso == 0


def interpretar_controles(texto: str) -> tuple[Control, ...]:
    """Lee la salida de «v4l2-ctl --list-ctrls-menus»."""
    encontrados: dict[str, Control] = {}
    actual = None
    for linea in texto.splitlines():
        if m := re.match(r"\s+(\w+) 0x[0-9a-f]+ \((\w+)\s*\)\s*:(.*)", linea):
            actual = None
            id, tipo, resto = m.groups()
            datos = dict(re.findall(r"(\w+)=(-?\d+)", resto))
            if id not in NOMBRES or tipo not in TIPOS or "value" not in datos:
                continue
            if "read-only" in resto:
                continue
            numeros = {k: int(v) for k, v in datos.items()}
            actual = id
            encontrados[id] = Control(
                id=id,
                nombre=NOMBRES[id],
                tipo=TIPOS[tipo],
                minimo=numeros.get("min", 0),
                maximo=numeros.get("max", 1),
                paso=max(numeros.get("step", 1), 1),
                inicial=numeros.get("default", numeros["value"]),
                valor=numeros["value"],
                activo="inactive" not in resto,
            )
        elif actual and (m := re.match(r"\s+(\d+): (.+)", linea)):
            encontrados[actual].opciones[int(m[1])] = OPCIONES.get(m[2].strip(), m[2].strip())
    return tuple(encontrados[id] for id in NOMBRES if id in encontrados)


def _ejecutar(camara: str, *argumentos: str) -> str:
    try:
        r = subprocess.run(
            ["v4l2-ctl", "-d", camara, *argumentos],
            capture_output=True,
            text=True,
            timeout=ESPERA_S,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ErrorCamara("La cámara no aceptó los ajustes de imagen.") from error
    return r.stdout


def leer_controles(camara: str) -> tuple[Control, ...]:
    return interpretar_controles(_ejecutar(camara, "--list-ctrls-menus"))


def aplicar_controles(camara: str, valores: dict[str, int]) -> tuple[Control, ...]:
    """Aplica los valores y devuelve cómo quedaron. No cambia nada si alguno no es válido."""
    controles = {c.id: c for c in leer_controles(camara)}
    for id, valor in valores.items():
        if id not in controles or not controles[id].admite(valor):
            raise ValueError(f"Valor no admitido para «{NOMBRES.get(id, id)}».")
    for id in sorted(valores, key=lambda id: id not in AUTOMATICOS):
        if id not in AUTOMATICOS:
            # Los automáticos ya aplicados pueden haber bloqueado este control.
            controles = {c.id: c for c in leer_controles(camara)}
            if not controles[id].activo:
                continue
        if controles[id].valor != valores[id]:
            _ejecutar(camara, f"--set-ctrl={id}={valores[id]}")
    return leer_controles(camara)
