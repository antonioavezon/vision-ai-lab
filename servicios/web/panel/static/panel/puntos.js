// Tabla con los 21 puntos de una mano. Permite elegir la mano y un punto para resaltarlo.
import { COLOR_DEDO, enPantalla } from "./capas.js";

const PERIODO_MS = 200; // más rápido no se alcanza a leer
const DISTANCIA_MAXIMA = 0.04; // para elegir con el ratón, respecto del ancho

/** «negative» evita mostrar «-0,000» cuando el valor redondeado es cero. */
export const decimal = (n, decimales) =>
  n.toLocaleString("es", {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
    signDisplay: "negative",
  });

export const nombreDe = (p) => (p.dedo ? `${p.dedo}, ${p.articulacion}` : p.articulacion);

export class TablaPuntos {
  #filas = [];
  #manos = [];
  #datos = null;
  #actualizada = 0;
  #indiceMano = 0;
  #idMano = null; // para conservar la mano elegida si aparece o desaparece otra
  #punto = null;

  /** «elementos»: { cuerpo, mano, unidad, ayuda, vacio, contenido } */
  /** «paneles» comparten la mano y el punto elegidos. */
  constructor(elementos, paneles, alElegir) {
    this.e = elementos;
    this.paneles = paneles;
    this.alElegir = alElegir;
    this.e.mano.addEventListener("change", () => {
      this.#indiceMano = this.e.mano.selectedIndex;
      this.#idMano = this.#manos[this.#indiceMano]?.id;
      this.#cambiar();
    });
    this.e.unidad.addEventListener("change", () => this.#pintar());
  }

  #cambiar() {
    this.#pintar();
    this.alElegir();
  }

  definirAnatomia(anatomia) {
    this.#filas = anatomia.puntos.map((punto) => {
      const fila = document.createElement("tr");
      const boton = document.createElement("button");
      boton.type = "button";
      boton.textContent = nombreDe(punto);
      boton.addEventListener("click", () => this.elegir(punto.id));
      const celdas = Array.from({ length: 5 }, () => document.createElement("td"));
      celdas[0].textContent = punto.id;
      celdas[1].append(boton);
      fila.style.setProperty("--dedo", COLOR_DEDO[punto.dedo] ?? "var(--suave)");
      fila.append(...celdas);
      return { fila, boton, valores: celdas.slice(2) };
    });
    this.e.cuerpo.replaceChildren(...this.#filas.map((f) => f.fila));
  }

  /** Pulsar otra vez el mismo punto deja de resaltarlo. */
  elegir(id) {
    this.#punto = this.#punto === id ? null : id;
    this.#cambiar();
  }

  elegirCerca(x, y, lienzo, espejo) {
    let mejor = { distancia: lienzo.width * DISTANCIA_MAXIMA };
    this.#manos.forEach((mano, indice) =>
      mano.puntos_imagen.forEach((q, id) => {
        const [px, py] = enPantalla(q, lienzo, espejo);
        const distancia = Math.hypot(px - x, py - y);
        if (distancia < mejor.distancia) mejor = { distancia, indice, id };
      }),
    );
    if (mejor.id === undefined) return;
    if (mejor.indice !== this.#indiceMano) this.#punto = null;
    this.#indiceMano = mejor.indice;
    this.#idMano = this.#manos[mejor.indice].id;
    this.elegir(mejor.id);
  }

  get elegido() {
    const mano = this.#manos[this.#indiceMano];
    return mano && this.#punto !== null ? { mano, punto: this.#punto } : null;
  }

  /** «yaMismo» actualiza sin esperar al siguiente turno. */
  actualizar(datos, manos, yaMismo = false) {
    this.#datos = datos;
    this.#manos = manos;
    this.#indiceMano = Math.max(0, manos.findIndex((m) => m.id === this.#idMano));
    this.#idMano = manos[this.#indiceMano]?.id ?? null;
    const ahora = performance.now();
    if (yaMismo || ahora - this.#actualizada >= PERIODO_MS) {
      this.#actualizada = ahora;
      this.#pintar();
    }
  }

  #pintar() {
    const mano = this.#manos[this.#indiceMano];
    this.e.contenido.hidden = !mano;
    this.e.vacio.hidden = Boolean(mano);
    if (!mano) return;

    const nombres = this.#manos.map((m) => `Mano ${m.lado}`);
    if (nombres.join() !== [...this.e.mano.options].map((o) => o.text).join()) {
      this.e.mano.replaceChildren(...nombres.map((n) => new Option(n)));
    }
    this.e.mano.selectedIndex = this.#indiceMano;
    for (const panel of this.paneles) panel.pintar(mano, this.#punto);

    const enCentimetros = this.e.unidad.value === "cm";
    const { ancho, alto } = this.#datos;
    this.#filas.forEach(({ fila, boton, valores }, id) => {
      const [x, y, z] = enCentimetros ? mano.puntos_metros[id] : mano.puntos_imagen[id];
      const textos = enCentimetros
        ? [x, y, z].map((v) => decimal(v * 100, 1))
        : [decimal(x * ancho, 0), decimal(y * alto, 0), decimal(z, 3)];
      textos.forEach((t, i) => (valores[i].textContent = t));
      fila.classList.toggle("elegido", id === this.#punto);
      boton.setAttribute("aria-pressed", id === this.#punto);
    });
    this.e.ayuda.textContent = enCentimetros
      ? "Estimación del modelo en tres dimensiones. El origen es el centro de la mano: x hacia la derecha de la imagen, y hacia abajo, z alejándose de la cámara."
      : "x e y se cuentan desde la esquina superior izquierda de la imagen original, sin espejar. La profundidad es relativa a la muñeca: negativa si el punto está más cerca de la cámara. Un punto oculto o fuera de la imagen también recibe coordenadas, porque el modelo las estima.";
  }
}
