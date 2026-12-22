"""Decide qué expresión tiene un rostro a partir de sus gestos. No interviene la IA.

Describe la expresión visible, no lo que siente la persona, y no sirve para identificarla.

La sonrisa y la sorpresa se reconocen igual en casi todo el mundo. Las cejas y las comisuras,
no: hay personas que serias tienen las cejas más bajas que otras enojadas. Por eso «triste»
y «enojado» se comparan con la cara seria de la propia persona, si la guardó. Sin ella se
exige mucho más, y es probable que una tristeza leve se tome por seriedad (docs/07, sección 12).

«Serio» es el punto intermedio: ni alegre, ni triste, ni enojado. El enojo frunce el ceño, y
a veces enseña los dientes, lo que la red confunde con una sonrisa. Ni los dientes ni un ceño
leve bastan por separado: se exigen a la vez. Una sonrisa muy marcada siempre es alegría. El
modelo mide la posición de las cejas, no las arrugas de la piel, así que un ceño que apenas
las mueve pasa inadvertido.
"""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass, fields

from ..contratos import Expresion, Lectura, Rostro

PROPORCION_MINIMA = 0.5  # de las imágenes en que debe verse el rostro
UN_OJO_CERRADO = 0.5  # para un guiño, además de la diferencia entre ambos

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
    "dientes": (
        "mouthUpperUpLeft",
        "mouthUpperUpRight",
        "mouthLowerDownLeft",
        "mouthLowerDownRight",
    ),
}


COMPLETAR = {"dientes": 0.0}  # gestos que no existían en lo guardado por versiones anteriores


@dataclass(frozen=True, slots=True)
class LimitesRostro:
    """Desde qué valor cuenta cada gesto. Los «aumento» se suman a los de la cara seria."""

    sonrisa_clara: float = 0.5
    sonrisa_leve: float = 0.3
    sonrisa_leve_aumento: float = 0.15
    sorpresa_boca: float = 0.2
    sorpresa_cejas: float = 0.4
    sorpresa_ojos: float = 0.15
    ojos_cerrados: float = 0.55
    guino_diferencia: float = 0.35
    enojo_cejas: float = 0.8
    enojo_cejas_aumento: float = 0.25
    # Con la boca abierta o los dientes a la vista basta un ceño menor. Se suma al de la cara
    # seria, si se guardó.
    enojo_boca: float = 0.3
    enojo_boca_cejas: float = 0.1
    enojo_dientes: float = 0.25
    enojo_dientes_cejas: float = 0.2
    alegria_segura: float = 0.8  # desde esta sonrisa, nunca se considera enojo
    tristeza_comisuras: float = 0.2
    tristeza_comisuras_aumento: float = 0.08
    tristeza_labio: float = 0.4
    tristeza_labio_aumento: float = 0.2
    tristeza_cejas_aumento: float = 0.3
    # Lo que se desplaza la nariz respecto del centro de la cara: 0 de frente, 1,1 a unos 45°.
    # Hasta aquí una sonrisa se distingue de una cara seria (docs/07, sección 12).
    giro_maximo: float = 1.3

    def __post_init__(self):
        for campo in fields(self):
            valor, maximo = getattr(self, campo.name), 3 if campo.name == "giro_maximo" else 1
            if type(valor) not in (int, float) or not 0 < valor <= maximo:
                raise ValueError("Cada límite debe ser un número mayor que 0 y de hasta 1.")
        if self.sonrisa_leve >= self.sonrisa_clara:
            raise ValueError("La sonrisa leve debe empezar antes que la clara.")

    @classmethod
    def desde(cls, datos: dict) -> "LimitesRostro":
        """Lee lo que produce «asdict». Lanza ValueError si falta algo o no es válido."""
        if not isinstance(datos, dict) or set(datos) != {c.name for c in fields(cls)}:
            raise ValueError("Los límites están incompletos o no son números.")
        return cls(**datos)


INICIALES = LimitesRostro()


def leer_base(datos: dict | None) -> dict[str, float] | None:
    """Comprueba la cara seria recibida. Lanza ValueError si no es válida."""
    if datos is None:
        return None
    datos = COMPLETAR | datos
    correcta = set(datos) == set(GESTOS) and all(
        type(v) in (int, float) and 0 <= v <= 1 for v in datos.values()
    )
    if not correcta:
        raise ValueError("La cara seria guardada no es válida.")
    return datos


