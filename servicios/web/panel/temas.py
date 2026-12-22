"""Lo que distingue a las manos de la cara al registrar, evaluar y calibrar.

Las páginas y la API son las mismas para ambas (calibracion.py). Cada tema indica qué se
espera de un ejemplo, qué se guarda, cómo se evalúa y qué límites se pueden ajustar.
"""

import math
from abc import ABC, abstractmethod
from typing import ClassVar

from django.http import JsonResponse

from . import evaluacion, evaluacion_cara
from .models import Configuracion, ConfiguracionCara, Ejemplo, EjemploCara, Preferencia
from .preferencias import CARA_SERIA
from .servicios import (
    ErrorVision,
    aplicar_criterio_cara,
    aplicar_umbrales,
    clasificar,
    clasificar_caras,
)

CUADROS_MAXIMOS = 10
ESTADOS = {"extendido", "doblado", "parcialmente doblado"}
LADOS = {"derecha", "izquierda"}
PUNTOS = 21


class DatosInvalidos(Exception):
    """El mensaje se muestra al usuario."""


def responder_errores(vista):
    """Convierte los errores previstos en una respuesta que la página puede mostrar."""

    def envuelta(request, *args, **kwargs):
        try:
            return vista(request, *args, **kwargs)
        except DatosInvalidos as error:
            return JsonResponse({"error": str(error)}, status=400)
        except ErrorVision as error:
            return JsonResponse({"error": str(error)}, status=error.codigo)

    return envuelta


class Tema(ABC):
    clave: str  # en las direcciones
    Ejemplo: type
    Configuracion: type
    INICIALES: ClassVar[dict]
    CONDICIONES: tuple[str, ...]
    COLUMNAS: ClassVar[list[str]]  # las propias, al exportar en CSV

    def umbrales_activos(self) -> dict:
        activa = self.Configuracion.objects.filter(activa=True).first()
        return self.completar(activa.umbrales) if activa else self.INICIALES

    def completar(self, umbrales: dict) -> dict:
        """Añade los límites que no existían cuando se guardó la configuración."""
        return self.INICIALES | umbrales

    @abstractmethod
    def leer(self, datos: dict) -> dict:
        """Comprueba lo que envía la página y devuelve los campos propios del ejemplo."""

    @abstractmethod
    def evaluar(self, ejemplos: list, umbrales: dict) -> list:
        """Aplica unos límites a los ejemplos, con las mismas reglas que la cámara en vivo."""

    @abstractmethod
    def resumir(self, prueba) -> dict: ...

    @abstractmethod
    def medir(self, pruebas: list) -> dict: ...

    @abstractmethod
    def describir(self, ejemplo) -> dict:
        """Lo que se esperaba."""

    @abstractmethod
    def comprobar_umbrales(self, umbrales) -> None:
        """Pide a «vision» que los valide. Lanza ErrorVision si no son correctos."""

    @abstractmethod
    def aplicar(self, umbrales: dict) -> None:
        """Los usa desde ahora con la cámara en vivo."""

    @abstractmethod
    def fila(self, ejemplo, resumen: dict) -> list:
        """Valores de COLUMNAS."""


def _numeros(valores, cantidad: int) -> bool:
    return (
        isinstance(valores, list)
        and len(valores) == cantidad
        and all(type(v) in (int, float) and math.isfinite(v) for v in valores)
    )


