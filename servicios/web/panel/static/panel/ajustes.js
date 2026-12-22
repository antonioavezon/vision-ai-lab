// Deslizadores de la estabilización temporal (partes/ajustes_tiempo.html).
import { $, numero } from "./comun.js";

const TODOS = { ventana: "ventana_ms", memoria: "memoria_lado_ms", "ventana-rostro": "ventana_rostro_ms" };
const AJUSTES = Object.fromEntries(Object.entries(TODOS).filter(([id]) => $(id)));

const mostrar = (id) => {
  const ms = $(id).valueAsNumber;
  $(`${id}-valor`).textContent = ms ? `${numero(ms)} ms` : "desactivada";
};

export function prepararAjustes(visor) {
  for (const id of Object.keys(AJUSTES)) {
    $(id).addEventListener("input", () => mostrar(id));
    $(id).addEventListener("change", () => {
      visor.enviar({
        orden: "estabilizacion",
        ...Object.fromEntries(Object.entries(AJUSTES).map(([id, clave]) => [clave, $(id).valueAsNumber])),
      });
      $(id).blur();
    });
  }
}

/** Muestra los valores vigentes, salvo en el deslizador que se esté usando. */
export function actualizarAjustes({ estabilizacion: e, rostro }) {
  $("cara-cambios-sin").textContent = numero(rostro.cambios_sin);
  $("cara-cambios-con").textContent = numero(rostro.cambios_con);
  $("cambios-sin").textContent = numero(e.cambios_sin);
  $("cambios-con").textContent = numero(e.cambios_con);
  for (const [id, clave] of Object.entries(AJUSTES)) {
    if (document.activeElement !== $(id)) $(id).value = e[clave];
    mostrar(id);
  }
}
