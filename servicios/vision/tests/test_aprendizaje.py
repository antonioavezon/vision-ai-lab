"""Aprender estados del usuario: con datos construidos y con fotografías."""

import threading
from dataclasses import asdict

import cv2
import numpy as np
import pytest
from test_deteccion import foto
from test_expresion import MODELOS, en_jpeg
from test_seguimiento import PASO, Escena, mano

from vision_app.analisis.apariencia import NINGUNA, medir_apariencia
from vision_app.analisis.aprendizaje import (
    APARIENCIA,
    CONTRAEJEMPLO,
    NOMBRES_MANO,
    RADIO_MINIMO,
    Aprendizaje,
    entrenar,
    rasgos_cara,
    rasgos_mano,
    validar,
)
from vision_app.analisis.geometria_rostro import medir_rostro
from vision_app.analisis.mediapipe_rostro import RostroMediaPipe
from vision_app.analisis.preproceso import preparar
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion
from vision_app.analisis.seguimiento_rostro import CriterioRostro, RastreadorRostro, datos_de
from vision_app.contratos import Lado
from vision_app.descripcion import describir_mano, describir_rostro

azar = np.random.default_rng(0)
RADIO = 0.1


def grupo(centro, n=4, ruido=0.02):
    return [np.array(centro) + azar.normal(0, ruido, len(centro)) for _ in range(n)]


def etiquetar(**grupos):
    return [(nombre, x) for nombre, xs in grupos.items() for x in xs]


A, B, LEJOS = [0.0, 0.0, 0.5], [1.0, 0.0, 0.5], [0.0, 1.0, 0.5]


def test_reconoce_lo_ensenado_y_calla_ante_lo_demas():
    e = entrenar(etiquetar(burla=grupo(A), serio=grupo(B)), RADIO)
    assert e.reconocer(np.array(A)).nombre == "burla"
    assert e.reconocer(np.array(B)).nombre == "serio"
    assert e.reconocer(np.array([0.5, 0.0, 0.5])) is None  # a medio camino
    assert e.reconocer(np.array([3.0, 3.0, 3.0])) is None


def test_con_menos_de_tres_ejemplos_no_se_usa():
    assert entrenar(etiquetar(burla=grupo(A, 2)), RADIO) is None
    e = entrenar(etiquetar(burla=grupo(A, 2), serio=grupo(B, 3)), RADIO)
    assert set(e.radios) == {"serio"}
    assert entrenar([], RADIO) is None


def test_entrenar_aprende_que_rasgos_importan():
    """El segundo rasgo varía al azar dentro de cada estado: debe acabar pesando poco."""

    def ruidoso(centro):
        return [np.array([centro, azar.uniform(0, 1), 0.5]) for _ in range(6)]

    e = entrenar(etiquetar(burla=ruidoso(0.0), serio=ruidoso(1.0)), RADIO)
    assert e.pesos[0] > 3 * e.pesos[1]
    assert e.pesos.sum() == pytest.approx(1)
    assert e.reconocer(np.array([0.0, 0.9, 0.5])).nombre == "burla"


def test_un_contraejemplo_corrige_un_falso_reconocimiento():
    ejemplos = etiquetar(burla=grupo(A))
    parecido = np.array([0.12, 0.0, 0.5])
    assert entrenar(ejemplos, RADIO).reconocer(parecido).nombre == "burla"
    e = entrenar([*ejemplos, (CONTRAEJEMPLO, parecido)], RADIO)
    assert e.reconocer(parecido) is None
    assert e.reconocer(np.array(A)).nombre == "burla"


def test_la_validacion_no_mira_el_ejemplo_que_evalua():
    raro = [("burla", np.array(LEJOS))]
    v = validar(etiquetar(burla=grupo(A, 5), serio=grupo(B, 5)) + raro, RADIO)
    assert v == {"burla": {"burla": 5, "ninguno": 1}, "serio": {"serio": 5}}
    assert validar(etiquetar(burla=grupo(A, 3)), RADIO) == {}  # aún no se puede medir


# --- Manos ---------------------------------------------------------------------


def cuadro_mano(m):
    puntos = [(p.x, p.y, p.z) for p in m.mano.puntos_metros]
    return {"lado": m.mano.lado, "puntos_metros": puntos}


