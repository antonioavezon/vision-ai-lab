#!/usr/bin/env bash
# Inicia el servidor HTTP incluido en Piper. Lo usan scripts/ejecutar.sh y el contenedor.
set -euo pipefail
cd "$(dirname "$0")"
exec "$PWD/.venv/bin/python" -m piper_tts.http_server --model "$VOZ_MODELO" \
    --data-dir "${MODELOS:-$PWD/../../modelos}/voces" \
    --host "${DIRECCION:-127.0.0.1}" --port "$PUERTO_VOZ"
