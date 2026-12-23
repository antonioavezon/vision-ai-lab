"""Inicia los tres servicios reales, juntos, en puertos libres.

Usa una carpeta temporal con enlaces a los servicios: su marca es distinta, así
que no interfiere con los servicios que ya estén en marcha.
"""

import http.client
import json
import re
import re
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path

from test_scripts import ENTORNO_LIMPIO, RAIZ, puerto_libre


def ip_de_red():
    """Dirección de este equipo en la red. No envía nada: solo consulta la ruta."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
        except OSError:
            return None
        return s.getsockname()[0]


class PruebaIntegracion(unittest.TestCase):
    def setUp(self):
        self.copia = Path(tempfile.mkdtemp(prefix="visionlab-"))
        self.addCleanup(shutil.rmtree, self.copia, ignore_errors=True)
        shutil.copytree(RAIZ / "scripts", self.copia / "scripts")
        for carpeta in ("servicios", "modelos"):
            (self.copia / carpeta).symlink_to(RAIZ / carpeta)
        self.web, self.vision, self.voz = puerto_libre(), puerto_libre(), puerto_libre()
        self.entorno = ENTORNO_LIMPIO | {
            "PUERTO_WEB": str(self.web),
            "PUERTO_VISION": str(self.vision),
            "PUERTO_VOZ": str(self.voz),
        }
        self.addCleanup(self.script, "detener.sh")

    def script(self, *orden):
        return subprocess.run(
            [self.copia / "scripts" / orden[0], *orden[1:]],
            env=self.entorno, capture_output=True, text=True, timeout=90,
        )

    def pedir(self, host, metodo="GET", ruta="/", puerto=None, **resto):
        c = http.client.HTTPConnection(host, puerto or self.web, timeout=5)
        self.addCleanup(c.close)
        c.request(metodo, ruta, **resto)
        return c.getresponse()

    def codigo_ws(self, host, cookie=""):
        """101 si el servidor acepta abrir el WebSocket del video."""
        origen = f"http://{host}:{self.web}"
        return self.pedir(host, ruta="/ws", headers={
            "Connection": "Upgrade", "Upgrade": "websocket", "Origin": origen, "Cookie": cookie,
            "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": "MDEyMzQ1Njc4OWFiY2RlZg==",
        }).status

    def test_los_tres_servicios_se_comunican(self):
        def estado():
            datos = json.load(self.pedir("127.0.0.1", ruta="/api/estado"))
            return {s["nombre"]: s["activo"] for s in datos["servicios"]}

        r = self.script("ejecutar.sh")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(estado(), {"vision": True, "voz": True})
        # Los límites iniciales están escritos en ambos servicios: deben ser iguales.
        inicial = json.load(self.pedir("127.0.0.1", ruta="/api/manos/configuraciones"))
        vigentes = json.load(self.pedir("127.0.0.1", ruta="/estado", puerto=self.vision))
        self.assertEqual(inicial["configuraciones"][0]["umbrales"], vigentes["umbrales"])
        inicial = json.load(self.pedir("127.0.0.1", ruta="/api/cara/configuraciones"))
        self.assertEqual(inicial["configuraciones"][0]["umbrales"], vigentes["rostro"]["limites"])
        # Cada fragmento de código que anuncian las lecciones existe en «vision».
        pagina = self.pedir("127.0.0.1", ruta="/como-funciona/").read().decode()
        fragmentos = set(re.findall(r'data-fragmento="([^"]+)"', pagina))
        self.assertTrue(fragmentos)
        for f in fragmentos:
            self.assertEqual(self.pedir("127.0.0.1", ruta=f"/api/codigo/{f}").status, 200, f)
        self.assertEqual(self.codigo_ws("127.0.0.1"), 101)

        # Sin RED=si, nada responde en la dirección de red.
        if ip := ip_de_red():
            for puerto in (self.web, self.vision, self.voz):
                with self.assertRaises(ConnectionRefusedError):
                    self.pedir(ip, puerto=puerto)

        # La voz es opcional: si se detiene, el resto debe seguir funcionando.
        self.assertEqual(self.script("detener.sh", "voz").returncode, 0)
        self.assertEqual(estado(), {"vision": True, "voz": False})

    def test_una_configuracion_guardada_sobrevive_a_un_reinicio(self):
        """«vision» no guarda nada: «web» le recuerda los límites al conectarse alguien."""

        def enviar(ruta, datos):
            pagina = self.pedir("127.0.0.1", ruta="/entrenamiento/")
            cookie = pagina.getheader("Set-Cookie").split(";")[0]
            r = self.pedir("127.0.0.1", "POST", ruta, body=json.dumps(datos), headers={
                "Cookie": cookie, "X-CSRFToken": cookie.split("=")[1],
                "Content-Type": "application/json",
            })
            cuerpo = json.load(r)
            self.assertLess(r.status, 300, cuerpo)
            return cuerpo

        def leer_estado():
            return json.load(self.pedir("127.0.0.1", ruta="/estado", puerto=self.vision))

        def vigentes():
            estado = leer_estado()
            aprendido = list(estado["aprendido"]["manos"]["radios"])
            return estado["umbrales"], estado["rostro"]["limites"], aprendido

        self.assertEqual(self.script("ejecutar.sh", "vision", "web").returncode, 0)
        manos, cara, _ = vigentes()
        nuevos = manos | {"rectitud_minima": 0.5}, cara | {"sonrisa_clara": 0.6}, ["cuernos"]
        for tema, umbrales in zip(("manos", "cara"), nuevos):
            ruta = f"/api/{tema}/configuraciones"
            creadas = enviar(ruta, {"nombre": "Prueba", "umbrales": umbrales})
            enviar(f"{ruta}/{creadas['configuraciones'][1]['id']}/activar", {})
        # También lo que enseñó el usuario: tres ejemplos de una postura.
        id = enviar("/api/manos/estados", {"nombre": "cuernos"})["estados"][0]["id"]
        puntos = [[i * 0.01, (i % 5) * 0.02, 0.0] for i in range(21)]
        cuadros = [{"lado": "derecha", "puntos_metros": puntos}] * 3
        for _ in range(3):
            enviar(f"/api/manos/estados/{id}/muestras", {"confirmado": True, "cuadros": cuadros})
        self.assertEqual(vigentes(), nuevos)

        self.script("detener.sh")
        self.assertEqual(self.script("ejecutar.sh", "vision", "web").returncode, 0)
        self.assertNotEqual(vigentes(), nuevos)
        self.assertEqual(self.codigo_ws("127.0.0.1"), 101)
        limite = time.monotonic() + 5
        while vigentes() != nuevos and time.monotonic() < limite:
            time.sleep(0.05)
        self.assertEqual(vigentes(), nuevos)
        self.assertTrue((self.copia / "datos" / "ejemplos.sqlite3").exists())

    def test_acceso_por_red_con_clave(self):
        ip = ip_de_red()
        if not ip:
            self.skipTest("Este equipo no está conectado a ninguna red")
        self.entorno["RED"] = "si"
        r = self.script("ejecutar.sh", "vision", "web")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"http://{ip}:{self.web}", r.stdout)
        archivo = self.copia / "datos" / "clave_acceso"
        clave = archivo.read_text().strip()
        self.assertIn(clave, r.stdout)
        self.assertEqual(archivo.stat().st_mode & 0o777, 0o600)

        # «vision» no debe quedar expuesto en ningún caso.
        with self.assertRaises(ConnectionRefusedError):
            self.pedir(ip, puerto=self.vision)

        self.assertEqual(self.pedir(ip).getheader("Location"), "/entrar/")
        self.assertEqual(self.codigo_ws(ip), 403)

        galletas = self.pedir(ip, ruta="/entrar/")
        csrf = galletas.getheader("Set-Cookie").split(";")[0]
        entrada = self.pedir(
            ip, "POST", "/entrar/",
            body=urllib.parse.urlencode({"clave": clave, "csrfmiddlewaretoken": csrf.split("=")[1]}),
            headers={"Cookie": csrf, "Content-Type": "application/x-www-form-urlencoded",
                     "Origin": f"http://{ip}:{self.web}"},
        )
        self.assertEqual((entrada.status, entrada.getheader("Location")), (302, "/"))
        acceso = entrada.getheader("Set-Cookie").split(";")[0]
        self.assertEqual(self.pedir(ip, headers={"Cookie": acceso}).status, 200)
        self.assertEqual(self.codigo_ws(ip, acceso), 101)


if __name__ == "__main__":
    unittest.main()
