"""Une las piezas de la prueba de concepto y las mantiene solo mientras alguien las mira.

Recibe los fotogramas que ya captura el motor: no abre la cámara. Tiene su propio hilo y se
queda siempre con el fotograma más reciente, así que si va lento se salta imágenes en lugar
de acumular retraso. Los modelos se cargan al llegar el primer espectador y se liberan al irse
el último.
"""

import hashlib
import logging
import statistics
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

import cv2
import numpy as np
import psutil

from ..analisis.mediapipe_rostro import RostroMediaPipe
from ..analisis.preproceso import preparar
from ..contratos import Analisis, Fotograma
from ..monitor.recursos import Recursos
from ..monitor.ritmo import Retardo, Ritmo
from .ajustes import Ajustes
from .calidad import LimitesCalidad, medir, permite_descartar
from .contratos import Calidad, Deteccion, Estado, Estrategia, Hallazgo, Modo, Tiempos
from .ensayos import Ensayos, Plan
from .estrategias import afinar, buscar
from .galeria import ErrorGaleria, Galeria, Muestra
from .identidad import comparar, votar
from .leccion import describir_leccion, observar, parecido
from .seguimiento import Rastreador, Trayectoria
from .sface import SFace
from .yunet import YuNet

registro = logging.getLogger(__name__)
YUNET, SFACE = "face_detection_yunet_2026may.onnx", "face_recognition_sface_2021dec.onnx"
PROFUNDIZAR_CADA_S = 1.0  # la híbrida busca por regiones al menos con esta frecuencia
FOTOGRAMA_VIGENTE_S = 1.0
ESPERA_S = 0.25
MIRANDO_S = 3.0  # sin nuevas consultas, deja de guardarse lo que se enseña
MIB = 1024 * 1024
# Registrar exige más calidad que reconocer: de las referencias depende todo lo demás.
CALIDAD_REGISTRO = LimitesCalidad(ancho_minimo_px=80, nitidez_minima=40, confianza_minima=0.85)
PARECIDO_ENTRE_MUESTRAS = 0.3  # menos sugiere que no es la misma persona


class NoDisponible(Exception):
    """El mensaje se muestra al usuario."""


