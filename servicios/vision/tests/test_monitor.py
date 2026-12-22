import psutil
import pynvml
import pytest

from vision_app.monitor.proteccion import Nivel, Proteccion
from vision_app.monitor.recursos import Medidor
from vision_app.monitor.ritmo import Ritmo


def sostener(proteccion, temperatura, segundos=3):
    for _ in range(segundos):
        proteccion.actualizar(temperatura)
    return proteccion.nivel


@pytest.mark.parametrize(
    ("temperatura", "nivel"),
    [
        (84, Nivel.NORMAL),
        (85, Nivel.AVISO),
        (90, Nivel.REDUCCION),
        (95, Nivel.PAUSA),
    ],
)
def test_umbrales_con_limite_de_95(temperatura, nivel):
    assert sostener(Proteccion(95), temperatura) is nivel


def test_un_pico_breve_no_pausa():
    p = Proteccion(95)
    sostener(p, 70)
    sostener(p, 99, segundos=2)
    assert p.nivel is Nivel.NORMAL
    assert sostener(p, 70) is Nivel.NORMAL


def test_histeresis_solo_reanuda_bajo_85():
    p = Proteccion(95)
    sostener(p, 96)
    assert sostener(p, 88) is Nivel.PAUSA
    assert sostener(p, 84) is Nivel.NORMAL


def test_limites_fuera_de_rango():
    for grados in (59, 99):
        with pytest.raises(ValueError, match="entre 60 y 98"):
            Proteccion(grados)


def test_medicion_real():
    r = Medidor().medir()
    assert 0 <= r.cpu_pct <= 100
    assert 0 < r.ram_usada_mib < r.ram_total_mib


def test_lo_que_no_se_puede_medir_es_none(monkeypatch):
    def sin_gpu():
        raise pynvml.NVMLError(pynvml.NVML_ERROR_LIBRARY_NOT_FOUND)

    monkeypatch.setattr(pynvml, "nvmlInit", sin_gpu)
    monkeypatch.setattr(psutil, "sensors_temperatures", dict)
    r = Medidor().medir()
    assert (r.gpu_pct, r.gpu_c, r.vram_usada_mib, r.cpu_c) == (None, None, None, None)


def test_ritmo_mide_y_vuelve_a_cero():
    ahora = [0.0]
    ritmo = Ritmo(reloj=lambda: ahora[0])
    for _ in range(31):
        ritmo.marcar()
        ahora[0] += 1 / 30
    assert ritmo.fps() == 30.0
    ahora[0] += 5
    assert ritmo.fps() == 0.0
