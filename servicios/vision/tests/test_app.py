import dataclasses
import json

import pytest
from conftest import esperar
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from test_clasificacion import CERRADO, RECTO, construir

from vision_app import app as modulo
from vision_app import canal
from vision_app.analisis.analizador import Criterio
from vision_app.analisis.aprendizaje import Aprendizaje
from vision_app.analisis.clasificacion import Umbrales
from vision_app.analisis.modo_rostro import ModoRostro, RostroNoDisponible
from vision_app.analisis.seguimiento import Ajustes, Fluctuacion
from vision_app.analisis.seguimiento_rostro import CriterioRostro
from vision_app.analisis.vigilia import Vigilia
from vision_app.captura.camaras import Camara, Modo
from vision_app.monitor.proteccion import Proteccion
from vision_app.monitor.recursos import Recursos
from vision_app.motor import EstadoCamara, Motor
from vision_app.servicio import Servicio

# Dirección completa: si no, el cliente se presenta como «testserver» y se rechaza por eso.
CANAL = "ws://127.0.0.1/ws"
ORIGEN = {"Origin": "http://web.vision-ai-lab.internal"}
INICIAR = {"orden": "iniciar", "camara": "/dev/video0", "ancho": 1280, "alto": 720}
CAMARAS = (Camara("/dev/video0", "Prueba", (Modo(1280, 720, 30),)),)


@pytest.fixture
def cliente(camara, procesador):
    def crear():
        p = Proteccion()
        return Servicio(
            Motor(camara, procesador, p),
            p,
            Ajustes(),
            Fluctuacion(),
            Criterio(),
            ModoRostro(),
            CriterioRostro(),
            Fluctuacion(),
            Vigilia(),
            Aprendizaje(),
            medir=lambda: Recursos(cpu_c=50.0),
            listar_camaras=lambda: CAMARAS,
            gracia_s=0.05,
        )

    with TestClient(modulo.crear_app(crear), base_url="http://127.0.0.1") as c:
        yield c


def motor_de(cliente):
    return cliente.app.state.servicio.motor


def recibir(ws, tipo):
    """Devuelve el siguiente mensaje del tipo pedido: «fotograma», «estado» o «aviso»."""
    while True:
        m = ws.receive()
        if m.get("bytes"):
            if tipo == "fotograma":
                largo = int.from_bytes(m["bytes"][:4], "little")
                return json.loads(m["bytes"][4 : 4 + largo]), m["bytes"][4 + largo :]
        elif (datos := json.loads(m["text"]))["tipo"] == tipo:
            return datos


def test_salud_y_estado(cliente):
    assert cliente.get("/health").json() == {"status": "healthy"}
    assert cliente.get("/estado").json()["modelo"] == "sin cargar"


def test_distingue_sin_manos_de_sin_analisis(cliente, procesador):
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json(INICIAR)
        datos, _ = recibir(ws, "fotograma")
        assert datos["manos"] == []
        procesador.falla_al_analizar = True
        while datos["manos"] is not None:
            ws.send_json({"mostrado": datos["id"]})
            datos, _ = recibir(ws, "fotograma")
        assert recibir(ws, "estado")["modelo"] == "error"


def test_rechaza_un_dominio_ajeno(cliente):
    assert cliente.get("/health", headers={"Host": "malicioso.example"}).status_code == 400


def test_la_anatomia_llega_una_vez_antes_que_los_fotogramas(cliente):
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        primero = ws.receive_json()
        assert primero["tipo"] == "anatomia"
        assert len(primero["puntos"]) == 21
        assert ws.receive_json()["tipo"] == "estado"


@pytest.mark.parametrize(
    "origen",
    [
        {},
        {"Origin": "https://malicioso.example"},
        {"Origin": "http://127.0.0.1:8010"},
        {"Origin": "http://web.vision-ai-lab.internal.malicioso.example"},
        {"Origin": "null"},
    ],
)
def test_ninguna_otra_pagina_puede_ver_la_camara(cliente, origen):
    with pytest.raises(WebSocketDisconnect), cliente.websocket_connect(CANAL, headers=origen):
        pass


