import pytest

from vision_app.captura import imagen
from vision_app.captura.imagen import aplicar_controles, interpretar_controles, leer_controles

# Salida real de una cámara integrada, abreviada.
SALIDA = """
User Controls

                     brightness 0x00980900 (int)    : min=0 max=255 step=1 default=128 value=140 flags=has-min-max
        white_balance_automatic 0x0098090c (bool)   : default=1 value=1
           power_line_frequency 0x00980918 (menu)   : min=0 max=2 default=1 value=1 (50 Hz)
				0: Disabled
				1: 50 Hz
				2: 60 Hz
      white_balance_temperature 0x0098091a (int)    : min=2800 max=6500 step=10 default=4600 value=4600 flags=inactive, has-min-max
   region_of_interest_rectangle 0x00981ae1 (rect)   : value=(0,0)/1x1 flags=has-payload, has-min-max

Camera Controls

                  auto_exposure 0x009a0901 (menu)   : min=0 max=3 default=3 value=3 (Aperture Priority Mode)
				1: Manual Mode
				3: Aperture Priority Mode
         exposure_time_absolute 0x009a0902 (int)    : min=2 max=1250 step=1 default=156 value=156 flags=inactive, has-min-max
                        privacy 0x009a0910 (bool)   : default=0 value=0 flags=read-only
"""


def test_interpreta_la_salida_real():
    c = {x.id: x for x in interpretar_controles(SALIDA)}
    assert list(c) == [
        "brightness",
        "power_line_frequency",
        "white_balance_automatic",
        "white_balance_temperature",
        "auto_exposure",
        "exposure_time_absolute",
    ]
    assert (c["brightness"].valor, c["brightness"].inicial, c["brightness"].maximo) == (
        140,
        128,
        255,
    )
    assert c["power_line_frequency"].opciones == {0: "Desactivado", 1: "50 Hz", 2: "60 Hz"}
    assert c["auto_exposure"].opciones == {1: "Manual", 3: "Automática"}
    assert c["white_balance_automatic"].tipo == "si_no"
    assert not c["white_balance_temperature"].activo


@pytest.mark.parametrize(
    ("id", "valor", "admite"),
    [
        ("brightness", 0, True),
        ("brightness", 256, False),
        ("brightness", "9", False),
        ("brightness", True, False),
        ("white_balance_temperature", 2805, False),
        ("auto_exposure", 2, False),
        ("auto_exposure", 1, True),
    ],
)
def test_valores_admitidos(id, valor, admite):
    c = {x.id: x for x in interpretar_controles(SALIDA)}
    assert c[id].admite(valor) is admite


class CamaraSimulada:
    """Imita a v4l2-ctl: la temperatura de color solo se puede cambiar sin el automático."""

    def __init__(self):
        self.ordenes = []
        self.salida = SALIDA

    def __call__(self, camara, *argumentos):
        if argumentos[0].startswith("--set-ctrl="):
            self.ordenes.append(argumentos[0].removeprefix("--set-ctrl="))
            if self.ordenes[-1] == "white_balance_automatic=0":
                self.salida = self.salida.replace("default=1 value=1\n", "default=1 value=0\n")
                self.salida = self.salida.replace(
                    "value=4600 flags=inactive, ", "value=4600 flags="
                )
        return self.salida


@pytest.fixture
def simulada(monkeypatch):
    camara = CamaraSimulada()
    monkeypatch.setattr(imagen, "_ejecutar", camara)
    return camara


def test_los_automaticos_se_aplican_antes(simulada):
    aplicar_controles("x", {"white_balance_temperature": 3000, "white_balance_automatic": 0})
    assert simulada.ordenes == ["white_balance_automatic=0", "white_balance_temperature=3000"]


def test_lo_bloqueado_o_sin_cambios_se_omite(simulada):
    aplicar_controles("x", {"white_balance_temperature": 3000, "brightness": 140})
    assert simulada.ordenes == []


def test_un_valor_invalido_no_cambia_nada(simulada):
    with pytest.raises(ValueError, match="Brillo"):
        aplicar_controles("x", {"auto_exposure": 1, "brightness": 999})
    with pytest.raises(ValueError, match="privacy"):
        aplicar_controles("x", {"privacy": 1})
    assert simulada.ordenes == []


@pytest.mark.camara
def test_camara_real_admite_sus_propios_valores():
    """Vuelve a aplicar los valores que ya tiene: no cambia la imagen."""
    antes = leer_controles("/dev/video0")
    assert {"brightness", "contrast"} <= {c.id for c in antes}
    assert aplicar_controles("/dev/video0", {c.id: c.valor for c in antes if c.activo}) == antes
