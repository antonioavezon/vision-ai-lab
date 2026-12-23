"""Responde preguntas en español sobre un resultado del reconocimiento.

El motor inicial usa reglas: busca palabras clave en la pregunta y consulta los datos. No
hay ningún modelo de lenguaje, así que no puede añadir nada que no esté en ellos. Si no
entiende la pregunta o le faltan datos, lo dice.

Para incorporar otro motor, por ejemplo con Ollama, basta con cumplir «Motor». Recibirá un
«Momento», que es inmutable: podrá redactar de otra forma, pero no cambiar los datos. La
página seguirá mostrando los datos originales junto a cada respuesta.
"""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Protocol

from django.utils import timezone

from .interprete import (
    EXPRESIONES,
    IA,
    INTERPRETACION,
    NUMEROS,
    SISTEMA,
    decir_expresion,
    describir_cabeza,
    enumerar,
    interpretar_manos,
    interpretar_rostro,
    nombrar,
    postura,
    resumir,
)

EXTENDIDO, PARCIAL = "extendido", "parcialmente doblado"
DOBLADO, INDETERMINADO = "doblado", "indeterminado"
LADOS = ("derecha", "izquierda")


@dataclass(frozen=True)
class Momento:
    """El resultado al que se refiere una pregunta."""

    tipo: str  # actual, congelada o anterior
    hora: float
    manos: list[dict] | None  # None si la imagen no se pudo analizar
    previas: list[dict] | None = None  # el resultado distinto inmediatamente anterior
    hora_previa: float | None = None
    rostro: dict | None = None
    rostro_analizado: bool = False  # distingue «no hay rostro» de «no se buscó»
    rostro_previo: dict | None = None
    estados: tuple[str, ...] = ()  # los que enseñó el usuario

    def describir(self) -> str:
        nombre = {
            "actual": "Imagen actual, de las",
            "congelada": "Imagen congelada a las",
            "anterior": "Resultado de las",
        }[self.tipo]
        return f"{nombre} {formato_hora(self.hora)}"


@dataclass(frozen=True)
class Respuesta:
    texto: str
    origen: str
    entendida: bool = True


class Motor(Protocol):
    """Lo que debe saber hacer cualquier motor de consultas."""

    def responder(self, pregunta: str, momento: Momento) -> Respuesta: ...


class SinDatos(Exception):
    """No hay un resultado sobre el que responder. El mensaje se muestra al usuario."""


def formato_hora(hora: float) -> str:
    return timezone.localtime(datetime.fromtimestamp(hora, UTC)).strftime("%H:%M:%S")


