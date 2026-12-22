"""Convierte los resultados en datos simples, listos para enviarse como JSON."""

import json
import time
from dataclasses import asdict

from .analisis import anatomia_rostro
from .analisis.anatomia import HUESOS, PUNTOS
from .analisis.apariencia import NINGUNA
from .analisis.expresion import resumir
from .analisis.geometria import ARTICULACIONES
from .contratos import (
    Aprendido,
    ClasificacionDedo,
    EstadoDedo,
    Fotograma,
    GeometriaDedo,
    ManoAnalizada,
    Punto,
    Resultado,
    RostroAnalizado,
)


def _redondear(punto: Punto, decimales: int) -> list[float]:
    return [round(v, decimales) for v in (punto.x, punto.y, punto.z)]


def _describir_dedo(
    dedo: GeometriaDedo, clasificacion: ClasificacionDedo, estable: EstadoDedo
) -> dict:
    return {
        "estado": estable,
        "estado_imagen": clasificacion.estado,  # solo con esta imagen
        "motivo": clasificacion.motivo,
        "orientacion": clasificacion.orientacion,
        "angulos": {id: a if a is None else round(a, 1) for id, a in dedo.angulos.items()},
        "huesos_cm": [round(h, 2) for h in dedo.huesos_cm],
        "rectitud": None if dedo.rectitud is None else round(dedo.rectitud, 3),
        "alejamiento": None if dedo.alejamiento is None else round(dedo.alejamiento, 3),
    }


def _describir_aprendido(aprendido: Aprendido | None) -> dict | None:
    return asdict(aprendido) if aprendido else None


def _describir_parecidos(parecidos: dict[str, float]) -> dict[str, float]:
    """Sin los contraejemplos, que no tienen nombre."""
    return {n: round(d, 3) for n, d in parecidos.items() if n}


def describir_mano(analizada: ManoAnalizada) -> dict:
    mano, geometria, seguida = analizada.mano, analizada.geometria, analizada.seguimiento
    return {
        "id": seguida.id,
        "segundos": round(seguida.segundos, 1),
        "lado": seguida.lado,
        "lado_modelo": mano.lado,  # lo que dice la IA en esta imagen
        "confianza_lado": round(mano.confianza_lado, 3),
        "recuadro": asdict(analizada.recuadro),
        "puntos_imagen": [_redondear(p, 4) for p in mano.puntos_imagen],
        # Más decimales: la interfaz repite el cálculo de los ángulos para explicarlo.
        "puntos_metros": [_redondear(p, 6) for p in mano.puntos_metros],
        "palma_cm": round(geometria.palma_cm, 2),
        "postura": _describir_aprendido(seguida.aprendido),
        "parecidos": _describir_parecidos(seguida.parecidos),
        "dedos": {
            dedo: _describir_dedo(medidas, analizada.dedos[dedo], seguida.estados[dedo])
            for dedo, medidas in geometria.dedos.items()
        },
    }


def resumir_mano(analizada: ManoAnalizada) -> dict:
    """Lo necesario para redactar y responder, sin puntos ni medidas."""
    completa = describir_mano(analizada)
    dedos = {
        nombre: {"estado": d["estado"], "orientacion": d["orientacion"]}
        for nombre, d in completa["dedos"].items()
    }
    return {c: completa[c] for c in ("id", "lado", "lado_modelo", "confianza_lado", "postura")} | {
        "dedos": dedos
    }


def resumir_rostro(analizado: RostroAnalizado) -> dict:
    """Lo necesario para redactar y responder, sin puntos."""
    lectura, visto = analizado.lectura, analizado.aprendido
    motivo = lectura.motivo
    if visto:
        distancia, radio = (f"{v:.2f}".replace(".", ",") for v in (visto.distancia, visto.radio))
        motivo = (
            f"Se parece a tus ejemplos de «{visto.nombre}»: distancia {distancia}, y se acepta "
            f"hasta {radio}. Sin ellos, las reglas dirían «{lectura.expresion}»."
        )
    return {
        "expresion": analizado.expresion,
        "expresion_reglas": lectura.expresion,
        "aprendido": _describir_aprendido(visto),
        "motivo": motivo,
        "gestos": lectura.gestos,
        "destacan": analizado.destacan,  # los que superan su límite
        "giro": round(analizado.rostro.giro, 2),
        "vigilancia": asdict(analizado.vigilancia),
        "medidas": {c: round(v, 3) for c, v in asdict(analizado.medidas).items()},
    }


def describir_rostro(analizado: RostroAnalizado) -> dict:
    rostro, una = analizado.rostro, analizado.lectura_imagen
    return resumir_rostro(analizado) | {
        "segundos": round(analizado.segundos, 1),
        "expresion_imagen": una.expresion,  # solo con esta imagen
        "gestos_imagen": resumir([rostro]),
        "gestos_modelo": {g: round(v, 3) for g, v in rostro.gestos.items()},
        "recuadro": asdict(rostro.recuadro),
        "puntos": [_redondear(p, 4) for p in rostro.puntos],
        "apariencia": NINGUNA | rostro.apariencia,
        "parecidos": _describir_parecidos(analizado.parecidos),
    }


def hora_de(fotograma: Fotograma) -> float:
    """Convierte el instante de la imagen, que es relativo, en una hora real."""
    return time.time() - (time.monotonic() - fotograma.instante)


def describir_anatomia() -> dict:
    """Se envía una sola vez, al conectar: no cambia de un fotograma a otro."""
    return {
        "tipo": "anatomia",
        "puntos": [asdict(p) for p in PUNTOS],
        "huesos": HUESOS,
        "articulaciones": ARTICULACIONES,
        "rostro": {
            "puntos": [asdict(p) for p in anatomia_rostro.PUNTOS],
            "rasgos": anatomia_rostro.RASGOS,
            "malla": anatomia_rostro.MALLA,
        },
    }


def describir_resultado(resultado: Resultado) -> dict:
    """«manos» vale null si no hubo análisis, y [] si se analizó y no había ninguna.

    «rostro» vale null si no hay ninguno; «rostro_analizado» indica si se buscó.
    """
    fotograma, analisis = resultado.fotograma, resultado.analisis
    return {
        "hora": round(hora_de(fotograma), 3),
        "id": fotograma.id,
        "ancho": fotograma.ancho,
        "alto": fotograma.alto,
        "entrada": analisis.entrada if analisis else None,
        "ganancia": round(analisis.ganancia, 2) if analisis else None,
        "rostro_analizado": analisis.rostro_analizado if analisis else False,
        "rostro": describir_rostro(analisis.rostro) if analisis and analisis.rostro else None,
        "manos": [describir_mano(m) for m in analisis.manos] if analisis else None,
    }


def empaquetar(resultado: Resultado) -> bytes:
    cabecera = json.dumps(describir_resultado(resultado)).encode()
    return len(cabecera).to_bytes(4, "little") + cabecera + resultado.fotograma.jpeg
