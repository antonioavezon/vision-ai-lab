import inspect

import pytest
from fastapi.testclient import TestClient

from vision_app.analisis.geometria import angulo
from vision_app.app import crear_app
from vision_app.codigo import FRAGMENTOS, leer


def test_es_el_codigo_que_se_ejecuta():
    f = leer("angulo")
    assert f["texto"] == inspect.getsource(angulo).strip()
    assert f["archivo"] == "vision_app/analisis/geometria.py"


@pytest.mark.parametrize("nombre", FRAGMENTOS)
def test_todos_los_fragmentos_se_pueden_leer(nombre):
    f = leer(nombre)
    assert f["texto"].startswith("def ")
    assert f["linea"] > 0


@pytest.mark.parametrize("nombre", ["", "app", "../app.py", "crear_app", "__init__"])
def test_no_se_puede_pedir_otra_cosa(nombre):
    with pytest.raises(KeyError):
        leer(nombre)


def test_la_ruta_responde_404_a_lo_desconocido():
    cliente = TestClient(crear_app(), base_url="http://127.0.0.1")
    assert cliente.get("/codigo/angulo").json()["texto"].startswith("def angulo(")
    assert cliente.get("/codigo/otro").status_code == 404
