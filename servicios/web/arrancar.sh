#!/usr/bin/env bash
# Inicia la interfaz web. Lo usan scripts/ejecutar.sh y el contenedor.
set -euo pipefail
cd "$(dirname "$0")"
umask 077 # la base de datos solo la puede leer este usuario
mkdir -p "${DATOS:-../../datos}"
"$PWD/.venv/bin/python" manage.py migrate --noinput --verbosity 0
# --no-proxy-headers: la dirección de quien se conecta decide si se pide la clave,
# así que no se debe aceptar la que declare una cabecera.
exec "$PWD/.venv/bin/python" -m uvicorn configuracion.asgi:application \
    --host "${DIRECCION:-127.0.0.1}" --port "$PUERTO_WEB" --lifespan off --no-proxy-headers \
    --ws-max-size 4096 --ws-per-message-deflate false --timeout-graceful-shutdown 3
