#!/usr/bin/env bash
# Inicia el servicio de visión. Lo usan scripts/ejecutar.sh y el contenedor.
set -euo pipefail
cd "$(dirname "$0")"
# Segundos sin imágenes antes de dar la cámara por desconectada (OpenCV usa 10).
export OPENCV_VIDEOIO_V4L_SELECT_TIMEOUT=3
exec "$PWD/.venv/bin/python" -m uvicorn vision_app.app:app \
    --host "${DIRECCION:-127.0.0.1}" --port "$PUERTO_VISION" \
    --ws-max-size 4096 --ws-per-message-deflate false --timeout-graceful-shutdown 3
