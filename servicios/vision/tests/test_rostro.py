"""Puntos, medidas y estabilidad del rostro."""

import itertools
import json
import math

import pytest
from mediapipe.tasks.python import vision
from test_deteccion import foto
from test_expresion import mirar, rostro

from vision_app.analisis.anatomia_rostro import MALLA, PUNTOS, PUNTOS_POR_ROSTRO, RASGOS
from vision_app.analisis.geometria_rostro import medir_rostro
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion
from vision_app.analisis.seguimiento_rostro import CriterioRostro, RastreadorRostro
from vision_app.contratos import Expresion, Punto, Recuadro, Rostro
from vision_app.descripcion import describir_rostro

E = Expresion
OFICIALES = vision.FaceLandmarksConnections


def pares(cadenas):
    return {frozenset(p) for c in cadenas for p in itertools.pairwise(c)}


@pytest.mark.parametrize(
    ("zona", "nombres"),
    [
        ("contorno", ["FACE_OVAL"]),
        ("ceja derecha", ["RIGHT_EYEBROW"]),
        ("ceja izquierda", ["LEFT_EYEBROW"]),
        ("ojo derecho", ["RIGHT_EYE", "RIGHT_IRIS"]),
        ("ojo izquierdo", ["LEFT_EYE", "LEFT_IRIS"]),
        ("nariz", ["NOSE"]),
        ("boca", ["LIPS"]),
    ],
)
def test_los_rasgos_son_los_oficiales(zona, nombres):
    oficiales = {
        frozenset((c.start, c.end))
        for n in nombres
        for c in getattr(OFICIALES, f"FACE_LANDMARKS_{n}")
    }
    assert pares(RASGOS[zona]) == oficiales


def test_la_malla_es_la_oficial():
    oficial = {frozenset((c.start, c.end)) for c in OFICIALES.FACE_LANDMARKS_TESSELATION}
    assert {frozenset(p) for p in MALLA} == oficial


def test_los_puntos_con_nombre_pertenecen_a_su_zona():
    for p in PUNTOS:
        en_su_zona = {i for c in RASGOS[p.zona] for i in c}
        assert p.id in en_su_zona or p.id in (468, 473), p  # el centro del iris va suelto


def test_puntos_sobre_una_fotografia():
    """Posiciones medidas a ojo, en píxeles, sobre la foto de 640x960."""
    r = mirar(foto("dos_manos.jpg"))[-1]
    assert len(r.puntos) == PUNTOS_POR_ROSTRO
    x = {i: r.puntos[i].x * 640 for i in (33, 263, 61, 291)}
    y = {i: r.puntos[i].y * 960 for i in (10, 168, 1, 13, 152)}
    assert x[33] < x[263]  # el ojo derecho de la persona se ve a la izquierda
    assert x[61] < x[291]
    assert y[10] < y[168] < y[1] < y[13] < y[152]


def construido(**cambios):
    """Una cara plana de medidas conocidas, en una imagen de 1000x1000."""
    puntos = {
        10: (500, 300), 152: (500, 700), 234: (350, 500), 454: (650, 500),
        33: (400, 450), 133: (460, 450), 159: (430, 441), 145: (430, 459),
        263: (600, 450), 362: (540, 450), 386: (570, 441), 374: (570, 459),
        105: (430, 401), 334: (570, 401),
        61: (440, 600), 291: (560, 600), 13: (500, 594), 14: (500, 606),
    }  # fmt: skip
    puntos |= cambios.pop("puntos", {})
    giro = math.radians(cambios.pop("grados", 0))
    c, s = math.cos(giro), math.sin(giro)

    def girar(x, y):
        dx, dy = x - 500, y - 500
        return Punto((500 + c * dx - s * dy) / 1000, (500 + s * dx + c * dy) / 1000, 0.0)

    lista = [Punto(0.5, 0.5, 0.0)] * PUNTOS_POR_ROSTRO
    for i, (x, y) in puntos.items():
        lista[i] = girar(x, y)
    return Rostro(Recuadro(0, 0, 1, 1), {}, 0.0, tuple(lista))


