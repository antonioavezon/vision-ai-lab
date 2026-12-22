"""Preguntas y descripciones sobre la cara, sola o junto a las manos."""

import json

import pytest
from django.test import Client
from test_consultas import HORA, TRES

from panel import vistas
from panel.consultas import MotorReglas, elegir_momento
from panel.interprete import interpretar, narrar, resumir
from panel.temas import CARA

DE_CARA = vistas.PREGUNTAS_CARA


DESPIERTO = {
    "estado": "despierto",
    "cerrados_s": 0.0,
    "parpadeos": 14,
    "largos": 0,
    "perclos": 0.04,
}


def rostro(
    expresion="serio", destacan=(), giro=0.0, inclinacion=0.0, vigilancia=DESPIERTO, **gestos
):
    return {
        "expresion": expresion,
        "motivo": "Motivo.",
        "gestos": {} if expresion == "de lado" else dict.fromkeys(CARA.GESTOS, 0.05) | gestos,
        "destacan": list(destacan),
        "giro": giro,
        "medidas": {"inclinacion": inclinacion},
        "vigilancia": vigilancia,
    }


FELIZ = rostro("feliz", ["sonrisa"], sonrisa=0.93)


def vision(cara, *manos, eventos=(), analizado=True):
    return {
        "camara": "activa",
        "modelo": "activo",
        "resultado": {
            "id": 9,
            "hora": HORA + 100,
            "manos": list(manos),
            "rostro": cara,
            "rostro_analizado": analizado,
        },
        "eventos": [
            {"id": i, "hora": HORA + i, "manos": m, "rostro": c, "rostro_analizado": True}
            for i, (m, c) in enumerate(eventos, 1)
        ],
    }


def preguntar(texto, cara, *manos, **resto):
    return MotorReglas().responder(texto, elegir_momento(vision(cara, *manos, **resto), None))


@pytest.mark.parametrize(
    ("pregunta", "esperada"),
    [
        ("¿Ves mi cara?", "Se ha detectado un rostro. Te ves feliz."),
        ("¿Qué expresión tengo?", "Te ves feliz. Motivo."),
        ("¿Cómo me veo?", "Te ves feliz. Motivo."),
        ("¿Estoy sonriendo?", "Sí, tienes una sonrisa clara: 0,93 de 1."),
        ("¿Estoy feliz?", "Sí: te ves feliz. Motivo."),
        ("¿Estoy triste?", "No lo parece: te ves feliz. Motivo."),
        ("¿Tengo los ojos abiertos?", "Sí, tienes los ojos abiertos."),
        ("¿Tengo los ojos cerrados?", "No, tienes los ojos abiertos."),
        ("¿Tengo la boca abierta?", "No, tienes la boca cerrada o casi cerrada: 0,05 de 1."),
        ("¿Tengo las cejas levantadas?", "No, tienes las cejas en una posición normal."),
        ("¿Hacia dónde tengo girada la cabeza?", "Estás casi de frente a la cámara"),
        (
            "¿Estoy despierto?",
            "Pareces despierto. En el último minuto tuviste los ojos cerrados el 4 %",
        ),
        ("¿Tengo sueño?", "Pareces despierto."),
        ("¿Me estoy durmiendo?", "Pareces despierto."),
        ("¿Cuántas caras ves?", "Veo un rostro. Si hay varios, solo analizo el más grande."),
        ("¿Qué tan seguro estás de mi expresión?", "El modelo no entrega una confianza"),
        ("¿Qué cambió en mi expresión?", "No hay un resultado anterior con el que comparar."),
    ],
)
def test_preguntas_sobre_la_cara(pregunta, esperada):
    r = preguntar(pregunta, FELIZ, TRES)
    assert r.entendida
    assert r.texto.startswith(esperada)