def test_iniciar_entrega_fotogramas_y_mide_el_retardo(cliente):
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        assert recibir(ws, "estado")["camara"]["estado"] == "detenida"
        ws.send_json(INICIAR)
        datos, jpeg = recibir(ws, "fotograma")
        assert (datos["ancho"], datos["alto"], jpeg) == (1280, 720, b"\xff\xd8jpeg")
        ws.send_json({"mostrado": datos["id"]})
        siguiente, _ = recibir(ws, "fotograma")
        assert siguiente["id"] > datos["id"]
        assert motor_de(cliente).retardo.mediana_ms() is not None


def test_un_navegador_lento_no_acumula_fotogramas(cliente):
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json(INICIAR)
        primero, _ = recibir(ws, "fotograma")
        motor = motor_de(cliente)
        esperar(lambda: motor.ultimo.fotograma.id >= primero["id"] + 20)
        ws.send_json({"mostrado": primero["id"]})
        segundo, _ = recibir(ws, "fotograma")
        assert segundo["id"] >= primero["id"] + 20  # se saltó los atrasados


@pytest.mark.parametrize(
    "mensaje",
    [
        "no es json",
        "[]",
        '{"orden": "otra"}',
        '{"orden": "limite", "grados": 300}',
        '{"orden": "limite", "grados": "95"}',
        '{"orden": "estabilizacion", "ventana_ms": 9999, "memoria_lado_ms": 0}',
        '{"orden": "estabilizacion"}',
        json.dumps(INICIAR | {"camara": "/etc/passwd"}),
        json.dumps(INICIAR | {"ancho": 5000}),
    ],
)
def test_ordenes_invalidas_avisan_sin_cortar_la_conexion(cliente, mensaje):
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_text(mensaje)
        assert recibir(ws, "aviso")["texto"]
        assert motor_de(cliente).estado is EstadoCamara.DETENIDA
        ws.send_json({"orden": "limite", "grados": 80})
        esperar(lambda: cliente.app.state.servicio.proteccion.limite_c == 80)


def test_al_cerrar_la_pagina_se_apaga_la_camara(cliente, camara):
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json(INICIAR)
        recibir(ws, "fotograma")
        assert camara.abiertas == 1
    # La cámara se cierra un instante antes de que cambie el estado.
    esperar(lambda: motor_de(cliente).estado is EstadoCamara.DETENIDA)
    assert camara.abiertas == 0


def test_una_pagina_congelada_no_mantiene_la_camara_encendida(cliente, camara, monkeypatch):
    monkeypatch.setattr(canal, "ESPERA_CONFIRMACION_S", 0.05)
    monkeypatch.setattr(canal, "MAXIMO_SIN_CONFIRMAR_S", 0.2)
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json(INICIAR)
        recibir(ws, "fotograma")  # nunca lo confirma
        esperar(lambda: camara.abiertas == 0)


def test_la_camara_sigue_si_queda_otra_pestana(cliente, camara):
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as una:
        with cliente.websocket_connect(CANAL, headers=ORIGEN) as otra:
            otra.send_json(INICIAR)
            recibir(otra, "fotograma")
        recibir(una, "estado")
        recibir(una, "estado")  # más de un segundo: muy superior a la espera de apagado
        assert camara.abiertas == 1


def test_cambiar_la_estabilizacion_en_marcha(cliente):
    orden = {"orden": "estabilizacion", "ventana_ms": 500, "memoria_lado_ms": 0}
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json(orden)
        esperar(lambda: cliente.app.state.servicio.ajustes == Ajustes(500, 0))
        while recibir(ws, "estado")["estabilizacion"]["ventana_ms"] != 500:
            pass


def test_el_ultimo_resultado_se_puede_consultar_sin_la_imagen(cliente):
    assert cliente.get("/resultado").json()["resultado"] is None
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json(INICIAR)
        datos, _ = recibir(ws, "fotograma")
        r = cliente.get("/resultado").json()
        assert r["camara"] == "activa"
        assert r["resultado"]["manos"] == []
        assert r["resultado"]["id"] >= datos["id"]


