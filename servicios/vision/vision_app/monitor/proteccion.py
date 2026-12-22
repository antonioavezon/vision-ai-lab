"""Protección térmica: decide cuánto se puede procesar según la temperatura."""

from enum import StrEnum

MINIMO_C, MAXIMO_C = 60, 98
MARGEN_REDUCCION_C = 5
MARGEN_AVISO_C = 10
LECTURAS_SEGUIDAS = 3  # una por segundo; evita reaccionar a picos breves


class Nivel(StrEnum):
    NORMAL = "normal"
    AVISO = "aviso"
    REDUCCION = "reduccion"  # se procesa uno de cada dos fotogramas
    PAUSA = "pausa"


class Proteccion:
    """Con un límite de 95 °C: avisa a 85, reduce a 90 y pausa a 95.

    Tras una pausa no se reanuda hasta bajar de 85 °C. Esa diferencia, llamada
    histéresis, evita que el sistema se pause y reanude sin parar.
    """

    def __init__(self, limite_c: int = 95):
        self.nivel = Nivel.NORMAL
        self._seguidas = 0
        self._candidato = Nivel.NORMAL
        self.fijar_limite(limite_c)

    def fijar_limite(self, limite_c: int) -> None:
        if not MINIMO_C <= limite_c <= MAXIMO_C:
            raise ValueError(f"El límite debe estar entre {MINIMO_C} y {MAXIMO_C} °C.")
        self.limite_c = limite_c

    def _nivel_para(self, temperatura: float) -> Nivel:
        if temperatura >= self.limite_c:
            return Nivel.PAUSA
        if self.nivel is Nivel.PAUSA and temperatura >= self.limite_c - MARGEN_AVISO_C:
            return Nivel.PAUSA
        if temperatura >= self.limite_c - MARGEN_REDUCCION_C:
            return Nivel.REDUCCION
        if temperatura >= self.limite_c - MARGEN_AVISO_C:
            return Nivel.AVISO
        return Nivel.NORMAL

    def actualizar(self, temperatura: float | None) -> Nivel:
        """Recibe una lectura por segundo. Sin sensor no hay protección posible."""
        propuesto = Nivel.NORMAL if temperatura is None else self._nivel_para(temperatura)
        self._seguidas = self._seguidas + 1 if propuesto is self._candidato else 1
        self._candidato = propuesto
        if self._seguidas >= LECTURAS_SEGUIDAS:
            self.nivel = propuesto
        return self.nivel
