#!/usr/bin/env bash
# Inicia los servicios en segundo plano y espera a que respondan en /health.
# Uso: scripts/ejecutar.sh [vision] [web] [voz]
set -euo pipefail
source "$(dirname "$0")/comun.sh"
elegir_servicios "$@"
mkdir -p "$RAIZ/.run"

# Con RED=si, solo «web» escucha fuera de este equipo. Los demás servicios, nunca.
if [[ "$RED" == si ]]; then preparar_clave; fi
direccion_de() { if [[ "$1" == web && "$RED" == si ]]; then echo 0.0.0.0; else echo 127.0.0.1; fi; }

iniciar() {
    local s=$1 puerto registro="$RAIZ/.run/$1.log" pid
    puerto="$(puerto_de "$s")"

    if [[ -n "$(pids_de "$s")" ]]; then
        ok "$s: ya estaba en marcha en el puerto $puerto"
        if ! al_dia "$s"; then aviso "$s: sigue con la versión o la configuración anterior. Para aplicar los cambios: scripts/reiniciar.sh"; fi
        return 0
    fi
    if puerto_ocupado "$puerto"; then
        fallo "$s: el puerto $puerto lo usa otro programa. Cambia PUERTO_${s^^} en .env"
        return 1
    fi

    # setsid lo separa de esta terminal: sigue activo al cerrarla.
    env "$(marca_de "$s")" "$(version_de)" DIRECCION="$(direccion_de "$s")" setsid "$RAIZ/servicios/$s/arrancar.sh" </dev/null >"$registro" 2>&1 &
    pid=$!
    for _ in {1..60}; do
        if curl -sf -m 1 -o /dev/null "http://127.0.0.1:$puerto/health"; then
            ok "$s: http://127.0.0.1:$puerto"
            return 0
        fi
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.5
    done
    fallo "$s: no respondió. Últimas líneas de $registro:"
    tail -n 5 "$registro"
    "$RAIZ/scripts/detener.sh" "$s" >/dev/null
    return 1
}

errores=0
for s in "${ELEGIDOS[@]}"; do iniciar "$s" || errores=1; done
if [[ "$POC_ROSTROS" == si ]]; then aviso "reconocimiento facial experimental activado (docs/08)"; fi
if [[ "$RED" == si && -n "$(pids_de web)" ]]; then mostrar_red; fi
exit "$errores"
