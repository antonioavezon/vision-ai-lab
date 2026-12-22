"""Ejemplos, métricas y límites de la cara. Lo común con las manos está en test_calibracion.py."""

import json

import pytest
from django.test import Client

from panel import temas
from panel.evaluacion_cara import PruebaCara, medir, resumir
from panel.models import ConfiguracionCara, Ejemplo, EjemploCara
from panel.preferencias import CARA_SERIA, guardar
from panel.servicios import ErrorVision
from panel.temas import CARA

pytestmark = pytest.mark.django_db
GESTOS = dict.fromkeys(CARA.GESTOS, 0.0)
ESTRICTOS = CARA.INICIALES | {"sonrisa_clara": 0.9}


@pytest.fixture
def cliente():
    return Client(headers={"host": "127.0.0.1"})


@pytest.fixture(autouse=True)
def vision(monkeypatch):
    """Sustituye a «vision» con una sola regla: la sonrisa. Anota lo que recibe."""
    recibido = {"aplicados": [], "bases": []}

    def clasificar(caras, limites, base):
        if not isinstance(limites, dict) or "sonrisa_clara" not in limites:
            raise ErrorVision("Los límites están incompletos o no son números.", 400)
        recibido["bases"].append(base)

        def leer(c):
            return "feliz" if c["gestos"]["sonrisa"] >= limites["sonrisa_clara"] else "serio"

        return [
            {"imagenes": [leer(c) for c in caras_], "final": leer(caras_[0]) if caras_ else None}
            for caras_ in caras
        ]

    monkeypatch.setattr(temas, "clasificar_caras", clasificar)
    monkeypatch.setattr(
        temas, "aplicar_criterio_cara", lambda li, b: recibido["aplicados"].append((li, b))
    )
    return recibido


def ejemplo(expresion="feliz", sonrisa=0.8, **cambios):
    datos = {
        "autorizo": True,
        "conjunto": "calibracion",
        "expresion": expresion,
        "condiciones": ["con gafas"],
        "inferencia_ms": 4,
        "retardo_ms": 30,
        "cuadros": [{"gestos": GESTOS | {"sonrisa": sonrisa}, "giro": -0.1}] * 3,
    }
    return datos | cambios


def enviar(cliente, ruta, datos):
    return cliente.post(f"/api/cara/{ruta}", json.dumps(datos), content_type="application/json")


def test_registrar_medir_y_borrar_sin_tocar_las_manos(cliente):
    Ejemplo.objects.create(conjunto="calibracion", lado="derecha", estados=[], ancho=1, alto=1)
    assert enviar(cliente, "ejemplos", ejemplo()).json()["resultado"]["acierta"]
    malo = enviar(cliente, "ejemplos", ejemplo("triste")).json()
    assert malo["resultado"]["tipo"] == "contrario"
    m = cliente.get("/api/cara/metricas/calibracion").json()
    assert (m["pruebas"], m["aciertos"]) == (2, 1)
    assert m["confusion"]["triste"] == {"feliz": 1}
    assert cliente.delete(f"/api/cara/ejemplos/{malo['id']}").status_code == 200
    assert cliente.delete("/api/cara/ejemplos").json() == {"borrados": 1}
    assert Ejemplo.objects.count() == 1


@pytest.mark.parametrize(
    "cambio",
    [
        {"autorizo": "si"},
        {"conjunto": "otro"},
        {"expresion": "no visible"},
        {"expresion": None},
        {"condiciones": ["por el dorso"]},
        {"cuadros": None},
        {"cuadros": [{"gestos": GESTOS, "giro": 0}] * 11},
        {"cuadros": [{"gestos": {"sonrisa": 1}, "giro": 0}]},
        {"cuadros": [{"gestos": GESTOS | {"sonrisa": 1.5}, "giro": 0}]},
        {"cuadros": [{"gestos": GESTOS | {"sonrisa": "x"}, "giro": 0}]},
        {"cuadros": [{"gestos": GESTOS}]},
        {"cuadros": [None]},
    ],
)
def test_datos_invalidos(cliente, cambio):
    assert enviar(cliente, "ejemplos", ejemplo(**cambio)).status_code == 400
    assert not EjemploCara.objects.exists()