def test_los_rasgos_de_la_mano_no_dependen_del_tamano_ni_del_lado():
    c = cuadro_mano(mano(extendidos=2))
    p = np.array(c["puntos_metros"])
    base = rasgos_mano(Lado.DERECHA, p)
    assert len(base) == len(NOMBRES_MANO)
    assert rasgos_mano(Lado.DERECHA, p * 1.4) == pytest.approx(base)
    assert rasgos_mano(Lado.IZQUIERDA, p * (-1, 1, 1)) == pytest.approx(base)


def test_una_postura_ensenada_aparece_y_desaparece():
    escena = Escena(ventana_ms=0)
    aprendizaje = escena.rastreador._aprendizaje
    ejemplo = [cuadro_mano(mano(extendidos=2))] * 3
    info = aprendizaje.aprender("manos", [("cuernos", ejemplo)] * 3)
    assert info["radios"] == {"cuernos": RADIO_MINIMO["manos"]}
    assert info["pesos"] == []  # con un solo estado no hay nada que distinguir

    def ver(m):
        escena.t += PASO
        return describir_mano(escena.rastreador.seguir((m,), 1280, 720, escena.t)[0])

    assert ver(mano(extendidos=2))["postura"]["nombre"] == "cuernos"
    otra = ver(mano(extendidos=4))
    assert otra["postura"] is None
    assert otra["parecidos"]["cuernos"] > RADIO_MINIMO["manos"]
    aprendizaje.aprender("manos", [])
    assert ver(mano(extendidos=2))["postura"] is None


# --- Cara ----------------------------------------------------------------------


@pytest.fixture(scope="module")
def modelo():
    m = RostroMediaPipe(MODELOS / "face_landmarker.task")
    yield m
    m.cerrar()


def mirar(modelo, imagen, veces=5):
    rgb = preparar(en_jpeg(imagen), imagen.shape[1]).rgb
    mirar.t += 1
    return [modelo.detectar(rgb, mirar.t + i / 30) for i in range(veces)][-1]


mirar.t = 0.0


def pintar_lengua(imagen, rostro):
    alto, ancho = imagen.shape[:2]
    p = np.array([(q.x * ancho, q.y * alto) for q in rostro.puntos])
    fin = p[17] + (p[152] - p[17]) * 0.45
    ejes = (int(np.linalg.norm(p[61] - p[291]) * 0.24), int(np.linalg.norm(fin - p[13]) / 2))
    centro = tuple(((p[13] + fin) / 2).astype(int).tolist())
    return cv2.ellipse(imagen.copy(), centro, ejes, 0, 0, 360, (105, 95, 205), -1)


def test_la_lengua_y_las_arrugas_se_notan(modelo):
    imagen = foto("dos_manos.jpg")
    alto, ancho = imagen.shape[:2]
    r = mirar(modelo, imagen)
    p = np.array([(q.x * ancho, q.y * alto) for q in r.puntos])
    arrugada = imagen.copy()
    for d in (-0.15, 0.0, 0.15):  # surcos verticales entre las cejas
        x = p[168] + (p[336] - p[107]) * d
        arriba = (p[107] + p[336]) / 2 + (p[336] - p[107]) * d
        cv2.line(arrugada, x.astype(int).tolist(), arriba.astype(int).tolist(), (40, 40, 60), 2)
    a = medir_apariencia(imagen[..., ::-1].copy(), r)
    assert set(a) == set(APARIENCIA) == set(NINGUNA)
    con_lengua = medir_apariencia(pintar_lengua(imagen, r)[..., ::-1].copy(), r)
    assert con_lengua["lengua"] > a["lengua"] + 0.4
    assert medir_apariencia(arrugada[..., ::-1].copy(), r)["entrecejo"] > a["entrecejo"] + 0.1


def test_la_luz_apenas_cambia_la_apariencia(modelo):
    imagen = foto("retrato.jpg")
    r = mirar(modelo, imagen)
    clara, oscura = (
        medir_apariencia((imagen[..., ::-1] * f).astype(np.uint8), r) for f in (1.0, 0.6)
    )
    for zona in APARIENCIA:
        assert abs(clara[zona] - oscura[zona]) < 0.2, zona