class Manos(Tema):
    clave = "manos"
    Ejemplo = Ejemplo
    Configuracion = Configuracion
    CONDICIONES = (
        "por el dorso",
        "girada",
        "inclinada",
        "lejos",
        "cerca",
        "poca luz",
        "parcialmente tapada",
        "junto al rostro",
    )
    COLUMNAS: ClassVar = [
        "lado_esperado",
        "lado_obtenido",
        *(f"{d}_{c}" for d in evaluacion.DEDOS for c in ("esperado", "obtenido")),
    ]
    INICIALES: ClassVar = {
        "alejamiento": {"bajo": 1.03, "alto": 1.17},
        "rectitud_minima": 0.87,
        "pulgar_alejamiento": {"bajo": 1.05, "alto": 1.10},
        "pulgar_rectitud": {"bajo": 0.92, "alto": 0.95},
        "palma_minima_px": 60,
    }

    def leer(self, datos: dict) -> dict:
        estados = datos.get("estados")
        if datos.get("lado") not in LADOS:
            raise DatosInvalidos("Indica si la mano es la derecha o la izquierda.")
        if not isinstance(estados, list) or len(estados) != 5 or not set(estados) <= ESTADOS:
            raise DatosInvalidos("Indica el estado esperado de los cinco dedos.")
        medidas = {}
        for clave in ("ancho", "alto"):
            if type(datos.get(clave)) is not int or not 0 < datos[clave] <= 10_000:
                raise DatosInvalidos("El tamaño de la imagen no es válido.")
            medidas[clave] = datos[clave]
        cuadros = []
        for c in datos["cuadros"]:
            if not isinstance(c, dict) or c.get("lado") not in LADOS:
                raise DatosInvalidos("Las imágenes analizadas no son válidas.")
            puntos = {k: c.get(k) for k in ("puntos_imagen", "puntos_metros")}
            for lista in puntos.values():
                if (
                    not isinstance(lista, list)
                    or len(lista) != PUNTOS
                    or not all(_numeros(p, 3) for p in lista)
                ):
                    raise DatosInvalidos("Los puntos de la mano no son válidos.")
            cuadros.append({"lado": c["lado"], **puntos})
        return {"lado": datos["lado"], "estados": estados, "cuadros": cuadros, **medidas}

    def evaluar(self, ejemplos: list, umbrales: dict) -> list[evaluacion.Prueba]:
        manos = [
            {
                "ancho": e.ancho,
                "alto": e.alto,
                "puntos_imagen": c["puntos_imagen"],
                "puntos_metros": c["puntos_metros"],
            }
            for e in ejemplos
            for c in e.cuadros
        ]
        estados = iter(clasificar(manos, umbrales) if manos else [])
        return [
            evaluacion.Prueba(
                id=e.id,
                lado=e.lado,
                esperados=e.estados,
                condiciones=e.condiciones,
                lados=[c["lado"] for c in e.cuadros],
                obtenidos=[next(estados) for _ in e.cuadros],
                inferencia_ms=e.inferencia_ms,
                retardo_ms=e.retardo_ms,
            )
            for e in ejemplos
        ]

    def resumir(self, prueba) -> dict:
        return evaluacion.resumir(prueba)

    def medir(self, pruebas: list) -> dict:
        return evaluacion.medir(pruebas)

    def describir(self, ejemplo) -> dict:
        return {"lado": ejemplo.lado, "estados": ejemplo.estados}

    def comprobar_umbrales(self, umbrales) -> None:
        clasificar([], umbrales)

    def aplicar(self, umbrales: dict) -> None:
        aplicar_umbrales(umbrales)

    def fila(self, ejemplo, resumen: dict) -> list:
        pares = zip(ejemplo.estados, resumen["obtenidos"], strict=True)
        return [
            ejemplo.lado,
            resumen["lado"] or "sin mano",
            *(v or "sin mano" for par in pares for v in par),
        ]


