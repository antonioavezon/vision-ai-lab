#!/usr/bin/env bash
# Detiene el proyecto, borra sus temporales y comprueba que no retenga recursos.
# No borra entornos virtuales, modelos ni datos. No cierra programas ajenos.
# Uso: scripts/liberar_recursos.sh
set -euo pipefail
source "$(dirname "$0")/comun.sh"

echo "Servicios"
"$RAIZ/scripts/detener.sh"
if [[ -f "$RAIZ/compose.yml" && -n "$(docker compose -f "$RAIZ/compose.yml" ps -q 2>/dev/null)" ]]; then
    docker compose -f "$RAIZ/compose.yml" down --timeout 10
    ok "contenedores del proyecto detenidos"
fi

echo "Temporales"
rm -rf -- "$RAIZ/.run"
find "$RAIZ" -name .git -prune -o -name .venv -prune -o \
    -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache \) -prune -exec rm -rf -- {} +
ok "registros y cachés borrados"

echo "Recursos"
for s in "${SERVICIOS[@]}"; do
    p="$(puerto_de "$s")"
    if puerto_ocupado "$p"; then aviso "puerto $p en uso por un programa ajeno"; else ok "puerto $p libre"; fi
done
for camara in /dev/video*; do
    [[ -e "$camara" ]] || continue
    if duenos="$(fuser "$camara" 2>/dev/null)"; then
        aviso "$camara en uso por un programa ajeno (PID$duenos)"
    else
        ok "$camara libre"
    fi
done
