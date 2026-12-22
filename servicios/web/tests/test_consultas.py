"""Preguntas en español sobre resultados conocidos."""

import json

import pytest
from django.test import Client
from test_interprete import mano

from panel import vistas
from panel.consultas import MotorReglas, SinDatos, elegir_momento
from panel.interprete import resumir

HORA = 1_800_000_000.0
ARRIBA, LADO = "hacia arriba", "de lado"


def con_orientacion(m, *orientaciones):
    for datos, hacia in zip(m["dedos"].values(), orientaciones or [ARRIBA] * 5, strict=True):
        datos["orientacion"] = hacia
    return m | {"lado_modelo": m["lado"], "confianza_lado": 0.998}


def evento(id, *manos):
    return {"id": id, "hora": HORA + id, "manos": list(manos)}


def vision(*manos, camara="activa", eventos=()):
    return {
        "camara": camara,
        "modelo": "activo",
        "resultado": {"id": 9, "hora": HORA + 100, "manos": list(manos)},
        "eventos": list(eventos),
    }


def preguntar(texto, *manos, eventos=()):
    momento = elegir_momento(vision(*manos, eventos=eventos), None)
    return MotorReglas().responder(texto, momento)


TRES = con_orientacion(mano("DEEED"), LADO, ARRIBA, ARRIBA, LADO, "hacia abajo")
IZQUIERDA = con_orientacion(mano("EDDDD", "izquierda", id=2))


@pytest.mark.parametrize(
    ("pregunta", "esperada"),
    [  # las ocho del encargo
        (
            "¿Qué estás viendo?",
            (
                "Se ha detectado una mano derecha. Los dedos índice, medio y anular están extendidos. "
                "El pulgar y el meñique están doblados. El resultado indica tres dedos extendidos."
            ),
        ),
        ("¿Cuántas manos detectas?", "Detecto una mano, la derecha."),
        (
            "¿Cuántos dedos tengo extendidos?",
            "Tienes tres dedos extendidos: índice, medio y anular.",
        ),
        ("¿Qué dedos tengo doblados?", "Tienes dos dedos doblados: pulgar y meñique."),
        ("¿Es mi mano izquierda o derecha?", "Es la mano derecha."),
        (
            "¿Qué cambió respecto de la posición anterior?",
            "No hay un resultado anterior con el que comparar.",
        ),
        ("¿Tengo el dedo índice extendido?", "Sí, el índice está extendido."),
        (
            "¿Cuántos dedos están orientados hacia arriba?",
            "Dos dedos extendidos apuntan hacia arriba: índice y medio.",
        ),
    ],
)
def test_las_preguntas_del_encargo(pregunta, esperada):
    assert preguntar(pregunta, TRES).texto == esperada


@pytest.mark.parametrize(
    ("pregunta", "esperada"),
    [
        ("cuantos dedos levantados hay", "Tienes tres dedos extendidos: índice, medio y anular."),
        ("CUÁNTOS DEDOS VES", "Tienes tres dedos extendidos: índice, medio y anular."),
        ("¿Está doblado el pulgar?", "Sí, el pulgar está doblado."),
        ("¿Tengo el meñique estirado?", "No, el meñique está doblado."),
        ("¿Cómo está el dedo medio?", "El dedo medio está extendido."),
        ("¿Cómo está mi dedo corazón?", "El dedo medio está extendido."),
        ("¿Cuántos dedos tengo a medio doblar?", "No tienes ningún dedo parcialmente doblado."),
        (
            "¿Qué dedos no están extendidos?",
            "No están extendidos: pulgar (doblado) y meñique (doblado).",
        ),
        ("¿Es la izquierda?", "No, es la mano derecha."),
        ("¿Es la mano derecha?", "Sí, es la mano derecha."),
        ("¿Tengo el puño cerrado?", "No del todo: el índice está extendido, el dedo medio está"),
        ("¿Hacia dónde apunta el anular?", "Los dedos extendidos apuntan así: el anular, de lado."),
        ("¿Apunta hacia arriba el pulgar?", "No lo puedo afirmar: solo indico la orientación"),
        ("¿Cuántos dedos apuntan hacia abajo?", "Ningún dedo extendido apunta hacia abajo."),
        ("¿Qué tan seguro estás?", "El modelo cree que es la derecha con una confianza del 99 %."),
        ("¿Tengo extendidos el índice y el pulgar?", "El pulgar está doblado y el índice está ext"),
        ("¿Cuántos dedos extendidos hay en la izquierda?", "No se detecta la mano izquierda."),
    ],
)
def test_otras_formas_de_preguntar(pregunta, esperada):
    r = preguntar(pregunta, TRES)
    assert r.entendida
    assert r.texto.startswith(esperada)


@pytest.mark.parametrize(
    "pregunta",
    [
        "¿Quién soy?",
        "¿De qué color es mi dedo índice?",
        "¿Cuánto mide mi pulgar?",
        "¿Cuántos años tengo?",
        "¿Llevo un anillo en el anular?",
        "¿Tengo cara de cansado?",
        "¿Qué hora es?",
        "¿Va a llover mañana?",
        "el índice",
        "asdf",
        "...",
    ],
)
def test_reconoce_lo_que_no_sabe(pregunta):
    r = preguntar(pregunta, TRES)
    assert not r.entendida
    assert r.texto.startswith("No sé responder a eso.")


