#!/usr/bin/env bash
# Ejecuta todas las pruebas. Los grupos son independientes y se lanzan a la vez.
# Uso: scripts/probar.sh [--camara]
#   --camara  añade las pruebas que encienden la cámara unos segundos (no guardan imágenes)
set -uo pipefail
source "$(dirname "$0")/comun.sh"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT

grupos=("${SERVICIOS[@]}" scripts integracion)
declare -A TAREA
for s in "${SERVICIOS[@]}"; do
    (cd "$RAIZ/servicios/$s" && .venv/bin/ruff check -q . && .venv/bin/python -m pytest -q) >"$tmp/$s" 2>&1 &
    TAREA[$s]=$!
done
if command -v node >/dev/null; then
    grupos+=(navegador)
    (cd "$RAIZ/servicios/web/tests" && node --test --test-reporter=tap ./*.test.mjs) >"$tmp/navegador" 2>&1 &
    TAREA[navegador]=$!
else
    aviso "navegador: se omite, porque Node no está instalado"
fi
for g in scripts integracion; do
    (cd "$RAIZ/tests" && python3 -m unittest "test_$g") >"$tmp/$g" 2>&1 &
    TAREA[$g]=$!
done

if [[ "${1:-}" == --camara ]]; then
    grupos+=(camara)
    (cd "$RAIZ/servicios/vision" && .venv/bin/python -m pytest -q -m camara) >"$tmp/camara" 2>&1 &
    TAREA[camara]=$!
fi

errores=0
for g in "${grupos[@]}"; do
    if wait "${TAREA[$g]}"; then ok "$g: $(grep -E 'passed|^Ran|^# pass' "$tmp/$g" | tail -1)"
    else fallo "$g"; cat "$tmp/$g"; errores=1; fi
done
exit "$errores"