INICIALES = dataclasses.asdict(Umbrales())


def test_cambiar_los_umbrales_se_refleja_en_el_estado(cliente):
    nuevos = INICIALES | {"alejamiento": {"bajo": 0.9, "alto": 1.3}}
    assert cliente.put("/umbrales", json=nuevos).status_code == 200
    assert cliente.get("/estado").json()["umbrales"] == nuevos


@pytest.mark.parametrize(
    "cambio",
    [
        {"alejamiento": {"bajo": 1.3, "alto": 1.0}},
        {"alejamiento": {"bajo": 1.0}},
        {"alejamiento": 5},
        {"rectitud_minima": 2},
        {"rectitud_minima": "0.9"},
        {"palma_minima_px": -1},
    ],
)
def test_umbrales_invalidos_no_cambian_nada(cliente, cambio):
    assert cliente.put("/umbrales", json=INICIALES | cambio).status_code == 422
    assert cliente.get("/estado").json()["umbrales"] == INICIALES


def test_reclasificar_una_mano_guardada_con_otros_limites(cliente):
    mano = construir([RECTO, RECTO, CERRADO, CERRADO])
    guardada = {
        "ancho": 1280,
        "alto": 720,
        "puntos_imagen": [(p.x, p.y, p.z) for p in mano.puntos_imagen],
        "puntos_metros": [(p.x, p.y, p.z) for p in mano.puntos_metros],
    }

    def clasificar(umbrales, manos):
        return cliente.post("/clasificar", json={"umbrales": umbrales, "manos": manos})

    esperado = ["extendido", "extendido", "extendido", "doblado", "doblado"]
    assert clasificar(INICIALES, [guardada]).json()["estados"] == [esperado]
    imposibles = INICIALES | {"alejamiento": {"bajo": 2.5, "alto": 2.9}}
    assert clasificar(imposibles, [guardada]).json()["estados"][0][1:] == ["doblado"] * 4
    incompleta = guardada | {"puntos_metros": guardada["puntos_metros"][:20]}
    assert clasificar(INICIALES, [incompleta]).status_code == 422


def test_ajustes_de_imagen_solo_en_camaras_detectadas(cliente, monkeypatch):
    aplicados = []

    def aplicar(camara, valores):
        if valores.get("brightness", 0) > 255:
            raise ValueError("Valor no admitido para «Brillo».")
        aplicados.append((camara, valores))
        return ()

    monkeypatch.setattr(modulo, "aplicar_controles", aplicar)

    def pedir(camara, valores):
        datos = {"camara": camara, "valores": valores}
        return cliente.put("/imagen", json=datos).status_code

    assert pedir("/dev/video0", {"brightness": 100}) == 200
    assert pedir("/etc/passwd", {"brightness": 100}) == 404
    assert pedir("/dev/video0", {"brightness": 999}) == 422
    assert pedir("/dev/video0", {"brightness": "100"}) == 422
    assert aplicados == [("/dev/video0", {"brightness": 100})]
    assert cliente.get("/imagen", params={"camara": "/dev/sda"}).status_code == 404


def test_cambiar_el_limite_de_temperatura(cliente):
    assert cliente.put("/limite", json={"grados": 80}).status_code == 200
    assert cliente.get("/estado").json()["proteccion"]["limite_c"] == 80
    assert cliente.put("/limite", json={"grados": 300}).status_code == 422


def test_la_expresion_necesita_la_camara_encendida(cliente):
    r = cliente.post("/expresion", json={})
    assert r.status_code == 409
    assert "apagada" in r.json()["detail"]


def test_mostrar_el_rostro_termina_al_cerrar_la_pagina(cliente):
    modo = cliente.app.state.servicio.modo_rostro
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json({"orden": "rostro", "activo": "si"})
        assert recibir(ws, "aviso")["texto"]
        assert not modo.activo
        ws.send_json({"orden": "rostro", "activo": True})
        esperar(lambda: modo.activo)
    esperar(lambda: not modo.activo)


