"""Decide qué expresión tiene un rostro a partir de sus gestos. No interviene la IA.

Describe la expresión visible, no lo que siente la persona, y no sirve para identificarla.

La sonrisa y la sorpresa se reconocen igual en casi todo el mundo. Las cejas y las comisuras,
no: hay personas que serias tienen las cejas más bajas que otras enojadas. Por eso «triste»
y «enojado» se comparan con la cara seria de la propia persona, si la guardó. Sin ella se
exige mucho más, y es probable que una tristeza leve se tome por seriedad (docs/07, sección 12).
"""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from ..contratos import Rostro

# Lo que se desplaza la nariz respecto del centro de la cara: 0 de frente, 1,1 a unos 45°.
# Hasta aquí una sonrisa se distingue de una cara seria (docs/07, sección 12).
GIRO_MAXIMO = 1.3
PROPORCION_MINIMA = 0.5  # de las imágenes en que debe verse el rostro


class Expresion(StrEnum):
    NO_VISIBLE = "no visible"
    DE_LADO = "de lado"
    FELIZ = "feliz"
    CONTENTO = "contento"
    TRISTE = "triste"
    ENOJADO = "enojado"
    SORPRENDIDO = "sorprendido"
    GUINO = "guiño"
    OJOS_CERRADOS = "ojos cerrados"
    SERIO = "serio"


@dataclass(frozen=True, slots=True)
class Lectura:
    expresion: Expresion
    motivo: str
    gestos: dict[str, float]  # vacío si no se vio bien el rostro
    giro: float | None = None  # como GIRO_MAXIMO, sin signo


# Cada gesto que se consulta, con los del modelo de los que se obtiene.
GESTOS = {
    "sonrisa": ("mouthSmileLeft", "mouthSmileRight"),
    "comisuras_abajo": ("mouthFrownLeft", "mouthFrownRight"),
    "cejas_abajo": ("browDownLeft", "browDownRight"),
    "cejas_juntas_arriba": ("browInnerUp",),
    "cejas_arriba": ("browOuterUpLeft", "browOuterUpRight"),
    "ojos_abiertos": ("eyeWideLeft", "eyeWideRight"),
    "ojo_izquierdo_cerrado": ("eyeBlinkLeft",),
    "ojo_derecho_cerrado": ("eyeBlinkRight",),
    "boca_abierta": ("jawOpen",),
    "labio_inferior_arriba": ("mouthShrugLower",),
}


def resumir(rostros: Sequence[Rostro]) -> dict[str, float]:
    """Mediana de cada gesto en varias imágenes: un parpadeo no influye."""
    return {
        gesto: round(
            statistics.median(
                statistics.mean(r.gestos.get(o, 0.0) for o in origenes) for r in rostros
            ),
            3,
        )
        for gesto, origenes in GESTOS.items()
    }


def _n(valor: float) -> str:
    return f"{valor:.2f}".replace(".", ",")


def leer(rostros: Sequence[Rostro | None], base: dict[str, float] | None = None) -> Lectura:
    """«rostros» son los de varias imágenes seguidas; None donde no se vio ninguno."""
    vistos = [r for r in rostros if r is not None]
    if not vistos or len(vistos) < len(rostros) * PROPORCION_MINIMA:
        return Lectura(
            Expresion.NO_VISIBLE,
            "No se ve un rostro. Si estás de perfil o lejos, mira de frente y acércate.",
            {},
        )
    giro = round(statistics.median(abs(r.giro) for r in vistos), 2)
    if giro > GIRO_MAXIMO:
        motivo = "Tu rostro está demasiado girado para leer sus gestos."
        return Lectura(Expresion.DE_LADO, motivo, {}, giro)
    g = resumir(vistos)
    expresion, motivo = _clasificar(g, base)
    return Lectura(expresion, motivo, g, giro)


def _clasificar(g: dict[str, float], base: dict[str, float] | None) -> tuple[Expresion, str]:
    izquierdo, derecho = g["ojo_izquierdo_cerrado"], g["ojo_derecho_cerrado"]
    if min(izquierdo, derecho) >= 0.55 and g["sonrisa"] < 0.5:
        return Expresion.OJOS_CERRADOS, f"Ojos cerrados: {_n(min(izquierdo, derecho))}."
    if abs(izquierdo - derecho) >= 0.35 and max(izquierdo, derecho) >= 0.5:
        return Expresion.GUINO, "Un ojo está mucho más cerrado que el otro."
    if g["sonrisa"] >= 0.5:
        return Expresion.FELIZ, f"Sonrisa clara: {_n(g['sonrisa'])}, desde 0,50."
    cejas = max(g["cejas_juntas_arriba"], g["cejas_arriba"])
    if g["boca_abierta"] >= 0.2 and (cejas >= 0.4 or g["ojos_abiertos"] >= 0.15):
        return Expresion.SORPRENDIDO, f"Boca abierta ({_n(g['boca_abierta'])}) y cejas altas."

    if base is not None:

        def aumento(gesto: str) -> float:
            return g[gesto] - base.get(gesto, 0.0)

        if aumento("cejas_abajo") >= 0.25:
            return Expresion.ENOJADO, _comparar("Cejas más bajas", g, base, "cejas_abajo")
        if aumento("comisuras_abajo") >= 0.08:
            return Expresion.TRISTE, _comparar("Comisuras más bajas", g, base, "comisuras_abajo")
        if aumento("labio_inferior_arriba") >= 0.2:
            return Expresion.TRISTE, _comparar(
                "Labio inferior más alto", g, base, "labio_inferior_arriba"
            )
        if aumento("cejas_juntas_arriba") >= 0.3 and g["boca_abierta"] < 0.2:
            return Expresion.TRISTE, _comparar(
                "Centro de las cejas más alto", g, base, "cejas_juntas_arriba"
            )
    else:
        if g["cejas_abajo"] >= 0.8:
            return Expresion.ENOJADO, f"Cejas muy bajas: {_n(g['cejas_abajo'])}, desde 0,80."
        if g["comisuras_abajo"] >= 0.2:
            return Expresion.TRISTE, f"Comisuras hacia abajo: {_n(g['comisuras_abajo'])}."
        if g["labio_inferior_arriba"] >= 0.4:
            return Expresion.TRISTE, f"Labio inferior alto: {_n(g['labio_inferior_arriba'])}."
    # Hay personas serias con las comisuras algo altas: con su referencia, se descuenta.
    if g["sonrisa"] >= 0.3 and (base is None or g["sonrisa"] - base.get("sonrisa", 0.0) >= 0.15):
        return Expresion.CONTENTO, f"Sonrisa leve: {_n(g['sonrisa'])}, entre 0,30 y 0,50."
    if base is None:
        return Expresion.SERIO, (
            "No destaca ningún gesto. Para distinguir mejor «triste» y «enojado», "
            "guarda tu cara seria en «Cómo se decide»."
        )
    return Expresion.SERIO, "Tus gestos son casi los de tu cara seria."


def _comparar(texto: str, g: dict[str, float], base: dict[str, float], gesto: str) -> str:
    return f"{texto} que en tu cara seria: {_n(g[gesto])} frente a {_n(base.get(gesto, 0.0))}."
