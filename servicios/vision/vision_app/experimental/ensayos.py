"""Pruebas de distancia y de cantidad de personas: cuenta aciertos y fallos.

Quien hace la prueba declara la verdad (cuántas personas hay, cuáles están registradas y a qué
distancia) y aquí se compara con lo que respondió el sistema. No se guardan imágenes, vectores
ni nombres: en lo exportado, las personas son «P1», «P2»…
"""

import statistics
import threading
from collections import Counter
from dataclasses import dataclass, field

from .contratos import Estado

DURACIONES_S = (5, 10, 20, 30, 60)
CONJUNTOS = ("calibración", "evaluación")
CONDICIONES = (
    "luz natural",
    "luz artificial",
    "poca luz",
    "contraluz",
    "de frente",
    "medio perfil",
    "en movimiento",
    "con lentes",
    "cruce de personas",
    "entrada y salida",
)
TRAMOS = ((0, 30), (30, 50), (50, 80), (80, 120), (120, 160), (160, 10_000))
MAXIMOS_GUARDADOS = 200


@dataclass(frozen=True)
class Plan:
    distancia_m: float | None  # medida con cinta; el sistema no la calcula
    personas: int
    esperadas: tuple[int, ...]  # identificadores de las registradas que están presentes
    condiciones: tuple[str, ...]
    conjunto: str
    duracion_s: int
    nota: str = ""

    def __post_init__(self):
        d = self.distancia_m
        if d is not None and (type(d) not in (int, float) or not 0.2 <= d <= 30):
            raise ValueError("La distancia debe estar entre 0,2 y 30 metros.")
        if type(self.personas) is not int or not 0 <= self.personas <= 20:
            raise ValueError("Indica cuántas personas hay, de 0 a 20.")
        if len(set(self.esperadas)) != len(self.esperadas) or len(self.esperadas) > self.personas:
            raise ValueError("No puede haber más personas registradas que presentes.")
        if not set(self.condiciones) <= set(CONDICIONES):
            raise ValueError("Hay una condición desconocida.")
        if self.conjunto not in CONJUNTOS:
            raise ValueError("Elige si el ensayo es de calibración o de evaluación.")
        if self.duracion_s not in DURACIONES_S:
            raise ValueError("Duración no admitida.")


def _percentil(valores: list[float], q: float) -> float | None:
    if not valores:
        return None
    orden = sorted(valores)
    return round(orden[min(int(q * len(orden)), len(orden) - 1)], 1)


def _mediana(valores: list[float]) -> float | None:
    return round(statistics.median(valores), 1) if valores else None