def decimal(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


# --- Elección del momento -----------------------------------------------------


def _firma(resultado: dict) -> tuple:
    manos = [
        (m["lado"], postura(m) or "", [d["estado"] for d in m["dedos"].values()])
        for m in resultado["manos"]
    ]
    return sorted(manos), (resultado.get("rostro") or {}).get("expresion")


def elegir_momento(respuesta: dict, evento: int | None, estados: tuple[str, ...] = ()) -> Momento:
    """«respuesta» es la de «vision» en /resultado; sin «evento», se usa la imagen actual."""
    return replace(_elegir(respuesta, evento), estados=estados)


def _elegir(respuesta: dict, evento: int | None) -> Momento:
    eventos = respuesta["eventos"]
    if evento is not None:
        for i, e in enumerate(eventos):
            if e["id"] == evento:
                previo = eventos[i - 1] if i else None
                return _crear("anterior", e, previo)
        raise SinDatos("Ese resultado ya no está disponible.")

    resultado = respuesta["resultado"]
    if resultado is None:
        raise SinDatos(
            "La cámara no está entregando imágenes. Enciéndela o elige un resultado anterior."
        )
    tipo = "congelada" if respuesta["camara"] == "pausada" else "actual"
    manos = resultado["manos"]
    distintos = [e for e in eventos if manos is None or _firma(e) != _firma(resultado)]
    return _crear(tipo, resultado, distintos[-1] if distintos else None)


def _crear(tipo: str, resultado: dict, previo: dict | None) -> Momento:
    return Momento(
        tipo,
        resultado["hora"],
        resultado["manos"],
        previo and previo["manos"],
        previo and previo["hora"],
        resultado.get("rostro"),
        resultado.get("rostro_analizado", False),
        previo and previo.get("rostro"),
    )


def describir_datos(momento: Momento) -> str | None:
    """Los datos en que se basa una respuesta, para poder comprobarla."""
    if momento.manos is None:
        return None
    texto = resumir(momento.manos, momento.rostro)
    if momento.rostro and momento.rostro["gestos"]:
        gestos = [
            f"{g.replace('_', ' ')} {decimal(v)}" for g, v in momento.rostro["gestos"].items()
        ]
        texto += f" Gestos, de 0 a 1: {'; '.join(gestos)}."
    return texto


# --- Comprensión de la pregunta -----------------------------------------------


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes ni signos, para comparar palabras."""
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    letras = "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", letras).split())


# El orden importa: «a medio doblar» se reconoce antes que «doblar» y que el dedo medio.
ESTADOS = (
    (PARCIAL, r"parcialmente doblad\w*|parcial\w*|(?:a )?medio doblad?[ao]?r?s?|semidoblad\w*"),
    (INDETERMINADO, r"indeterminad\w*|sin determinar|dudos\w*"),
    (EXTENDIDO, r"extend\w*|extiend\w*|levant\w*|estir\w*|rect[ao]s?"),
    (DOBLADO, r"dobl\w*|cerrad\w*|flexion\w*|encogid\w*|plegad\w*"),
)
DEDOS = (
    ("pulgar", r"pulgar(?:es)?|dedos? gordos?"),
    ("índice", r"indices?"),
    ("medio", r"medios?|corazon"),
    ("anular", r"anular(?:es)?"),
    ("meñique", r"meniques?"),
)
DIRECCIONES = (
    ("hacia arriba", r"arriba"),
    ("hacia abajo", r"abajo"),
    ("de lado", r"de lado|al lado|hacia (?:un|el) lado|costado|horizontal\w*"),
    ("en la dirección de la cámara", r"camara|frente"),
)
# Se comprueban primero: mencionar un dedo no convierte la pregunta en respondible.
FUERA_DE_ALCANCE = (
    r"color\w*|ropa|anillo\w*|reloj|unas?|gafas|lentes|barba|bigote|pelo|cansad\w*|guap\w*"
    r"|mide\w*|miden|largo|grande|centimetros|grados|angulos?|distancia|piensa\w*|pienso"
)
IDENTIDAD = r"quien|edad|anos|nombre|persona\w*|hombre|mujer|me llamo|me conoces|genero|raza"


@dataclass(frozen=True)
class Pregunta:
    texto: str
    estado: str | None
    dedos: tuple[str, ...]
    direccion: str | None
    lados: tuple[str, ...]
    negada: bool

    def dice(self, patron: str) -> bool:
        return bool(re.search(rf"\b(?:{patron})\b", self.texto))


def comprender(texto: str) -> Pregunta:
    t = resto = normalizar(texto)
    estado = None
    for nombre, patron in ESTADOS:
        if re.search(rf"\b(?:{patron})\b", resto):
            estado = estado or nombre
            resto = re.sub(rf"\b(?:{patron})\b", " ", resto)

    def buscar(opciones) -> tuple[str, ...]:
        return tuple(n for n, p in opciones if re.search(rf"\b(?:{p})\b", resto))

    direcciones = buscar(DIRECCIONES)
    return Pregunta(
        texto=t,
        estado=estado,
        dedos=buscar(DEDOS),
        direccion=direcciones[0] if direcciones else None,
        lados=tuple(lado for lado in LADOS if re.search(rf"\b{lado}s?\b", t)),
        negada=bool(re.search(r"\bno\b", t)),
    )


# --- Respuestas ---------------------------------------------------------------


def _singular(dedo: str) -> str:
    return "el dedo medio" if dedo == "medio" else f"el {dedo}"


def _mayuscula(texto: str) -> str:
    return texto[0].upper() + texto[1:]


def _con_estado(mano: dict, estado: str) -> list[str]:
    return [d for d, datos in mano["dedos"].items() if datos["estado"] == estado]


def _plural(estado: str, cantidad: int) -> str:
    return (
        estado.replace("doblado", "doblados")
        .replace("extendido", "extendidos")
        .replace("indeterminado", "indeterminados")
        if cantidad != 1
        else estado
    )


def _cantidad(dedos: list[str], estado: str) -> str:
    n = len(dedos)
    if n == 0:
        return f"ningún dedo {estado}"
    numero = "un dedo" if n == 1 else f"{NUMEROS[n]} dedos"
    cuales = "" if n == 5 else f": {enumerar(dedos)}"
    return f"{numero} {_plural(estado, n)}{cuales}"


def _por_mano(manos: list[dict], describir: Callable[[dict], str]) -> str:
    """Una frase si hay una mano; si hay dos, una por cada una."""
    if len(manos) == 1:
        return _mayuscula(describir(manos[0])) + "."
    return " ".join(
        _mayuscula(f"en {nombrar(manos, i)}, {describir(m)}.") for i, m in enumerate(manos)
    )


def _dudas(manos: list[dict]) -> str:
    dudosos = sum(len(_con_estado(m, INDETERMINADO)) for m in manos)
    if not dudosos:
        return ""
    cuantos = "un dedo" if dudosos == 1 else f"{NUMEROS[dudosos]} dedos"
    return f" Ojo: no se pudo determinar el estado de {cuantos}, así que podría haber más."


def comparado_con(m: Momento) -> str:
    return f"Comparado con el resultado de las {formato_hora(m.hora_previa)}."


def _responder_cambio(p: Pregunta, m: Momento) -> Respuesta:
    if m.previas is None:
        return Respuesta("No hay un resultado anterior con el que comparar.", SISTEMA)
    ahora = {mano["lado"]: mano for mano in m.manos}
    antes = {mano["lado"]: mano for mano in m.previas}
    frases = [f"Ya no se ve la mano {lado}." for lado in antes if lado not in ahora]
    frases += [f"Apareció la mano {lado}." for lado in ahora if lado not in antes]
    for lado in ahora:
        if lado not in antes:
            continue
        grupos: dict[tuple[str, str], list[str]] = {}
        for dedo, datos in ahora[lado]["dedos"].items():
            previo = antes[lado]["dedos"][dedo]["estado"]
            if previo != datos["estado"]:
                grupos.setdefault((previo, datos["estado"]), []).append(dedo)
        for (de, a), dedos in grupos.items():
            quienes = enumerar([_singular(d) for d in dedos])
            verbo = "pasó" if len(dedos) == 1 else "pasaron"
            frases.append(f"En la mano {lado}, {quienes} {verbo} de {de} a {a}.")
    if not frases and len(m.manos) != len(m.previas):
        frases.append("Cambió la cantidad de manos a la vista.")
    texto = " ".join(frases) or "No cambió nada."
    return Respuesta(f"{texto} {comparado_con(m)}", INTERPRETACION)


def _responder_direccion(p: Pregunta, m: Momento) -> Respuesta:
    def describir(mano: dict) -> str:
        dedos = [d for d in _con_estado(mano, EXTENDIDO) if d in (p.dedos or mano["dedos"])]
        if p.dedos and not dedos:
            return "no lo puedo afirmar: solo indico la orientación de los dedos extendidos"
        if p.direccion:
            elegidos = [d for d in dedos if mano["dedos"][d]["orientacion"] == p.direccion]
            if not elegidos:
                return f"ningún dedo extendido apunta {p.direccion}"
            verbo = "extendido apunta" if len(elegidos) == 1 else "extendidos apuntan"
            cuantos = "un dedo" if len(elegidos) == 1 else f"{NUMEROS[len(elegidos)]} dedos"
            return f"{cuantos} {verbo} {p.direccion}: {enumerar(elegidos)}"
        if not dedos:
            return "no hay dedos extendidos, y solo de ellos indico la orientación"
        grupos: dict[str, list[str]] = {}
        for d in dedos:
            hacia = mano["dedos"][d]["orientacion"] or "sin una dirección clara"
            grupos.setdefault(hacia, []).append(d)
        partes = [f"{enumerar([_singular(d) for d in g])}, {hacia}" for hacia, g in grupos.items()]
        return f"los dedos extendidos apuntan así: {'; '.join(partes)}"

    return Respuesta(_por_mano(m.manos, describir), INTERPRETACION)


def _responder_cantidad_de_manos(p: Pregunta, m: Momento) -> Respuesta:
    if len(m.manos) == 1:
        return Respuesta(f"Detecto una mano, la {m.manos[0]['lado']}.", IA)
    return Respuesta(f"Detecto dos manos: {nombrar(m.manos, 0)} y {nombrar(m.manos, 1)}.", IA)


def _responder_estados(p: Pregunta, m: Momento) -> Respuesta:
    """¿Cuántos dedos…? y ¿qué dedos…?"""
    estado = p.estado or EXTENDIDO
    if p.negada:

        def describir(mano: dict) -> str:
            otros = [d for d in mano["dedos"] if mano["dedos"][d]["estado"] != estado]
            if not otros:
                return f"los cinco dedos están {_plural(estado, 5)}"
            detalle = [f"{d} ({mano['dedos'][d]['estado']})" for d in otros]
            verbo = "no está" if len(otros) == 1 else "no están"
            return f"{verbo} {_plural(estado, len(otros))}: {enumerar(detalle)}"

        return Respuesta(_por_mano(m.manos, describir), INTERPRETACION)

    def contar(mano: dict) -> str:
        dedos = _con_estado(mano, estado)
        return f"{'tienes' if dedos else 'no tienes'} {_cantidad(dedos, estado)}"

    texto = _por_mano(m.manos, contar)
    if len(m.manos) > 1:
        total = sum(len(_con_estado(mano, estado)) for mano in m.manos)
        texto += f" En total, {NUMEROS[total]}."
    return Respuesta(texto + (_dudas(m.manos) if estado != INDETERMINADO else ""), INTERPRETACION)


def _responder_dedos(p: Pregunta, m: Momento) -> Respuesta:
    """Preguntas sobre dedos concretos, con o sin un estado esperado."""

    def describir(mano: dict) -> str:
        partes = []
        for dedo in p.dedos:
            estado = mano["dedos"][dedo]["estado"]
            if estado == INDETERMINADO:
                partes.append(f"no se pudo determinar cómo está {_singular(dedo)}")
            else:
                partes.append(f"{_singular(dedo)} está {estado}")
        return enumerar(partes)

    texto = _por_mano(m.manos, describir)
    # «Sí» o «no» solo cuando no hay ninguna ambigüedad.
    if p.estado and not p.negada and len(m.manos) == 1:
        obtenidos = {m.manos[0]["dedos"][d]["estado"] for d in p.dedos}
        if obtenidos == {p.estado}:
            texto = f"Sí, {texto[0].lower()}{texto[1:]}"
        elif p.estado not in obtenidos and INDETERMINADO not in obtenidos:
            texto = f"No, {texto[0].lower()}{texto[1:]}"
    return Respuesta(texto, INTERPRETACION)


def _responder_postura(p: Pregunta, m: Momento) -> Respuesta:
    """¿Tengo el puño cerrado?, ¿tengo la mano abierta?"""
    buscado = EXTENDIDO if p.dice(r"manos? abiertas?|palma abierta") else DOBLADO

    def describir(mano: dict) -> str:
        otros = [d for d in mano["dedos"] if mano["dedos"][d]["estado"] != buscado]
        if not otros:
            return f"sí, los cinco dedos están {_plural(buscado, 5)}"
        detalle = [f"{_singular(d)} está {mano['dedos'][d]['estado']}" for d in otros]
        return f"no del todo: {enumerar(detalle)}"

    return Respuesta(_por_mano(m.manos, describir), INTERPRETACION)


def _responder_lado(p: Pregunta, m: Momento) -> Respuesta:
    if len(m.manos) == 2:
        return _responder_cantidad_de_manos(p, m)
    lado = m.manos[0]["lado"]
    if len(p.lados) == 1 and not p.negada:
        texto = f"Sí, es la mano {lado}." if p.lados[0] == lado else f"No, es la mano {lado}."
        return Respuesta(texto, IA)
    return Respuesta(f"Es la mano {lado}.", IA)


def _responder_confianza(p: Pregunta, m: Momento) -> Respuesta:
    def describir(mano: dict) -> str:
        valor = min(round(mano["confianza_lado"] * 100), 99)
        return f"el modelo cree que es la {mano['lado_modelo']} con una confianza del {valor} %"

    aclaracion = " No entrega ninguna confianza sobre los dedos."
    return Respuesta(_por_mano(m.manos, describir) + aclaracion, IA)


def _responder_descripcion(p: Pregunta, m: Momento) -> Respuesta:
    return Respuesta(" ".join(f.texto for f in interpretar_manos(m.manos)), INTERPRETACION)


NO_IDENTIFICO = Respuesta(
    "No sé responder a eso. No identifico a las personas ni deduzco nada sobre ellas: solo "
    "describo sus dedos y sus gestos.",
    SISTEMA,
    entendida=False,
)
NO_ENTENDIDA = Respuesta(
    "No sé responder a eso. De las manos sé cuántas hay, cuál es cada una, cómo está cada dedo y "
    "hacia dónde apunta. De la cara, tu expresión, los ojos, la boca, las cejas y hacia dónde la "
    "giras. También, qué cambió.",
    SISTEMA,
    entendida=False,
)

# Se usa la primera regla que coincida.
REGLAS: tuple[tuple[Callable[[Pregunta], bool], Callable[[Pregunta, Momento], Respuesta]], ...] = (
    (lambda p: p.dice(r"cambi\w*|diferen\w*|antes|anterior"), _responder_cambio),
    (lambda p: p.dice(r"confianza|segur[oa]s?|seguridad|certeza"), _responder_confianza),
    (
        lambda p: p.dice(r"apunt\w*|orient\w*|direccion|hacia donde") or p.direccion is not None,
        _responder_direccion,
    ),
    (
        lambda p: p.dice(r"punos?|manos? (?:abiertas?|cerradas?)|palma abierta"),
        _responder_postura,
    ),
    (
        lambda p: p.dice(
            r"cuantas manos|hay (?:alguna |una )?manos?|(?:ves|detectas) (?:alguna |mis? )?manos?"
        ),
        _responder_cantidad_de_manos,
    ),
    (
        lambda p: bool(p.dedos) and (p.estado is not None or p.dice(r"como|estado")),
        _responder_dedos,
    ),
    (
        lambda p: (
            not p.dedos and p.dice(r"dedos?") and (p.estado is not None or p.dice(r"cuantos"))
        ),
        _responder_estados,
    ),
    (lambda p: bool(p.lados) or p.dice(r"que mano|cual mano|lado"), _responder_lado),
    (
        lambda p: (
            not p.dedos
            and p.dice(
                r"que (?:es lo que )?(?:estas )?(?:viendo|ves|ve|hay|detectas|observas|muestro|reconoces)|describe\w*|descripcion|resum\w*|gesto|postura"
            )
        ),
        _responder_descripcion,
    ),
)


# --- Preguntas sobre la cara --------------------------------------------------

EXPRESION_DE = (  # el orden importa: «ojos cerrados» no es un estado de los dedos
    ("feliz", r"feliz|felices|alegre\w*"),
    ("contento", r"content[oa]"),
    ("triste", r"triste\w*|desanimad[oa]"),
    ("enojado", r"enojad[oa]|enfadad[oa]|molest[oa]|furios[oa]"),
    ("sorprendido", r"sorprendid[oa]|asombrad[oa]"),
    ("serio", r"seri[oa]"),
    ("guiño", r"guin\w*"),
)
OJOS, BOCA, CEJAS = r"ojos?|parpad\w*", r"boca|labios?|dientes", r"cejas?|ceno|frente"
SONRISA = r"sonri\w*|rei\w*|rio|riendo"
CABEZA = r"cabeza|de perfil|de lado|gir\w*|inclinad\w*"
ANIMO = r"expresion\w*|animo|(?:me|te) (?:siento|sientes|veo|ves)|como estoy"
SUENO = r"suenos?|somnolient\w*|despiert\w*|dormi\w*|durm\w*|duerm\w*"
CARA = r"caras?|rostros?"


def _expresion_pedida(p: Pregunta) -> str | None:
    return next((e for e, patron in EXPRESION_DE if p.dice(patron)), None)


def es_de_cara(p: Pregunta) -> bool:
    return _expresion_pedida(p) is not None or p.dice(
        f"{OJOS}|{BOCA}|{CEJAS}|{SONRISA}|{CABEZA}|{ANIMO}|{SUENO}|{CARA}"
    )


def _valor(rostro: dict, gesto: str) -> str:
    return decimal(rostro["gestos"][gesto])


def _cara_ojos(p: Pregunta, r: dict) -> Respuesta:
    cerrados = [lado for lado in ("izquierdo", "derecho") if f"ojo_{lado}_cerrado" in r["destacan"]]
    medida = ", ".join(f"{la} {_valor(r, f'ojo_{la}_cerrado')}" for la in ("izquierdo", "derecho"))
    if len(cerrados) == 2:
        estado = "tienes los ojos cerrados"
    elif cerrados:
        estado = f"tienes cerrado solo el ojo {cerrados[0]}"
    else:
        muy = "muy " if "ojos_abiertos" in r["destacan"] else ""
        estado = f"tienes los ojos {muy}abiertos"
    pregunta_cerrados = p.dice(r"cerrad\w*")
    texto = estado
    if len(cerrados) != 1 and (pregunta_cerrados or p.dice(r"abiert\w*")):
        texto = f"{'sí' if bool(cerrados) == pregunta_cerrados else 'no'}, {estado}"
    return Respuesta(
        f"{_mayuscula(texto)}. Cuánto se cierra cada uno, de 0 a 1: {medida}.", INTERPRETACION
    )


def _cara_boca(p: Pregunta, r: dict) -> Respuesta:
    abierta = "boca_abierta" in r["destacan"]
    estado = f"tienes la boca {'abierta' if abierta else 'cerrada o casi cerrada'}"
    if p.dice(r"abiert\w*|cerrad\w*"):
        estado = f"{'sí' if abierta == p.dice(r'abiert\w*') else 'no'}, {estado}"
    return Respuesta(f"{_mayuscula(estado)}: {_valor(r, 'boca_abierta')} de 1.", INTERPRETACION)


def _cara_cejas(p: Pregunta, r: dict) -> Respuesta:
    if {"cejas_arriba", "cejas_juntas_arriba"} & set(r["destacan"]):
        estado, arriba = "tienes las cejas levantadas", True
    elif "cejas_abajo" in r["destacan"]:
        estado, arriba = "tienes el ceño fruncido, con las cejas bajas", False
    else:
        estado, arriba = "tienes las cejas en una posición normal", None
    if p.dice(r"levant\w*|alt[ao]s?|arriba|subid\w*"):
        estado = f"{'sí' if arriba else 'no'}, {estado}"
    elif p.dice(r"baj[ao]s?|abajo|frunc\w*|arrug\w*"):
        estado = f"{'sí' if arriba is False else 'no'}, {estado}"
    medida = f"altas {_valor(r, 'cejas_arriba')}, bajas {_valor(r, 'cejas_abajo')}"
    return Respuesta(f"{_mayuscula(estado)}. De 0 a 1: {medida}.", INTERPRETACION)


def _cara_sonrisa(p: Pregunta, r: dict) -> Respuesta:
    if "sonrisa" in r["destacan"]:
        texto = "Sí, tienes una sonrisa clara"
    elif r["expresion"] == "contento":
        texto = "Un poco: tienes una sonrisa leve"
    else:
        texto = "No estás sonriendo"
    return Respuesta(f"{texto}: {_valor(r, 'sonrisa')} de 1.", INTERPRETACION)


def _cara_cabeza(p: Pregunta, r: dict) -> Respuesta:
    if cabeza := describir_cabeza(r):
        return Respuesta(f"Tienes la cabeza {cabeza}.", INTERPRETACION)
    return Respuesta("Estás casi de frente a la cámara, con la cabeza recta.", INTERPRETACION)


def _cara_vigilia(p: Pregunta, r: dict) -> Respuesta:
    v = r["vigilancia"]
    largos = {0: "ningún parpadeo largo", 1: "un parpadeo largo"}.get(
        v["largos"], f"{v['largos']} parpadeos largos"
    )
    cerrados = round(v["perclos"] * 100)
    medida = f"En el último minuto tuviste los ojos cerrados el {cerrados} % del tiempo y {largos}."
    textos = {
        "observando": "Aún no lo sé: necesito verte los ojos al menos diez segundos.",
        "despierto": f"Pareces despierto. {medida}",
        "somnoliento": f"Pareces somnoliento. {medida}",
        "ojos cerrados": f"Llevas los ojos cerrados {decimal(v['cerrados_s'])} segundos.",
    }
    return Respuesta(textos[v["estado"]], INTERPRETACION)


def _cara_expresion(p: Pregunta, r: dict) -> Respuesta:
    pedida = _expresion_pedida(p)
    texto = decir_expresion(r["expresion"])
    if pedida and not p.negada:
        parecidas = {"feliz", "contento"}
        acierta = r["expresion"] == pedida or {r["expresion"], pedida} == parecidas
        texto = f"{'Sí' if acierta else 'No lo parece'}: {texto[0].lower()}{texto[1:]}"
    return Respuesta(f"{texto} {r['motivo']}", INTERPRETACION)


def cambio_de_cara(m: Momento) -> str | None:
    """Qué cambió en el rostro, o None si nada."""
    antes, ahora = m.rostro_previo, m.rostro
    if antes is None or ahora is None:
        if antes is ahora:
            return None
        return "Apareció tu rostro." if antes is None else "Ya no se ve tu rostro."
    if antes["expresion"] == ahora["expresion"]:
        return None
    return f"Tu expresión pasó de «{antes['expresion']}» a «{ahora['expresion']}»."


REGLAS_CARA = (
    (SUENO, _cara_vigilia),
    (OJOS, _cara_ojos),
    (BOCA, _cara_boca),
    (CEJAS, _cara_cejas),
    (SONRISA, _cara_sonrisa),
    (CABEZA, _cara_cabeza),
)


def responder_cara(p: Pregunta, m: Momento) -> Respuesta:
    if not m.rostro_analizado:
        return Respuesta("En ese momento no se estaba analizando el rostro.", SISTEMA)
    if p.dice(r"cambi\w*|diferen\w*|antes|anterior"):
        if m.previas is None:
            return Respuesta("No hay un resultado anterior con el que comparar.", SISTEMA)
        return Respuesta(
            f"{cambio_de_cara(m) or 'Tu expresión no cambió.'} {comparado_con(m)}", INTERPRETACION
        )
    r = m.rostro
    if r is None:
        return Respuesta(EXPRESIONES["no visible"], IA)
    if p.dice(r"confianza|segur[oa]s?|seguridad|certeza"):
        texto = (
            "El modelo no entrega una confianza sobre la expresión, solo la fuerza de cada gesto."
        )
        return Respuesta(f"{texto} {r['motivo']}", IA)
    if p.dice(r"cuant[ao]s (?:caras|rostros)"):
        return Respuesta("Veo un rostro. Si hay varios, solo analizo el más grande.", IA)
    if _expresion_pedida(p) or p.dice(ANIMO):
        return _cara_expresion(p, r)
    regla = next((responder for patron, responder in REGLAS_CARA if p.dice(patron)), None)
    if regla is _cara_cabeza:
        return regla(p, r)
    if regla and not r["gestos"]:
        return Respuesta(EXPRESIONES["de lado"], INTERPRETACION)
    if regla:
        return regla(p, r)
    if p.dice(r"ves|detectas|hay|reconoces|como|describe\w*|viendo|que cara"):
        return Respuesta(" ".join(f.texto for f in interpretar_rostro(r)), INTERPRETACION)
    return NO_ENTENDIDA


# --- Motor --------------------------------------------------------------------

PALABRAS_MANO = r"manos?|dedos?|punos?|palma"


def responder_propio(nombre: str, p: Pregunta, m: Momento) -> Respuesta | None:
    """¿Estoy haciendo burla? None si es una expresión corriente y la cara no la muestra."""
    if m.manos is None:
        return None
    vistas = [mano["lado"] for mano in m.manos if postura(mano) == nombre]
    if vistas:
        return Respuesta(f"Sí, reconozco «{nombre}» en tu mano {vistas[0]}.", IA)
    if m.rostro and (m.rostro.get("aprendido") or {}).get("nombre") == nombre:
        return Respuesta(f"Sí, reconozco «{nombre}» en tu cara.", IA)
    if nombre in EXPRESIONES or p.dedos or p.dice(PALABRAS_MANO):
        return None  # «¿estoy enojado?» también tiene respuesta sin haberlo enseñado
    return Respuesta(f"No, ahora no reconozco «{nombre}».", INTERPRETACION)


def _responder_cambios(p: Pregunta, m: Momento, solo_manos: bool) -> Respuesta:
    """«¿Qué cambió?», sin más, se refiere a las manos y a la cara."""
    if m.previas is None or solo_manos or not m.rostro_analizado:
        return _responder_cambio(p, m)
    cara = cambio_de_cara(m)
    if cara is None:
        return _responder_cambio(p, m)
    manos = _responder_cambio(p, m)
    if manos.texto.startswith("No cambió nada."):
        return Respuesta(f"{cara} {comparado_con(m)}", INTERPRETACION)
    return Respuesta(f"{cara} {manos.texto}", INTERPRETACION)


def _describir_todo(m: Momento) -> Respuesta:
    frases = interpretar_manos(m.manos)
    if m.rostro_analizado:
        if m.rostro and not m.manos:
            frases = []  # basta con lo que sí se ve
        frases += interpretar_rostro(m.rostro) if m.rostro or m.manos else []
        if not m.rostro and not m.manos:
            return Respuesta("No se detecta ninguna mano ni ningún rostro.", IA)
    return Respuesta(" ".join(f.texto for f in frases), INTERPRETACION)


class MotorReglas:
    def responder(self, pregunta: str, momento: Momento) -> Respuesta:
        p = comprender(pregunta)
        if p.dice(IDENTIDAD):
            return NO_IDENTIFICO
        propios = (e for e in momento.estados if p.dice(re.escape(normalizar(e))))
        respuesta = next((r for e in propios if (r := responder_propio(e, p, momento))), None)
        if respuesta:
            return respuesta
        if p.dice(FUERA_DE_ALCANCE):
            return NO_ENTENDIDA
        habla_de_manos = bool(p.dedos) or p.dice(PALABRAS_MANO)
        if es_de_cara(p) and not habla_de_manos:
            return responder_cara(p, momento)
        regla = next((responder for coincide, responder in REGLAS if coincide(p)), None)
        if regla is None:
            return NO_ENTENDIDA
        if momento.manos is None:
            return Respuesta("Esa imagen no se pudo analizar, así que no lo sé.", SISTEMA)
        if regla is _responder_cambio:
            return _responder_cambios(p, momento, habla_de_manos)
        if regla is _responder_descripcion and not habla_de_manos:
            return _describir_todo(momento)
        manos = momento.manos
        # «…en la mano izquierda»: se responde solo sobre ella, salvo al preguntar por el lado.
        if len(p.lados) == 1 and regla not in (_responder_lado, _responder_cantidad_de_manos):
            manos = [m for m in manos if m["lado"] == p.lados[0]]
            if momento.manos and not manos:
                return Respuesta(f"No se detecta la mano {p.lados[0]}.", IA)
        if not manos:
            return Respuesta("No se detecta ninguna mano.", IA)
        return regla(p, Momento(momento.tipo, momento.hora, manos))


# Motor en uso. Aquí se elegirá otro cuando exista.
MOTOR: Motor = MotorReglas()
