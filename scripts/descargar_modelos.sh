#!/usr/bin/env bash
# Obtiene los modelos de modelos/manifiesto.tsv y comprueba su SHA-256.
# Si un modelo ya está y es correcto, no hace nada.
# Uso: scripts/descargar_modelos.sh [--origen-local CARPETA]...
#   --origen-local  busca antes una copia en esa carpeta; solo la lee.
set -euo pipefail
source "$(dirname "$0")/comun.sh"
MANIFIESTO="${MANIFIESTO:-$RAIZ/modelos/manifiesto.tsv}"

locales=()
while (($#)); do
    case "$1" in
        --origen-local) [[ -d "${2:-}" ]] || { fallo "Carpeta no válida: ${2:-}"; exit 2; }; locales+=("$2"); shift 2 ;;
        *) fallo "Opción desconocida: $1"; exit 2 ;;
    esac
done

coincide() { [[ -f "$1" && "$(sha256sum "$1" | cut -d' ' -f1)" == "$2" ]]; }

errores=0
while IFS=$'\t' read -r sha ruta url; do
    [[ -z "$sha" || "$sha" == \#* ]] && continue
    destino="$RAIZ/modelos/$ruta"
    if coincide "$destino" "$sha"; then ok "$ruta: ya disponible"; continue; fi

    mkdir -p "$(dirname "$destino")"
    # Se trabaja en un archivo temporal: el definitivo solo aparece si es correcto.
    temporal="$destino.parcial"
    origen=""
    for carpeta in "${locales[@]}"; do
        if coincide "$carpeta/$(basename "$ruta")" "$sha"; then origen="$carpeta/$(basename "$ruta")"; break; fi
    done
    if [[ -n "$origen" ]]; then
        cp -- "$origen" "$temporal"
        procedencia="copia local"
    else
        curl --fail --silent --show-error --location --max-time 600 --output "$temporal" "$url" || true
        procedencia="descarga oficial"
    fi

    if coincide "$temporal" "$sha"; then
        mv -- "$temporal" "$destino"
        ok "$ruta: $procedencia verificada"
    else
        rm -f -- "$temporal"
        fallo "$ruta: no se obtuvo o su huella no coincide; se descarta"
        errores=1
    fi
done <"$MANIFIESTO"
exit "$errores"
