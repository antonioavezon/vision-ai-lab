from test_expresion import rostro as hacer_rostro
from test_seguimiento import IZQUIERDA, PASO, Escena, mano

from vision_app.analisis.seguimiento import Ajustes, Fluctuacion
from vision_app.analisis.seguimiento_rostro import CriterioRostro, RastreadorRostro
from vision_app.contratos import Analisis, Fotograma, Resultado
from vision_app.descripcion import resumir_mano, resumir_rostro
from vision_app.registro import MAXIMO, Registro


class Vigilante:
    """Pasa manos construidas por el seguimiento real y las anota."""

    def __init__(self):
        self.registro = Registro()
        self.escena = Escena(ventana_ms=0)
        self.rastreador = RastreadorRostro(
            Ajustes(ventana_rostro_ms=0), Fluctuacion(), CriterioRostro()
        )

    def ver(self, *manos, segundos=0.5, rostro=None):
        for _ in range(round(segundos / PASO)):
            self.escena.t += PASO
            t = self.escena.t
            vistas = self.escena.rastreador.seguir(manos, 1280, 720, t)
            cara = self.rastreador.seguir(rostro, 1280, 720, t)
            r = Resultado(
                Fotograma(1, t, b"", 1280, 720),
                Analisis(vistas, 1, 1, 1, rostro=cara, rostro_analizado=True),
            )
            self.registro.observar(r, resumir_mano, resumir_rostro, t)
        return self.registro.eventos()


def extendidos(evento):
    return [sum(d["estado"] == "extendido" for d in m["dedos"].values()) for m in evento.manos]


def test_anota_solo_los_cambios_que_se_mantienen():
    v = Vigilante()
    v.ver(mano(extendidos=4), segundos=2)
    v.ver(mano(extendidos=2), segundos=0.2)  # de paso
    eventos = v.ver(mano(extendidos=0), segundos=1)
    assert [extendidos(e) for e in eventos] == [[5], [1]]
    assert eventos[0].id < eventos[1].id
    assert eventos[0].hora < eventos[1].hora


def test_perder_y_recuperar_la_mano_un_instante_no_es_un_cambio():
    v = Vigilante()
    v.ver(mano())
    v.ver(segundos=0.2)
    assert len(v.ver(mano())) == 1


def test_quedarse_sin_manos_y_ver_otra_si_son_cambios():
    v = Vigilante()
    v.ver(mano())
    v.ver(segundos=1)
    eventos = v.ver(mano(0.2), mano(0.8, lado=IZQUIERDA))
    assert [len(e.manos) for e in eventos] == [1, 0, 2]


def test_no_guarda_puntos_y_tiene_un_maximo():
    v = Vigilante()
    for i in range(MAXIMO + 5):
        eventos = v.ver(mano(extendidos=4 * (i % 2)))
    assert len(eventos) == MAXIMO
    assert set(eventos[0].manos[0]) == {
        "id",
        "lado",
        "lado_modelo",
        "confianza_lado",
        "dedos",
        "postura",
    }


def test_sin_analisis_no_se_anota_nada():
    r = Registro()
    r.observar(None, resumir_mano, resumir_rostro, 0)
    r.observar(Resultado(Fotograma(1, 0, b"", 1, 1), None), resumir_mano, resumir_rostro, 0)
    assert r.eventos() == []
    assert r.ultimo_id == 0


def test_un_cambio_de_expresion_tambien_se_anota():
    v = Vigilante()
    v.ver(rostro=hacer_rostro())
    eventos = v.ver(rostro=hacer_rostro(sonrisa=0.9))
    assert [e.rostro["expresion"] for e in eventos] == ["serio", "feliz"]
    assert "puntos" not in eventos[0].rostro
    assert v.ver(segundos=1)[-1].rostro is None
