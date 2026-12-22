"""Registro de ejemplos, configuraciones y exportación."""

import csv
import io
import json

import pytest
from django.test import Client
from test_evaluacion import estados

from panel import temas
from panel.models import Configuracion, Ejemplo
from panel.servicios import ErrorVision

pytestmark = pytest.mark.django_db
EXIGENTES = temas.MANOS.INICIALES | {"alejamiento": {"bajo": 2.0, "alto": 2.5}}


@pytest.fixture
def cliente():
    return Client(headers={"host": "127.0.0.1"})


@pytest.fixture(autouse=True)
def vision(monkeypatch):
    """Sustituye a «vision»: la primera coordenada de la mano indica cuántos dedos extiende.

    Con los límites exigentes, todo resulta doblado. El servicio real se prueba en
    tests/test_integracion.py.
    """
    aplicados = []

    def clasificar(manos, umbrales):
        if not isinstance(umbrales, dict) or "alejamiento" not in umbrales:
            raise ErrorVision("Los límites están incompletos o no son números.", 400)
        if umbrales == EXIGENTES:
            return [estados("DDDDD") for _ in manos]
        cuantos = [int(m["puntos_metros"][0][0]) for m in manos]
        return [estados("E" * n + "D" * (5 - n)) for n in cuantos]

    monkeypatch.setattr(temas, "clasificar", clasificar)
    monkeypatch.setattr(temas, "aplicar_umbrales", aplicados.append)
    return aplicados


def cuadro(extendidos, lado="derecha"):
    puntos = [[float(extendidos), 0.0, 0.0]] * 21
    return {"lado": lado, "puntos_imagen": puntos, "puntos_metros": puntos}


def ejemplo(esperados="EEDDD", obtenidos=2, **cambios):
    datos = {
        "autorizo": True,
        "conjunto": "calibracion",
        "lado": "derecha",
        "estados": estados(esperados),
        "condiciones": ["poca luz"],
        "ancho": 1280,
        "alto": 720,
        "inferencia_ms": 5.2,
        "retardo_ms": 30,
        "cuadros": [cuadro(obtenidos)] * 3,
    }
    return datos | cambios


def enviar(cliente, ruta, datos):
    return cliente.post(ruta, json.dumps(datos), content_type="application/json")


def registrar(cliente, *args, **cambios):
    r = enviar(cliente, "/api/manos/ejemplos", ejemplo(*args, **cambios))
    assert r.status_code == 201, r.content
    return r.json()


def test_registrar_comparar_y_borrar(cliente):
    bueno = registrar(cliente)
    malo = registrar(cliente, "EEEDD", 2)
    assert bueno["resultado"]["acierta"]
    assert malo["resultado"]["dedos"][2] == "contrario"
    assert len(cliente.get("/api/manos/ejemplos").json()["ejemplos"]) == 2
    assert cliente.delete(f"/api/manos/ejemplos/{malo['id']}").status_code == 200
    assert [e["id"] for e in cliente.get("/api/manos/ejemplos").json()["ejemplos"]] == [bueno["id"]]
    assert cliente.delete("/api/manos/ejemplos").json() == {"borrados": 1}


@pytest.mark.parametrize("autorizo", [False, None, "true", 1])
def test_sin_autorizacion_expresa_no_se_guarda_nada(cliente, autorizo):
    r = enviar(cliente, "/api/manos/ejemplos", ejemplo(autorizo=autorizo))
    assert r.status_code == 400
    assert "autorización" in r.json()["error"]
    assert not Ejemplo.objects.exists()


@pytest.mark.parametrize(
    "cambio",
    [
        {"conjunto": "otro"},
        {"lado": "arriba"},
        {"estados": estados("EEEE")},
        {"estados": estados("EEEEI")},
        {"condiciones": ["<script>"]},
        {"ancho": 0},
        {"ancho": True},
        {"cuadros": None},
        {"cuadros": [cuadro(1)] * 11},
        {"cuadros": [cuadro(1) | {"puntos_metros": [[0, 0, 0]] * 20}]},
        {"cuadros": [cuadro(1) | {"puntos_metros": [["a", 0, 0]] * 21}]},
        {"cuadros": [cuadro(1) | {"lado": "x"}]},
    ],
)
def test_datos_invalidos(cliente, cambio):
    assert enviar(cliente, "/api/manos/ejemplos", ejemplo(**cambio)).status_code == 400
    assert not Ejemplo.objects.exists()


def test_solo_se_guardan_los_campos_previstos(cliente):
    """Aunque la página enviara una imagen, no debe llegar a la base de datos."""
    datos = ejemplo(imagen="data:image/jpeg;base64,AAAA")
    datos["cuadros"] = [cuadro(2) | {"jpeg": "AAAA"}]
    assert enviar(cliente, "/api/manos/ejemplos", datos).status_code == 201
    guardado = Ejemplo.objects.get()
    assert set(guardado.cuadros[0]) == {"lado", "puntos_imagen", "puntos_metros"}