@pytest.mark.parametrize(
    ("pregunta", "cara", "esperada"),
    [
        (
            "¿Tengo los ojos cerrados?",
            rostro("ojos cerrados", ["ojo_izquierdo_cerrado", "ojo_derecho_cerrado"]),
            "Sí, tienes los ojos cerrados.",
        ),
        (
            "¿Tengo los ojos abiertos?",
            rostro("guiño", ["ojo_izquierdo_cerrado"]),
            "Tienes cerrado solo el ojo izquierdo.",
        ),
        ("¿Tengo la boca abierta?", rostro(destacan=["boca_abierta"]), "Sí, tienes la boca ab"),
        ("¿Tengo la boca cerrada?", rostro(destacan=["boca_abierta"]), "No, tienes la boca ab"),
        ("¿Tengo las cejas levantadas?", rostro(destacan=["cejas_arriba"]), "Sí, tienes las ce"),
        ("¿Tengo las cejas bajas?", rostro(destacan=["cejas_abajo"]), "Sí, tienes el ceño fru"),
        ("¿Estoy frunciendo el ceño?", rostro("enojado", ["cejas_abajo"]), "Sí, tienes el ceño"),
        ("¿Estoy frunciendo el ceño?", rostro(), "No, tienes las cejas en una posición normal"),
        (
            "¿Estoy despierto?",
            rostro(vigilancia=DESPIERTO | {"estado": "ojos cerrados", "cerrados_s": 1.2}),
            "Llevas los ojos cerrados 1,20 segundos.",
        ),
        ("¿Tengo sueño?", rostro(vigilancia=DESPIERTO | {"estado": "observando"}), "Aún no lo sé"),
        (
            "¿Tengo sueño?",
            rostro(vigilancia=DESPIERTO | {"estado": "somnoliento", "perclos": 0.2, "largos": 1}),
            "Pareces somnoliento. En el último minuto tuviste los ojos cerrados el 20 % del tiempo y",
        ),
        ("¿Estoy sonriendo?", rostro("contento"), "Un poco: tienes una sonrisa leve"),
        ("¿Estoy sonriendo?", rostro(), "No estás sonriendo"),
        ("¿Estoy contento?", FELIZ, "Sí: te ves feliz."),
        (
            "¿Hacia dónde tengo girada la cabeza?",
            rostro(giro=0.8, inclinacion=-15.0),
            "Tienes la cabeza girada hacia tu izquierda e inclinada hacia tu hombro derecho.",
        ),
        ("¿Tengo la boca abierta?", rostro("de lado", giro=2), "Te veo de lado, mírame a la cá"),
        ("¿Estoy triste?", None, "No puedo verte, mírame a la cámara."),
        ("¿Ves mi cara?", None, "No puedo verte, mírame a la cámara."),
    ],
)
def test_segun_lo_que_se_ve(pregunta, cara, esperada):
    assert preguntar(pregunta, cara).texto.startswith(esperada)


def test_todas_las_sugeridas_se_entienden():
    for pregunta in (*vistas.PREGUNTAS_MANOS, *DE_CARA):
        assert preguntar(pregunta, FELIZ, TRES).entendida, pregunta
    assert len(vistas.PREGUNTAS_MANOS) == len(DE_CARA)


@pytest.mark.parametrize(
    "pregunta", ["¿Quién soy?", "¿Qué edad tengo?", "¿Soy hombre o mujer?", "¿Me conoces?"]
)
def test_nunca_identifica(pregunta):
    r = preguntar(pregunta, FELIZ, TRES)
    assert not r.entendida
    assert "No identifico a las personas" in r.texto


@pytest.mark.parametrize("pregunta", ["¿Tengo cara de cansado?", "¿De qué color son mis ojos?"])
def test_lo_que_no_sabe_de_la_cara(pregunta):
    assert not preguntar(pregunta, FELIZ).entendida


def test_mencionar_un_dedo_lo_convierte_en_una_pregunta_sobre_la_mano():
    r = preguntar("¿Cuántos dedos tengo extendidos junto a la cara?", FELIZ, TRES)
    assert r.texto.startswith("Tienes tres dedos extendidos")


def test_que_estas_viendo_describe_ambas():
    r = preguntar("¿Qué estás viendo?", FELIZ, TRES).texto
    assert r.startswith("Se ha detectado una mano derecha.")
    assert r.endswith("Se ha detectado un rostro. Te ves feliz.")
    assert (
        preguntar("¿Qué estás viendo?", FELIZ).texto == "Se ha detectado un rostro. Te ves feliz."
    )
    nada = preguntar("¿Qué estás viendo?", None).texto
    assert nada == "No se detecta ninguna mano ni ningún rostro."


def test_que_cambio_incluye_la_cara():
    antes = [([TRES], rostro()), ([TRES], FELIZ)]
    r = preguntar("¿Qué cambió?", FELIZ, TRES, eventos=antes).texto
    assert r.startswith("Tu expresión pasó de «serio» a «feliz». Comparado con")
    r = preguntar("¿Qué cambió en mi expresión?", FELIZ, eventos=[([TRES], FELIZ)]).texto
    assert r.startswith("Tu expresión no cambió. Comparado con")
    r = preguntar("¿Qué cambió?", FELIZ, eventos=[([TRES], None)]).texto
    assert r.startswith("Apareció tu rostro. Ya no se ve la mano derecha. Comparado con")