def test_dos_manos():
    manos = (TRES, IZQUIERDA)
    assert preguntar("¿Cuántos dedos tengo extendidos?", *manos).texto == (
        "En la derecha, tienes tres dedos extendidos: índice, medio y anular. "
        "En la izquierda, tienes un dedo extendido: pulgar. En total, cuatro."
    )
    assert preguntar("¿Cuántos dedos extendidos hay en la izquierda?", *manos).texto == (
        "Tienes un dedo extendido: pulgar."
    )
    assert preguntar("¿Es mi mano izquierda o derecha?", *manos).texto == (
        "Detecto dos manos: la derecha y la izquierda."
    )
    # Con dos respuestas distintas no se contesta «sí» ni «no».
    assert preguntar("¿Tengo el índice extendido?", *manos).texto == (
        "En la derecha, el índice está extendido. En la izquierda, el índice está doblado."
    )


def test_la_incertidumbre_se_declara():
    dudosa = con_orientacion(mano("IEDDD"))
    r = preguntar("¿Cuántos dedos tengo extendidos?", dudosa).texto
    assert r == (
        "Tienes un dedo extendido: índice. "
        "Ojo: no se pudo determinar el estado de un dedo, así que podría haber más."
    )
    assert preguntar("¿Tengo el pulgar extendido?", dudosa).texto == (
        "No se pudo determinar cómo está el pulgar."
    )


@pytest.mark.parametrize(
    "pregunta", ["¿Cuántos dedos tengo extendidos?", "¿Qué ves?", "¿Es la derecha?"]
)
def test_sin_manos(pregunta):
    assert preguntar(pregunta).texto == "No se detecta ninguna mano."


def test_que_cambio():
    puno = con_orientacion(mano("DDDDD"))
    r = preguntar("¿Qué cambió?", TRES, eventos=[evento(1, puno), evento(2, TRES)]).texto
    assert r.startswith(
        "En la mano derecha, el índice, el dedo medio y el anular pasaron de doblado a extendido. "
        "Comparado con el resultado de las "
    )
    r = preguntar("¿Qué cambió?", IZQUIERDA, eventos=[evento(1, TRES)]).texto
    assert r.startswith("Ya no se ve la mano derecha. Apareció la mano izquierda. Comparado")


def test_momentos():
    eventos = [evento(1, TRES), evento(2), evento(3, IZQUIERDA)]
    datos = vision(IZQUIERDA, eventos=eventos)
    assert elegir_momento(datos, None).describir().startswith("Imagen actual, de las ")
    assert elegir_momento(datos | {"camara": "pausada"}, None).tipo == "congelada"
    pasado = elegir_momento(datos, 1)
    assert pasado.describir().startswith("Resultado de las ")
    assert MotorReglas().responder("¿Cuántas manos detectas?", pasado).texto == (
        "Detecto una mano, la derecha."
    )
    assert elegir_momento(datos, 2).previas == [TRES]
    with pytest.raises(SinDatos, match="ya no está"):
        elegir_momento(datos, 99)
    with pytest.raises(SinDatos, match="Enciéndela"):
        elegir_momento(datos | {"resultado": None}, None)
    assert elegir_momento(datos | {"resultado": None}, 3).manos == [IZQUIERDA]


def test_una_imagen_sin_analizar_no_se_confunde_con_no_ver_manos():
    datos = vision()
    datos["resultado"]["manos"] = None
    r = MotorReglas().responder("¿Cuántas manos ves?", elegir_momento(datos, None))
    assert r.texto == "Esa imagen no se pudo analizar, así que no lo sé."


def test_resumen_para_el_historial():
    assert resumir([]) == "Sin manos ni rostro a la vista."
    assert resumir([IZQUIERDA, TRES]) == (
        "Mano derecha: tres dedos extendidos (índice, medio y anular). "
        "Mano izquierda: un dedo extendido (pulgar)."
    )


# --- API ----------------------------------------------------------------------


@pytest.fixture
def cliente(monkeypatch, db):
    datos = vision(TRES, eventos=[evento(1), evento(2, TRES)])
    monkeypatch.setattr(vistas, "consultar_resultado", lambda: datos)
    return Client(headers={"host": "127.0.0.1"})


def enviar(cliente, datos):
    return cliente.post("/api/consulta", json.dumps(datos), content_type="application/json")


def test_api_indica_siempre_el_momento_y_los_datos(cliente):
    r = enviar(cliente, {"pregunta": "¿Cuántas manos ves?"}).json()
    assert r["texto"] == "Detecto una mano, la derecha."
    assert r["momento"].startswith("Imagen actual, de las ")
    assert r["datos"].startswith("Mano derecha: tres dedos")
    r = enviar(cliente, {"pregunta": "¿Cuántas manos ves?", "evento": 1}).json()
    assert (r["texto"], r["momento"][:16]) == ("No se detecta ninguna mano.", "Resultado de las")


@pytest.mark.parametrize(
    ("datos", "codigo"),
    [
        ({"pregunta": ""}, 400),
        ({"pregunta": "a" * 201}, 400),
        ({"pregunta": 5}, 400),
        ({}, 400),
        ([], 400),
        ({"pregunta": "¿Qué ves?", "evento": "1"}, 400),
        ({"pregunta": "¿Qué ves?", "evento": 99}, 409),
    ],
)
def test_api_errores(cliente, datos, codigo):
    r = enviar(cliente, datos)
    assert r.status_code == codigo
    assert r.json()["error"]


def test_historial_del_mas_reciente_al_mas_antiguo(cliente):
    eventos = cliente.get("/api/historial").json()["eventos"]
    assert [e["id"] for e in eventos] == [2, 1]
    assert eventos[1]["texto"] == "Sin manos ni rostro a la vista."


def test_vision_caido(cliente, monkeypatch):
    monkeypatch.setattr(vistas, "consultar_resultado", lambda: None)
    assert enviar(cliente, {"pregunta": "¿Qué ves?"}).status_code == 503
    assert cliente.get("/api/historial").status_code == 503
