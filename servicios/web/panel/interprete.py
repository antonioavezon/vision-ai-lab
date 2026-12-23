"""Convierte los datos del reconocimiento en frases en español.

Trabaja con reglas, sin IA, y solo describe los datos que recibe: si algo no se sabe, lo
dice. Cada frase indica de dónde procede la información.
"""

from dataclasses import dataclass

IA, CALCULO, SISTEMA = "IA", "Cálculo", "Sistema"
INTERPRETACION = "Interpretación"  # reglas y límites elegidos por personas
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
    union = "e" if elementos[-1].lower().startswith(("i", "í", "hi")) else "y"
    return f"{', '.join(elementos[:-1])} {union} {elementos[-1]}"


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
            frases.append(Frase(_mayuscula(f"{prefijo}{_sujeto(dedos)} {verbo}."), INTERPRETACION))
            prefijo = ""  # basta con nombrar la mano una vez
    dudosos = [d for d, datos in mano["dedos"].items() if datos["estado"] == "indeterminado"]
    if dudosos:
        de = _sujeto(dudosos)
        de = f"d{de}" if de.startswith("el ") else f"de {de}"
        texto = f"{prefijo}no se puede determinar el estado {de}."
        frases.append(Frase(_mayuscula(texto), INTERPRETACION))
    return frases


def postura(mano: dict) -> str | None:
    """Nombre de la postura que enseñó el usuario, si la reconoce."""
    return (mano.get("postura") or {}).get("nombre")


def _decir_postura(mano: dict, inicio: str) -> list[Frase]:
    nombre = postura(mano)
    return [Frase(f"{inicio} «{nombre}», que me enseñaste.", IA)] if nombre else []


def _contar(mano: dict) -> int:
    return sum(datos["estado"] == "extendido" for datos in mano["dedos"].values())


def interpretar(respuesta: dict, ver: str = "todo") -> list[Frase]:
    """Recibe la respuesta de «vision» en /resultado. «ver»: todo, manos o cara."""
    resultado = respuesta["resultado"]
    if resultado is None:
        encendida = respuesta["camara"] in ("activa", "iniciando")
        texto = "Todavía no hay imágenes." if encendida else "La cámara está apagada."
        return [Frase(texto, SISTEMA)]
    if resultado["manos"] is None:
        return [Frase("La imagen no se ha analizado: el modelo no está disponible.", SISTEMA)]
    frases = interpretar_manos(resultado["manos"]) if ver != "cara" else []
    if ver != "manos":
        if resultado.get("rostro_analizado"):
            frases += interpretar_rostro(resultado["rostro"])
        elif ver == "cara":
            frases.append(Frase("No se está analizando el rostro.", SISTEMA))
    return frases


def interpretar_manos(manos: list[dict]) -> list[Frase]:
    manos = sorted(manos, key=lambda m: m["id"])
    if not manos:
        return [Frase("No se detecta ninguna mano.", IA)]
    if len(manos) == 1:
        (mano,) = manos
        return [
            Frase(f"Se ha detectado una mano {mano['lado']}.", IA),
            *_describir_dedos(mano, ""),
            Frase(_concluir("El resultado indica", _contar(mano)), CALCULO),
            *_decir_postura(mano, "Reconozco"),
        ]

    frases = [Frase(f"Se han detectado {_dos_manos(manos)}.", IA)]
    for i, mano in enumerate(manos):
        frases += _describir_dedos(mano, f"en {nombrar(manos, i)}, ")
        frases += _decir_postura(mano, f"En {nombrar(manos, i)} reconozco")
    total = sum(map(_contar, manos))
    return [*frases, Frase(_concluir("Entre ambas suman", total), CALCULO)]


EXPRESIONES = {
    "no visible": "No puedo verte, mírame a la cámara.",
    "de lado": "Te veo de lado, mírame a la cámara.",
    "feliz": "Te ves feliz.",
    "contento": "Te ves contento, con una sonrisa leve.",
    "triste": "Te ves triste.",
    "enojado": "Te ves enojado.",
    "sorprendido": "Te ves sorprendido.",
    "guiño": "Me estás guiñando un ojo.",
    "ojos cerrados": "Tienes los ojos cerrados.",
    "serio": "Te ves serio.",
}


def decir_expresion(nombre: str) -> str:
    """Las que enseñó el usuario no tienen frase propia."""
    return EXPRESIONES.get(nombre) or f"Reconozco «{nombre}», que me enseñaste."