def test_no_haberlo_analizado_no_es_no_verlo():
    r = preguntar("¿Estoy feliz?", None, TRES, analizado=False)
    assert r.texto == "En ese momento no se estaba analizando el rostro."
    textos = " ".join(f.texto for f in interpretar(vision(None, TRES, analizado=False)))
    assert "rostro" not in textos


def test_interpretar_y_narrar_segun_lo_elegido():
    datos = vision(FELIZ, TRES)
    solo_cara = [f.texto for f in interpretar(datos, "cara")]
    assert solo_cara == ["Se ha detectado un rostro.", "Te ves feliz."]
    assert "rostro" not in " ".join(f.texto for f in interpretar(datos, "manos"))
    assert narrar(datos["resultado"]) == (
        "He detectado una mano derecha con tres dedos extendidos. Te ves feliz."
    )
    assert narrar(datos["resultado"], "cara") == "Te ves feliz."
    assert narrar(vision(FELIZ)["resultado"]) == "Te ves feliz."
    assert narrar(vision(None)["resultado"], "cara") == "No puedo verte, mírame a la cámara."


def test_historial_con_ambas():
    assert resumir([TRES], FELIZ).endswith("(índice, medio y anular). Cara: feliz.")
    assert resumir([], FELIZ) == "Cara: feliz."


@pytest.mark.django_db
def test_api(monkeypatch):
    monkeypatch.setattr(vistas, "consultar_resultado", lambda: vision(FELIZ, TRES))
    cliente = Client(headers={"host": "127.0.0.1"})
    datos = json.dumps({"pregunta": "¿Estoy sonriendo?"})
    r = cliente.post("/api/consulta", datos, content_type="application/json").json()
    assert "Cara: feliz. Gestos, de 0 a 1: sonrisa 0,93;" in r["datos"]
    assert cliente.get("/api/interpretacion?ver=cara").json()["narracion"] == "Te ves feliz."
    assert cliente.get("/api/interpretacion?ver=otra").status_code == 400


# --- Estados enseñados por el usuario -----------------------------------------


def con_postura(nombre):
    return TRES | {"postura": {"nombre": nombre, "distancia": 0.05, "radio": 0.16}}


BURLA = rostro("burla") | {"aprendido": {"nombre": "burla", "distancia": 0.04, "radio": 0.09}}
ESTADOS = ("burla", "cuernos", "enojado", "gafas de sol")


def preguntar_con_estados(texto, cara, *manos):
    momento = elegir_momento(vision(cara, *manos), None, ESTADOS)
    return MotorReglas().responder(texto, momento)


@pytest.mark.parametrize(
    ("pregunta", "esperada"),
    [
        ("¿Estoy haciendo burla?", "Sí, reconozco «burla» en tu cara."),
        ("¿Qué expresión tengo?", "Reconozco «burla», que me enseñaste. Motivo."),
        ("¿Hago los cuernos?", "Sí, reconozco «cuernos» en tu mano derecha."),
        ("¿Llevo gafas de sol?", "No, ahora no reconozco «gafas de sol»."),
        ("¿Estoy enojado?", "No lo parece: reconozco «burla»"),
        ("¿Quién soy? ¿Un burla?", "No sé responder a eso. No identifico"),
    ],
)
def test_preguntas_sobre_lo_ensenado(pregunta, esperada):
    assert preguntar_con_estados(pregunta, BURLA, con_postura("cuernos")).texto.startswith(esperada)


def test_lo_ensenado_se_describe_y_se_narra():
    datos = vision(BURLA, con_postura("cuernos"))
    textos = [f.texto for f in interpretar(datos)]
    assert "Reconozco «cuernos», que me enseñaste." in textos
    assert textos[-1] == "Reconozco «burla», que me enseñaste."
    assert narrar(datos["resultado"]) == (
        "Tu mano derecha muestra «cuernos». Reconozco «burla», que me enseñaste."
    )
    assert resumir([con_postura("cuernos")], BURLA) == (
        "Mano derecha: «cuernos», tres dedos extendidos (índice, medio y anular). Cara: burla."
    )


def test_cambiar_de_postura_aprendida_es_un_cambio():
    antes = [([TRES], None), ([con_postura("cuernos")], None)]
    r = elegir_momento(vision(None, con_postura("cuernos"), eventos=antes), None)
    assert r.previas == [TRES]
