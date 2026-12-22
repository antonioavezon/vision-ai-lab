// Línea de tiempo: estado de cada dedo en los últimos segundos, con y sin estabilizar.
import { COLOR_DEDO } from "./capas.js";

export const DURACION_MS = 10_000;
export const PERIODO_MS = 100;
const ALTO_FILA = 38;
export const ALTO_EJE = 22;
const IZQUIERDA = 74;
const NIVEL = { extendido: 0, "parcialmente doblado": 1, doblado: 2 }; // indeterminado: sin línea
const DEDOS = Object.keys(COLOR_DEDO);

/** Ajusta el lienzo a su tamaño real y devuelve lo necesario para dibujar en él. */
export function prepararGrafico(lienzo, alto) {
  const ancho = lienzo.clientWidth;
  if (!ancho) return null; // no está a la vista
  const dpr = devicePixelRatio || 1;
  lienzo.width = Math.round(ancho * dpr);
  lienzo.height = Math.round(alto * dpr);
  lienzo.style.height = `${alto}px`;
  const p = lienzo.getContext("2d");
  p.scale(dpr, dpr);
  const estilo = getComputedStyle(lienzo);
  const color = (nombre) => estilo.getPropertyValue(nombre).trim();
  p.font = `13px ${estilo.fontFamily}`;
  p.textBaseline = "middle";
  return { p, color, texto: estilo.color, ancho };
}

/** Marcas de tiempo bajo el gráfico. */
export function dibujarEje(p, xDe, ahora, y, tinta) {
  p.fillStyle = tinta;
  for (const s of [10, 5, 0]) {
    p.textAlign = s === 10 ? "left" : s === 0 ? "right" : "center";
    p.fillText(s ? `hace ${s} s` : "ahora", xDe(ahora - s * 1000), y);
  }
  p.textAlign = "left";
}

/** La muestra más cercana al puntero, o null. */
export function masCercana(lista, cursor, xDe) {
  if (cursor === null) return null;
  let mejor = { d: 24, m: null };
  for (const m of lista) {
    const d = Math.abs(xDe(m.t) - cursor);
    if (d < mejor.d) mejor = { d, m };
  }
  return mejor.m;
}

export class LineaDeTiempo {
  #muestras = new Map(); // por identificador de mano
  #mano = null;
  #dibujada = 0;
  #cursor = null; // posición horizontal del puntero

  constructor(lienzo, leyenda) {
    this.lienzo = lienzo;
    this.leyenda = leyenda;
    new ResizeObserver(() => this.#dibujar()).observe(lienzo);
    lienzo.addEventListener("pointermove", (e) => {
      this.#cursor = e.offsetX;
      this.#dibujar();
    });
    lienzo.addEventListener("pointerleave", () => {
      this.#cursor = null;
      this.#dibujar();
    });
  }

  anotar(manos) {
    const t = performance.now();
    this.ahora = t;
    for (const mano of manos) {
      const lista = this.#muestras.get(mano.id) ?? [];
      lista.push({
        t,
        con: DEDOS.map((d) => mano.dedos[d].estado),
        sin: DEDOS.map((d) => mano.dedos[d].estado_imagen),
      });
      this.#muestras.set(mano.id, lista);
    }
    for (const [id, lista] of this.#muestras) {
      while (lista.length && lista[0].t < t - DURACION_MS) lista.shift();
      if (!lista.length) this.#muestras.delete(id);
    }
    if (t - this.#dibujada >= PERIODO_MS) this.#dibujar();
  }

  /** Panel de la mano elegida: recibe cuál se debe mostrar. */
  pintar(mano) {
    if (this.#mano === mano.id) return;
    this.#mano = mano.id;
    this.#dibujar();
  }

  borrar() {
    this.#muestras.clear();
    this.#dibujar();
  }

  #dibujar() {
    this.#dibujada = performance.now();
    const alto = DEDOS.length * ALTO_FILA + ALTO_EJE;
    const grafico = prepararGrafico(this.lienzo, alto);
    if (!grafico) return;
    const { p, color, texto, ancho } = grafico;
    const [suave, rejilla] = [color("--grafico-suave"), color("--grafico-rejilla")];
    const izquierda = IZQUIERDA;
    const util = ancho - izquierda - 6;
    const xDe = (t) => izquierda + util * (1 - (this.ahora - t) / DURACION_MS);
    const yDe = (fila, estado) => fila * ALTO_FILA + 8 + NIVEL[estado] * 11;

    DEDOS.forEach((dedo, fila) => {
      const base = (fila + 1) * ALTO_FILA - 1;
      p.fillStyle = COLOR_DEDO[dedo];
      p.fillRect(0, base - ALTO_FILA + 7, 4, ALTO_FILA - 13);
      p.fillStyle = texto;
      p.fillText(dedo[0].toUpperCase() + dedo.slice(1), 11, base - ALTO_FILA / 2);
      p.fillStyle = rejilla;
      p.fillRect(izquierda, base, util, 1);
    });
    dibujarEje(p, xDe, this.ahora, alto - 8, suave);

    const lista = this.#muestras.get(this.#mano) ?? [];
    const trazar = (serie, tinta, grosor) => {
      p.strokeStyle = tinta;
      p.lineWidth = grosor;
      p.lineJoin = "round";
      DEDOS.forEach((_, fila) => {
        p.beginPath();
        let previa = null;
        for (const m of lista) {
          const y = m[serie][fila] in NIVEL ? yDe(fila, m[serie][fila]) : null;
          // Un hueco sin imágenes o un estado indeterminado interrumpen la línea.
          if (y === null || !previa || m.t - previa.t > 400) {
            if (y !== null) p.moveTo(xDe(m.t), y);
          } else {
            p.lineTo(xDe(m.t), previa.y);
            p.lineTo(xDe(m.t), y);
          }
          previa = y === null ? null : { t: m.t, y };
        }
        p.stroke();
      });
    };
    if (lista.length) {
      trazar("sin", color("--grafico-sin"), 1.5);
      trazar("con", color("--grafico-con"), 2.5);
    }
    this.#mostrarCursor(p, lista, xDe, izquierda, alto, suave);
  }

  #mostrarCursor(p, lista, xDe, izquierda, alto, tinta) {
    const cerca = masCercana(lista, this.#cursor, xDe);
    if (!cerca) {
      this.leyenda.textContent =
        "Cada línea: arriba, extendido; al centro, parcialmente doblado; abajo, doblado; interrumpida, indeterminado.";
      return;
    }
    p.fillStyle = tinta;
    p.fillRect(xDe(cerca.t), 0, 1, alto - ALTO_EJE);
    const segundos = ((this.ahora - cerca.t) / 1000).toLocaleString("es", { maximumFractionDigits: 1 });
    const detalle = DEDOS.map((dedo, i) =>
      cerca.con[i] === cerca.sin[i] ? `${dedo} ${cerca.con[i]}` : `${dedo} ${cerca.con[i]} (sin estabilizar, ${cerca.sin[i]})`,
    );
    this.leyenda.textContent = `Hace ${segundos} s: ${detalle.join(", ")}.`;
  }
}
