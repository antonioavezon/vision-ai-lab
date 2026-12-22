#!/usr/bin/env bash
# Comprueba, sin modificar nada, si el equipo está listo.
# FALLO impide usar el proyecto (código de salida 1); AVISO no lo impide.
# Uso: scripts/verificar_entorno.sh
set -uo pipefail
source "$(dirname "$0")/comun.sh"
errores=0
error() { fallo "$@"; errores=1; }

echo "Herramientas"
for h in uv git curl ss fuser v4l2-ctl; do
    if command -v "$h" >/dev/null; then ok "$h"; else error "falta $h"; fi
done
if docker info >/dev/null 2>&1; then ok "Docker en marcha"; else aviso "Docker detenido (es opcional)"; fi

echo "Entornos virtuales"
for s in "${SERVICIOS[@]}"; do
    if [[ ! -x "$RAIZ/servicios/$s/.venv/bin/python" ]]; then
        error "$s: sin instalar; ejecuta scripts/instalar_dependencias.sh"
    elif uv sync --quiet --locked --check --project "$RAIZ/servicios/$s" 2>/dev/null; then
        ok "$s: $("$RAIZ/servicios/$s/.venv/bin/python" --version), igual a uv.lock"
    else
        error "$s: no coincide con uv.lock; ejecuta scripts/instalar_dependencias.sh"
    fi
done

echo "Modelos"
while IFS=$'\t' read -r sha ruta _; do
    [[ -z "$sha" || "$sha" == \#* ]] && continue
    if [[ ! -f "$RAIZ/modelos/$ruta" ]]; then
        error "$ruta: falta; ejecuta scripts/descargar_modelos.sh"
    elif [[ "$(sha256sum "$RAIZ/modelos/$ruta" | cut -d' ' -f1)" == "$sha" ]]; then
        ok "$ruta"
    else
        error "$ruta: huella incorrecta"
    fi
done <"$RAIZ/modelos/manifiesto.tsv"

echo "Cámara"
camaras=0
for d in /dev/video*; do
    [[ -e "$d" ]] || continue
    # Algunos dispositivos solo entregan metadatos: se descartan los que no listan formatos.
    v4l2-ctl -d "$d" --list-formats 2>/dev/null | grep -q '\[0\]' || continue
    camaras=$((camaras + 1))
    if fuser "$d" >/dev/null 2>&1; then aviso "$d está en uso"; else ok "$d disponible"; fi
done
((camaras > 0)) || aviso "no hay cámaras accesibles"

echo "Puertos"
for s in "${SERVICIOS[@]}"; do
    p="$(puerto_de "$s")"
    if [[ -n "$(pids_de "$s")" ]]; then ok "$p: en uso por $s"
    elif puerto_ocupado "$p"; then aviso "$p: ocupado por otro programa; cambia PUERTO_${s^^} en .env"
    else ok "$p: libre ($s)"; fi
done

echo "Recursos"
ram="$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)"
if ((ram >= 2048)); then ok "RAM disponible: $ram MiB"; else aviso "RAM disponible baja: $ram MiB"; fi
disco="$(df --output=avail -BG "$RAIZ" | tail -1 | tr -dc 0-9)"
if ((disco >= 10)); then ok "Disco disponible: $disco GiB"; else aviso "Disco disponible bajo: $disco GiB"; fi
temperatura=""
for etiqueta in /sys/class/hwmon/hwmon*/temp*_label; do
    if [[ "$(cat "$etiqueta" 2>/dev/null)" == "Package id 0" ]]; then
        temperatura=$(($(cat "${etiqueta%_label}_input") / 1000))
    fi
done
if [[ -z "$temperatura" ]]; then aviso "Temperatura de CPU: No disponible"
elif ((temperatura < 85)); then ok "Temperatura de CPU: $temperatura °C"
else aviso "Temperatura de CPU alta: $temperatura °C"; fi
gpu="$(nvidia-smi --query-gpu=name,temperature.gpu --format=csv,noheader 2>/dev/null)" \
    && ok "GPU (opcional): $gpu °C" || aviso "GPU NVIDIA: No disponible (es opcional)"

echo
if ((errores)); then echo "Resultado: hay fallos que corregir."; else echo "Resultado: el entorno está listo."; fi
exit "$errores"
