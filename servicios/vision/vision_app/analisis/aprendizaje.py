"""Aprende los estados que enseña el usuario: «burla», «enojado», una seña con la mano…

Es un entrenamiento de verdad, pero pequeño. Las redes de Google no cambian: sobre lo que
ellas miden se entrena un clasificador por vecinos cercanos, con los ejemplos confirmados.

  1. Cada ejemplo se resume en una lista de rasgos.
  2. Entrenar es calcular cuánto fiarse de cada rasgo: pierde peso el que varía entre los
     ejemplos de un mismo estado sin ayudar a distinguirlo de otro. Los demás conservan el
     suyo, aunque no distingan nada todavía: gracias a ellos se nota que algo es nuevo.
  3. Un estado se reconoce si se parece lo suficiente a uno de sus ejemplos y bastante más
     que a los de otro estado. Si no, no se dice nada y deciden las reglas de siempre.

Los contraejemplos («no, no es eso») cuentan como un estado más, que nunca se muestra.
"""

import itertools
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..contratos import Aprendido, Lado

CONTRAEJEMPLO = ""  # nombre reservado
MINIMO_EJEMPLOS = 3  # antes, un estado no se usa
MARGEN = 0.85  # debe estar así de más cerca que el segundo estado
HOLGURA = 1.3  # sobre la distancia entre los ejemplos de un mismo estado
SUAVIZADO = 0.02  # con pocos ejemplos, evita fiarse de un solo rasgo

PUNTAS, NUDILLOS = (4, 8, 12, 16, 20), (2, 5, 9, 13, 17)
PESO_ORIENTACION = 0.3
DEDOS = ("pulgar", "índice", "medio", "anular", "meñique")
NOMBRES_MANO = (
    *(f"distancia {a}–{b}" for a, b in itertools.combinations(DEDOS, 2)),
    *(f"distancia {d}–muñeca" for d in DEDOS),
    *(f"largo aparente del {d}" for d in DEDOS),
    *(f"orientación de la palma, {eje}" for eje in ("horizontal", "vertical", "profundidad")),
    *(f"giro de la palma, {eje}" for eje in ("horizontal", "vertical", "profundidad")),
)
# Cuánto puede variar un mismo estado. Medido con fotografías (docs/07, sección 14).
RADIO_MINIMO = {"manos": 0.16, "cara": 0.09}
# La mirada cambia sin cesar y no forma parte de una expresión.
IGNORADOS = ("eyeLook", "_neutral")
MEDIDAS = ("boca", "ancho_boca", "comisuras", "ceja_derecha", "ceja_izquierda")
APARIENCIA = ("lengua", "dientes_claros", "entrecejo", "frente")


def rasgos_mano(lado: str, puntos: Sequence[Sequence[float]]) -> np.ndarray:
    """Distancias entre dedos, respecto del tamaño de la palma, y hacia dónde apunta la mano."""
    p = np.asarray(puntos, dtype=float)
    if p.shape != (21, 3) or not np.isfinite(p).all():
        raise ValueError("Los puntos de la mano no son válidos.")
    if lado == Lado.IZQUIERDA:
        p = p * (-1, 1, 1)  # así, lo aprendido con una mano sirve para la otra
    palma = max(float(np.linalg.norm(p[9] - p[0])), 1e-6)

    def d(a: int, b: int) -> float:
        return float(np.linalg.norm(p[a] - p[b])) / palma

    distancias = [d(a, b) for a, b in itertools.combinations(PUNTAS, 2)]
    distancias += [d(a, 0) for a in PUNTAS]
    distancias += [d(a, b) for a, b in zip(PUNTAS, NUDILLOS, strict=True)]
    ancho = p[17] - p[5]
    ancho = ancho / max(float(np.linalg.norm(ancho)), 1e-6)
    return np.concatenate(
        (distancias, PESO_ORIENTACION * (p[9] - p[0]) / palma, PESO_ORIENTACION * ancho)
    )


def nombres_cara(datos: dict) -> tuple[str, ...]:
    gestos = [g for g in sorted(datos["gestos"]) if not g.startswith(IGNORADOS)]
    return (*gestos, *MEDIDAS, *APARIENCIA)