def test_si_vision_no_responde_no_se_guarda_a_medias(cliente, monkeypatch):
    def falla(*_):
        raise ErrorVision("El servicio de visión no responde.")

    monkeypatch.setattr(temas, "clasificar", falla)
    assert enviar(cliente, "/api/manos/ejemplos", ejemplo()).status_code == 503
    assert not Ejemplo.objects.exists()


def test_los_conjuntos_no_se_mezclan(cliente):
    registrar(cliente, "EEDDD", 2)
    registrar(cliente, "EEEDD", 2, conjunto="evaluacion")
    calibrar = cliente.get("/api/manos/metricas/calibracion").json()
    evaluar = cliente.get("/api/manos/metricas/evaluacion").json()
    assert (calibrar["pruebas"], calibrar["exactitud"]) == (1, 1.0)
    assert (evaluar["pruebas"], evaluar["exactitud"]) == (1, 0.0)
    assert cliente.get("/api/manos/metricas/todo").status_code == 400


def test_comparar_limites_nunca_usa_los_ejemplos_de_evaluacion(cliente):
    registrar(cliente, "EEDDD", 2)
    registrar(cliente, "DDDDD", 0)
    registrar(cliente, "EEEEE", 5, conjunto="evaluacion")
    r = enviar(cliente, "/api/manos/comparar", {"umbrales": EXIGENTES}).json()
    assert (r["activos"]["aciertos"], r["activos"]["pruebas"]) == (2, 2)
    assert (r["propuestos"]["aciertos"], r["propuestos"]["pruebas"]) == (1, 2)


def test_ciclo_de_una_configuracion(cliente, vision):
    registrar(cliente, "EEDDD", 2)
    r = enviar(
        cliente, "/api/manos/configuraciones", {"nombre": " Estricta ", "umbrales": EXIGENTES}
    )
    inicial, estricta = r.json()["configuraciones"]
    assert (inicial["activa"], estricta["nombre"], estricta["activa"]) == (True, "Estricta", False)

    ruta = f"/api/manos/configuraciones/{estricta['id']}"
    assert enviar(cliente, f"{ruta}/activar", {}).status_code == 200
    assert vision == [EXIGENTES]
    assert temas.MANOS.umbrales_activos() == EXIGENTES
    assert cliente.get("/api/manos/metricas/calibracion").json()["aciertos"] == 0
    assert cliente.delete(ruta).status_code == 400  # está en uso

    assert enviar(cliente, "/api/manos/configuraciones/0/activar", {}).status_code == 200
    assert vision[-1] == temas.MANOS.INICIALES
    assert cliente.delete(ruta).status_code == 200
    assert not Configuracion.objects.exists()


@pytest.mark.parametrize(
    "datos",
    [
        {"nombre": "", "umbrales": EXIGENTES},
        {"nombre": "x" * 41, "umbrales": EXIGENTES},
        {"nombre": "inicial", "umbrales": EXIGENTES},
        {"nombre": "Repetida", "umbrales": EXIGENTES},
        {"nombre": "Mala", "umbrales": {}},
    ],
)
def test_configuraciones_invalidas(cliente, datos):
    Configuracion.objects.create(nombre="repetida", umbrales=EXIGENTES)
    assert enviar(cliente, "/api/manos/configuraciones", datos).status_code == 400
    assert Configuracion.objects.count() == 1


def test_exportar_csv(cliente):
    registrar(cliente, "EEDDD", 2)
    registrar(cliente, "EEEEE", cuadros=[])
    texto = cliente.get("/api/manos/exportar.csv").content.decode("utf-8-sig")
    primera, segunda = csv.DictReader(io.StringIO(texto))
    assert (primera["índice_esperado"], primera["índice_obtenido"]) == ("extendido", "extendido")
    assert (primera["acierta"], primera["condiciones"]) == ("sí", "poca luz")
    assert (segunda["acierta"], segunda["pulgar_obtenido"]) == ("no", "sin mano")


def test_exportar_json_aclara_que_no_hay_reentrenamiento(cliente):
    registrar(cliente)
    datos = cliente.get("/api/manos/exportar.json").json()
    assert "no ha sido reentrenado" in datos["nota"]
    assert datos["metricas"]["calibracion"]["aciertos"] == 1
    assert len(datos["ejemplos"][0]["cuadros"]) == 3


def test_una_web_ajena_no_puede_borrar_ni_guardar():
    estricto = Client(enforce_csrf_checks=True, headers={"host": "127.0.0.1"})
    assert estricto.delete("/api/manos/ejemplos").status_code == 403
    assert enviar(estricto, "/api/manos/ejemplos", ejemplo()).status_code == 403