def test_solo_se_guardan_gestos_y_giro(cliente):
    cuadro = {"gestos": GESTOS, "giro": 0.1, "puntos": [[0, 0, 0]], "imagen": "AAAA"}
    enviar(cliente, "ejemplos", ejemplo(cuadros=[cuadro]))
    assert EjemploCara.objects.get().cuadros == [{"gestos": GESTOS, "giro": 0.1}]


def test_se_evalua_con_la_cara_seria_guardada(cliente, vision):
    enviar(cliente, "ejemplos", ejemplo())
    guardar(CARA_SERIA, GESTOS)
    cliente.get("/api/cara/metricas/calibracion")
    assert vision["bases"] == [None, GESTOS]


def test_comparar_y_activar_limites(cliente, vision):
    enviar(cliente, "ejemplos", ejemplo())
    enviar(cliente, "ejemplos", ejemplo(conjunto="evaluacion"))
    r = enviar(cliente, "comparar", {"umbrales": ESTRICTOS}).json()
    assert [r[c]["aciertos"] for c in ("activos", "propuestos")] == [1, 0]
    assert r["propuestos"]["pruebas"] == 1  # los de evaluación no se usan
    assert enviar(cliente, "comparar", {"umbrales": {}}).status_code == 400
    datos = {"nombre": "Estricta", "umbrales": ESTRICTOS}
    nueva = enviar(cliente, "configuraciones", datos).json()["configuraciones"][1]
    enviar(cliente, f"configuraciones/{nueva['id']}/activar", {})
    assert vision["aplicados"] == [(ESTRICTOS, None)]
    assert CARA.umbrales_activos() == ESTRICTOS
    assert temas.MANOS.umbrales_activos() == temas.MANOS.INICIALES
    assert ConfiguracionCara.objects.count() == 1


def test_exportar(cliente):
    enviar(cliente, "ejemplos", ejemplo("triste"))
    csv = cliente.get("/api/cara/exportar.csv").content.decode("utf-8-sig").splitlines()
    assert csv[0].startswith("id,creado,conjunto,expresion_esperada,expresion_obtenida,acierta")
    assert ",triste,feliz,no," in csv[1]
    datos = cliente.get("/api/cara/exportar.json").json()
    assert "no ha sido reentrenado" in datos["nota"]
    assert datos["ejemplos"][0]["cuadros"][0]["giro"] == -0.1


def prueba(esperada, final, imagenes=None):
    return PruebaCara(1, esperada, [], [final] * 4 if imagenes is None else imagenes, final)


@pytest.mark.parametrize(
    ("esperada", "obtenida", "tipo"),
    [
        ("feliz", "feliz", "acierto"),
        ("feliz", "contento", "duda"),
        ("contento", "feliz", "duda"),
        ("triste", "serio", "duda"),  # no lo reconoce, pero tampoco se inventa otra cosa
        ("triste", "enojado", "contrario"),
        ("serio", "triste", "contrario"),
        ("serio", "de lado", "sin cara"),
        ("serio", None, "sin cara"),
    ],
)
def test_tipos_de_error(esperada, obtenida, tipo):
    r = resumir(prueba(esperada, obtenida, None if obtenida else []))
    assert (r["tipo"], r["acierta"]) == (tipo, tipo == "acierto")


def test_medir():
    pruebas = [prueba("feliz", "feliz", ["feliz"] * 3 + ["serio"]), prueba("triste", "serio")]
    m = medir(pruebas)
    assert (m["aciertos"], m["exactitud"]) == (1, 0.5)
    assert m["tipos"] == {"acierto": 1, "duda": 1}
    assert m["estabilidad"] == pytest.approx(0.875)
    assert m["por_expresion"]["triste"] == {"duda": 1}
    assert medir([])["exactitud"] is None


def test_una_configuracion_antigua_se_completa(cliente):
    """Si se añade un límite nuevo, lo guardado antes debe seguir sirviendo."""
    antigua = {
        c: v
        for c, v in ESTRICTOS.items()
        if not c.startswith(("enojo_boca", "enojo_dientes", "alegria"))
    }
    ConfiguracionCara.objects.create(nombre="Antigua", umbrales=antigua, activa=True)
    assert CARA.umbrales_activos() == ESTRICTOS
    lista = cliente.get("/api/cara/configuraciones").json()["configuraciones"]
    assert lista[1]["umbrales"] == ESTRICTOS
