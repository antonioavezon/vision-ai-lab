#!/usr/bin/env bash
# Maneja la prueba de concepto de reconocimiento facial (docs/08). Apagada por defecto.
# Uso: scripts/poc_rostros.sh iniciar | parar | estado | descargar | activar | desactivar | borrar-datos
#   iniciar       todo en uno: descarga lo que falte, activa, reinicia y comprueba
#   parar         desactiva y reinicia: la aplicación queda como antes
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
reiniciar() { echo "Para que tenga efecto: scripts/reiniciar.sh"; }

descargar() { MANIFIESTO="$RAIZ/modelos/manifiesto_experimental.tsv" "$RAIZ/scripts/descargar_modelos.sh"; }

# «ejecutar.sh» ya comprueba que los servicios responden; aquí, que la pantalla existe.
comprobar() {
    local url="http://127.0.0.1:$PUERTO_WEB/experimental/"
    if curl -sf -m 5 -o /dev/null "$url"; then
        ok "identificación en marcha"
        echo "Abre en este equipo: $url"
        # Desde una terminal con escritorio, se abre sola.
        if [[ -t 1 && -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] && command -v xdg-open >/dev/null; then
            xdg-open "$url" >/dev/null 2>&1 &
            echo "La abro en tu navegador."
        fi
    else
        fallo "la aplicación responde, pero no la pantalla de identificación. Mira .run/web.log"
        return 1
    fi
}

case "${1:-}" in
    iniciar)
        descargar
        escribir si
        "$RAIZ/scripts/reiniciar.sh"
        comprobar ;;
    parar) escribir no; "$RAIZ/scripts/reiniciar.sh" ;;
    descargar) descargar ;;
    activar)
        for m in face_detection_yunet_2026may face_recognition_sface_2021dec; do
            [[ -f "$RAIZ/modelos/experimental/$m.onnx" ]] || { fallo "Falta $m. Ejecuta antes: scripts/poc_rostros.sh descargar"; exit 1; }
        done
        escribir si; ok "activada"; reiniciar ;;
    desactivar) escribir no; ok "desactivada"; reiniciar ;;
    estado)
        echo "POC_ROSTROS=$POC_ROSTROS"
        for s in vision web; do
            if [[ -z "$(pids_de "$s")" ]]; then aviso "$s: no está en marcha"
            elif ! al_dia "$s"; then aviso "$s: sigue con la configuración anterior; ejecuta scripts/reiniciar.sh"; fi
        done
        if [[ -f "$GALERIA/galeria.json" ]]; then aviso "hay un registro de rostros guardado en $GALERIA"
        else ok "no hay ningún registro de rostros guardado"; fi ;;
    borrar-datos)
        # Solo los archivos que crea la prueba de concepto; nunca el resto de datos/.
        rm -f -- "$GALERIA/galeria.json" "$GALERIA/galeria.parcial"
        if [[ -d "$GALERIA" ]]; then rmdir -- "$GALERIA"; fi
        ok "registro de rostros borrado" ;;
    *) fallo "Uso: scripts/poc_rostros.sh iniciar | parar | estado | descargar | activar | desactivar | borrar-datos"; exit 2 ;;
esac
