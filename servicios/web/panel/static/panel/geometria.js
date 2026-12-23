// Tabla de ángulos por dedo y explicación, paso a paso, de cómo se calcula uno.
import { COLOR_DEDO } from "./capas.js";
import { $, NO_DISPONIBLE, numero } from "./comun.js";
import { nombreDe } from "./puntos.js";
import { escalar, largo, restar } from "./vectores.js";

const grados = (g) => (g === null ? NO_DISPONIBLE : `${numero(g, 0)}°`);

const escribir = (v) => `(${v.map((x) => numero(x, 1)).join("; ")})`;

export class PanelGeometria {
  #anatomia = null;
  #filas = new Map();

  constructor(alElegir) {
    this.e = {
      cuerpo: $("geometria-cuerpo"),
      palma: $("geometria-palma"),
      titulo: $("calculo-titulo"),
      pasos: $("calculo-pasos"),
      lectura: $("calculo-lectura"),
    };
    this.alElegir = alElegir;
  }

  definirAnatomia(anatomia) {
    this.#anatomia = anatomia;
    this.#filas.clear();
    for (const dedo of Object.keys(COLOR_DEDO)) {
      const fila = document.createElement("tr");
      fila.style.setProperty("--dedo", COLOR_DEDO[dedo]);
      const nombre = document.createElement("th");
      nombre.scope = "row";
      nombre.textContent = dedo;
      const articulaciones = anatomia.puntos.filter((p) => p.dedo === dedo && p.sigla !== "TIP");
      const botones = articulaciones.map((p) => {
        const boton = document.createElement("button");
        boton.type = "button";
        boton.title = `Explicar el ángulo en ${nombreDe(p)}`;
        boton.addEventListener("click", () => this.alElegir(p.id));
        return [p.id, boton];
      });
      const [largoDedo, rectitud] = [document.createElement("td"), document.createElement("td")];
      const celdas = botones.map(([, boton]) => {
        const celda = document.createElement("td");
        celda.append(boton);
        return celda;
      });
      fila.append(nombre, ...celdas, largoDedo, rectitud);
      this.#filas.set(dedo, { fila, botones, largoDedo, rectitud });
    }
    this.e.cuerpo.replaceChildren(...[...this.#filas.values()].map((f) => f.fila));
  }

  pintar(mano, puntoElegido) {
    this.e.palma.textContent = `${numero(mano.palma_cm, 1)} cm`;
    for (const [dedo, { botones, largoDedo, rectitud }] of this.#filas) {
      const medidas = mano.dedos[dedo];
      for (const [id, boton] of botones) {
        boton.textContent = grados(medidas.angulos[id]);
        boton.setAttribute("aria-pressed", id === puntoElegido);
      }
      largoDedo.textContent = numero(medidas.huesos_cm.reduce((a, b) => a + b, 0), 1);
      rectitud.textContent = medidas.rectitud === null ? NO_DISPONIBLE : numero(medidas.rectitud, 2);
    }
    this.#explicar(mano, puntoElegido);
  }

  /** Repite el cálculo del servicio con los mismos puntos, mostrando cada paso. */
  #explicar(mano, elegido) {
    const punto = this.#anatomia.puntos[elegido ?? 6]; // si no se eligió ninguno, el índice
    const vecinos = this.#anatomia.articulaciones[punto.id];
    this.e.titulo.textContent = `Cálculo en: ${nombreDe(punto)} (punto ${punto.id})`;
    if (!vecinos) {
      this.e.pasos.replaceChildren();
      this.e.lectura.textContent =
        "Este punto es un extremo: no une dos huesos, así que no tiene ángulo. Elige una articulación.";
      return;
    }
    const [a, b, c] = [vecinos[0], punto.id, vecinos[1]].map((id) =>
      mano.puntos_metros[id].map((v) => v * 100),
    );
    const [u, v] = [restar(a, b), restar(c, b)];
    const [largoU, largoV, producto] = [largo(u), largo(v), escalar(u, v)];
    const resultado = mano.dedos[punto.dedo].angulos[punto.id];
    const pasos = [
      `Vector u, del punto ${punto.id} al ${vecinos[0]}: ${escribir(u)} cm`,
      `Vector v, del punto ${punto.id} al ${vecinos[1]}: ${escribir(v)} cm`,
      `Longitudes: |u| = ${numero(largoU, 2)} cm y |v| = ${numero(largoV, 2)} cm`,
      `Producto escalar: u · v = ${numero(producto, 2)}`,
      `cos θ = u · v / (|u| × |v|) = ${resultado === null ? NO_DISPONIBLE : numero(producto / (largoU * largoV), 3)}`,
      `θ = ${grados(resultado)}`,
    ];
    if (this.e.pasos.children.length !== pasos.length) {
      // Al pasar por un paso se señala en la imagen lo que calcula.
      const senales = ["vectorU", "vectorV", "vectorU vectorV", "vectorU vectorV", "vectorU vectorV arco", "arco"];
      this.e.pasos.replaceChildren(
        ...senales.map((senal) => {
          const li = document.createElement("li");
          li.dataset.senal = `dedo ${senal}`;
          return li;
        }),
      );
    }
    pasos.forEach((texto, i) => (this.e.pasos.children[i].textContent = texto));
    this.e.lectura.textContent =
      "180° es una articulación recta; cuanto menor es el ángulo, más doblada está. " +
      "Como solo importan las direcciones de los dos huesos, girar o alejar la mano no debería cambiarlo.";
  }
}
