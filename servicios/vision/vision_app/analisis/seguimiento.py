"""Sigue cada mano de una imagen a la siguiente y evita que el resultado parpadee.

Aquí no interviene la IA. Resuelve tres problemas:

1. El modelo no dice cuál es cada mano ni las entrega siempre en el mismo orden. Se
   empareja cada una con la más cercana de la imagen anterior.
2. El estado de un dedo puede variar de una imagen a otra aunque la mano esté quieta. Se
   elige el más votado durante los últimos milisegundos.
3. El modelo puede confundir la mano izquierda con la derecha por un instante. Una mano no
   cambia de lado, así que se acumulan pruebas y un error breve no basta para cambiarlo.

Todo se mide en tiempo y no en imágenes, para que funcione igual a 10 que a 30 FPS.
"""

import itertools
import math
from collections import Counter, deque
from dataclasses import dataclass, replace

from ..contratos import Aprendido, Dedo, EstadoDedo, Lado, ManoAnalizada, Seguimiento
from .aprendizaje import Aprendizaje

OLVIDO_S = 0.5  # una mano que desaparece menos tiempo conserva su identidad
SALTO_BASE = 1.2  # desplazamiento admitido entre imágenes, en largos de palma
SALTO_POR_SEGUNDO = 4.0
COSTE_OTRO_LADO = 0.6  # ayuda a no intercambiar dos manos que se cruzan
PALMA = (0, 5, 9, 13, 17)
PASO_MAXIMO_S = 0.1  # tras una pausa, una sola imagen no vale por todo el tiempo perdido
PERIODO_FLUCTUACION_S = 10.0


@dataclass(slots=True)
class Ajustes:
    """Parámetros que el usuario puede cambiar mientras la cámara funciona."""

    ventana_ms: int = 200  # medido en docs/07, sección 8
    memoria_lado_ms: int = 2000
    ventana_rostro_ms: int = 800
    parpadeo_largo_ms: int = 700  # los normales duran hasta unos 500

    def fijar_parpadeo_largo(self, ms: object) -> None:
        if type(ms) is not int or not 300 <= ms <= 3000:
            raise ValueError("El parpadeo largo debe estar entre 0,3 y 3 segundos.")
        self.parpadeo_largo_ms = ms

    def fijar(
        self, ventana_ms: object, memoria_lado_ms: object, ventana_rostro_ms: object = None
    ) -> None:
        if ventana_rostro_ms is None:
            ventana_rostro_ms = self.ventana_rostro_ms
        for valor, maximo in (
            (ventana_ms, 1500),
            (memoria_lado_ms, 5000),
            (ventana_rostro_ms, 3000),
        ):
            if type(valor) is not int or not 0 <= valor <= maximo:
                raise ValueError(
                    "La ventana debe estar entre 0 y 1500 ms (3000 en el rostro), "
                    "y la memoria entre 0 y 5000 ms."
                )
        self.ventana_ms, self.memoria_lado_ms = ventana_ms, memoria_lado_ms
        self.ventana_rostro_ms = ventana_rostro_ms


class Fluctuacion:
    """Cuenta los cambios de estado recientes, con y sin estabilizar, para compararlos."""

    def __init__(self):
        self.reiniciar()

    def reiniciar(self) -> None:
        self._sin: deque[float] = deque()
        self._con: deque[float] = deque()

    def anotar(self, instante: float, sin_estabilizar: int, estabilizados: int) -> None:
        self._sin.extend([instante] * sin_estabilizar)
        self._con.extend([instante] * estabilizados)
        for marcas in (self._sin, self._con):
            while marcas and marcas[0] < instante - PERIODO_FLUCTUACION_S:
                marcas.popleft()

    def describir(self) -> dict:
        return {"cambios_sin": len(self._sin), "cambios_con": len(self._con)}


class Votacion:
    """Elige el valor más frecuente durante los últimos milisegundos."""

    def __init__(self, inicial):
        self.actual = inicial
        self._votos: deque[tuple[float, object]] = deque()

    def votar(self, valor, instante: float, ventana_s: float):
        self._votos.append((instante, valor))
        while self._votos[0][0] < instante - ventana_s:
            self._votos.popleft()
        recuento = Counter(v for _, v in self._votos)
        ganador, votos = recuento.most_common(1)[0]
        # En caso de empate no se cambia: el valor vigente tiene preferencia.
        if votos > recuento[self.actual]:
            self.actual = ganador
        return self.actual


class LadoEstable:
    """Acumula pruebas a favor de cada lado, en segundos y según la confianza del modelo.

    El saldo tiene un máximo. Cuanto mayor es, más debe durar un error para imponerse, y a
    la vez se puede corregir un comienzo equivocado.
    """

    def __init__(self):
        self._saldo = 0.0  # positivo: derecha; negativo: izquierda
        self.actual: Lado | None = None

    def anotar(self, lado: Lado, confianza: float, segundos: float, memoria_s: float) -> Lado:
        signo = 1 if lado is Lado.DERECHA else -1
        self._saldo += signo * confianza * segundos
        self._saldo = max(-memoria_s, min(memoria_s, self._saldo))
        if self.actual is None or self._saldo * signo > 0 or memoria_s == 0:
            self.actual = lado
        return self.actual


