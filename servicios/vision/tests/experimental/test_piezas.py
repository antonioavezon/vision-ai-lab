"""Geometría, estrategias, calidad, identidad, seguimiento, galería y ensayos, sin modelos."""

import json
import math
import stat

import numpy as np
import pytest

from vision_app.experimental.ajustes import Ajustes
from vision_app.experimental.calidad import LimitesCalidad, medir, permite_descartar
from vision_app.experimental.contratos import Calidad, Comparacion, Deteccion, Estado, Estrategia
from vision_app.experimental.ensayos import Ensayos, Plan
from vision_app.experimental.estrategias import buscar, dividir
from vision_app.experimental.galeria import ErrorGaleria, Galeria, Muestra
from vision_app.experimental.geometria import iou, unir
from vision_app.experimental.identidad import NINGUNA, Expediente, LimitesIdentidad, comparar, votar
from vision_app.experimental.seguimiento import OLVIDO_S, Rastreador

L = LimitesIdentidad()


def cara(x, y, ancho=100, alto=None, confianza=0.95):
    alto = alto or ancho * 1.3
    en = lambda a, b: (x + a * ancho, y + b * alto)
    puntos = (en(0.3, 0.4), en(0.7, 0.4), en(0.5, 0.6), en(0.35, 0.8), en(0.65, 0.8))
    return Deteccion(x, y, ancho, alto, confianza, puntos)


# --- Geometría y estrategias ----------------------------------------------------


def test_iou():
    assert iou(cara(0, 0), cara(0, 0)) == pytest.approx(1)
    assert iou(cara(0, 0, 100, 100), cara(50, 0, 100, 100)) == pytest.approx(1 / 3)
    assert iou(cara(0, 0), cara(500, 0)) == 0


def test_unir_quita_repetidos_y_recortes_pero_no_vecinos():
    entero, corrido, cortado = cara(100, 100), cara(104, 98, confianza=0.9), cara(100, 100, 40, 130)
    vecino = cara(190, 100)
    unidas, quitadas = unir([cortado, corrido, entero, vecino])
    assert vecino in unidas
    assert len(unidas) == 2
    assert cortado not in unidas
    assert quitadas == 2


@pytest.mark.parametrize("partes", [2, 3])
@pytest.mark.parametrize("solape", [0.1, 0.2, 0.3])
def test_las_regiones_cubren_todo_y_se_solapan(partes, solape):
    regiones = dividir(1920, 1080, partes, partes, solape)
    cubierto = np.zeros((1080, 1920), np.uint8)
    for x, y, w, h in regiones:
        assert x >= 0
        assert y >= 0
        assert x + w <= 1920
        assert y + h <= 1080
        cubierto[y : y + h, x : x + w] += 1
    assert len(regiones) == partes**2
    assert cubierto.min() >= 1
    assert cubierto.max() >= 4  # donde se cruzan


def detector_falso(verdad, ancho_total=1920):
    """Encuentra los rostros enteros o cortados que haya en la imagen que recibe.

    Cada píxel de la imagen contiene su propia posición, así que sabe qué zona le dieron.
    """

    def detectar(bgr):
        h, w = bgr.shape[:2]
        x0, y0 = float(bgr[0, 0, 0]), float(bgr[0, 0, 1])
        if w == 640:  # es la copia reducida, no una región
            x0, y0, escala = 0.0, 0.0, ancho_total / w
        else:
            escala = 1
        hallados = []
        for d in verdad:
            a, b = max(d.x, x0), max(d.y, y0)
            c, e = min(d.x + d.ancho, x0 + w * escala), min(d.y + d.alto, y0 + h * escala)
            if (c - a) * (e - b) > 0.4 * d.ancho * d.alto and c > a and e > b:
                puntos = tuple(((px - x0) / escala, (py - y0) / escala) for px, py in d.puntos)
                hallados.append(
                    Deteccion(
                        (a - x0) / escala,
                        (b - y0) / escala,
                        (c - a) / escala,
                        (e - b) / escala,
                        0.9,
                        puntos,
                    )
                )
        return hallados

    return detectar


def lienzo():
    y, x = np.mgrid[0:1080, 0:1920].astype(np.float32)
    return np.dstack([x, y, np.zeros_like(x)])


