"""Personas voluntarias y sus referencias: el registro biométrico.

Registrar no entrena nada: solo guarda ejemplos con los que comparar. Todo vive en la memoria
y se pierde al cerrar. Solo si la persona lo autoriza se guardan los vectores en un archivo de
este equipo, legible únicamente por su dueño y excluido de Git. Nunca se guarda la foto.
"""

import itertools
import json
import os
import threading
import time
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .contratos import Calidad
from .sface import DIMENSIONES

PERSONAS_MAXIMAS = 20
REFERENCIAS_MAXIMAS = 20
PENDIENTES_MAXIMAS = 10
CADUCIDAD_S = 300  # una muestra sin confirmar se borra sola
VERSION = 1


class ErrorGaleria(ValueError):
    """El mensaje se muestra al usuario."""


@dataclass(frozen=True)
class Muestra:
    """Captura a la espera de que la persona la confirme."""

    vector: np.ndarray
    calidad: Calidad
    etiqueta: str
    creada: float = field(default_factory=time.monotonic)


@dataclass
class Referencia:
    id: int
    vector: np.ndarray
    etiqueta: str
    ancho_px: float
    nitidez: float


@dataclass
class Persona:
    id: int
    alias: str
    referencias: list[Referencia] = field(default_factory=list)


class Galeria:
    def __init__(self, archivo: Path | None, huella_modelo: str):
        self._archivo = archivo
        self._huella = huella_modelo
        self._cerrojo = threading.RLock()
        self._ids = itertools.count(1)
        self._personas: dict[int, Persona] = {}
        self._pendientes: dict[int, Muestra] = {}
        self.guardada = False  # si hay copia en disco
        self.aviso = ""
        self._cargar()

    # --- Muestras pendientes ----------------------------------------------------

    def proponer(self, muestra: Muestra) -> int:
        with self._cerrojo:
            self._caducar()
            if len(self._pendientes) >= PENDIENTES_MAXIMAS:
                raise ErrorGaleria(
                    "Hay demasiadas muestras sin revisar. Confírmalas o descártalas."
                )
            id = next(self._ids)
            self._pendientes[id] = muestra
            return id

    def descartar(self, id: int) -> None:
        with self._cerrojo:
            self._pendientes.pop(id, None)

    def _caducar(self) -> None:
        limite = time.monotonic() - CADUCIDAD_S
        self._pendientes = {i: m for i, m in self._pendientes.items() if m.creada >= limite}

    def confirmar(self, id: int, alias: str) -> Persona:
        """La persona vio la muestra y la acepta: pasa a ser una referencia."""
        alias = " ".join(str(alias).split())
        if not 1 <= len(alias) <= 30 or not alias.isprintable():
            raise ErrorGaleria("Escribe un nombre o alias de hasta 30 caracteres.")
        with self._cerrojo:
            self._caducar()
            if id not in self._pendientes:
                raise ErrorGaleria("Esa muestra ya no está. Captura otra.")
            persona = next(
                (p for p in self._personas.values() if p.alias.casefold() == alias.casefold()), None
            )
            if persona is None:
                if len(self._personas) >= PERSONAS_MAXIMAS:
                    raise ErrorGaleria(f"La galería admite {PERSONAS_MAXIMAS} personas.")
                persona = Persona(next(self._ids), alias)
            if len(persona.referencias) >= REFERENCIAS_MAXIMAS:
                raise ErrorGaleria(f"Ya tiene {REFERENCIAS_MAXIMAS} referencias. Borra alguna.")
            m = self._pendientes.pop(id)
            persona.referencias.append(
                Referencia(
                    next(self._ids), m.vector, m.etiqueta, m.calidad.ancho_px, m.calidad.nitidez
                )
            )
            self._personas[persona.id] = persona
            self._guardar_si_procede()
            return persona

    # --- Consulta y borrado -------------------------------------------------------

    def vectores(self) -> Mapping[int, np.ndarray]:
        with self._cerrojo:
            return {
                p.id: np.stack([r.vector for r in p.referencias])
                for p in self._personas.values()
                if p.referencias
            }

    def alias(self, id: int | None) -> str | None:
        persona = self._personas.get(id)
        return persona.alias if persona else None

    def borrar_persona(self, id: int) -> None:
        with self._cerrojo:
            self._personas.pop(id, None)
            self._guardar_si_procede()

    def borrar_referencia(self, id: int) -> None:
        with self._cerrojo:
            for p in list(self._personas.values()):
                p.referencias = [r for r in p.referencias if r.id != id]
                if not p.referencias:
                    del self._personas[p.id]
            self._guardar_si_procede()

    def vaciar(self) -> None:
        """Borra todo, también el archivo."""
        with self._cerrojo:
            self._personas.clear()
            self._pendientes.clear()
            self.dejar_de_guardar()

    def describir(self) -> dict:
        """Sin vectores: no hacen falta fuera de aquí."""
        with self._cerrojo:
            self._caducar()
            return {
                "personas": [
                    {
                        "id": p.id,
                        "alias": p.alias,
                        "referencias": [
                            {k: v for k, v in asdict(r).items() if k != "vector"}
                            for r in p.referencias
                        ],
                    }
                    for p in self._personas.values()
                ],
                "guardada": self.guardada,
                "se_puede_guardar": self._archivo is not None,
                "aviso": self.aviso,
            }

    # --- Copia en disco, solo con autorización --------------------------------------

    def guardar(self) -> None:
        if self._archivo is None:
            raise ErrorGaleria("No hay una carpeta de datos donde guardar.")
        with self._cerrojo:
            datos = {
                "version": VERSION,
                "modelo": self._huella,  # los vectores de otro modelo no son comparables
                "personas": [
                    {
                        "alias": p.alias,
                        "referencias": [
                            asdict(r) | {"vector": [round(float(v), 7) for v in r.vector]}
                            for r in p.referencias
                        ],
                    }
                    for p in self._personas.values()
                ],
            }
            self._archivo.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            temporal = self._archivo.with_suffix(".parcial")
            temporal.unlink(missing_ok=True)
            # Se crea ya cerrado a los demás: nunca es legible por otros, ni un instante.
            with os.fdopen(
                os.open(temporal, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
            ) as f:
                json.dump(datos, f)
            temporal.replace(self._archivo)
            self.guardada = True

    def _guardar_si_procede(self) -> None:
        if self.guardada:
            self.guardar()

    def dejar_de_guardar(self) -> None:
        with self._cerrojo:
            if self._archivo is not None:
                self._archivo.unlink(missing_ok=True)
            self.guardada = False

    def _cargar(self) -> None:
        if self._archivo is None or not self._archivo.exists():
            return
        try:
            datos = json.loads(self._archivo.read_text())
            if datos["version"] != VERSION or datos["modelo"] != self._huella:
                self.aviso = "La galería guardada es de otro modelo y no se puede usar."
                return
            for p in datos["personas"]:
                persona = Persona(next(self._ids), p["alias"])
                for r in p["referencias"]:
                    vector = np.array(r["vector"], dtype=np.float32)
                    if vector.shape != (DIMENSIONES,) or not np.isfinite(vector).all():
                        raise ValueError
                    persona.referencias.append(
                        Referencia(
                            next(self._ids), vector, r["etiqueta"], r["ancho_px"], r["nitidez"]
                        )
                    )
                self._personas[persona.id] = persona
            self.guardada = True
        except (OSError, ValueError, KeyError, TypeError):
            self._personas.clear()
            self.aviso = "No se pudo leer la galería guardada."
