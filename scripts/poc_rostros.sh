#!/usr/bin/env bash
# Maneja la prueba de concepto de reconocimiento facial (docs/08). Apagada por defecto.
# Uso: scripts/poc_rostros.sh descargar | activar | desactivar | estado | borrar-datos
#   descargar     obtiene YuNet y SFace (39 MB) y comprueba su huella
#   activar       escribe POC_ROSTROS=si en .env
#   desactivar    escribe POC_ROSTROS=no en .env
#   borrar-datos  borra el registro de rostros guardado en este equipo
set -euo pipefail
source "$(dirname "$0")/comun.sh"
GALERIA="$DATOS/experimental_rostros"

escribir() {
    local env="$RAIZ/.env"
    touch "$env"
    if grep -q '^POC_ROSTROS=' "$env"; then sed -i "s/^POC_ROSTROS=.*/POC_ROSTROS=$1/" "$env"
    else
        [[ -s "$env" && -n "$(tail -c1 "$env")" ]] && echo >>"$env"
        echo "POC_ROSTROS=$1" >>"$env"
    fi
}
reiniciar() { echo "Para que tenga efecto: scripts/detener.sh y scripts/ejecutar.sh"; }

case "${1:-}" in
    descargar) MANIFIESTO="$RAIZ/modelos/manifiesto_experimental.tsv" "$RAIZ/scripts/descargar_modelos.sh" ;;
    activar)
        for m in face_detection_yunet_2026may face_recognition_sface_2021dec; do
            [[ -f "$RAIZ/modelos/experimental/$m.onnx" ]] || { fallo "Falta $m. Ejecuta antes: scripts/poc_rostros.sh descargar"; exit 1; }
        done
        escribir si; ok "activada"; reiniciar ;;
    desactivar) escribir no; ok "desactivada"; reiniciar ;;
    estado)
        echo "POC_ROSTROS=$POC_ROSTROS"
        if [[ -f "$GALERIA/galeria.json" ]]; then aviso "hay un registro de rostros guardado en $GALERIA"
        else ok "no hay ningún registro de rostros guardado"; fi ;;
    borrar-datos)
        # Solo los archivos que crea la prueba de concepto; nunca el resto de datos/.
        rm -f -- "$GALERIA/galeria.json" "$GALERIA/galeria.parcial"
        if [[ -d "$GALERIA" ]]; then rmdir -- "$GALERIA"; fi
        ok "registro de rostros borrado" ;;
    *) fallo "Uso: scripts/poc_rostros.sh descargar | activar | desactivar | estado | borrar-datos"; exit 2 ;;
esac