def ejemplo_de(modelo, imagen):
    alto, ancho = imagen.shape[:2]
    r = mirar(modelo, imagen)
    return r, datos_de(r, medir_rostro(r, ancho, alto))


def test_ensenar_burla_con_la_lengua_fuera(modelo):
    """El modelo de Google no mide la lengua: solo se aprende gracias a la apariencia."""
    seria = foto("dos_manos.jpg")
    burla = pintar_lengua(seria, mirar(modelo, seria))
    aprendizaje = Aprendizaje()

    def variar(imagen, n=3):
        return [
            np.clip(imagen + azar.normal(0, 8, imagen.shape), 0, 255).astype(np.uint8)
            for _ in range(n)
        ]

    ejemplos = [("burla", [ejemplo_de(modelo, i)[1]]) for i in variar(burla)]
    ejemplos += [("serio", [ejemplo_de(modelo, i)[1]]) for i in variar(seria)]
    aprendizaje.aprender("cara", ejemplos)
    alto, ancho = seria.shape[:2]
    for imagen, esperado in ((burla, "burla"), (seria, "serio"), (foto("retrato.jpg"), None)):
        rastreador = RastreadorRostro(Ajustes(), Fluctuacion(), CriterioRostro(), None, aprendizaje)
        r, _ = ejemplo_de(modelo, variar(imagen, 1)[0])
        visto = describir_rostro(rastreador.seguir(r, ancho, alto, 0.0))
        if esperado is None:
            assert (visto["aprendido"], visto["expresion"]) == (None, "feliz")
        else:
            assert visto["expresion"] == visto["aprendido"]["nombre"] == esperado
            assert "tus ejemplos" in visto["motivo"]
        assert set(visto["parecidos"]) == {"burla", "serio"}


@pytest.mark.parametrize(
    "datos", [{}, {"gestos": {}, "medidas": {}, "apariencia": {}}, {"gestos": 1}]
)
def test_datos_de_cara_invalidos(datos):
    with pytest.raises(ValueError, match="rostro"):
        rasgos_cara(datos)


def test_aprender_rechaza_lo_que_no_entiende_y_conserva_lo_anterior():
    a = Aprendizaje()
    bueno = [("cuernos", [cuadro_mano(mano(extendidos=2))])] * 3
    a.aprender("manos", bueno)
    for tema, malo in (
        ("pies", bueno),
        ("manos", [("x", [])]),
        ("manos", [("x", [{"lado": "derecha", "puntos_metros": [[0, 0]]}])]),
        ("cara", [("x", [{"gestos": {}}])]),
    ):
        with pytest.raises(ValueError, match="."):
            a.aprender(tema, malo)
    assert a.describir()["manos"]["radios"] == {"cuernos": RADIO_MINIMO["manos"]}


def test_explica_que_rasgos_distinguen(modelo):
    seria = foto("dos_manos.jpg")
    burla = ejemplo_de(modelo, pintar_lengua(seria, mirar(modelo, seria)))[1]
    ejemplos = [("burla", [burla])] * 3 + [("serio", [ejemplo_de(modelo, seria)[1]])] * 3
    pesos = Aprendizaje().aprender("cara", ejemplos)["pesos"]
    assert pesos[0] == {"rasgo": "lengua", "peso": 1.0}
    assert pesos[-1]["peso"] < 0.5


def test_se_puede_entrenar_mientras_la_camara_reconoce():
    a, fallos, fin = Aprendizaje(), [], threading.Event()
    c = cuadro_mano(mano(extendidos=2))

    def usar():
        while not fin.is_set():
            try:
                parecidos = a.leer_mano(c["lado"], c["puntos_metros"])
                a.decidir("manos", parecidos)
            except Exception as error:  # noqa: BLE001 - se comprueba abajo
                fallos.append(error)

    hilo = threading.Thread(target=usar)
    hilo.start()
    for i in range(60):
        a.aprender("manos", [(f"estado {i % 3}", [c])] * 3 if i % 4 else [])
    fin.set()
    hilo.join(5)
    assert fallos == []


def test_la_mano_construida_es_valida():
    assert asdict(mano(extendidos=2).mano)["lado"] == Lado.DERECHA