@dataclass
class Ensayo:
    id: int
    plan: Plan
    contexto: dict  # modo, estrategia, resolución y ajustes vigentes
    fin: float
    analisis: int = 0
    rostros: Counter = field(default_factory=Counter)  # cuántos se vieron en cada análisis
    estados: Counter = field(default_factory=Counter)
    aciertos: Counter = field(default_factory=Counter)  # por persona esperada
    falsas: int = 0
    rechazos: int = 0
    repetidos: int = 0
    duplicados: int = 0
    dudosas: int = 0
    anchos: list[float] = field(default_factory=list)
    similitudes: list[float] = field(default_factory=list)
    totales: list[float] = field(default_factory=list)
    detecciones: list[float] = field(default_factory=list)
    latencias: list[float] = field(default_factory=list)
    recursos: list[dict] = field(default_factory=list)
    primera_identificacion_s: float | None = None
    inicio: float = 0.0
    hallados_ms: dict = field(default_factory=dict)  # por estrategia, en el modo comparación

    def anotar(self, r: dict, instante: float) -> None:
        """«r» es el resultado de un análisis, tal como se envía a la página."""
        self.analisis += 1
        caras = r["rostros"]
        self.rostros[len(caras)] += 1
        self.duplicados += r["duplicados"]
        self.totales.append(r["tiempos"]["total"])
        self.detecciones.append(r["tiempos"]["detectar"])
        self.latencias.append(r["latencia_ms"])
        self.recursos.append(r["recursos"])
        nombradas = Counter()
        for c in caras:
            self.estados[c["estado"]] += 1
            self.anchos.append(c["ancho"])
            if c["similitud"] is not None:
                self.similitudes.append(c["similitud"])
            if c["estado"] == Estado.CONOCIDO:
                nombradas[c["persona"]] += 1
        for persona, veces in nombradas.items():
            if persona in self.plan.esperadas:
                self.aciertos[persona] += 1
                self.repetidos += veces - 1  # el mismo nombre en dos rostros a la vez
                self.falsas += veces - 1
            else:
                self.falsas += veces
        ajenas = self.plan.personas - len(self.plan.esperadas)
        sin = sum(c["estado"] == Estado.SIN_COINCIDENCIA for c in caras)
        self.rechazos += max(0, sin - ajenas)
        if nombradas and self.primera_identificacion_s is None:
            self.primera_identificacion_s = round(instante - self.inicio, 2)
        for e in r.get("comparacion") or ():
            suma = self.hallados_ms.setdefault(e["nombre"], {"rostros": [], "ms": []})
            suma["rostros"].append(e["rostros"])
            suma["ms"].append(e["ms"])

    def resumir(self) -> dict:
        n, plan = self.analisis, self.plan
        esperados = n * plan.personas
        vistos = sum(min(k, plan.personas) * v for k, v in self.rostros.items())
        de_mas = sum(max(0, k - plan.personas) * v for k, v in self.rostros.items())

        def tasa(a: int, b: int) -> float | None:
            return round(a / b, 4) if b else None

        def recurso(clave: str) -> float | None:
            return _mediana([r[clave] for r in self.recursos if r.get(clave) is not None])

        duracion = max(plan.duracion_s, 1)
        return {
            "id": self.id,
            "conjunto": plan.conjunto,
            "distancia_m": plan.distancia_m,
            "personas": plan.personas,
            "registradas": len(plan.esperadas),
            "condiciones": list(plan.condiciones),
            "nota": plan.nota,
            **self.contexto,
            "analisis": n,
            "fps_analisis": round(n / duracion, 1),
            "tasa_deteccion": tasa(vistos, esperados),
            "rostros_de_mas": de_mas,
            "tasa_identificacion": tasa(sum(self.aciertos.values()), n * len(plan.esperadas)),
            "por_persona": {
                f"P{i}": tasa(self.aciertos[p], n) for i, p in enumerate(plan.esperadas, 1)
            },
            "coincidencias_falsas": self.falsas,
            "registradas_rechazadas": self.rechazos,
            "sin_evidencia": self.estados[Estado.CALIDAD],
            "ambiguas": self.estados[Estado.AMBIGUO],
            "sin_coincidencia": self.estados[Estado.SIN_COINCIDENCIA],
            "nombres_repetidos": self.repetidos,
            "duplicados_eliminados": self.duplicados,
            "asociaciones_dudosas": self.dudosas,
            "primera_identificacion_s": self.primera_identificacion_s,
            "ancho_px_mediana": _mediana(self.anchos),
            "ancho_px_por_tramo": {
                f"{a}-{b - 1}" if b < 10_000 else f"{a} o más": sum(a <= w < b for w in self.anchos)
                for a, b in TRAMOS
            },
            "similitud_mediana": round(statistics.median(self.similitudes), 3)
            if self.similitudes
            else None,
            "deteccion_ms": _mediana(self.detecciones),
            "analisis_ms": _mediana(self.totales),
            "latencia_ms": _mediana(self.latencias),
            "latencia_p95_ms": _percentil(self.latencias, 0.95),
            "cpu_pct": recurso("cpu_pct"),
            "proceso_nucleos": recurso("proceso_nucleos"),
            "proceso_ram_mib": recurso("proceso_ram_mib"),
            "cpu_c": recurso("cpu_c"),
            "estrategias": {
                k: {"rostros": statistics.median(v["rostros"]), "ms": _mediana(v["ms"])}
                for k, v in self.hallados_ms.items()
            },
        }


class Ensayos:
    """El ensayo en curso y los terminados. En memoria: se pierden al cerrar."""

    def __init__(self):
        self._cerrojo = threading.Lock()
        self._numero = 0
        self.actual: Ensayo | None = None
        self.terminados: list[dict] = []

    def empezar(self, plan: Plan, contexto: dict, instante: float) -> None:
        with self._cerrojo:
            if self.actual is not None:
                raise ValueError("Ya hay un ensayo en curso.")
            self._numero += 1
            self.actual = Ensayo(self._numero, plan, contexto, instante + plan.duracion_s)
            self.actual.inicio = instante

    def anotar(self, resultado: dict, instante: float, dudosas: int) -> None:
        with self._cerrojo:
            if (e := self.actual) is None:
                return
            if instante < e.fin:
                e.anotar(resultado, instante)
                e.dudosas += dudosas
            else:
                self.terminados = [*self.terminados, e.resumir()][-MAXIMOS_GUARDADOS:]
                self.actual = None

    def cancelar(self) -> None:
        with self._cerrojo:
            self.actual = None

    def borrar(self) -> None:
        with self._cerrojo:
            self.actual, self.terminados = None, []

    def describir(self, instante: float) -> dict:
        with self._cerrojo:
            falta = max(0.0, round(self.actual.fin - instante, 1)) if self.actual else None
            return {"faltan_s": falta, "terminados": list(self.terminados)}