class Cara(Tema):
    clave = "cara"
    Ejemplo = EjemploCara
    Configuracion = ConfiguracionCara
    CONDICIONES = (
        "de medio lado",
        "con gafas",
        "con barba o bigote",
        "lejos",
        "cerca",
        "poca luz",
        "parcialmente tapada",
        "junto a una mano",
    )
    COLUMNAS: ClassVar = ["expresion_esperada", "expresion_obtenida"]
    INICIALES: ClassVar = {
        "sonrisa_clara": 0.5,
        "sonrisa_leve": 0.3,
        "sonrisa_leve_aumento": 0.15,
        "sorpresa_boca": 0.2,
        "sorpresa_cejas": 0.4,
        "sorpresa_ojos": 0.15,
        "ojos_cerrados": 0.55,
        "guino_diferencia": 0.35,
        "enojo_cejas": 0.8,
        "enojo_cejas_aumento": 0.25,
        "enojo_boca": 0.3,
        "enojo_boca_cejas": 0.1,
        "enojo_dientes": 0.25,
        "enojo_dientes_cejas": 0.2,
        "alegria_segura": 0.8,
        "tristeza_comisuras": 0.2,
        "tristeza_comisuras_aumento": 0.08,
        "tristeza_labio": 0.4,
        "tristeza_labio_aumento": 0.2,
        "tristeza_cejas_aumento": 0.3,
        "giro_maximo": 1.3,
    }
    GESTOS: ClassVar = {
        "sonrisa": "Sonrisa",
        "comisuras_abajo": "Comisuras hacia abajo",
        "cejas_abajo": "Ceño fruncido",
        "cejas_juntas_arriba": "Centro de las cejas alto",
        "cejas_arriba": "Cejas altas",
        "ojos_abiertos": "Ojos muy abiertos",
        "ojo_izquierdo_cerrado": "Ojo izquierdo cerrado",
        "ojo_derecho_cerrado": "Ojo derecho cerrado",
        "boca_abierta": "Boca abierta",
        "labio_inferior_arriba": "Labio inferior alto",
        "dientes": "Dientes a la vista",
    }

    def cara_seria(self) -> dict | None:
        guardada = Preferencia.objects.filter(clave=CARA_SERIA).first()
        return guardada.valor if guardada else None

    def leer(self, datos: dict) -> dict:
        if datos.get("expresion") not in evaluacion_cara.EXPRESIONES:
            raise DatosInvalidos("Indica qué expresión estás poniendo.")
        cuadros = []
        for c in datos["cuadros"]:
            gestos = c.get("gestos") if isinstance(c, dict) else None
            if not isinstance(gestos, dict) or set(gestos) != set(self.GESTOS):
                raise DatosInvalidos("Los gestos del rostro no son válidos.")
            valores = list(gestos.values())
            if not _numeros(valores, len(self.GESTOS)) or not all(0 <= v <= 1 for v in valores):
                raise DatosInvalidos("Los gestos del rostro no son válidos.")
            if not _numeros([c.get("giro")], 1):
                raise DatosInvalidos("El giro de la cabeza no es válido.")
            cuadros.append({"gestos": gestos, "giro": c["giro"]})
        return {"expresion": datos["expresion"], "cuadros": cuadros}

    def evaluar(self, ejemplos: list, umbrales: dict) -> list[evaluacion_cara.PruebaCara]:
        caras = [e.cuadros for e in ejemplos]
        leidas = clasificar_caras(caras, umbrales, self.cara_seria()) if caras else []
        return [
            evaluacion_cara.PruebaCara(
                id=e.id,
                esperada=e.expresion,
                condiciones=e.condiciones,
                imagenes=leida["imagenes"],
                final=leida["final"],
                inferencia_ms=e.inferencia_ms,
                retardo_ms=e.retardo_ms,
            )
            for e, leida in zip(ejemplos, leidas, strict=True)
        ]

    def resumir(self, prueba) -> dict:
        return evaluacion_cara.resumir(prueba)

    def medir(self, pruebas: list) -> dict:
        return evaluacion_cara.medir(pruebas)

    def describir(self, ejemplo) -> dict:
        return {"expresion": ejemplo.expresion}

    def comprobar_umbrales(self, umbrales) -> None:
        clasificar_caras([], umbrales, None)

    def aplicar(self, umbrales: dict) -> None:
        aplicar_criterio_cara(umbrales, self.cara_seria())

    def fila(self, ejemplo, resumen: dict) -> list:
        return [ejemplo.expresion, resumen["obtenida"] or "no visible"]


MANOS, CARA = Manos(), Cara()
TEMAS = {t.clave: t for t in (MANOS, CARA)}


class ConversorTema:
    """Permite escribir «<tema:tema>» en las direcciones."""

    regex = "|".join(TEMAS)

    def to_python(self, valor: str) -> Tema:
        return TEMAS[valor]

    def to_url(self, valor) -> str:
        return valor if isinstance(valor, str) else valor.clave


class ConversorFormato:
    """Formatos en que se pueden exportar los ejemplos."""

    regex = "csv|json"

    def to_python(self, valor: str) -> str:
        return valor

    def to_url(self, valor: str) -> str:
        return valor
