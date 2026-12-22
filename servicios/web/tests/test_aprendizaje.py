"""Estados enseñados por el usuario: guardar, entrenar, corregir y olvidar."""

import json

import pytest
from django.test import Client

from panel import aprendizaje
from panel.models import Estado, Muestra
from panel.servicios import ErrorVision

pytestmark = pytest.mark.django_db
CARA = {
    "gestos": {f"gesto{i}": 0.1 for i in range(52)},
    "medidas": {"boca": 0.1},
    "apariencia": {"lengua": 0.0},
}
MANO = {"lado": "derecha", "puntos_metros": [[0.0, 0.1, 0.2]] * 21}


@pytest.fixture
def cliente():
    return Client(headers={"host": "127.0.0.1"})


@pytest.fixture(autouse=True)
def vision(monkeypatch):
    """Sustituye a «vision» y anota con qué se le pidió entrenar. El de verdad se prueba allí."""
    recibido = {"veces": [], "falla": None}

    def entrenar(tema, ejemplos):
        if recibido["falla"]:
            raise recibido["falla"]
        nombres = [e["estado"] for e in ejemplos]
        recibido["veces"].append((tema, nombres))
        utiles = {n for n in nombres if n and nombres.count(n) >= 4}
        validacion = {n: {n: nombres.count(n)} for n in utiles}
        return {"radios": {}, "pesos": [], "validacion": validacion}

    monkeypatch.setattr(aprendizaje, "entrenar", entrenar)
    return recibido


def enviar(cliente, ruta, datos, tema="cara"):
    return cliente.post(f"/api/{tema}/{ruta}", json.dumps(datos), content_type="application/json")


def crear(cliente, nombre, tema="cara"):
    r = enviar(cliente, "estados", {"nombre": nombre}, tema)
    assert r.status_code == 201, r.content
    return next(e["id"] for e in r.json()["estados"] if e["nombre"] == nombre)


def ensenar(cliente, id, tema="cara", **cambios):
    cuadro = CARA if tema == "cara" else MANO
    datos = {"confirmado": True, "cuadros": [cuadro] * 5} | cambios
    return enviar(cliente, f"estados/{id}/muestras", datos, tema)


def test_ensenar_burla_paso_a_paso(cliente, vision):
    burla = crear(cliente, "burla")
    faltan = [ensenar(cliente, burla).json()["estados"][0]["faltan"] for _ in range(4)]
    assert faltan == [2, 1, 0, 0]
    assert vision["veces"][-1] == ("cara", ["burla"] * 4)  # se entrena con todos, cada vez
    estado = cliente.get("/api/cara/estados").json()["estados"][0]
    assert (len(estado["muestras"]), estado["prueba"]) == (4, {"burla": 4})


@pytest.mark.parametrize("confirmado", [False, None, "true", 1])
def test_sin_confirmar_no_se_guarda_ni_se_entrena(cliente, vision, confirmado):
    burla = crear(cliente, "burla")
    veces = len(vision["veces"])
    assert ensenar(cliente, burla, confirmado=confirmado).status_code == 400
    assert not Muestra.objects.exists()
    assert len(vision["veces"]) == veces


def test_nunca_se_guarda_la_imagen(cliente):
    burla = crear(cliente, "burla")
    extra = {"imagen": "data:image/jpeg;base64,AAAA", "puntos": [[0, 0, 0]] * 478}
    assert ensenar(cliente, burla, cuadros=[CARA | extra] * 3).status_code == 201
    assert Muestra.objects.get().cuadros == [CARA] * 3


@pytest.mark.parametrize(
    "cuadros",
    [
        None,
        [],
        [CARA] * 2,
        [CARA] * 11,
        [{"gestos": {}}] * 3,
        [CARA | {"gestos": {"x": "texto"}}] * 3,
        [CARA | {"gestos": {"x": True}}] * 3,
        [CARA | {"gestos": {str(i): 0 for i in range(500)}}] * 3,
        [MANO] * 3,
    ],
)
def test_ejemplos_invalidos(cliente, cuadros):
    burla = crear(cliente, "burla")
    assert ensenar(cliente, burla, cuadros=cuadros).status_code == 400
    assert not Muestra.objects.exists()