class Modulo:
    def __init__(
        self,
        modelos: Path,
        archivo_galeria: Path | None,
        leer_recursos: Callable[[], Recursos] = Recursos,
    ):
        self._modelos = modelos
        self._leer_recursos = leer_recursos
        self._ajustes = Ajustes()
        self._cerrojo = threading.RLock()  # arranque y parada
        self._redes = threading.Lock()  # las redes no admiten dos usos a la vez
        self._hay = threading.Condition()
        self._fotograma: Fotograma | None = None
        self._activo = False
        self._espectadores: set[object] = set()
        self._oyentes: set[Callable[[], None]] = set()
        self._hilo: threading.Thread | None = None
        self._yunet: YuNet | None = None
        self._sface: SFace | None = None
        self._mediapipe: RostroMediaPipe | None = None
        self._hilos_previos = 0
        self._proceso = psutil.Process()
        self._medido = 0.0
        self._recursos: dict = {}
        self._profundizado = 0.0
        self._mirando_hasta = 0.0
        self._reiniciar_medidas()
        self.rastreador = Rastreador()
        self.ensayos = Ensayos()
        self.ultimo: dict | None = None
        self.error = ""
        self.galeria = Galeria(archivo_galeria, self._huella(modelos / "experimental" / SFACE))

    @staticmethod
    def _huella(modelo: Path) -> str:
        return hashlib.sha256(modelo.read_bytes()).hexdigest() if modelo.exists() else ""

    def _reiniciar_medidas(self) -> None:
        self.analizados, self.recibidos = Ritmo(), Ritmo()
        self.medianas = {
            c: Retardo()
            for c in ("decodificar", "detectar", "calidad", "alinear", "extraer", "comparar")
            + ("seguir", "total")
        }
        self._latencias: deque[float] = deque(maxlen=120)
        self.saltados = 0

    # --- Espectadores: sin nadie mirando no se carga ni se calcula nada ----------------

    def llega(self, quien: object) -> None:
        with self._cerrojo:
            self._espectadores.add(quien)
            if self._hilo is None:
                self._encender()

    def se_va(self, quien: object) -> None:
        with self._cerrojo:
            self._espectadores.discard(quien)
            if not self._espectadores:
                self.apagar()

    @property
    def espectadores(self) -> int:
        return len(self._espectadores)

    def suscribir(self, oyente: Callable[[], None]) -> None:
        self._oyentes.add(oyente)

    def desuscribir(self, oyente: Callable[[], None]) -> None:
        self._oyentes.discard(oyente)

    def _encender(self) -> None:
        self.error = ""
        self._reiniciar_medidas()
        self.rastreador.reiniciar()
        self.ultimo = None
        # Vale para todo el proceso, así que se repone al apagar.
        self._hilos_previos = cv2.getNumThreads()
        self._activo = True
        self._hilo = threading.Thread(target=self._trabajar, name="experimental", daemon=True)
        self._hilo.start()

    def apagar(self) -> None:
        with self._cerrojo:
            if self._hilo is None:
                return
            with self._hay:
                self._activo = False
                self._hay.notify_all()
            self._hilo.join()
            self._hilo = None
            self.ensayos.cancelar()
            with self._redes:
                self._yunet = self._sface = None
                if self._mediapipe is not None:
                    self._mediapipe.cerrar()
                    self._mediapipe = None
            self._fotograma = None
            self.rastreador.reiniciar()
            self.ultimo = None
            cv2.setNumThreads(self._hilos_previos)

    # --- Ajustes ------------------------------------------------------------------------

    @property
    def ajustes(self) -> Ajustes:
        return self._ajustes

    def ajustar(self, cambios: dict) -> None:
        nuevos = self._ajustes.con(cambios)
        if self.ensayos.actual is not None:
            raise ValueError("No se puede cambiar nada durante un ensayo.")
        self._ajustes = nuevos
        self.olvidar_identidades()

    def olvidar_identidades(self) -> None:
        with self._redes:
            self.rastreador.olvidar_identidades()
        self._reiniciar_medidas()

    # --- Entrada de fotogramas ------------------------------------------------------------

    def entregar(self, fotograma: Fotograma) -> None:
        """Lo llama el hilo de la cámara: solo deja el fotograma y vuelve."""
        if not self._activo:
            return
        with self._hay:
            self.recibidos.marcar()
            self._fotograma = fotograma
            self._hay.notify_all()

    def _trabajar(self) -> None:
        ultimo_id, siguiente = 0, 0.0
        while True:
            with self._hay:
                if self._activo and (self._fotograma is None or self._fotograma.id == ultimo_id):
                    self._hay.wait(ESPERA_S)
                if not self._activo:
                    return
                f = self._fotograma
            if f is None or f.id == ultimo_id:
                continue
            espera = siguiente - time.monotonic()
            if espera > 0:
                # Se espera sin tomar el fotograma: al terminar se usará el más nuevo.
                time.sleep(min(espera, ESPERA_S))
                continue
            fps = self._ajustes.fps
            periodo = 1 / fps if fps else 0.0
            # Se compensa un pequeño retraso, pero no se recuperan turnos perdidos.
            siguiente = max(siguiente, time.monotonic() - periodo / 2) + periodo
            self.saltados += max(0, f.id - ultimo_id - 1) if ultimo_id else 0
            ultimo_id = f.id
            try:
                with self._redes:
                    self._analizar(f)
                self.error = ""
            except NoDisponible as error:
                self.error = str(error)
                time.sleep(ESPERA_S)
            except Exception:  # noqa: BLE001 - un fallo aquí no debe afectar a lo demás
                registro.exception("Falló el análisis experimental")
                self.error = "Falló el análisis experimental. Revisa el registro."
                time.sleep(ESPERA_S)
            for oyente in tuple(self._oyentes):
                oyente()

    # --- Modelos ------------------------------------------------------------------------------

    def _ruta(self, nombre: str) -> Path:
        ruta = self._modelos / "experimental" / nombre
        if not ruta.exists():
            raise NoDisponible("Faltan los modelos. Ejecuta scripts/poc_rostros.sh descargar")
        return ruta

    def _cargar(self, modo: Modo) -> None:
        cv2.setNumThreads(self._ajustes.hilos)
        if modo is not Modo.MEDIAPIPE:
            self._yunet = self._yunet or YuNet(self._ruta(YUNET))
            self._yunet.fijar_confianza(self._ajustes.confianza)
        if modo is Modo.IDENTIDAD:
            self._sface = self._sface or SFace(self._ruta(SFACE))
        if modo in (Modo.MEDIAPIPE, Modo.COMPARACION) and self._mediapipe is None:
            # Un ejemplar propio: el del análisis habitual no se toca.
            self._mediapipe = RostroMediaPipe(self._modelos / "face_landmarker.task")

    # --- Análisis -------------------------------------------------------------------------------

    def _detectar(self, bgr: np.ndarray, estrategia: Estrategia, instante: float) -> Hallazgo:
        a = self._ajustes
        profundizar = True
        if estrategia is Estrategia.HIBRIDA and a.modo is not Modo.COMPARACION:
            # Hay dificultad si no se ve a nadie, si se perdió a alguien o si alguno es pequeño.
            recientes = self.rastreador.trayectorias
            dificil = (
                not recientes
                or any(t.visto < recientes[0].visto for t in recientes)
                or min(t.deteccion.ancho for t in recientes) < 80
            )
            profundizar = dificil or instante - self._profundizado >= PROFUNDIZAR_CADA_S
        if profundizar:
            self._profundizado = instante
        return buscar(
            self._yunet.detectar,
            bgr,
            estrategia,
            solape=a.solape,
            ancho_reducido=a.ancho_reducido,
            profundizar=profundizar,
        )

    def _detectar_mediapipe(self, f: Fotograma) -> Hallazgo:
        """El modelo actual, con su preprocesamiento y su búsqueda por zonas."""
        inicio = time.perf_counter()
        imagen = preparar(f.jpeg, f.ancho).rgb
        r = self._mediapipe.detectar(imagen, f.instante)
        ms = (time.perf_counter() - inicio) * 1000
        pixeles = imagen.shape[0] * imagen.shape[0]
        if r is None:
            return Hallazgo((), ms, 1, pixeles)
        c = r.recuadro
        cinco = tuple(
            (r.puntos[i].x * f.ancho, r.puntos[i].y * f.alto) for i in (468, 473, 1, 61, 291)
        )
        d = Deteccion(
            c.x0 * f.ancho,
            c.y0 * f.alto,
            (c.x1 - c.x0) * f.ancho,
            (c.y1 - c.y0) * f.alto,
            1.0,  # este modelo no informa una confianza
            cinco,
        )
        return Hallazgo((d,), ms, 1, pixeles)

    def _analizar(self, f: Fotograma) -> None:
        inicio, a, t = time.perf_counter(), self._ajustes, Tiempos()
        self._cargar(a.modo)
        bgr = None
        if a.modo is not Modo.MEDIAPIPE:
            bgr = cv2.imdecode(np.frombuffer(f.jpeg, np.uint8), cv2.IMREAD_COLOR)
            if bgr is None:
                return  # JPEG dañado
        t.decodificar = (time.perf_counter() - inicio) * 1000

        comparacion = None
        if a.modo is Modo.MEDIAPIPE:
            hallazgo = self._detectar_mediapipe(f)
        elif a.modo is Modo.COMPARACION:
            hallazgos = {e.value: self._detectar(bgr, e, f.instante) for e in Estrategia}
            hallazgos["mediapipe"] = self._detectar_mediapipe(f)
            comparacion = [self._describir_hallazgo(n, h) for n, h in hallazgos.items()]
            hallazgo = hallazgos[a.estrategia.value]
        else:
            hallazgo = self._detectar(bgr, a.estrategia, f.instante)
        t.detectar = hallazgo.ms

        antes = time.perf_counter()
        # Si hay más rostros que el máximo, se atienden los más grandes.
        elegidas = sorted(hallazgo.detecciones, key=lambda d: d.ancho * d.alto, reverse=True)
        dudosas = self.rastreador.dudosas
        visibles = self.rastreador.seguir(elegidas[: a.maximo], f.instante)
        t.seguir = (time.perf_counter() - antes) * 1000
        if a.modo is Modo.IDENTIDAD:
            self._identificar(bgr, visibles, f.instante, t)
        t.total = (time.perf_counter() - inicio) * 1000
        self._publicar(f, visibles, hallazgo, comparacion, t, len(elegidas))
        self.ensayos.anotar(self.ultimo, time.monotonic(), self.rastreador.dudosas - dudosas)

    def _identificar(
        self, bgr: np.ndarray, visibles: list[Trayectoria], instante: float, t: Tiempos
    ) -> None:
        a, vectores = self._ajustes, self.galeria.vectores()
        for r in visibles:
            resuelto = r.expediente.persona(a.identidad) is not None
            if not r.expediente.toca_observar(instante, a.identidad, resuelto):
                continue  # lo ya resuelto se reutiliza: extraer es la parte más cara
            m0 = time.perf_counter()
            fina = afinar(self._yunet.detectar, bgr, r.deteccion)
            alineado = self._sface.alinear(bgr, fina)
            m1 = time.perf_counter()
            r.calidad = medir(bgr, alineado, fina, a.calidad)
            m2 = time.perf_counter()
            mirando = time.monotonic() < self._mirando_hasta
            previa = r.observacion
            r.observacion = observar(bgr, fina, alineado, instante) if mirando else None
            t.alinear += (m1 - m0) * 1000
            t.calidad += (m2 - m1) * 1000
            if not r.calidad.suficiente:
                r.expediente.anotar_mala_calidad()
                continue
            vector = self._sface.extraer(alineado)
            m3 = time.perf_counter()
            if mirando:
                r.observacion = replace(
                    r.observacion, vector=vector, parecido_previo=parecido(vector, previa)
                )
            r.anotar_vector(vector)
            r.comparacion = comparar(vector, vectores)
            if r.comparacion.persona is not None:
                voto = votar(r.comparacion, a.identidad, permite_descartar(r.calidad, a.calidad))
                r.expediente.anotar(instante, voto, r.comparacion.similitud, a.identidad)
            t.extraer += (m3 - m2) * 1000
            t.comparar += (time.perf_counter() - m3) * 1000
            t.extracciones += 1
        self._resolver_repetidos(visibles)

    def _resolver_repetidos(self, visibles: list[Trayectoria]) -> None:
        """Nadie está en dos sitios: si dos rostros tienen el mismo nombre, uno lo pierde."""
        por_persona: dict[int, list[Trayectoria]] = {}
        for r in visibles:
            if (p := r.expediente.persona(self._ajustes.identidad)) is not None:
                por_persona.setdefault(p, []).append(r)
        for iguales in por_persona.values():
            iguales.sort(
                key=lambda r: r.comparacion.similitud if r.comparacion else 0, reverse=True
            )
            for r in iguales[1:]:
                r.reiniciar()

    # --- Resultado ---------------------------------------------------------------------------------

    def _estado_de(self, r: Trayectoria) -> Estado:
        if self._ajustes.modo is not Modo.IDENTIDAD:
            return Estado.DETECTADO
        return r.expediente.estado(self._ajustes.identidad, bool(self.galeria.vectores()))

    def _describir_rostro(self, r: Trayectoria, instante: float) -> dict:
        d, c, limites = r.deteccion, r.comparacion, self._ajustes.identidad
        estado = self._estado_de(r)
        persona = r.expediente.persona(limites) if estado is Estado.CONOCIDO else None
        redondo = None if c is None or c.similitud is None else round(c.similitud, 3)
        return {
            "id": r.id,
            "nombre": r.nombre,
            "x": round(d.x, 1),
            "y": round(d.y, 1),
            "ancho": round(d.ancho, 1),
            "alto": round(d.alto, 1),
            "confianza": round(d.confianza, 3),
            "puntos": [[round(v, 1) for v in p] for p in d.puntos],
            "estado": estado,
            "persona": persona,
            "alias": self.galeria.alias(persona),
            "candidato": self.galeria.alias(c.persona) if c else None,
            "similitud": redondo,
            "segunda": round(c.segunda, 3) if c and c.segunda is not None else None,
            "calidad": asdict(r.calidad) if r.calidad else None,
            "observaciones": r.expediente.utiles,
            "estabilidad": r.expediente.estabilidad(limites),
            "reinicios": r.expediente.reinicios,
            "segundos": round(instante - r.inicio, 1),
        }

    @staticmethod
    def _describir_hallazgo(nombre: str, h: Hallazgo) -> dict:
        anchos = [d.ancho for d in h.detecciones]
        return {
            "nombre": nombre,
            "rostros": len(anchos),
            "ms": round(h.ms, 1),
            "pasadas": h.pasadas,
            "megapixeles": round(h.pixeles / 1e6, 2),
            "duplicados": h.duplicados,
            "menor_px": round(min(anchos)) if anchos else None,
        }

    def _medir_equipo(self) -> dict:
        ahora = time.monotonic()
        if ahora - self._medido >= 1.0:
            self._medido = ahora
            r = self._leer_recursos()
            self._recursos = {
                "cpu_pct": r.cpu_pct,
                "cpu_c": r.cpu_c,
                "gpu_pct": r.gpu_pct,
                "gpu_c": r.gpu_c,
                "ram_usada_mib": r.ram_usada_mib,
                "ram_total_mib": r.ram_total_mib,
                # Solo este servicio: 1,0 es un núcleo completo.
                "proceso_nucleos": round(self._proceso.cpu_percent() / 100, 2),
                "proceso_ram_mib": self._proceso.memory_info().rss // MIB,
            }
        return self._recursos

    def _publicar(self, f, visibles, hallazgo, comparacion, t: Tiempos, hallados: int) -> None:
        self.analizados.marcar()
        for clave, mediana in self.medianas.items():
            # Alinear, extraer y comparar se informan por rostro, no por imagen.
            valor = getattr(t, clave)
            if clave in ("calidad", "alinear", "extraer", "comparar"):
                if t.extracciones:
                    mediana.anotar(valor / t.extracciones)
            else:
                mediana.anotar(valor)
        latencia = (time.monotonic() - f.instante) * 1000
        self._latencias.append(latencia)
        rostros = [self._describir_rostro(r, f.instante) for r in visibles]
        self.ultimo = {
            "fotograma": f.id,
            "ancho": f.ancho,
            "alto": f.alto,
            "rostros": rostros,
            "hallados": hallados,  # puede superar el máximo elegido
            "duplicados": hallazgo.duplicados,
            "pasadas": hallazgo.pasadas,
            "megapixeles": round(hallazgo.pixeles / 1e6, 2),
            "comparacion": comparacion,
            "tiempos": {c: round(getattr(t, c), 2) for c in self.medianas}
            | {"extracciones": t.extracciones},
            "latencia_ms": round(latencia, 1),
            "recursos": self._medir_equipo(),
        }

    def describir(self) -> dict:
        latencias = sorted(self._latencias)
        p95 = latencias[int(0.95 * (len(latencias) - 1))] if latencias else None
        return {
            "error": self.error,
            "ajustes": self._ajustes.describir(),
            "ritmo": {
                "recibidos_fps": self.recibidos.fps(),
                "analizados_fps": self.analizados.fps(),
                "saltados": self.saltados,
                "latencia_ms": round(statistics.median(latencias), 1) if latencias else None,
                "latencia_p95_ms": round(p95, 1) if p95 is not None else None,
                **{f"{c}_ms": r.mediana_ms() for c, r in self.medianas.items()},
            },
            "asociaciones_dudosas": self.rastreador.dudosas,
            "ensayos": self.ensayos.describir(time.monotonic()),
            "galeria": self.galeria.describir(),
        }

    # --- Registro de rostros ------------------------------------------------------------------------

    def capturar_muestra(self, etiqueta: str) -> dict:
        """Toma el fotograma actual y propone una muestra. No guarda nada."""
        f = self._fotograma
        if not self._activo or f is None or time.monotonic() - f.instante > FOTOGRAMA_VIGENTE_S:
            raise NoDisponible("La cámara no está entregando imágenes.")
        with self._redes:
            self._cargar(Modo.IDENTIDAD)
            bgr = cv2.imdecode(np.frombuffer(f.jpeg, np.uint8), cv2.IMREAD_COLOR)
            if bgr is None:
                raise NoDisponible("La imagen llegó dañada. Vuelve a intentarlo.")
            halladas = buscar(self._yunet.detectar, bgr, Estrategia.COMPLETA).detecciones
            if not halladas:
                raise ErrorGaleria("No se ve ningún rostro.")
            if len(halladas) > 1:
                raise ErrorGaleria("Hay más de un rostro a la vista. Debe estar solo la persona.")
            fina = afinar(self._yunet.detectar, bgr, halladas[0])
            alineado = self._sface.alinear(bgr, fina)
            calidad: Calidad = medir(bgr, alineado, fina, CALIDAD_REGISTRO)
            if not calidad.suficiente:
                raise ErrorGaleria("No sirve como referencia. " + ". ".join(calidad.motivos) + ".")
            vector = self._sface.extraer(alineado)
        c = comparar(vector, self.galeria.vectores())
        id = self.galeria.proponer(Muestra(vector, calidad, str(etiqueta)[:40]))
        correcto, png = cv2.imencode(".png", alineado)
        return {
            "id": id,
            "calidad": asdict(calidad),
            "vista": png.tobytes() if correcto else b"",
            "parecida_a": self.galeria.alias(c.persona),
            "similitud": round(c.similitud, 3) if c.similitud is not None else None,
        }

    def confirmar_muestra(self, id: int, alias: str) -> None:
        self.galeria.confirmar(id, alias)
        self.olvidar_identidades()

    # --- Lección de «Cómo funciona» -----------------------------------------------------------------

    def detallar(self, id: int, persona: int | None) -> dict:
        """Lo que se calculó con un rostro. Vive en memoria y solo mientras se consulta.

        «persona» es la referencia con la que se quiere comparar; None usa la más parecida.
        """
        self._mirando_hasta = time.monotonic() + MIRANDO_S
        with self._redes:
            r = next((t for t in self.rastreador.trayectorias if t.id == id), None)
            if r is None:
                raise NoDisponible("Ese rostro ya no está a la vista.")
            return describir_leccion(r, self.galeria, persona, time.monotonic())

    # --- Ensayos ---------------------------------------------------------------------------------------

    def empezar_ensayo(self, plan: Plan) -> None:
        if self.ultimo is None or not self._activo:
            raise NoDisponible("Enciende la cámara y espera a ver resultados.")
        conocidas = set(self.galeria.vectores())
        if not set(plan.esperadas) <= conocidas:
            raise ValueError("Una de las personas indicadas no está registrada.")
        self.olvidar_identidades()  # todos los ensayos parten de cero
        a = self._ajustes
        contexto = {
            "modo": a.modo.value,
            "estrategia": a.estrategia.value,
            "resolucion": f"{self.ultimo['ancho']}x{self.ultimo['alto']}",
            "fps_objetivo": a.fps,
            "maximo_rostros": a.maximo,
            "hilos": a.hilos,
            "limite_conocido": a.identidad.conocido,
            "limite_descartado": a.identidad.descartado,
        }
        self.ensayos.empezar(plan, contexto, time.monotonic())


class AnalizadorConmutable:
    """Envuelve al analizador habitual. Si solo se mira la página experimental, no se buscan
    manos ni expresiones: nadie las vería y falsearían las medidas de consumo."""

    def __init__(self, analizador, solo_experimental: Callable[[], bool]):
        self._analizador = analizador
        self._solo_experimental = solo_experimental

    def analizar(self, fotograma: Fotograma) -> Analisis | None:
        return None if self._solo_experimental() else self._analizador.analizar(fotograma)

    def cerrar(self) -> None:
        self._analizador.cerrar()
