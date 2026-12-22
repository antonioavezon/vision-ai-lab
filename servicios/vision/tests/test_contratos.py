import subprocess
import sys

import pytest

from vision_app.contratos import PUNTOS_POR_MANO, Lado, Mano, Punto


def test_una_mano_exige_21_puntos():
    puntos = (Punto(0, 0, 0),) * PUNTOS_POR_MANO
    assert Mano(Lado.DERECHA, 0.9, puntos, puntos).lado == "derecha"
    with pytest.raises(ValueError, match="21"):
        Mano(Lado.DERECHA, 0.9, puntos[:-1], puntos)


def test_los_contratos_no_dependen_de_ninguna_tecnologia():
    """Si falla, cambiar de modelo o de cámara obligaría a tocar los contratos."""
    codigo = (
        "import sys, vision_app.contratos;"
        "print({'cv2', 'mediapipe', 'fastapi'} & set(sys.modules) or 'ninguna')"
    )
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, check=True)
    assert r.stdout.strip() == "ninguna"