def test_nan_se_rechaza(cliente):
    burla = crear(cliente, "burla")
    cuerpo = json.dumps({"confirmado": True, "cuadros": [CARA | {"medidas": {"boca": 1}}] * 3})
    r = cliente.post(
        f"/api/cara/estados/{burla}/muestras",
        cuerpo.replace('"boca": 1', '"boca": NaN'),
        content_type="application/json",
    )
    assert r.status_code == 400


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 31, "<b>", "de lado", "Ninguno", None, 5])
def test_nombres_invalidos(cliente, nombre):
    assert enviar(cliente, "estados", {"nombre": nombre}).status_code == 400


def test_los_nombres_no_se_repiten_dentro_de_un_tema(cliente):
    crear(cliente, "burla")
    assert enviar(cliente, "estados", {"nombre": "  BURLA "}).status_code == 400
    crear(cliente, "burla", "manos")
    assert aprendizaje.nombres("cara") == ("burla",)


def test_manos_y_cara_se_entrenan_por_separado(cliente, vision):
    ensenar(cliente, crear(cliente, "cuernos", "manos"), "manos")
    ensenar(cliente, crear(cliente, "burla"))
    assert vision["veces"][-1] == ("cara", ["burla"])
    cuernos = Estado.objects.get(nombre="cuernos").id
    assert ensenar(cliente, cuernos).status_code == 404  # es de las manos


def test_una_correccion_ensena_lo_que_no_es(cliente, vision):
    datos = {"confirmado": True, "cuadros": [CARA] * 3}
    r = enviar(cliente, "contraejemplos", datos).json()
    assert (r["estados"], len(r["contraejemplos"])) == ([], 1)
    assert vision["veces"][-1] == ("cara", [""])
    assert aprendizaje.nombres("cara") == ()
    assert cliente.delete("/api/cara/contraejemplos").json()["contraejemplos"] == []


def test_borrar_un_ejemplo_un_estado_o_todo(cliente, vision):
    burla, serio = crear(cliente, "burla"), crear(cliente, "serio")
    for id in (burla, burla, serio):
        ensenar(cliente, id)
    muestra = Muestra.objects.filter(estado_id=burla).first().id
    assert cliente.delete(f"/api/cara/muestras/{muestra}").status_code == 200
    assert vision["veces"][-1] == ("cara", ["burla", "serio"])
    cliente.delete(f"/api/cara/estados/{burla}")
    assert vision["veces"][-1] == ("cara", ["serio"])
    assert cliente.delete("/api/cara/estados").json()["estados"] == []
    assert not Muestra.objects.exists()


def test_si_vision_no_responde_no_queda_nada_a_medias(cliente, vision):
    burla = crear(cliente, "burla")
    vision["falla"] = ErrorVision("El servicio de visión no responde.")
    assert ensenar(cliente, burla).status_code == 503
    assert not Muestra.objects.exists()
    assert cliente.delete(f"/api/cara/estados/{burla}").status_code == 503
    assert Estado.objects.filter(id=burla).exists()


def test_al_conectar_se_recuerda_lo_aprendido(cliente, vision):
    ensenar(cliente, crear(cliente, "burla"))
    aprendizaje.recordar()
    assert vision["veces"][-2:] == [("manos", []), ("cara", ["burla"])]
    vision["falla"] = ErrorVision("No se entiende.", 400)
    aprendizaje.recordar()  # no impide aplicar lo demás
    vision["falla"] = ErrorVision("No responde.")
    with pytest.raises(ErrorVision):
        aprendizaje.recordar()


def test_una_web_ajena_no_puede_ensenar_ni_borrar():
    estricto = Client(enforce_csrf_checks=True, headers={"host": "127.0.0.1"})
    assert enviar(estricto, "estados", {"nombre": "x"}).status_code == 403
    assert estricto.delete("/api/cara/estados").status_code == 403