def rasgos_cara(datos: dict) -> np.ndarray:
    """«datos» reúne los gestos del modelo, las medidas y la apariencia."""
    try:
        gestos = [
            float(v) for g, v in sorted(datos["gestos"].items()) if not g.startswith(IGNORADOS)
        ]
        # Se escalan para que un cambio visible valga parecido en todos.
        medidas = [2 * float(datos["medidas"][m]) for m in MEDIDAS]
        apariencia = [float(datos["apariencia"][a]) for a in APARIENCIA]
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Los datos del rostro no son válidos.") from error
    x = np.array(gestos + medidas + apariencia)
    if not np.isfinite(x).all():
        raise ValueError("Los datos del rostro no son válidos.")
    return x


@dataclass(frozen=True)
class Entrenado:
    """Lo que se obtiene al entrenar. Sirve para reconocer y no se modifica."""

    x: np.ndarray  # un ejemplo por fila
    nombres: tuple[str, ...]  # el estado de cada fila
    pesos: np.ndarray
    radios: dict[str, float]  # hasta qué distancia se acepta cada estado
    utilidad: np.ndarray  # cuánto ayuda cada rasgo a distinguir los estados; solo informa

    def comparar(self, rasgos: np.ndarray) -> dict[str, float]:
        """Distancia al ejemplo más parecido de cada estado."""
        distancias = np.sqrt((((self.x - rasgos) ** 2) * self.pesos).sum(axis=1))
        cercana: dict[str, float] = {}
        for nombre, d in zip(self.nombres, distancias, strict=True):
            cercana[nombre] = min(float(d), cercana.get(nombre, np.inf))
        return cercana

    def decidir(self, cercana: dict[str, float]) -> Aprendido | None:
        orden = sorted(cercana, key=cercana.get)
        mejor = orden[0]
        d, radio = cercana[mejor], self.radios[mejor]
        if mejor == CONTRAEJEMPLO or d > radio:
            return None
        if len(orden) > 1 and d > MARGEN * cercana[orden[1]]:
            return None
        return Aprendido(mejor, round(d, 3), round(radio, 3))

    def reconocer(self, rasgos: np.ndarray) -> Aprendido | None:
        return self.decidir(self.comparar(rasgos))


def entrenar(ejemplos: Sequence[tuple[str, np.ndarray]], radio_minimo: float) -> Entrenado | None:
    """Usa los estados con ejemplos suficientes. None si todavía no hay ninguno."""
    cuantos = Counter(n for n, _ in ejemplos)
    utiles = [(n, x) for n, x in ejemplos if n == CONTRAEJEMPLO or cuantos[n] >= MINIMO_EJEMPLOS]
    if not any(n != CONTRAEJEMPLO for n, _ in utiles):
        return None
    nombres = tuple(n for n, _ in utiles)
    x = np.stack([v for _, v in utiles])
    y = np.array(nombres)
    estados = [e for e in dict.fromkeys(nombres) if e != CONTRAEJEMPLO]
    medias = np.stack([x[y == e].mean(axis=0) for e in estados])
    dentro = np.mean(
        [((x[y == e] - m) ** 2).mean(axis=0) for e, m in zip(estados, medias, strict=True)], axis=0
    )
    entre = medias.var(axis=0)
    pesos = (entre + SUAVIZADO) / (dentro + entre + SUAVIZADO)
    pesos = pesos / pesos.sum()
    distancias = np.sqrt((((x[:, None] - x[None]) ** 2) * pesos).sum(axis=-1))
    np.fill_diagonal(distancias, np.inf)
    radios = {CONTRAEJEMPLO: 0.0} if CONTRAEJEMPLO in nombres else {}
    for e in estados:
        propia = distancias[np.ix_(y == e, y == e)].min(axis=1).max()
        radios[e] = max(radio_minimo, HOLGURA * float(propia))
    return Entrenado(x, nombres, pesos, radios, pesos * entre)


