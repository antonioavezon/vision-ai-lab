#!/usr/bin/env bash
# Detiene los servicios de este proyecto y los vuelve a iniciar, para aplicar cambios.
# Uso: scripts/reiniciar.sh [vision] [web] [voz]
set -euo pipefail
"$(dirname "$0")/detener.sh" "$@"
exec "$(dirname "$0")/ejecutar.sh" "$@"
