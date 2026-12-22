// Tabla con el estado de cada dedo y el motivo de la decisión.
import { COLOR_DEDO } from "./capas.js";

export class PanelEstados {
  #filas = new Map();

  constructor(cuerpo) {
    for (const [dedo, color] of Object.entries(COLOR_DEDO)) {
      const fila = document.createElement("tr");
      fila.style.setProperty("--dedo", color);
      const nombre = document.createElement("th");
      nombre.scope = "row";
      nombre.textContent = dedo;
      const estado = document.createElement("td");
      const motivo = document.createElement("td");
      fila.append(nombre, estado, motivo);
      cuerpo.append(fila);
      this.#filas.set(dedo, { estado, motivo });
    }
  }

  pintar(mano) {
    for (const [dedo, { estado, motivo }] of this.#filas) {
      const datos = mano.dedos[dedo];
      estado.textContent = datos.estado;
      estado.dataset.estado = datos.estado;
      const apunta = datos.orientacion ? ` Apunta ${datos.orientacion.replace("de lado", "hacia un lado")}.` : "";
      // El motivo es el de esta imagen; el estado tiene en cuenta también las anteriores.
      const difiere = datos.estado !== datos.estado_imagen ? ` En esta imagen: ${datos.estado_imagen}.` : "";
      motivo.textContent = datos.motivo + apunta + difiere;
    }
  }
}