def exigencias(base: dict[str, float] | None, limites: LimitesRostro) -> dict[str, float]:
    """Desde qué valor cuenta cada gesto para esta persona."""
    u = limites
    comunes = {
        "sonrisa": u.sonrisa_clara,
        "cejas_arriba": u.sorpresa_cejas,
        "ojos_abiertos": u.sorpresa_ojos,
        "ojo_izquierdo_cerrado": u.ojos_cerrados,
        "ojo_derecho_cerrado": u.ojos_cerrados,
        "boca_abierta": u.sorpresa_boca,
        "dientes": u.enojo_dientes,
    }
    if base is None:
        propias = {
            "comisuras_abajo": u.tristeza_comisuras,
            "cejas_abajo": u.enojo_cejas,
            "cejas_juntas_arriba": u.sorpresa_cejas,
            "labio_inferior_arriba": u.tristeza_labio,
        }
    else:
        propias = {
            "comisuras_abajo": base["comisuras_abajo"] + u.tristeza_comisuras_aumento,
            "cejas_abajo": base["cejas_abajo"] + u.enojo_cejas_aumento,
            "cejas_juntas_arriba": base["cejas_juntas_arriba"] + u.tristeza_cejas_aumento,
            "labio_inferior_arriba": base["labio_inferior_arriba"] + u.tristeza_labio_aumento,
        }
    todas = comunes | propias
    return {gesto: round(todas[gesto], 3) for gesto in GESTOS}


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


def leer(
    rostros: Sequence[Rostro | None],
    base: dict[str, float] | None = None,
    limites: LimitesRostro = INICIALES,
) -> Lectura:
    """«rostros» son los de varias imágenes seguidas; None donde no se vio ninguno."""
    vistos = [r for r in rostros if r is not None]
    if not vistos or len(vistos) < len(rostros) * PROPORCION_MINIMA:
        motivo = "No se ve un rostro. Si estás de perfil o lejos, mira de frente y acércate."
        return Lectura(Expresion.NO_VISIBLE, motivo, {})
    giro = round(statistics.median(abs(r.giro) for r in vistos), 2)
    return _leer_gestos(resumir(vistos), giro, base, limites)


def _leer_gestos(
    g: dict[str, float], giro: float, base: dict[str, float] | None, limites: LimitesRostro
) -> Lectura:
    if giro > limites.giro_maximo:
        motivo = "Tu rostro está demasiado girado para leer sus gestos."
        return Lectura(Expresion.DE_LADO, motivo, {}, giro)
    return Lectura(*clasificar(g, base, limites), g, giro)


def leer_guardados(
    cuadros: Sequence[tuple[dict[str, float], float]],
    base: dict[str, float] | None,
    limites: LimitesRostro,
) -> tuple[list[Expresion], Expresion | None]:
    """Relee un ejemplo guardado: lo que se vería en cada imagen y en el conjunto.

    Cada cuadro contiene los gestos que produjo «resumir» y el giro.
    """
    cuadros = [(COMPLETAR | gestos, giro) for gestos, giro in cuadros]
    for gestos, _ in cuadros:
        if set(gestos) != set(GESTOS):
            raise ValueError("Los gestos guardados no son válidos.")
    if not cuadros:
        return [], None
    imagenes = [_leer_gestos(g, abs(giro), base, limites).expresion for g, giro in cuadros]
    medianas = {k: statistics.median(g[k] for g, _ in cuadros) for k in GESTOS}
    giro = statistics.median(abs(giro) for _, giro in cuadros)
    return imagenes, _leer_gestos(medianas, giro, base, limites).expresion


