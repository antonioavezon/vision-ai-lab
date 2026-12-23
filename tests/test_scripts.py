"""Pruebas de los scripts de gestión.

Trabajan sobre una copia en una carpeta temporal. Como la marca de los procesos
incluye la ruta del proyecto, nunca afectan a los servicios reales.
"""

import hashlib
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
# La configuración personal del .env no debe influir en las pruebas.
AJENAS = ("POC_ROSTROS", "DATOS", "RED", "CLAVE_ACCESO", "VOZ_MODELO", "TEMPERATURA_MAXIMA",
          "PUERTO_WEB", "PUERTO_VISION")
ENTORNO_LIMPIO = {k: v for k, v in os.environ.items() if k not in AJENAS}


def puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class PruebaPrivacidad(unittest.TestCase):
    """El repositorio es público: nunca debe llevar caras, imágenes, ejemplos ni claves."""

    def git(self, *orden):
        return subprocess.run(["git", "-C", RAIZ, *orden], capture_output=True, text=True)

    def setUp(self):
        if self.git("rev-parse").returncode:
            self.skipTest("Esta copia no es un repositorio de Git.")

    def test_git_no_sigue_datos_personales(self):
        prohibido = re.compile(
            r"(^|/)(datos|\.run)/|(^|/)\.env$|galeria\.json|clave_acceso|"
            r"\.(png|jpe?g|webp|gif|bmp|mp4|webm|avi|wav|onnx|task|pkl|np[yz]|sqlite3?|db|pem|key)$", re.I)
        seguidos = self.git("ls-files").stdout.splitlines()
        self.assertGreater(len(seguidos), 100)
        self.assertEqual([a for a in seguidos if prohibido.search(a)], [])

    def test_lo_que_se_guarda_de_una_persona_esta_excluido(self):
        for ruta in ("datos/experimental_rostros/galeria.json", "datos/ejemplos.sqlite3",
                     "datos/clave_acceso", ".env", ".run/web.log",
                     "modelos/cualquiera.onnx"):
            self.assertEqual(self.git("check-ignore", "-q", ruta).returncode, 0, ruta)