def test_medidas_conocidas():
    m = medir_rostro(construido(), 1000, 1000)
    assert m.ojo_derecho == pytest.approx(18 / 60)
    assert m.ojo_izquierdo == pytest.approx(18 / 60)
    assert m.boca == pytest.approx(12 / 120)
    assert m.ancho_boca == pytest.approx(120 / 300)
    assert m.comisuras == pytest.approx(0)
    assert m.ceja_derecha == pytest.approx(40 / 200)
    assert m.inclinacion == pytest.approx(0)


def test_las_comisuras_suben_y_bajan():
    sube = construido(puntos={61: (440, 588), 291: (560, 588)})
    baja = construido(puntos={61: (440, 612), 291: (560, 612)})
    assert medir_rostro(sube, 1000, 1000).comisuras == pytest.approx(0.1)
    assert medir_rostro(baja, 1000, 1000).comisuras == pytest.approx(-0.1)


def test_inclinar_la_cabeza_solo_cambia_la_inclinacion():
    recta = medir_rostro(construido(), 1000, 1000)
    inclinada = medir_rostro(construido(grados=20), 1000, 1000)
    assert inclinada.inclinacion == pytest.approx(20)
    for medida in ("ojo_derecho", "boca", "ancho_boca", "comisuras", "ceja_izquierda"):
        assert getattr(inclinada, medida) == pytest.approx(getattr(recta, medida), abs=1e-6)


def test_una_sonrisa_real_ensancha_la_boca_y_sube_las_comisuras():
    imagenes = {n: foto(f"{n}.jpg") for n in ("retrato", "dos_manos")}
    m = {n: medir_rostro(mirar(i)[-1], i.shape[1], i.shape[0]) for n, i in imagenes.items()}
    assert m["retrato"].ancho_boca > m["dos_manos"].ancho_boca
    assert m["retrato"].comisuras > m["dos_manos"].comisuras


# --- Estabilidad --------------------------------------------------------------


def seguir(secuencia, ventana_ms=800, fps=30):
    fluctuacion = Fluctuacion()
    ajustes = Ajustes(ventana_rostro_ms=ventana_ms)
    r = RastreadorRostro(ajustes, fluctuacion, CriterioRostro())
    vistos = [r.seguir(c, 1280, 720, i / fps) for i, c in enumerate(secuencia)]
    return vistos, fluctuacion.describir()


def test_un_parpadeo_no_parpadea():
    cerrados = rostro(ojo_izquierdo_cerrado=0.9, ojo_derecho_cerrado=0.9)
    vistos, cambios = seguir([rostro()] * 30 + [cerrados] * 9 + [rostro()] * 30)  # 0,3 s
    assert {v.lectura.expresion for v in vistos} == {E.SERIO}
    assert E.OJOS_CERRADOS in {v.lectura_imagen.expresion for v in vistos}
    assert cambios == {"cambios_sin": 2, "cambios_con": 0}


def test_una_expresion_nueva_tarda_media_ventana():
    vistos, _ = seguir([rostro()] * 30 + [rostro(sonrisa=0.9)] * 30)
    retraso = next(i for i, v in enumerate(vistos[30:]) if v.lectura.expresion is E.FELIZ)
    assert retraso / 30 == pytest.approx(0.4, abs=0.07)


def test_al_volver_a_aparecer_empieza_de_nuevo():
    vistos, _ = seguir([rostro(sonrisa=0.9)] * 30 + [None] * 20 + [rostro()] * 3)
    assert vistos[30] is None
    assert vistos[-1].lectura.expresion is E.SERIO  # no recuerda la sonrisa de antes
    assert vistos[-1].segundos < 0.2


def test_la_descripcion_se_puede_enviar():
    (visto,), _ = seguir([rostro(sonrisa=0.9)])
    datos = json.loads(json.dumps(describir_rostro(visto)))
    assert datos["expresion"] == datos["expresion_imagen"] == "feliz"
    assert len(datos["puntos"]) == PUNTOS_POR_ROSTRO