def clasificar(
    g: dict[str, float], base: dict[str, float] | None, limites: LimitesRostro
) -> tuple[Expresion, str]:
    """Se aplica la primera regla que se cumpla. El orden importa: al reír se cierran los ojos."""
    u, desde = limites, exigencias(base, limites)
    izquierdo, derecho = g["ojo_izquierdo_cerrado"], g["ojo_derecho_cerrado"]
    if min(izquierdo, derecho) >= u.ojos_cerrados and g["sonrisa"] < u.sonrisa_clara:
        return Expresion.OJOS_CERRADOS, f"Ambos ojos cerrados: {_n(min(izquierdo, derecho))}."
    if abs(izquierdo - derecho) >= u.guino_diferencia and max(izquierdo, derecho) >= UN_OJO_CERRADO:
        return Expresion.GUINO, "Un ojo está mucho más cerrado que el otro."
    reposo = base["cejas_abajo"] if base else 0.0
    for gesto, texto, minimo, ceno in (
        ("boca_abierta", "Boca abierta", u.enojo_boca, u.enojo_boca_cejas + reposo),
        ("dientes", "Dientes a la vista", u.enojo_dientes, u.enojo_dientes_cejas + reposo),
    ):
        # Enseñar los dientes es propio de la sonrisa: solo cuentan si no la hay.
        tope = u.alegria_segura if gesto == "boca_abierta" else u.sonrisa_leve
        if g[gesto] >= minimo and g["cejas_abajo"] >= ceno and g["sonrisa"] < tope:
            motivo = (
                f"{texto} ({_n(g[gesto])}) y ceño fruncido a la vez "
                f"({_n(g['cejas_abajo'])}, desde {_n(ceno)})."
            )
            if g["sonrisa"] >= u.sonrisa_leve:
                motivo += " La boca parece sonreír, pero el ceño indica lo contrario."
            return Expresion.ENOJADO, motivo
    if g["sonrisa"] >= u.sonrisa_clara:
        motivo = f"Sonrisa clara: {_n(g['sonrisa'])}, desde {_n(u.sonrisa_clara)}."
        return Expresion.FELIZ, motivo
    cejas = max(g["cejas_juntas_arriba"], g["cejas_arriba"])
    if g["boca_abierta"] >= u.sorpresa_boca and (
        cejas >= u.sorpresa_cejas or g["ojos_abiertos"] >= u.sorpresa_ojos
    ):
        motivo = f"Boca abierta ({_n(g['boca_abierta'])}) y cejas altas u ojos muy abiertos."
        return Expresion.SORPRENDIDO, motivo

    def destaca(gesto: str) -> bool:
        return g[gesto] >= desde[gesto]

    def explicar(texto: str, gesto: str) -> str:
        if base is None:
            return f"{texto}: {_n(g[gesto])}, desde {_n(desde[gesto])}."
        return f"{texto} que en tu cara seria: {_n(g[gesto])} frente a {_n(base[gesto])}."

    mas = "Ceño más fruncido" if base else "Ceño muy fruncido"
    if destaca("cejas_abajo"):
        return Expresion.ENOJADO, explicar(mas, "cejas_abajo")
    if destaca("comisuras_abajo"):
        texto = "Comisuras más bajas" if base else "Comisuras hacia abajo"
        return Expresion.TRISTE, explicar(texto, "comisuras_abajo")
    if destaca("labio_inferior_arriba"):
        texto = "Labio inferior más alto" if base else "Labio inferior alto"
        return Expresion.TRISTE, explicar(texto, "labio_inferior_arriba")
    # Sin referencia no se usa: el centro de las cejas alto es normal en muchas personas.
    if base and destaca("cejas_juntas_arriba") and g["boca_abierta"] < u.sorpresa_boca:
        texto = "Centro de las cejas más alto"
        return Expresion.TRISTE, explicar(texto, "cejas_juntas_arriba")

    # Hay personas serias con las comisuras algo altas: con su referencia, se descuenta.
    leve = u.sonrisa_leve if base is None else base["sonrisa"] + u.sonrisa_leve_aumento
    if g["sonrisa"] >= max(leve, u.sonrisa_leve):
        return Expresion.CONTENTO, f"Sonrisa leve: {_n(g['sonrisa'])}."
    if base is None:
        return Expresion.SERIO, (
            "Ni alegre, ni triste, ni enojado: no destaca ningún gesto. "
            "Para distinguir mejor «triste» y «enojado», "
            "guarda tu cara seria."
        )
    return Expresion.SERIO, "Ni alegre, ni triste, ni enojado: casi igual que tu cara seria."