class _Pista:
    """Una mano en seguimiento."""

    def __init__(self, id: int, mano: ManoAnalizada, instante: float):
        self.id = id
        self.inicio = self.visto = instante
        self.lado = LadoEstable()
        self.dedos = {d: Votacion(c.estado) for d, c in mano.dedos.items()}
        self.anteriores: dict[Dedo, EstadoDedo] = {d: c.estado for d, c in mano.dedos.items()}
        self.nombre = Votacion(None)  # de la postura aprendida
        self.postura: Aprendido | None = None  # la última reconocida
        self.centro = (0.0, 0.0)
        self.palma = 1.0


def _situar(mano: ManoAnalizada, ancho: int, alto: int) -> tuple[tuple[float, float], float]:
    """Centro de la palma y su tamaño, en píxeles."""
    p = [(q.x * ancho, q.y * alto) for q in mano.mano.puntos_imagen]
    centro = (sum(p[i][0] for i in PALMA) / 5, sum(p[i][1] for i in PALMA) / 5)
    return centro, max(math.dist(p[0], p[9]), math.dist(p[5], p[17]), 1.0)


class Rastreador:
    def __init__(
        self,
        ajustes: Ajustes,
        fluctuacion: Fluctuacion,
        aprendizaje: Aprendizaje | None = None,
    ):
        self._ajustes = ajustes
        self._fluctuacion = fluctuacion
        self._aprendizaje = aprendizaje or Aprendizaje()
        self._pistas: list[_Pista] = []
        self._ids = itertools.count(1)

    def seguir(
        self, manos: tuple[ManoAnalizada, ...], ancho: int, alto: int, instante: float
    ) -> tuple[ManoAnalizada, ...]:
        self._pistas = [p for p in self._pistas if instante - p.visto <= OLVIDO_S]
        lugares = [_situar(m, ancho, alto) for m in manos]
        parejas = self._emparejar(manos, lugares, instante)

        ventana = self._ajustes.ventana_ms / 1000
        memoria = self._ajustes.memoria_lado_ms / 1000
        seguidas, sin_estabilizar, estabilizados = [], 0, 0
        for i, mano in enumerate(manos):
            pista = parejas.get(i)
            if pista is None:
                pista = _Pista(next(self._ids), mano, instante)
                self._pistas.append(pista)
            transcurrido = min(instante - pista.visto, PASO_MAXIMO_S)
            pista.visto = instante
            pista.centro, pista.palma = lugares[i]
            lado = pista.lado.anotar(
                mano.mano.lado, mano.mano.confianza_lado, transcurrido, memoria
            )
            estados = {}
            for dedo, votacion in pista.dedos.items():
                estado, previo = mano.dedos[dedo].estado, votacion.actual
                estados[dedo] = votacion.votar(estado, instante, ventana)
                estabilizados += estados[dedo] is not previo
                sin_estabilizar += estado is not pista.anteriores[dedo]
                pista.anteriores[dedo] = estado
            puntos = [(p.x, p.y, p.z) for p in mano.mano.puntos_metros]
            parecidos = self._aprendizaje.leer_mano(lado, puntos)
            visto = self._aprendizaje.decidir("manos", parecidos) if parecidos else None
            if visto:
                pista.postura = visto
            nombre = pista.nombre.votar(visto.nombre if visto else None, instante, ventana)
            aprendido = pista.postura if nombre and pista.postura.nombre == nombre else None
            seguimiento = Seguimiento(
                pista.id, lado, estados, instante - pista.inicio, aprendido, parecidos
            )
            seguidas.append(replace(mano, seguimiento=seguimiento))
        self._fluctuacion.anotar(instante, sin_estabilizar, estabilizados)
        return tuple(seguidas)

    def _emparejar(self, manos, lugares, instante: float) -> dict[int, _Pista]:
        """Prueba todas las parejas posibles (son dos manos como máximo) y elige la mejor."""
        mejor: dict[int, _Pista] = {}
        mejor_puntaje = (0, 0.0)  # primero, seguir más manos; después, menor distancia
        opciones = [*self._pistas, *[None] * len(manos)]
        for eleccion in itertools.permutations(opciones, len(manos)):
            parejas, coste = {}, 0.0
            for i, pista in enumerate(eleccion):
                if pista is None:
                    continue
                centro, palma = lugares[i]
                distancia = math.dist(centro, pista.centro) / max(palma, pista.palma)
                if distancia > SALTO_BASE + SALTO_POR_SEGUNDO * (instante - pista.visto):
                    break
                otro_lado = manos[i].mano.lado is not pista.lado.actual
                parejas[i] = pista
                coste += distancia + COSTE_OTRO_LADO * otro_lado
            else:
                puntaje = (len(parejas), -coste)
                if puntaje > mejor_puntaje:
                    mejor, mejor_puntaje = parejas, puntaje
        return mejor
