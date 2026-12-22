#!/usr/bin/env bash
# Maneja el proyecto en contenedores. Es una alternativa a ejecutar.sh y detener.sh:
# usan los mismos puertos, así que no pueden estar en marcha a la vez.
# Uso: scripts/contenedores.sh iniciar | detener | estado
set -euo pipefail
source "$(dirname "$0")/comun.sh"
cd "$RAIZ"

docker info >/dev/null 2>&1 || { fallo "Docker no responde. Se inicia con: sudo systemctl start docker"; exit 1; }

case "${1:-}" in
    iniciar)
        for s in "${SERVICIOS[@]}"; do
            [[ -z "$(pids_de "$s")" ]] || { fallo "$s ya está en marcha sin contenedor; ejecuta scripts/detener.sh"; exit 1; }
        done
        if [[ "$RED" == si ]]; then preparar_clave; export DIRECCION_PUBLICA=0.0.0.0; fi
        mkdir -p "$DATOS" # si la creara Docker, pertenecería al administrador
        docker compose build
        docker compose up --detach --wait # espera a que las pruebas de salud pasen
        ok "Interfaz: http://127.0.0.1:$PUERTO_WEB"
        if [[ "$RED" == si ]]; then mostrar_red; fi
        ;;
    # Compose solo actúa sobre los contenedores de este proyecto.
    detener) docker compose down ;;
    estado) docker compose ps ;;
    *) echo "Uso: $0 iniciar | detener | estado"; exit 2 ;;
esac
