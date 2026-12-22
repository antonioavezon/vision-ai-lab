"""Convierte los datos del reconocimiento en frases en español.

Trabaja con reglas, sin IA, y solo describe los datos que recibe: si algo no se sabe, lo
dice. Cada frase indica de dónde procede la información.
"""

from dataclasses import dataclass

IA, CALCULO, SISTEMA = "IA", "Cálculo", "Sistema"
NUMEROS = [
    "cero",
    "uno",
    "dos",
    "tres",
    "cuatro",
    "cinco",
    "seis",
    "siete",
    "ocho",
    "nueve",
    "diez",
]
PARTICIPIOS = (  # estado, singular, plural
    ("extendido", "extendido", "extendidos"),
    ("parcialmente doblado", "parcialmente doblado", "parcialmente doblados"),
    ("doblado", "doblado", "doblados"),
)


@dataclass(frozen=True)
class Frase:
    texto: str
    origen: str


def enumerar(elementos: list[str]) -> str:
    if len(elementos) < 2:
        return "".join(elementos)
    return f"{', '.join(elementos[:-1])} y {elementos[-1]}"


def _sujeto(dedos: list[str]) -> str:
    """«el pulgar», «el pulgar y el meñique» o «los dedos índice, medio y anular»."""
    if len(dedos) == 5:
        return "los cinco dedos"
    if len(dedos) > 2:
        return f"los dedos {enumerar(dedos)}"
    return enumerar(["el dedo medio" if d == "medio" else f"el {d}" for d in dedos])


def _mayuscula(texto: str) -> str:
    return texto[0].upper() + texto[1:]


def _describir_dedos(mano: dict, prefijo: str) -> list[Frase]:
    frases = []
    for estado, singular, plural in PARTICIPIOS:
        dedos = [d for d, datos in mano["dedos"].items() if datos["estado"] == estado]
        if dedos:
            verbo = f"está {singular}" if len(dedos) == 1 else f"están {plural}"
            frases.append(Frase(_mayuscula(f"{prefijo}{_sujeto(dedos)} {verbo}."), CALCULO))
            prefijo = ""  # basta con nombrar la mano una vez
    dudosos = [d for d, datos in mano["dedos"].items() if datos["estado"] == "indeterminado"]
    if dudosos:
        de = _sujeto(dudosos)
        de = f"d{de}" if de.startswith("el ") else f"de {de}"
        texto = f"{prefijo}no se puede determinar el estado {de}."
        frases.append(Frase(_mayuscula(texto), CALCULO))
    return frases


def _contar(mano: dict) -> int:
    return sum(datos["estado"] == "extendido" for datos in mano["dedos"].values())


def interpretar(respuesta: dict) -> list[Frase]:
    """Recibe la respuesta de «vision» en /resultado."""
    resultado = respuesta["resultado"]
    if resultado is None:
        encendida = respuesta["camara"] in ("activa", "iniciando")
        texto = "Todavía no hay imágenes." if encendida else "La cámara está apagada."
        return [Frase(texto, SISTEMA)]
    if resultado["manos"] is None:
        return [Frase("La imagen no se ha analizado: el modelo no está disponible.", SISTEMA)]

    manos = sorted(resultado["manos"], key=lambda m: m["id"])
    if not manos:
        return [Frase("No se detecta ninguna mano.", IA)]
    if len(manos) == 1:
        (mano,) = manos
        return [
            Frase(f"Se ha detectado una mano {mano['lado']}.", IA),
            *_describir_dedos(mano, ""),
            Frase(_concluir("El resultado indica", _contar(mano)), CALCULO),
        ]

    frases = [Frase(f"Se han detectado {_dos_manos(manos)}.", IA)]
    for i, mano in enumerate(manos):
        frases += _describir_dedos(mano, f"en {_nombrar(manos, i)}, ")
    total = sum(map(_contar, manos))
    return [*frases, Frase(_concluir("Entre ambas suman", total), CALCULO)]


def _concluir(inicio: str, extendidos: int) -> str:
    if extendidos == 0:
        return "No hay ningún dedo extendido."
    if extendidos == 1:
        return f"{inicio} un dedo extendido."
    return f"{inicio} {NUMEROS[extendidos]} dedos extendidos."


def _dos_manos(manos: list[dict]) -> str:
    lados = [m["lado"] for m in manos]
    if lados[0] == lados[1]:
        return f"dos manos, y ambas parecen {lados[0]}s"
    return "dos manos, la derecha y la izquierda"


def _nombrar(manos: list[dict], indice: int) -> str:
    if manos[0]["lado"] != manos[1]["lado"]:
        return f"la {manos[indice]['lado']}"
    return ("la primera", "la segunda")[indice]