class PruebaScripts(unittest.TestCase):
    def setUp(self):
        self.copia = Path(tempfile.mkdtemp(prefix="visionlab-"))
        self.addCleanup(shutil.rmtree, self.copia, ignore_errors=True)
        shutil.copytree(RAIZ / "scripts", self.copia / "scripts")
        self.puerto = puerto_libre()
        self.entorno = ENTORNO_LIMPIO | {"PUERTO_VOZ": str(self.puerto)}

    def script(self, nombre, *argumentos):
        return subprocess.run(
            [self.copia / "scripts" / nombre, *argumentos],
            env=self.entorno, capture_output=True, text=True, timeout=60,
        )

    def proceso(self, *orden, marca=None):
        entorno = dict(os.environ)
        if marca:
            entorno["VISION_AI_LAB_MARCA"] = marca
        p = subprocess.Popen(orden, env=entorno)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        time.sleep(0.2)
        return p

    def servicio_falso(self, contenido):
        carpeta = self.copia / "servicios" / "voz"
        carpeta.mkdir(parents=True)
        (carpeta / "health").write_text("ok")
        arranque = carpeta / "arrancar.sh"
        arranque.write_text(f'#!/usr/bin/env bash\ncd "$(dirname "$0")"\n{contenido}\n')
        arranque.chmod(0o755)

    def test_detener_solo_afecta_a_este_proyecto(self):
        propio = self.proceso("sleep", "60", marca=f"{self.copia}:voz")
        otro_servicio = self.proceso("sleep", "60", marca=f"{self.copia}:web")
        otro_proyecto = self.proceso("sleep", "60", marca="/otro/proyecto:voz")
        ajeno = self.proceso("sleep", "60")

        r = self.script("detener.sh", "voz")

        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIsNotNone(propio.poll())
        for p in (otro_servicio, otro_proyecto, ajeno):
            self.assertIsNone(p.poll())

    def test_detener_fuerza_si_no_hay_respuesta(self):
        terco = self.proceso(
            "bash", "-c", "trap '' TERM; while :; do sleep 0.2; done", marca=f"{self.copia}:voz"
        )
        self.entorno["ESPERA_CIERRE_S"] = "1"
        r = self.script("detener.sh", "voz")
        self.assertIn("se fuerza", r.stdout)
        self.assertIsNotNone(terco.poll())

    def test_ciclo_iniciar_repetir_y_detener(self):
        self.servicio_falso('exec python3 -m http.server "$PUERTO_VOZ" --bind 127.0.0.1')
        self.addCleanup(self.script, "detener.sh")

        self.assertEqual(self.script("ejecutar.sh", "voz").returncode, 0)
        self.assertIn("ya estaba en marcha", self.script("ejecutar.sh", "voz").stdout)
        self.assertEqual(self.script("detener.sh", "voz").returncode, 0)
        with socket.socket() as s:
            self.assertNotEqual(s.connect_ex(("127.0.0.1", self.puerto)), 0)

    def test_avisa_si_lo_que_esta_en_marcha_es_anterior_a_los_cambios(self):
        self.servicio_falso(f"exec python3 -m http.server {self.puerto} --bind 127.0.0.1")
        self.addCleanup(self.script, "detener.sh")
        self.script("ejecutar.sh", "voz")
        self.assertNotIn("AVISO", self.script("ejecutar.sh", "voz").stdout)
        (self.copia / ".env").write_text("POC_ROSTROS=si\n")
        self.assertIn("reiniciar.sh", self.script("ejecutar.sh", "voz").stdout)
        self.assertEqual(self.script("reiniciar.sh", "voz").returncode, 0)
        self.assertNotIn("anterior", self.script("ejecutar.sh", "voz").stdout)

    def test_poc_no_se_activa_sin_modelos_y_conserva_el_resto_de_la_configuracion(self):
        env = self.copia / ".env"
        env.write_text("RED=no")  # sin salto de línea final
        r = self.script("poc_rostros.sh", "activar")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(env.read_text(), "RED=no")
        self.script("poc_rostros.sh", "desactivar")
        self.script("poc_rostros.sh", "desactivar")
        self.assertEqual(env.read_text(), "RED=no\nPOC_ROSTROS=no\n")

    def test_ejecutar_respeta_un_puerto_ajeno(self):
        self.servicio_falso("exec sleep 60")
        with socket.socket() as ajeno:
            ajeno.bind(("127.0.0.1", self.puerto))
            ajeno.listen()
            r = self.script("ejecutar.sh", "voz")
        self.assertEqual(r.returncode, 1)
        self.assertIn("lo usa otro programa", r.stdout)

    def test_ejecutar_informa_si_el_servicio_falla(self):
        self.servicio_falso("echo motivo del error; exit 3")
        r = self.script("ejecutar.sh", "voz")
        self.assertEqual(r.returncode, 1)
        self.assertIn("motivo del error", r.stdout)

    def test_servicio_desconocido(self):
        self.assertEqual(self.script("detener.sh", "otro").returncode, 2)

    def test_modelo_local_valido_se_acepta_y_alterado_se_descarta(self):
        local = self.copia / "local"
        local.mkdir()
        (local / "bueno.bin").write_bytes(b"correcto")
        (local / "malo.bin").write_bytes(b"alterado")
        sha = hashlib.sha256(b"correcto").hexdigest()
        modelos = self.copia / "modelos"
        modelos.mkdir()
        # El origen «file://» inexistente simula una descarga fallida, sin usar la red.
        (modelos / "manifiesto.tsv").write_text(
            f"{sha}\tbueno.bin\tfile:///no-existe\n{sha}\tmalo.bin\tfile://{local}/malo.bin\n"
        )
        r = self.script("descargar_modelos.sh", "--origen-local", str(local))
        self.assertEqual(r.returncode, 1)
        self.assertEqual((modelos / "bueno.bin").read_bytes(), b"correcto")
        self.assertEqual(sorted(p.name for p in modelos.iterdir()), ["bueno.bin", "manifiesto.tsv"])

    def test_liberar_conserva_entornos_y_modelos(self):
        conservar = [
            self.copia / "servicios/voz/.venv/lib/__pycache__/x.pyc",
            self.copia / "modelos/voces/voz.onnx",
        ]
        borrar = [self.copia / ".run/voz.log", self.copia / "servicios/voz/tests/__pycache__/y.pyc"]
        for ruta in conservar + borrar:
            ruta.parent.mkdir(parents=True)
            ruta.touch()
        self.assertEqual(self.script("liberar_recursos.sh").returncode, 0)
        self.assertTrue(all(r.exists() for r in conservar))
        self.assertFalse(any(r.exists() for r in borrar))


if __name__ == "__main__":
    unittest.main()
