"""Nombres de los puntos del rostro. El modelo entrega 478 y cada número es siempre el mismo.

«Derecho» e «izquierdo» son los de la persona, no los de la imagen.
"""

import json
from dataclasses import dataclass
from pathlib import Path

PUNTOS_POR_ROSTRO = 478


@dataclass(frozen=True, slots=True)
class PuntoRostro:
    id: int
    zona: str
    nombre: str


# Los que se usan para medir o para orientarse. Los demás forman la malla.
PUNTOS = tuple(
    PuntoRostro(*p)
    for p in (
        (10, "contorno", "alto de la frente"),
        (152, "contorno", "mentón"),
        (234, "contorno", "lado derecho"),
        (454, "contorno", "lado izquierdo"),
        (105, "ceja derecha", "centro"),
        (107, "ceja derecha", "extremo interior"),
        (334, "ceja izquierda", "centro"),
        (336, "ceja izquierda", "extremo interior"),
        (33, "ojo derecho", "esquina exterior"),
        (133, "ojo derecho", "esquina interior"),
        (159, "ojo derecho", "párpado superior"),
        (145, "ojo derecho", "párpado inferior"),
        (468, "ojo derecho", "centro del iris"),
        (263, "ojo izquierdo", "esquina exterior"),
        (362, "ojo izquierdo", "esquina interior"),
        (386, "ojo izquierdo", "párpado superior"),
        (374, "ojo izquierdo", "párpado inferior"),
        (473, "ojo izquierdo", "centro del iris"),
        (168, "nariz", "entrecejo"),
        (1, "nariz", "punta"),
        (61, "boca", "comisura derecha"),
        (291, "boca", "comisura izquierda"),
        (0, "boca", "borde superior"),
        (13, "boca", "labio superior, por dentro"),
        (14, "boca", "labio inferior, por dentro"),
        (17, "boca", "borde inferior"),
    )
)

# Líneas que dibujan cada zona: cada una une puntos consecutivos.
RASGOS: dict[str, tuple[tuple[int, ...], ...]] = {
    "contorno": (
        (10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377)
        + (152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109)
        + (10,),
    ),
    "ceja derecha": ((46, 53, 52, 65, 55), (70, 63, 105, 66, 107)),
    "ceja izquierda": ((276, 283, 282, 295, 285), (300, 293, 334, 296, 336)),
    "ojo derecho": (
        (33, 7, 163, 144, 145, 153, 154, 155, 133),
        (33, 246, 161, 160, 159, 158, 157, 173, 133),
        (469, 470, 471, 472, 469),
    ),
    "ojo izquierdo": (
        (263, 249, 390, 373, 374, 380, 381, 382, 362),
        (263, 466, 388, 387, 386, 385, 384, 398, 362),
        (474, 475, 476, 477, 474),
    ),
    "nariz": (
        (168, 6, 197, 195, 5, 4, 1, 19, 94, 2),
        (4, 45, 220, 115, 48, 64, 98, 97, 2, 326, 327, 294, 278, 344, 440, 275, 4),
    ),
    "boca": (
        (61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291),
        (61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291),
        (78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308),
        (78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308),
    ),
}

# Uniones entre puntos vecinos, según MediaPipe (licencia Apache 2.0). Solo para dibujar.
MALLA: tuple[tuple[int, int], ...] = tuple(
    tuple(par) for par in json.loads(Path(__file__).with_name("malla_rostro.json").read_text())
)
