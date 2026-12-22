"""Mediciones reales del equipo. Lo que no se puede medir vale None."""

import logging
from dataclasses import dataclass

import psutil
import pynvml

registro = logging.getLogger(__name__)
MIB = 1024 * 1024


@dataclass(frozen=True, slots=True)
class Recursos:
    cpu_pct: float | None = None
    cpu_c: float | None = None
    ram_usada_mib: int | None = None
    ram_total_mib: int | None = None
    gpu_pct: int | None = None
    gpu_c: int | None = None
    vram_usada_mib: int | None = None
    vram_total_mib: int | None = None


def _temperatura_cpu() -> float | None:
    sensores = psutil.sensors_temperatures()
    # Intel publica «coretemp» y AMD «k10temp». Se toma el valor más alto.
    lecturas = sensores.get("coretemp") or sensores.get("k10temp") or []
    return max((lectura.current for lectura in lecturas), default=None)


class Medidor:
    def __init__(self):
        psutil.cpu_percent()  # la primera llamada solo fija el punto de partida
        try:
            pynvml.nvmlInit()
            self._gpu = pynvml.nvmlDeviceGetHandleByIndex(0)
        except pynvml.NVMLError as error:
            registro.info("GPU NVIDIA no disponible: %s", error)
            self._gpu = None

    def _medir_gpu(self) -> dict:
        if self._gpu is None:
            return {}
        try:
            memoria = pynvml.nvmlDeviceGetMemoryInfo(self._gpu)
            return {
                "gpu_pct": pynvml.nvmlDeviceGetUtilizationRates(self._gpu).gpu,
                "gpu_c": pynvml.nvmlDeviceGetTemperature(self._gpu, pynvml.NVML_TEMPERATURE_GPU),
                "vram_usada_mib": memoria.used // MIB,
                "vram_total_mib": memoria.total // MIB,
            }
        except pynvml.NVMLError:
            return {}

    def medir(self) -> Recursos:
        ram = psutil.virtual_memory()
        return Recursos(
            cpu_pct=psutil.cpu_percent(),
            cpu_c=_temperatura_cpu(),
            ram_usada_mib=(ram.total - ram.available) // MIB,
            ram_total_mib=ram.total // MIB,
            **self._medir_gpu(),
        )