def validar(ejemplos: Sequence[tuple[str, np.ndarray]], radio_minimo: float) -> dict[str, dict]:
    """Qué respondería ante cada ejemplo si no lo hubiera visto: se aparta y se entrena sin él.

    Devuelve, por estado, cuántas veces responde cada cosa. «ninguno» es no reconocerlo.
    """
    cuantos = Counter(n for n, _ in ejemplos)
    resultado: dict[str, Counter] = {}
    for i, (nombre, rasgos) in enumerate(ejemplos):
        # Con tres, al apartar uno quedarían dos y el estado dejaría de usarse.
        if nombre == CONTRAEJEMPLO or cuantos[nombre] <= MINIMO_EJEMPLOS:
            continue
        entrenado = entrenar([*ejemplos[:i], *ejemplos[i + 1 :]], radio_minimo)
        visto = entrenado.reconocer(rasgos) if entrenado else None
        dicho = visto.nombre if visto else "ninguno"
        resultado.setdefault(nombre, Counter())[dicho] += 1
    return {n: dict(c) for n, c in resultado.items()}


def _resumir_ejemplo(tema: str, cuadros: Sequence[dict]) -> np.ndarray:
    """La mediana de sus imágenes: un parpadeo o un temblor no influyen."""
    if not cuadros:
        raise ValueError("Hay un ejemplo sin imágenes.")
    if tema == "cara":
        filas = [rasgos_cara(c) for c in cuadros]
    else:
        filas = [rasgos_mano(c.get("lado"), c.get("puntos_metros")) for c in cuadros]
    if len({f.shape for f in filas}) > 1:
        raise ValueError("Las imágenes de un ejemplo no coinciden.")
    return np.median(filas, axis=0)


class Aprendizaje:
    """Lo aprendido hasta ahora de cada tema. Lo comparten el análisis y la API."""

    def __init__(self):
        self.entrenado: dict[str, Entrenado | None] = {t: None for t in RADIO_MINIMO}
        self._pesos: dict[str, list[dict]] = {t: [] for t in RADIO_MINIMO}

    def aprender(self, tema: str, ejemplos: Sequence[tuple[str, Sequence[dict]]]) -> dict:
        """Entrena de nuevo con todos los ejemplos. Lanza ValueError si alguno no es válido."""
        if tema not in RADIO_MINIMO:
            raise ValueError("Tema desconocido.")
        preparados = [(nombre, _resumir_ejemplo(tema, c)) for nombre, c in ejemplos]
        if len({x.shape for _, x in preparados}) > 1:
            raise ValueError("Los ejemplos no coinciden entre sí.")
        radio = RADIO_MINIMO[tema]
        entrenado = entrenar(preparados, radio)
        validacion = validar(preparados, radio)
        pesos = []
        if entrenado and entrenado.utilidad.max() > 0:  # con un solo estado no hay qué distinguir
            nombres = nombres_cara(ejemplos[0][1][0]) if tema == "cara" else NOMBRES_MANO
            orden = np.argsort(-entrenado.utilidad)[:8]
            maximo = float(entrenado.utilidad.max())
            pesos = [
                {"rasgo": nombres[i], "peso": round(float(entrenado.utilidad[i]) / maximo, 2)}
                for i in orden
            ]
        # Se cambia al final y de una vez: la cámara puede estar usándolo.
        self.entrenado[tema], self._pesos[tema] = entrenado, pesos
        return self.describir()[tema] | {"validacion": validacion}

    def describir(self) -> dict:
        return {
            tema: {
                "radios": {n: round(r, 3) for n, r in e.radios.items() if n} if e else {},
                "pesos": self._pesos[tema],
            }
            for tema, e in self.entrenado.items()
        }

    def leer_mano(self, lado: str, puntos: Sequence[Sequence[float]]) -> dict[str, float]:
        """Distancia a cada postura enseñada. Vacío si no hay ninguna."""
        e = self.entrenado["manos"]
        return e.comparar(rasgos_mano(lado, puntos)) if e else {}

    def decidir(self, tema: str, cercanias: dict[str, float]) -> Aprendido | None:
        e = self.entrenado[tema]
        # Pudo entrenarse de nuevo entre una llamada y otra.
        return e.decidir(cercanias) if e and set(cercanias) == set(e.radios) else None
