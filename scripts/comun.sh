# Funciones compartidas. No se ejecuta: los demás scripts lo cargan con «source».
# shellcheck shell=bash

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICIOS=(vision web voz)

if [[ -f "$RAIZ/.env" ]]; then
    set -a
    source "$RAIZ/.env"
    set +a
fi
export PUERTO_WEB="${PUERTO_WEB:-8010}" PUERTO_VISION="${PUERTO_VISION:-8011}" PUERTO_VOZ="${PUERTO_VOZ:-8012}"
export TEMPERATURA_MAXIMA="${TEMPERATURA_MAXIMA:-95}"
export RED="${RED:-no}"
export DATOS="${DATOS:-$RAIZ/datos}" # ejemplos y clave de acceso; nunca se sube a Git
export POC_ROSTROS="${POC_ROSTROS:-no}" # reconocimiento facial experimental (docs/08)
export VOZ_MODELO="${VOZ_MODELO:-es_MX-ald-medium}"

# Colores solo en una terminal: los registros y tuberías reciben texto limpio.
if [[ -t 1 ]]; then VERDE=$'\e[32m' AMARILLO=$'\e[33m' ROJO=$'\e[31m' NORMAL=$'\e[0m'
else VERDE="" AMARILLO="" ROJO="" NORMAL=""; fi
ok()    { echo "  ${VERDE}OK${NORMAL}     $*"; }
aviso() { echo "  ${AMARILLO}AVISO${NORMAL}  $*"; }
fallo() { echo "  ${ROJO}FALLO${NORMAL}  $*"; }

puerto_de() { local v="PUERTO_${1^^}"; echo "${!v}"; }

puerto_ocupado() { [[ -n "$(ss -Hltn "sport = :$1")" ]]; }

es_servicio() { [[ " ${SERVICIOS[*]} " == *" $1 "* ]]; }

# Cada servicio se inicia con esta variable de entorno. Contiene la ruta del
# proyecto, así que ningún programa ajeno puede tenerla por casualidad.
marca_de() { echo "VISION_AI_LAB_MARCA=$RAIZ:$1"; }

# Con qué código y configuración se inicia un servicio. Permite saber si se quedó atrás.
version_de() { echo "VISION_AI_LAB_VERSION=$(git -C "$RAIZ" rev-parse HEAD 2>/dev/null || true):$POC_ROSTROS"; }

al_dia() {
    local pid
    for pid in $(pids_de "$1"); do
        grep -qzxF "$(version_de)" "/proc/$pid/environ" 2>/dev/null || return 1
    done
}

# Muestra los PID de un servicio de ESTE proyecto, buscando su marca.
# No se usa el nombre del proceso ni el puerto: podrían ser de otro programa.
pids_de() {
    { grep -lzxF "$(marca_de "$1")" /proc/[0-9]*/environ 2>/dev/null || true; } | cut -d/ -f3
}

# Valida los servicios pedidos; sin argumentos, devuelve todos.
elegir_servicios() {
    if (($# == 0)); then
        ELEGIDOS=("${SERVICIOS[@]}")
        return
    fi
    ELEGIDOS=("$@")
    local s
    for s in "$@"; do
        es_servicio "$s" || { fallo "Servicio desconocido: $s (opciones: ${SERVICIOS[*]})" >&2; exit 2; }
    done
}

# Clave para entrar desde otros equipos. Se crea una vez y se conserva en datos/,
# que no se sube a Git. Para cambiarla, borra el archivo o define CLAVE_ACCESO en .env.
preparar_clave() {
    local archivo="$DATOS/clave_acceso"
    if [[ -z "${CLAVE_ACCESO:-}" ]]; then
        if [[ ! -s "$archivo" ]]; then
            mkdir -p "$DATOS"
            # Sin letras ni números que se confundan entre sí (0 y o, 1 y l).
            (umask 077 && python3 -c "import secrets; c = lambda: ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(4)); print(c() + '-' + c())" >"$archivo")
        fi
        CLAVE_ACCESO="$(<"$archivo")"
    fi
    export CLAVE_ACCESO
}

# Muestra las direcciones para entrar desde otro equipo, sin las de contenedores.
mostrar_red() {
    echo "Desde otro equipo de la red:"
    ip -4 -o addr show scope global |
        awk '$2 !~ /^(docker|br-|veth|virbr|podman)/ {split($4, d, "/"); print d[1]}' |
        while read -r ip; do echo "  http://$ip:$PUERTO_WEB"; done
    echo "  Clave de acceso: $CLAVE_ACCESO"
}
