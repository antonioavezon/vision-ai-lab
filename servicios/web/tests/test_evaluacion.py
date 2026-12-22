"""Métricas con casos calculados a mano."""

import pytest

from panel.evaluacion import Prueba, intervalo, medir, resumir

LETRAS = {"E": "extendido", "D": "doblado", "P": "parcialmente doblado", "I": "indeterminado"}


def estados(texto):
    return [LETRAS[c] for c in texto]


def prueba(esperados, *obtenidos, lado="derecha", lados=None, condiciones=(), id=1):
    return Prueba(
        id=id,
        lado=lado,
        esperados=estados(esperados),
        condiciones=list(condiciones),
        lados=lados or [lado] * len(obtenidos),
        obtenidos=[estados(o) for o in obtenidos],
        inferencia_ms=5.0,
    )


def test_cada_dedo_se_compara_con_lo_mas_repetido():
    r = resumir(prueba("DEEDD", "DEEDD", "DEPDD", "DEEDD"))
    assert r["acierta"]
    assert r["obtenidos"] == estados("DEEDD")
    # Cuatro dedos fueron iguales en las tres imágenes, y uno en dos de tres.
    assert r["estabilidad"] == pytest.approx((4 + 2 / 3) / 5)


def test_distingue_dudar_de_afirmar_lo_contrario():
    r = resumir(prueba("EEEDD", "PIDED"))
    assert r["dedos"] == ["duda", "duda", "contrario", "contrario", "acierto"]
    assert not r["acierta"]


def test_no_detectar_la_mano_es_un_error_y_no_se_oculta():
    m = medir([prueba("EEEEE", "EEEEE"), prueba("EEEEE", id=2)])
    assert (m["pruebas"], m["aciertos"], m["errores"], m["sin_mano"]) == (2, 1, 1, 1)
    assert m["exactitud"] == 0.5
    assert m["por_dedo"]["pulgar"] == {"acierto": 1, "sin mano": 1}
    assert m["estabilidad"] == 1  # solo cuenta la que se vio


def test_el_lado_se_evalua_aparte():
    m = medir([prueba("EEEEE", "EEEEE", lados=["izquierda"])])
    assert m["aciertos"] == 1
    assert m["lado_correcto"] == 0


def test_desgloses():
    m = medir(
        [
            prueba("DDDDD", "DDDDD"),
            prueba("DEEDD", "DEEDD", condiciones=["poca luz", "girada"]),
            prueba("DEEDD", "DDEDD", condiciones=["poca luz"]),
        ]
    )
    assert {k: (v["aciertos"], v["pruebas"]) for k, v in m["por_extendidos"].items()} == {
        "0": (1, 1),
        "2": (1, 2),
    }
    assert {k: (v["aciertos"], v["pruebas"]) for k, v in m["por_condicion"].items()} == {
        "girada": (1, 1),
        "poca luz": (1, 2),
        "sin condiciones especiales": (1, 1),
    }


def test_sin_pruebas_no_se_inventa_una_exactitud():
    m = medir([])
    assert (m["pruebas"], m["exactitud"], m["intervalo"]) == (0, None, None)


@pytest.mark.parametrize(
    ("aciertos", "total", "esperado"),
    [(3, 3, (0.438, 1.0)), (45, 50, (0.786, 0.957)), (0, 10, (0.0, 0.278))],
)
def test_intervalo_de_wilson(aciertos, total, esperado):
    """Valores de referencia del intervalo de Wilson al 95 %."""
    assert intervalo(aciertos, total) == pytest.approx(esperado, abs=0.001)
