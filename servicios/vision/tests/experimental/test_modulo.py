"""El módulo completo con YuNet y SFace, sobre escenas hechas con fotografías reales."""

import base64
import importlib
import itertools
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import pytest
from conftest import esperar
from test_app import CANAL, ORIGEN
from test_deteccion import MODELOS, foto

from vision_app.contratos import Fotograma
from vision_app.experimental.contratos import Estado, Estrategia
from vision_app.experimental.galeria import ErrorGaleria
from vision_app.experimental.modulo import SFACE, YUNET, Modulo

faltan = not all((MODELOS / "experimental" / m).exists() for m in (YUNET, SFACE))
pytestmark = pytest.mark.skipif(faltan, reason="Faltan los modelos de la prueba de concepto")

EXPERIMENTAL = "ws://127.0.0.1/experimental/ws"
PERSONAS = ("retrato", "dos_manos", "rostro_y_mano")
ids = itertools.count(1)
azar = np.random.default_rng(0)


def escena(*quienes, alto=520):
    """Las personas indicadas, una junto a otra, en una imagen de 1920 × 1080."""
    lienzo = np.full((1080, 1920, 3), 150, np.uint8)
    x, y = 60, min(280, 1080 - alto)
    for nombre in quienes:
        f = foto(f"{nombre}.jpg")
        f = cv2.resize(f, (f.shape[1] * alto // f.shape[0], alto), interpolation=cv2.INTER_AREA)
        lienzo[y : y + alto, x : x + f.shape[1]] = f
        x += f.shape[1] + 80
    sucio = np.clip(lienzo + azar.normal(0, 3, lienzo.shape), 0, 255).astype(np.uint8)
    return cv2.imencode(".jpg", sucio)[1].tobytes()


def fotograma(jpeg):
    return Fotograma(next(ids), time.monotonic(), jpeg, 1920, 1080)


@pytest.fixture
def modulo(tmp_path):
    m = Modulo(MODELOS, tmp_path / "experimental_rostros" / "galeria.json")
    m.ajustar({"fps": 0, "identidad": {"separacion_ms": 0, "repaso_ms": 0}})
    quien = object()
    m.llega(quien)
    yield m
    m.apagar()


def ver(modulo, jpeg, veces=5):
    """Entrega la escena varias veces y devuelve el último resultado."""
    for _ in range(veces):
        f = fotograma(jpeg)
        modulo.entregar(f)
        esperar(lambda f=f: modulo.error or (modulo.ultimo or {}).get("fotograma") == f.id)
        assert not modulo.error
    return modulo.ultimo


def registrar(modulo, quien, alias, veces=3):
    for i in range(veces):
        ver(modulo, escena(quien, alto=640 + 40 * i), 1)
        modulo.confirmar_muestra(modulo.capturar_muestra("de frente")["id"], alias)


def test_distingue_a_la_registrada_de_las_demas(modulo):
    registrar(modulo, "retrato", "Antonio")
    r = ver(modulo, escena(*PERSONAS))
    por_posicion = sorted(r["rostros"], key=lambda c: c["x"])
    assert [(c["estado"], c["alias"]) for c in por_posicion] == [
        (Estado.CONOCIDO, "Antonio"),
        (Estado.SIN_COINCIDENCIA, None),
        (Estado.SIN_COINCIDENCIA, None),
    ]
    assert len({c["id"] for c in por_posicion}) == 3
    antonio = por_posicion[0]
    assert antonio["similitud"] > 0.6
    assert antonio["confianza"] != antonio["similitud"]  # son cosas distintas
    assert all(c["similitud"] < 0.363 for c in por_posicion[1:])


def test_varias_personas_registradas_a_la_vez(modulo):
    for quien in PERSONAS:
        registrar(modulo, quien, quien)
    r = ver(modulo, escena(*PERSONAS))
    assert [c["alias"] for c in sorted(r["rostros"], key=lambda c: c["x"])] == list(PERSONAS)
    # Cambian de sitio de golpe: nadie recibe el nombre de otro, ni un instante.
    for _ in range(6):
        r = ver(modulo, escena(*reversed(PERSONAS)), 1)
        vistos = [c["alias"] for c in sorted(r["rostros"], key=lambda c: c["x"])]
        for visto, real in zip(vistos, reversed(PERSONAS), strict=True):
            assert visto in (None, real)
    assert vistos == list(reversed(PERSONAS))


def test_la_misma_cara_se_parece_a_si_misma_a_cualquier_tamano(modulo):
    """Acercarse o alejarse no debe cambiar la identidad, tampoco con la cara inclinada."""
    registrar(modulo, "dos_manos", "Antonio")
    for alto in (420, 520, 760, 900):
        r = ver(modulo, escena("dos_manos", alto=alto))
        assert r["rostros"][0]["alias"] == "Antonio", (alto, r["rostros"][0])


def test_sin_referencias_no_se_opina(modulo):
    r = ver(modulo, escena("retrato"))
    assert r["rostros"][0]["estado"] is Estado.SIN_REFERENCIAS


def test_una_cara_borrosa_es_evidencia_insuficiente_y_no_un_desconocido(modulo):
    registrar(modulo, "retrato", "Antonio")
    imagen = cv2.imdecode(np.frombuffer(escena("dos_manos"), np.uint8), 1)
    borrosa = cv2.imencode(".jpg", cv2.GaussianBlur(imagen, (0, 0), 3))[1].tobytes()
    r = ver(modulo, borrosa)
    assert [c["estado"] for c in r["rostros"]] == [Estado.CALIDAD]
    assert r["rostros"][0]["calidad"]["motivos"][0].startswith("Borroso")


def test_respeta_el_maximo_de_rostros(modulo):
    modulo.ajustar({"maximo": 2, "modo": "deteccion"})
    r = ver(modulo, escena(*PERSONAS), 1)
    assert (len(r["rostros"]), r["hallados"]) == (2, 3)
    assert {c["estado"] for c in r["rostros"]} == {Estado.DETECTADO}


@pytest.mark.parametrize("estrategia", list(Estrategia))
def test_todas_las_estrategias_ven_a_las_tres(modulo, estrategia):
    modulo.ajustar({"estrategia": estrategia.value, "modo": "deteccion"})
    # La reducida solo ve rostros desde unos 65 píxeles.
    assert len(ver(modulo, escena(*PERSONAS, alto=680), 1)["rostros"]) == 3


def test_comparacion_con_el_modelo_actual(modulo):
    modulo.ajustar({"modo": "comparacion"})
    r = ver(modulo, escena(*PERSONAS), 2)
    filas = {f["nombre"]: f for f in r["comparacion"]}
    assert set(filas) == {e.value for e in Estrategia} | {"mediapipe"}
    assert filas["completa"]["rostros"] == 3
    assert filas["mediapipe"]["rostros"] <= 1  # entrega solo el mayor
    assert filas["regiones 3x3"]["pasadas"] == 9


def test_modo_mediapipe(modulo):
    modulo.ajustar({"modo": "mediapipe"})
    r = ver(modulo, escena("retrato", alto=900), 5)
    assert len(r["rostros"]) == 1
    assert len(r["rostros"][0]["puntos"]) == 5


def test_registrar_rechaza_dos_personas_y_malas_capturas(modulo):
    ver(modulo, escena("retrato", "dos_manos"), 1)
    with pytest.raises(ErrorGaleria, match="más de un rostro"):
        modulo.capturar_muestra("")
    ver(modulo, escena(), 1)
    with pytest.raises(ErrorGaleria, match="ningún rostro"):
        modulo.capturar_muestra("")
    ver(modulo, escena("retrato", alto=200), 1)
    with pytest.raises(ErrorGaleria, match="Muy pequeño"):
        modulo.capturar_muestra("")


def test_la_muestra_se_ve_antes_de_confirmar_y_avisa_si_se_parece_a_otra(modulo):
    ver(modulo, escena("retrato", alto=700), 1)
    m = modulo.capturar_muestra("de frente")
    assert cv2.imdecode(np.frombuffer(m["vista"], np.uint8), 1).shape == (112, 112, 3)
    assert m["parecida_a"] is None
    modulo.confirmar_muestra(m["id"], "Antonio")
    otra = modulo.capturar_muestra("de frente")
    assert (otra["parecida_a"], otra["similitud"] > 0.9) == ("Antonio", True)


def test_un_ensayo_completo(modulo):
    from vision_app.experimental.ensayos import Plan

    registrar(modulo, "retrato", "Antonio")
    ver(modulo, escena(*PERSONAS), 1)
    (persona,) = modulo.galeria.vectores()
    modulo.empezar_ensayo(Plan(2.0, 3, (persona,), (), "evaluación", 5))
    with pytest.raises(ValueError, match="durante un ensayo"):
        modulo.ajustar({"fps": 5})
    ver(modulo, escena(*PERSONAS), 8)
    modulo.ensayos.actual.fin = 0
    ver(modulo, escena(*PERSONAS), 1)
    (r,) = modulo.ensayos.describir(0)["terminados"]
    assert r["tasa_deteccion"] == 1
    assert r["tasa_identificacion"] >= 0.6  # los primeros análisis aún no confirman
    assert (r["coincidencias_falsas"], r["registradas_rechazadas"]) == (0, 0)


# --- Consumo y convivencia -------------------------------------------------------------


def test_sin_espectadores_no_carga_nada_y_repone_los_hilos(tmp_path):
    antes = cv2.getNumThreads()
    m = Modulo(MODELOS, None)
    m.entregar(fotograma(escena("retrato")))
    assert m.ultimo is None
    assert m._hilo is None
    quien = object()
    m.ajustar({"hilos": 2, "modo": "deteccion"})
    m.llega(quien)
    ver(m, escena("retrato"), 1)
    assert m._yunet is not None
    assert m._sface is None  # el modo elegido no lo necesita
    assert cv2.getNumThreads() == 2
    m.se_va(quien)
    assert m._yunet is None
    assert m.ultimo is None
    assert cv2.getNumThreads() == antes
    assert "experimental" not in {h.name for h in threading.enumerate()}


def test_si_va_lento_usa_el_mas_reciente(modulo):
    modulo.ajustar({"fps": 5, "modo": "deteccion"})
    jpeg = escena("retrato")
    for _ in range(40):
        modulo.entregar(f := fotograma(jpeg))
        time.sleep(0.02)
    esperar(lambda: modulo.ultimo["fotograma"] == f.id)
    assert modulo.saltados > 20
    assert modulo.analizados.fps() < 7


def test_si_faltan_los_modelos_lo_explica(tmp_path):
    m = Modulo(tmp_path, None)
    quien = object()
    m.llega(quien)
    m.entregar(fotograma(escena("retrato")))
    esperar(lambda: m.error)
    assert "poc_rostros.sh descargar" in m.error
    m.se_va(quien)


def test_apagado_no_se_importa_ni_hay_rutas():
    codigo = (
        "import sys; from vision_app.app import app;"
        "print([m for m in sys.modules if 'experimental' in m],"
        "[r.path for r in app.routes if 'experimental' in getattr(r, 'path', '')])"
    )
    for valor in ("", "no", "SI ", "1"):
        r = subprocess.run(
            [sys.executable, "-c", codigo],
            env=os.environ | {"POC_ROSTROS": valor},
            check=True,
            capture_output=True,
            text=True,
            cwd=Path(__file__).parents[2],
        )
        assert r.stdout.strip() == "[] []", valor


@pytest.fixture
def con_poc(monkeypatch, tmp_path, camara, procesador):
    """La aplicación real con la bandera encendida y una cámara falsa que muestra una escena."""
    from vision_app import app as modulo_app

    monkeypatch.setenv("DATOS", str(tmp_path))
    monkeypatch.setattr(modulo_app, "POC_ROSTROS", True)
    fixture = importlib.import_module("test_app").cliente.__wrapped__
    yield from fixture(camara, procesador)


def test_por_la_api(con_poc):
    cliente, m = con_poc, con_poc.app.state.experimental
    assert cliente.put("/experimental/ajustes", json={"maximo": 3}).status_code == 422
    assert cliente.put("/experimental/ajustes", json={"fps": 0}).json()["fps"] == 0
    assert cliente.post("/experimental/muestras", json={}).status_code == 409
    with cliente.websocket_connect(EXPERIMENTAL, headers=ORIGEN) as ws:
        assert ws.receive_json()["tipo"] == "estado"
        ver(m, escena("retrato", alto=700), 1)
        muestra = cliente.post("/experimental/muestras", json={"etiqueta": "frontal"}).json()
        assert base64.b64decode(muestra["vista"]).startswith(b"\x89PNG")
        ruta = f"/experimental/muestras/{muestra['id']}"
        assert cliente.post(ruta, json={"alias": "Antonio", "autorizo": False}).status_code == 422
        r = cliente.post(ruta, json={"alias": "Antonio", "autorizo": True}).json()
        assert [p["alias"] for p in r["personas"]] == ["Antonio"]
        guardar = "/experimental/galeria/guardada"
        assert cliente.put(guardar, json={"activar": True}).status_code == 422
        assert cliente.put(guardar, json={"activar": True, "autorizo": True}).json()["guardada"]
        assert cliente.delete("/experimental/galeria").json()["personas"] == []
    esperar(lambda: m._hilo is None)  # al irse quien miraba, se apaga


def test_una_web_ajena_no_puede_conectarse(con_poc):
    from starlette.websockets import WebSocketDisconnect

    with (
        pytest.raises(WebSocketDisconnect),
        con_poc.websocket_connect(EXPERIMENTAL, headers={"origin": "http://otra.example"}) as ws,
    ):
        ws.receive_json()


def test_solo_se_dejan_de_buscar_manos_si_nadie_mas_mira(con_poc, procesador):
    servicio, m = con_poc.app.state.servicio, con_poc.app.state.experimental
    analizador = servicio.motor._crear_procesador()
    f = fotograma(b"")
    assert analizador.analizar(f) is not None  # nadie mira la página experimental
    with (
        con_poc.websocket_connect(CANAL, headers=ORIGEN),
        con_poc.websocket_connect(EXPERIMENTAL, headers=ORIGEN),
    ):
        esperar(lambda: m.espectadores == 1)
        assert analizador.analizar(f) is None
        with con_poc.websocket_connect(CANAL, headers=ORIGEN):  # alguien abre «Cámara»
            esperar(lambda: servicio._espectadores == 2)
            assert analizador.analizar(f) is not None


def test_la_leccion_solo_conserva_lo_que_ensena_mientras_se_consulta(modulo, monkeypatch):
    from vision_app.experimental import modulo as parte

    imagen = escena("retrato")
    id = ver(modulo, imagen, 1)["rostros"][0]["id"]
    (r,) = modulo.rastreador.trayectorias
    assert r.observacion is None  # nadie ha pedido verla
    assert modulo.detallar(id, None) == {"id": id, "observacion": None}

    ver(modulo, imagen, 1)
    d = modulo.detallar(id, None)
    assert len(d["observacion"]["vector"]) == 128
    assert np.linalg.norm(d["observacion"]["vector"]) == pytest.approx(1, abs=1e-3)
    assert d["referencia"] is None  # no hay nadie registrado

    monkeypatch.setattr(parte, "MIRANDO_S", -1.0)
    modulo.detallar(id, None)  # deja vencido el plazo
    ver(modulo, imagen, 1)
    assert r.observacion is None
    with pytest.raises(parte.NoDisponible):
        modulo.detallar(9999, None)
