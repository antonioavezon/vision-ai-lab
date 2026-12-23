"""Configuración de Django. Solo se activa lo que el proyecto ya utiliza."""

import os
import secrets
from pathlib import Path

from django.core.management.utils import get_random_secret_key
from django.utils.csp import CSP

# Todavía no hay sesiones ni datos firmados, así que basta una clave nueva en cada
# inicio. Cuando los haya, deberá conservarse entre reinicios.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or get_random_secret_key()
DEBUG = False
# Cambia en cada arranque: así una página abierta sabe que se quedó atrás (al_dia.js).
INICIO = secrets.token_hex(8)

# Con RED=si se puede entrar desde otros equipos, pero solo con la clave de acceso.
CLAVE_ACCESO = os.environ.get("CLAVE_ACCESO", "") if os.environ.get("RED") == "si" else ""

# El nombre de equipo lo comprueba panel/acceso.py, tanto en las páginas como en el
# WebSocket: Django no permite expresar «cualquier dirección IP, pero ningún dominio».
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = ["django.contrib.staticfiles", "panel"]
MIDDLEWARE = [
    "panel.acceso.solo_equipos_permitidos",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "panel.acceso.exigir_clave",
]
ROOT_URLCONF = "configuracion.urls"
ASGI_APPLICATION = "configuracion.asgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "panel.preferencias.contexto",
            ]
        },
    },
]

# Prueba de concepto de reconocimiento facial (docs/08). Apagada, no añade rutas ni enlaces.
POC_ROSTROS = os.environ.get("POC_ROSTROS", "") == "si"
if POC_ROSTROS:
    TEMPLATES[0]["OPTIONS"]["context_processors"].append("panel.experimental.acceso.contexto")

# Esta cabecera solo tiene efecto con HTTPS; en una IP por HTTP, el navegador la rechaza.
SECURE_CROSS_ORIGIN_OPENER_POLICY = None

# Ejemplos de calibración y evaluación. Fuera del código y de Git.
# arrancar.sh sitúa el proceso en servicios/web; el contenedor define DATOS.
DATOS = Path(os.environ.get("DATOS", "../../datos"))
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATOS / "ejemplos.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 5},
    }
}
# Un ejemplo ocupa unos 60 KB. El valor de Django (2,5 MB) sobra, pero se deja explícito.
DATA_UPLOAD_MAX_MEMORY_SIZE = 1_000_000

LANGUAGE_CODE = "es"
TIME_ZONE = "America/Santiago"

# WhiteNoise sirve el CSS y el JavaScript directamente desde cada aplicación.
STATIC_URL = "static/"
WHITENOISE_USE_FINDERS = True
# El navegador pregunta siempre si cambió: tras actualizar, no mezcla código nuevo y antiguo.
WHITENOISE_MAX_AGE = 0

# El navegador solo puede cargar recursos de esta aplicación: nada de internet.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
    "base-uri": [CSP.NONE],
}

URL_VISION = os.environ.get(
    "URL_VISION", f"http://127.0.0.1:{os.environ.get('PUERTO_VISION', '8011')}"
)
# Voz que se usa hasta elegir otra en «Configurar».
VOZ_MODELO = os.environ.get("VOZ_MODELO", "es_MX-ald-medium")
URL_VOZ = os.environ.get("URL_VOZ", f"http://127.0.0.1:{os.environ.get('PUERTO_VOZ', '8012')}")