def test_la_expresion_con_la_camara_encendida(cliente, monkeypatch):
    modo = cliente.app.state.servicio.modo_rostro
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json(INICIAR)
        recibir(ws, "fotograma")
        monkeypatch.setattr(modo, "observar", lambda _: [None] * 10)
        assert cliente.post("/expresion", json={}).json()["expresion"] == "no visible"
        monkeypatch.setattr(modo, "observar", lambda _: [])
        assert cliente.post("/expresion", json={}).status_code == 503

        def fallar(_):
            raise RostroNoDisponible

        monkeypatch.setattr(modo, "observar", fallar)
        r = cliente.post("/expresion", json={})
        assert r.status_code == 503
        assert "descargar_modelos" in r.json()["detail"]


def test_criterio_del_rostro(cliente):
    estado = cliente.get("/estado").json()["rostro"]
    assert estado["cara_seria"] is None
    assert estado["exigencias"]["sonrisa"] == estado["limites"]["sonrisa_clara"]
    limites = estado["limites"] | {"sonrisa_clara": 0.7}
    base = dict.fromkeys(estado["exigencias"], 0.1)
    r = cliente.put("/rostro", json={"limites": limites, "cara_seria": base})
    assert r.status_code == 200
    estado = cliente.get("/estado").json()["rostro"]
    assert (estado["limites"], estado["cara_seria"]) == (limites, base)
    assert estado["exigencias"]["cejas_abajo"] == pytest.approx(0.35)
    for malo in ({"limites": {}}, {"limites": limites, "cara_seria": {"sonrisa": 1}}):
        assert cliente.put("/rostro", json=malo).status_code == 422


def test_reclasificar_rostros_guardados(cliente):
    estado = cliente.get("/estado").json()["rostro"]
    gestos = dict.fromkeys(estado["exigencias"], 0.0)
    ejemplo = [{"gestos": gestos | {"sonrisa": s}, "giro": 0.1} for s in (0.4, 0.8, 0.9)]
    datos = {"limites": estado["limites"], "rostros": [ejemplo, []]}
    r = cliente.post("/clasificar_rostros", json=datos)
    assert r.json()["expresiones"] == [
        {"imagenes": ["contento", "feliz", "feliz"], "final": "feliz"},
        {"imagenes": [], "final": None},
    ]
    datos["rostros"] = [[{"gestos": {"sonrisa": 1}, "giro": 0}]]
    assert cliente.post("/clasificar_rostros", json=datos).status_code == 422


def test_ajustar_el_parpadeo_largo(cliente):
    ajustes = cliente.app.state.servicio.ajustes
    with cliente.websocket_connect(CANAL, headers=ORIGEN) as ws:
        ws.send_json({"orden": "parpadeo_largo", "ms": 100})
        assert "entre 0,3 y 3" in recibir(ws, "aviso")["texto"]
        ws.send_json({"orden": "parpadeo_largo", "ms": 1200})
        esperar(lambda: ajustes.parpadeo_largo_ms == 1200)
        ws.send_json({"orden": "vigilia"})


def test_api_de_aprendizaje(cliente):
    puntos = [[i * 0.01, (i % 5) * 0.02, 0.0] for i in range(21)]
    ejemplo = {"estado": "cuernos", "cuadros": [{"lado": "derecha", "puntos_metros": puntos}]}
    r = cliente.put("/aprendizaje", json={"tema": "manos", "ejemplos": [ejemplo] * 4})
    assert r.status_code == 200, r.text
    assert r.json()["validacion"] == {"cuernos": {"cuernos": 4}}
    assert "cuernos" in cliente.get("/estado").json()["aprendido"]["manos"]["radios"]
    malo = {"tema": "manos", "ejemplos": [{"estado": "x", "cuadros": [{"lado": "derecha"}]}]}
    assert cliente.put("/aprendizaje", json=malo).status_code == 422
    assert "cuernos" in cliente.get("/estado").json()["aprendido"]["manos"]["radios"]
