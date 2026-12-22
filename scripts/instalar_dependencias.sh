#!/usr/bin/env bash
# Crea un entorno virtual por servicio con las versiones exactas de su uv.lock.
# No usa sudo ni modifica el Python del sistema.
# Uso: scripts/instalar_dependencias.sh [vision] [web] [voz]
set -euo pipefail
source "$(dirname "$0")/comun.sh"

command -v uv >/dev/null || { fallo "Falta uv: https://docs.astral.sh/uv/"; exit 1; }
elegir_servicios "$@"

# Se instalan a la vez porque cada servicio tiene su propio entorno.
declare -A TAREA
for s in "${ELEGIDOS[@]}"; do
    # --locked: falla si pyproject.toml y uv.lock no coinciden, en vez de cambiar versiones.
    uv sync --quiet --locked --project "$RAIZ/servicios/$s" &
    TAREA[$s]=$!
done

errores=0
for s in "${ELEGIDOS[@]}"; do
    if wait "${TAREA[$s]}"; then ok "$s: entorno listo"; else fallo "$s: no se pudo instalar"; errores=1; fi
done
exit "$errores"