GIRO_NOTABLE = 0.5  # unos 20°
INCLINACION_NOTABLE = 10  # grados


def describir_cabeza(rostro: dict) -> str | None:
    """Hacia dónde está girada o inclinada, desde el punto de vista de la persona."""
    giro, inclinacion = rostro["giro"], rostro["medidas"]["inclinacion"]
    partes = []
    if abs(giro) >= GIRO_NOTABLE:
        partes.append(f"girada hacia tu {'izquierda' if giro > 0 else 'derecha'}")
    if abs(inclinacion) >= INCLINACION_NOTABLE:
        partes.append(f"inclinada hacia tu hombro {'izquierdo' if inclinacion > 0 else 'derecho'}")
    return enumerar(partes) or None


def interpretar_rostro(rostro: dict | None) -> list[Frase]:
    if rostro is None:
        return [Frase("No se detecta ningún rostro.", IA)]
    frases = [Frase("Se ha detectado un rostro.", IA)]
    if cabeza := describir_cabeza(rostro):
        frases.append(Frase(f"Tienes la cabeza {cabeza}.", INTERPRETACION))
    aprendida = rostro["expresion"] not in EXPRESIONES
    frases.append(Frase(decir_expresion(rostro["expresion"]), IA if aprendida else INTERPRETACION))
    return frases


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


def nombrar(manos: list[dict], indice: int) -> str:
    if manos[0]["lado"] != manos[1]["lado"]:
        return f"la {manos[indice]['lado']}"
    return ("la primera", "la segunda")[indice]


def resumir(manos: list[dict], rostro: dict | None = None) -> str:
    """Versión breve para el historial: «Mano derecha: dos dedos extendidos. Cara: feliz.»"""
    partes = []
    for mano in sorted(manos, key=lambda m: m["id"]):
        dedos = [d for d, datos in mano["dedos"].items() if datos["estado"] == "extendido"]
        dudosos = sum(d["estado"] == "indeterminado" for d in mano["dedos"].values())
        if not dedos:
            texto = "ningún dedo extendido"
        elif len(dedos) == 1:
            texto = f"un dedo extendido ({dedos[0]})"
        else:
            cuales = "" if len(dedos) == 5 else f" ({enumerar(dedos)})"
            texto = f"{NUMEROS[len(dedos)]} dedos extendidos{cuales}"
        if dudosos:
            texto += f", {NUMEROS[dudosos] if dudosos > 1 else 'uno'} sin determinar"
        if nombre := postura(mano):
            texto = f"«{nombre}», {texto}"
        partes.append(f"Mano {mano['lado']}: {texto}.")
    if rostro is not None:
        partes.append(f"Cara: {rostro['expresion']}.")
    return " ".join(partes) or "Sin manos ni rostro a la vista."


def narrar_manos(manos: list[dict]) -> str:

    def cantidad(mano: dict) -> str:
        n = _contar(mano)
        if n == 0:
            return "ningún dedo extendido"
        return "un dedo extendido" if n == 1 else f"{NUMEROS[n]} dedos extendidos"

    manos = sorted(manos, key=lambda m: m["id"])
    if not manos:
        return "No veo ninguna mano."
    if len(manos) == 1:
        (mano,) = manos
        dudosos = sum(d["estado"] == "indeterminado" for d in mano["dedos"].values())
        if dudosos == 5:
            return f"He detectado una mano {mano['lado']}, pero no distingo sus dedos."
        preposicion = "sin" if _contar(mano) == 0 else "con"
        duda = ". Algún dedo no se distingue bien" if dudosos else ""
        if nombre := postura(mano):
            return f"Tu mano {mano['lado']} muestra «{nombre}»."
        return f"He detectado una mano {mano['lado']} {preposicion} {cantidad(mano)}{duda}."
    detalle = enumerar([f"en {nombrar(manos, i)}, {cantidad(m)}" for i, m in enumerate(manos)])
    return f"He detectado dos manos: {detalle}."


def narrar(resultado: dict, ver: str = "todo") -> str:
    """Frase corta para la lectura automática, donde una descripción completa cansaría."""
    manos = resultado["manos"] if ver != "cara" else []
    rostro = resultado.get("rostro") if ver != "manos" else None
    if rostro is None:
        if ver == "cara":
            return EXPRESIONES["no visible"]
        return narrar_manos(manos)
    expresion = decir_expresion(rostro["expresion"])
    return f"{narrar_manos(manos)} {expresion}" if manos else expresion
