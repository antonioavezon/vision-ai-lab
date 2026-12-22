#!/usr/bin/env bash
# Detiene los servicios de este proyecto, y ningún otro proceso.
# Uso: scripts/detener.sh [vision] [web] [voz]
set -euo pipefail
source "$(dirname "$0")/comun.sh"
elegir_servicios "$@"

espera="${ESPERA_CIERRE_S:-10}" # segundos antes de forzar el cierre

errores=0
for s in "${ELEGIDOS[@]}"; do
    mapfile -t pids < <(pids_de "$s")
    if ((${#pids[@]} == 0)); then ok "$s: no estaba en marcha"; continue; fi

    # SIGTERM pide un cierre ordenado, para que el servicio libere sus recursos.
    kill -TERM "${pids[@]}" 2>/dev/null || true
    for ((i = 0; i < espera * 5; i++)); do [[ -z "$(pids_de "$s")" ]] && break; sleep 0.2; done

    # Solo si no responde a tiempo se fuerza, volviendo a comprobar la marca.
    mapfile -t pids < <(pids_de "$s")
    if ((${#pids[@]} > 0)); then
        aviso "$s: no respondió al cierre ordenado; se fuerza"
        kill -KILL "${pids[@]}" 2>/dev/null || true
        sleep 0.5
    fi
    if [[ -z "$(pids_de "$s")" ]]; then ok "$s: detenido"; else fallo "$s: sigue en marcha"; errores=1; fi
done
exit "$errores"
