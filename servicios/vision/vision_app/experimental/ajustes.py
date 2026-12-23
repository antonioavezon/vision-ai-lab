"""Lo que se puede cambiar desde la página, sin reiniciar nada."""

from dataclasses import asdict, dataclass, field

from .calidad import LimitesCalidad
from .contratos import Estrategia, Modo
from .identidad import LimitesIdentidad

MAXIMOS = (1, 2, 4, 8)
FRECUENCIAS = (1, 2, 5, 10, 15, 0)  # análisis por segundo; 0 es «sin límite»
HILOS = (1, 2, 4, 8)
ANCHOS_REDUCIDOS = (320, 480, 640, 960)
SOLAPES = (0.1, 0.2, 0.3)


@dataclass(frozen=True)
class Ajustes:
    modo: Modo = Modo.IDENTIDAD
    estrategia: Estrategia = Estrategia.COMPLETA
    maximo: int = 4
    fps: int = 5
    hilos: int = 4
    ancho_reducido: int = 640
    solape: float = 0.2
    confianza: float = 0.7  # mínima del detector
    calidad: LimitesCalidad = field(default_factory=LimitesCalidad)
    identidad: LimitesIdentidad = field(default_factory=LimitesIdentidad)

    def __post_init__(self):
        for valor, admitidos, nombre in (
            (self.maximo, MAXIMOS, "número de rostros"),
            (self.fps, FRECUENCIAS, "análisis por segundo"),
            (self.hilos, HILOS, "hilos"),
            (self.ancho_reducido, ANCHOS_REDUCIDOS, "ancho reducido"),
            (self.solape, SOLAPES, "solape"),
        ):
            if type(valor) is bool or valor not in admitidos:
                raise ValueError(f"Valor no admitido para «{nombre}».")
        if type(self.confianza) not in (int, float) or not 0.3 <= self.confianza <= 0.95:
            raise ValueError("La confianza del detector debe estar entre 0,3 y 0,95.")

    def con(self, cambios: dict) -> "Ajustes":
        """Una copia con los cambios. Lanza ValueError si alguno no es válido."""
        if not isinstance(cambios, dict) or not set(cambios) <= set(self.__dataclass_fields__):
            raise ValueError("Hay un ajuste desconocido.")
        datos = {c: getattr(self, c) for c in self.__dataclass_fields__} | cambios
        if "calidad" in cambios:
            datos["calidad"] = LimitesCalidad.desde(asdict(self.calidad) | cambios["calidad"])
        if "identidad" in cambios:
            datos["identidad"] = LimitesIdentidad.desde(
                asdict(self.identidad) | cambios["identidad"]
            )
        try:
            datos["modo"], datos["estrategia"] = (
                Modo(datos["modo"]),
                Estrategia(datos["estrategia"]),
            )
        except ValueError as error:
            raise ValueError("Ese modo o estrategia no existe.") from error
        return Ajustes(**datos)

    def describir(self) -> dict:
        return asdict(self)
