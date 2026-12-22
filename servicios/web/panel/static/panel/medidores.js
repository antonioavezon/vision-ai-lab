// Compara la medida de cada dedo con los límites que deciden su estado.
import { COLOR_DEDO } from "./capas.js";
import { $, NO_DISPONIBLE, numero } from "./comun.js";

const MEDIDAS = {
  alejamiento: { escala: [0.4, 1.6], nombre: "alejamiento" },
  rectitud: { escala: [0.4, 1], nombre: "rectitud" },
};

function crearMedidor(dedo, medida, { bajo, alto }) {
  const { escala, nombre } = MEDIDAS[medida];
  const [min, max] = escala;
  const aPorcentaje = (v) => ((Math.min(Math.max(v, min), max) - min) / (max - min)) * 100;
  const caja = document.createElement("div");
  caja.className = "medidor";
  caja.style.setProperty("--dedo", COLOR_DEDO[dedo]);
  caja.style.setProperty("--bajo", `${aPorcentaje(bajo)}%`);
  caja.style.setProperty("--alto", `${aPorcentaje(alto)}%`);
  const titulo = document.createElement("p");
  const pista = document.createElement("div");
  pista.className = "pista";
  const marca = document.createElement("i");
  pista.append(marca);
  const limites = document.createElement("p");
  limites.className = "limites";
  limites.textContent = `Doblado hasta ${numero(bajo, 2)} · Extendido desde ${numero(alto, 2)}`;
  caja.append(titulo, pista, limites);
  return {
    caja,
    pintar(valor, estado) {
      titulo.replaceChildren(Object.assign(document.createElement("b"), { textContent: dedo }));
      titulo.append(` · ${nombre} ${valor === null ? NO_DISPONIBLE : numero(valor, 2)} · ${estado}`);
      marca.hidden = valor === null;
      if (valor !== null) marca.style.left = `${aPorcentaje(valor)}%`;
    },
  };
}

export class PanelMedidores {
  #medidores = [];
  #vigentes = "";

  /** Se llama con cada estado; solo reconstruye los medidores si los límites cambiaron. */
  definirLimites(u) {
    if (JSON.stringify(u) === this.#vigentes) return;
    this.#vigentes = JSON.stringify(u);
    this.#medidores = Object.keys(COLOR_DEDO).flatMap((dedo) =>
      dedo === "pulgar"
        ? [
            { dedo, medida: "alejamiento", m: crearMedidor(dedo, "alejamiento", u.pulgar_alejamiento) },
            { dedo, medida: "rectitud", m: crearMedidor(dedo, "rectitud", u.pulgar_rectitud) },
          ]
        : [{ dedo, medida: "alejamiento", m: crearMedidor(dedo, "alejamiento", u.alejamiento) }],
    );
    $("e6-medidores").replaceChildren(...this.#medidores.map(({ m }) => m.caja));
  }

  pintar(mano) {
    for (const { dedo, medida, m } of this.#medidores) {
      const datos = mano.dedos[dedo];
      m.pintar(datos[medida], datos.estado_imagen);
    }
  }
}
