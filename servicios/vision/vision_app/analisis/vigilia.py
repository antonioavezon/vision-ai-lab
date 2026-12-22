"""Mide si la persona parece despierta, a partir de cuánto cierra los ojos. No interviene la IA.

Un parpadeo normal dura de 0,1 a 0,5 segundos y se alarga con el sueño (docs/07, sección 13).
Se miden dos cosas:
  - cuánto llevan cerrados los ojos: un cierre largo pide un aviso inmediato;
  - PERCLOS: qué parte del último minuto han estado cerrados. Es la medida más estudiada.

Es una demostración. No sirve para conducir ni para diagnosticar nada.
"""

import threading
from collections import deque

from ..contratos import EstadoVigilia, Vigilancia

PERIODO_S = 60.0
PASO_MAXIMO_S = 0.1  # tras una pausa, una sola imagen no vale por todo el tiempo perdido
APERTURA_MINIMA_S = 0.07  # abrir los ojos en una sola imagen suele ser un error del modelo
PERDIDA_MAXIMA_S = 0.5  # perder la cara menos tiempo no interrumpe un cierre
OBSERVACION_MINIMA_S = 10.0  # antes no se opina
# Elegidos por este proyecto, sin validar con personas: no hay un límite aceptado por todos.
PERCLOS_SOMNOLIENTO = 0.15
LARGOS_SOMNOLIENTO = 2


class Vigilia:
    """Se comparte entre el análisis, que la alimenta, y el canal, que puede reiniciarla."""

    def __init__(self):
        self._cerrojo = threading.Lock()
        self.reiniciar()

    def reiniciar(self) -> None:
        with self._cerrojo:
            self._pasos: deque[tuple[float, float, bool]] = deque()  # instante, duración, cerrados
            self._cierres: deque[tuple[float, float]] = deque()  # fin y duración
            self._previo: float | None = None
            self._cierre_desde: float | None = None
            self._ultimo_cerrado = 0.0

    def observar(self, cerrados: bool | None, instante: float, largo_s: float) -> Vigilancia:
        """«cerrados» es None si no se ven los ojos: ese tiempo no cuenta."""
        with self._cerrojo:
            paso = 0.0 if self._previo is None else min(instante - self._previo, PASO_MAXIMO_S)
            self._previo = instante
            if cerrados is None:
                if instante - self._ultimo_cerrado >= PERDIDA_MAXIMA_S:
                    self._terminar_cierre()
            else:
                self._pasos.append((instante, paso, cerrados))
                if cerrados:
                    if self._cierre_desde is None:
                        self._cierre_desde = instante
                    self._ultimo_cerrado = instante
                elif instante - self._ultimo_cerrado >= APERTURA_MINIMA_S:
                    self._terminar_cierre()
            for cola in (self._pasos, self._cierres):
                while cola and cola[0][0] < instante - PERIODO_S:
                    cola.popleft()
            return self._describir(largo_s)

    def _terminar_cierre(self) -> None:
        if self._cierre_desde is not None:
            duracion = self._ultimo_cerrado - self._cierre_desde
            self._cierres.append((self._ultimo_cerrado, duracion))
            self._cierre_desde = None

    def _describir(self, largo_s: float) -> Vigilancia:
        actual = 0.0 if self._cierre_desde is None else self._ultimo_cerrado - self._cierre_desde
        observado = sum(d for _, d, _ in self._pasos)
        cerrado = sum(d for _, d, si in self._pasos if si)
        largos = sum(d >= largo_s for _, d in self._cierres)
        perclos = cerrado / observado if observado else 0.0
        if actual >= largo_s:
            estado = EstadoVigilia.OJOS_CERRADOS
        elif observado < OBSERVACION_MINIMA_S:
            estado = EstadoVigilia.OBSERVANDO
        elif perclos >= PERCLOS_SOMNOLIENTO or largos >= LARGOS_SOMNOLIENTO:
            estado = EstadoVigilia.SOMNOLIENTO
        else:
            estado = EstadoVigilia.DESPIERTO
        return Vigilancia(
            estado=estado,
            cerrados_s=round(actual, 2),
            parpadeos=len(self._cierres) - largos,
            largos=largos,
            perclos=round(perclos, 3),
            observado_s=round(observado, 1),
        )