@pytest.mark.parametrize("estrategia", list(Estrategia))
def test_todas_las_estrategias_devuelven_las_posiciones_originales(estrategia):
    # Uno en el centro, donde se cruzan las regiones; otro en una esquina y otro en un corte.
    verdad = [cara(910, 480), cara(5, 5, 60), cara(640, 300, 80)]
    h = buscar(detector_falso(verdad), lienzo(), estrategia)
    assert len(h.detecciones) == len(verdad)
    for v in verdad:
        mejor = max(h.detecciones, key=lambda d: iou(d, v))
        assert iou(mejor, v) > 0.9
        assert np.allclose(mejor.puntos, v.puntos, atol=2)


def test_la_hibrida_solo_profundiza_si_se_le_pide():
    detectar = detector_falso([cara(910, 480)])
    assert buscar(detectar, lienzo(), Estrategia.HIBRIDA, profundizar=False).pasadas == 1
    completo = buscar(detectar, lienzo(), Estrategia.HIBRIDA)
    assert completo.pasadas == 5
    assert completo.duplicados >= 1


# --- Calidad -----------------------------------------------------------------------

azar = np.random.default_rng(0)
NITIDA = azar.integers(60, 200, (112, 112, 3), dtype=np.uint8)
ESCENA = np.zeros((1080, 1920, 3), np.uint8)


def calidad(alineada=NITIDA, d=None, **limites):
    return medir(ESCENA, alineada, d or cara(500, 300), LimitesCalidad(**limites))


