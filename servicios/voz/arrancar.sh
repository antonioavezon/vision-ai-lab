#!/usr/bin/env bash
# Inicia el servicio de voz. Lo usan scripts/ejecutar.sh y el contenedor.
set -euo pipefail
cd "$(dirname "$0")"
exec "$PWD/.venv/bin/python" servidor.py