@pytest.mark.parametrize(
    ("alineada", "deteccion", "motivo"),
    [
        (NITIDA, cara(500, 300, 25), "Muy pequeño"),
        (np.full((112, 112, 3), 120, np.uint8), None, "Borroso"),
        (NITIDA // 8, None, "Poca luz"),
        (np.clip(NITIDA.astype(int) // 8 + 230, 0, 255).astype(np.uint8), None, "Demasiada luz"),
        (NITIDA, cara(-60, 300), "Cortado"),
        (NITIDA, cara(500, 300, confianza=0.72), "Tapado"),
    ],
)
def test_explica_por_que_no_sirve(alineada, deteccion, motivo):
    c = calidad(alineada, deteccion)
    assert not c.suficiente
    assert any(m.startswith(motivo) for m in c.motivos), c.motivos


def test_una_cara_girada_o_inclinada_no_sirve():
    d = cara(500, 300)
    (a, b, _, e, f) = d.puntos
    girada = Deteccion(d.x, d.y, d.ancho, d.alto, 0.95, (a, b, (b[0] + 5, 380), e, f))
    assert calidad(d=girada).motivos[0].startswith("Girado")
    torcida = Deteccion(d.x, d.y, d.ancho, d.alto, 0.95, (a, (b[0], b[1] + 60), d.puntos[2], e, f))
    assert any(m.startswith("Inclinado") for m in calidad(d=torcida).motivos)


def test_los_limites_de_calidad_se_pueden_cambiar():
    assert calidad(d=cara(500, 300, 25), ancho_minimo_px=20, contraste_minimo=0).suficiente
    with pytest.raises(ValueError, match="desconocido"):
        LimitesCalidad.desde({"otro": 1})
    with pytest.raises(ValueError, match="números"):
        LimitesCalidad.desde({"nitidez_minima": "x"})


def test_para_descartar_a_alguien_hay_que_verlo_mejor():
    def con(ancho, nitidez):
        c = Calidad(ancho, nitidez, 120, 40, 0, 0, 0.9)
        return c.suficiente, permite_descartar(c, LimitesCalidad())

    assert con(45, 100) == (True, False)
    assert con(100, 30) == (True, False)
    assert con(100, 100) == (True, True)


# --- Identidad ------------------------------------------------------------------------


def vector(angulo, resto=0.0):
    v = np.zeros(128, np.float32)
    v[0], v[1], v[2] = math.cos(angulo), math.sin(angulo), resto
    return v / np.linalg.norm(v)


def test_comparar_devuelve_las_dos_personas_mas_parecidas():
    galeria = {7: np.stack([vector(0), vector(0.1)]), 9: np.stack([vector(1.5)])}
    c = comparar(vector(0.05), galeria)
    assert c.persona == 7
    assert c.similitud > 0.99
    assert c.segunda == pytest.approx(math.cos(1.45), abs=1e-3)
    assert comparar(vector(0), {}) == Comparacion(None, None, None)


@pytest.mark.parametrize(
    ("similitud", "segunda", "se_ve_bien", "voto"),
    [
        (0.70, None, True, 7),
        (0.70, 0.30, False, 7),
        (0.70, 0.65, True, None),  # dos personas casi iguales: ambigua
        (0.40, None, True, None),  # zona de incertidumbre
        (0.20, None, True, NINGUNA),
        (0.20, None, False, None),  # no se vio bien: no se afirma que sea desconocido
    ],
)
def test_voto_de_una_imagen(similitud, segunda, se_ve_bien, voto):
    assert votar(Comparacion(7, similitud, segunda), L, se_ve_bien) == voto


def expediente(*votos):
    e = Expediente()
    for i, v in enumerate(votos):
        e.anotar(i * 0.5, v, 0.6, L)
    return e


@pytest.mark.parametrize(
    ("votos", "estado"),
    [
        ((), Estado.ANALIZANDO),
        ((7, 7), Estado.ANALIZANDO),  # aún no hay tres
        ((7, 7, 7), Estado.CONOCIDO),
        ((7, None, 7, 7), Estado.CONOCIDO),
        ((NINGUNA,) * 3, Estado.SIN_COINCIDENCIA),
        ((None, None, None), Estado.AMBIGUO),
        ((7, None, None, 7, None, 7), Estado.AMBIGUO),  # solo la mitad
    ],
)
def test_se_exigen_varias_observaciones(votos, estado):
    assert expediente(*votos).estado(L, hay_galeria=True) is estado


def test_no_ver_bien_no_es_ser_desconocido():
    e = Expediente()
    for _ in range(20):
        e.anotar_mala_calidad()
    assert e.estado(L, hay_galeria=True) is Estado.CALIDAD
    assert e.estado(L, hay_galeria=False) is Estado.SIN_REFERENCIAS


def test_un_nombre_distinto_borra_lo_anterior():
    e = expediente(7, 7, 7)
    e.anotar(9, 9, 0.6, L)
    assert e.persona(L) is None
    assert (e.utiles, e.reinicios) == (1, 1)


def test_las_observaciones_se_separan_en_el_tiempo():
    e = expediente(7)
    assert not e.toca_observar(0.1, L, resuelto=False)
    assert e.toca_observar(0.31, L, resuelto=False)
    assert not e.toca_observar(0.31, L, resuelto=True)
    assert e.toca_observar(2.1, L, resuelto=True)


@pytest.mark.parametrize(
    "malo",
    [{"conocido": 0.2}, {"margen": -1}, {"observaciones": 0}, {"conocido": "x"}, {"otro": 1}],
)
def test_limites_de_identidad_invalidos(malo):
    with pytest.raises(ValueError, match="."):
        LimitesIdentidad.desde(malo)


# --- Seguimiento -------------------------------------------------------------------------


def confirmar(t, persona=7):
    for i in range(3):
        t.expediente.anotar(i, persona, 0.7, L)


def test_cada_rostro_conserva_su_numero():
    r = Rastreador()
    ids = []
    for i in range(10):
        a, b = cara(100 + 15 * i, 100), cara(900 - 10 * i, 120, 80)
        vistos = r.seguir([a, b] if i % 2 else [b, a], i / 5)
        ids.append({round(t.deteccion.ancho): t.nombre for t in vistos})
    assert all(d == {100: ids[0][100], 80: ids[0][80]} for d in ids)
    assert set(ids[0].values()) == {"Rostro 01", "Rostro 02"}


def test_al_cruzarse_se_pierde_la_identidad_y_no_se_intercambia():
    r = Rastreador()
    a, b = r.seguir([cara(100, 100), cara(700, 100)], 0.0)
    confirmar(a, 7)
    confirmar(b, 9)
    for i in range(1, 13):  # se cruzan hacia la mitad
        t = i / 5
        visibles = r.seguir([cara(100 + 50 * i, 100), cara(700 - 50 * i, 104)], t)
        nombres = {v.deteccion.x: v.expediente.persona(L) for v in visibles}
        # Nunca aparece un nombre sobre el rostro de la otra persona.
        assert nombres[100 + 50 * i] in (7, None)
        assert nombres[700 - 50 * i] in (9, None)
    assert r.dudosas >= 1


def test_reaparecer_obliga_a_confirmar_de_nuevo():
    r = Rastreador()
    (t,) = r.seguir([cara(100, 100)], 0.0)
    confirmar(t)
    r.seguir([], 0.5)
    (otra,) = r.seguir([cara(110, 100)], 1.0)
    assert otra is t
    assert otra.expediente.persona(L) is None


def test_quien_llega_mas_tarde_es_otro_rostro():
    r = Rastreador()
    (t,) = r.seguir([cara(100, 100)], 0.0)
    (nuevo,) = r.seguir([cara(100, 100)], OLVIDO_S + 0.1)
    assert (t.id, nuevo.id) == (1, 2)
    (lejos,) = r.seguir([cara(1500, 700)], OLVIDO_S + 0.3)
    assert lejos.id == 3


def test_si_cambia_la_cara_dentro_del_recuadro_se_empieza_de_nuevo():
    """Alguien ocupa el lugar de otra persona sin que el recuadro se mueva."""
    r = Rastreador()
    (t,) = r.seguir([cara(100, 100)], 0.0)
    assert t.anotar_vector(vector(0))
    confirmar(t)
    assert t.anotar_vector(vector(0.3))
    assert t.expediente.persona(L) == 7
    assert not t.anotar_vector(vector(1.5))
    assert t.expediente.persona(L) is None


# --- Galería ---------------------------------------------------------------------------------


def muestra(angulo=0.0):
    return Muestra(vector(angulo), Calidad(120, 80, 120, 40, 0.1, 2, 0.95), "de frente")


@pytest.fixture
def archivo(tmp_path):
    return tmp_path / "experimental_rostros" / "galeria.json"


def registrar(galeria, alias, *angulos):
    for a in angulos:
        persona = galeria.confirmar(galeria.proponer(muestra(a)), alias)
    return persona.id


def test_una_muestra_no_cuenta_hasta_confirmarla(archivo):
    g = Galeria(archivo, "h")
    id = g.proponer(muestra())
    assert g.vectores() == {}
    g.descartar(id)
    with pytest.raises(ErrorGaleria, match="ya no está"):
        g.confirmar(id, "Antonio")


def test_registrar_y_borrar(archivo):
    g = Galeria(archivo, "h")
    a = registrar(g, "Antonio", 0, 0.1)
    assert registrar(g, "  ANTONIO ", 0.2) == a  # es la misma persona
    b = registrar(g, "Otra", 1)
    assert {k: len(v) for k, v in g.vectores().items()} == {a: 3, b: 1}
    descrita = g.describir()["personas"][0]
    assert "vector" not in json.dumps(descrita)
    g.borrar_referencia(descrita["referencias"][0]["id"])
    assert len(g.vectores()[a]) == 2
    g.borrar_persona(a)
    assert set(g.vectores()) == {b}
    assert not archivo.exists()  # sin autorización no se escribe nada


@pytest.mark.parametrize("alias", ["", "  ", "x" * 31, "a\x00b"])
def test_alias_invalidos(archivo, alias):
    g = Galeria(archivo, "h")
    with pytest.raises(ErrorGaleria):
        g.confirmar(g.proponer(muestra()), alias)


def test_guardar_es_opcional_privado_y_reversible(archivo):
    g = Galeria(archivo, "h")
    registrar(g, "Antonio", 0)
    g.guardar()
    assert stat.S_IMODE(archivo.stat().st_mode) == 0o600
    assert stat.S_IMODE(archivo.parent.stat().st_mode) == 0o700
    registrar(g, "Antonio", 0.1)  # se actualiza sola
    otra = Galeria(archivo, "h")
    assert otra.guardada
    ((_, v),) = otra.vectores().items()
    assert np.allclose(v, [vector(0), vector(0.1)], atol=1e-6)
    otra.vaciar()
    assert not archivo.exists()
    assert not otra.guardada


@pytest.mark.parametrize("contenido", ["", "{}", '{"version": 1, "modelo": "h", "personas": [1]}'])
def test_un_archivo_danado_no_impide_arrancar_ni_se_borra(archivo, contenido):
    archivo.parent.mkdir()
    archivo.write_text(contenido)
    g = Galeria(archivo, "h")
    assert g.vectores() == {}
    assert g.aviso
    assert archivo.read_text() == contenido


def test_no_se_mezclan_vectores_de_otro_modelo(archivo):
    g = Galeria(archivo, "h")
    registrar(g, "Antonio", 0)
    g.guardar()
    otra = Galeria(archivo, "otro modelo")
    assert otra.vectores() == {}
    assert "otro modelo" in otra.aviso


# --- Ajustes y ensayos ----------------------------------------------------------------------------


def test_ajustes():
    a = Ajustes().con({"modo": "deteccion", "maximo": 8, "identidad": {"conocido": 0.5}})
    assert (a.modo, a.maximo, a.identidad.conocido, a.identidad.margen) == (
        "deteccion",
        8,
        0.5,
        0.1,
    )
    for malo in ({"modo": "x"}, {"maximo": 3}, {"fps": 30}, {"hilos": True}, {"otro": 1}, []):
        with pytest.raises(ValueError, match="."):
            a.con(malo)


def resultado(*rostros, total=20.0):
    caras = [{"estado": e, "persona": p, "similitud": s, "ancho": w} for e, p, s, w in rostros]
    return {
        "rostros": caras,
        "duplicados": 0,
        "tiempos": {"total": total, "detectar": 10.0},
        "latencia_ms": 50.0,
        "recursos": {"cpu_pct": 10, "cpu_c": 60},
    }


def plan(**cambios):
    base = {"distancia_m": 2.0, "personas": 2, "esperadas": (7,), "condiciones": ("luz natural",)}
    return Plan(**(base | {"conjunto": "evaluación", "duracion_s": 5} | cambios))


def ensayar(p, *resultados):
    e = Ensayos()
    e.empezar(p, {"modo": "identidad"}, 0.0)
    for i, r in enumerate(resultados):
        e.anotar(r, i * 0.1, 0)
    e.anotar(resultados[-1], 99.0, 0)
    return e.describir(99.0)["terminados"][0]


C, X, Q = Estado.CONOCIDO, Estado.SIN_COINCIDENCIA, Estado.CALIDAD


def test_un_ensayo_cuenta_aciertos_y_fallos():
    r = ensayar(
        plan(),
        resultado((C, 7, 0.6, 70), (X, None, 0.1, 75)),  # todo bien
        resultado((X, None, 0.3, 70), (X, None, 0.1, 75)),  # rechaza a la registrada
        resultado((C, 7, 0.6, 70), (C, 9, 0.5, 75)),  # nombra a quien no está
        resultado((Q, None, None, 20)),  # se pierde a una persona y la otra no se ve bien
    )
    assert r["tasa_deteccion"] == round(7 / 8, 4)
    assert r["tasa_identificacion"] == 0.5
    assert (r["coincidencias_falsas"], r["registradas_rechazadas"]) == (1, 1)
    assert r["sin_evidencia"] == 1
    assert r["ancho_px_por_tramo"]["50-79"] == 6
    assert r["latencia_p95_ms"] == 50.0


def test_el_mismo_nombre_en_dos_rostros_es_un_fallo():
    r = ensayar(plan(), resultado((C, 7, 0.6, 70), (C, 7, 0.5, 75)))
    assert (r["nombres_repetidos"], r["coincidencias_falsas"]) == (1, 1)


def test_lo_exportado_no_identifica_a_nadie():
    texto = json.dumps(ensayar(plan(), resultado((C, 7, 0.6, 70))))
    assert '"P1"' in texto
    for prohibido in ("alias", "vector", "imagen", "Antonio"):
        assert prohibido not in texto


@pytest.mark.parametrize(
    "malo",
    [
        {"distancia_m": -1},
        {"personas": 0},
        {"esperadas": (7, 7)},
        {"condiciones": ("otra",)},
        {"conjunto": "x"},
        {"duracion_s": 7},
    ],
)
def test_planes_invalidos(malo):
    with pytest.raises(ValueError, match="."):
        plan(**malo)
