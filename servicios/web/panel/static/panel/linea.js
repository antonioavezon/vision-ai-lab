// Línea de tiempo: estado de cada dedo en los últimos segundos, con y sin estabilizar.
import { COLOR_DEDO } from "./capas.js";

const DURACION_MS = 10_000;
const PERIODO_MS = 100;
const ALTO_FILA = 38;
const ALTO_EJE = 22;
const NIVEL = { extendido: 0, "parcialmente doblado": 1, doblado: 2 }; // indeterminado: sin línea
const DEDOS = Object.keys(COLOR_DEDO);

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
    const ancho = this.lienzo.clientWidth;
    const alto = DEDOS.length * ALTO_FILA + ALTO_EJE;
    if (!ancho) return;
    const dpr = devicePixelRatio || 1;
    this.lienzo.width = Math.round(ancho * dpr);
    this.lienzo.height = Math.round(alto * dpr);
    this.lienzo.style.height = `${alto}px`;
    const p = this.lienzo.getContext("2d");
    p.scale(dpr, dpr);
    const estilo = getComputedStyle(this.lienzo);
    const color = (nombre) => estilo.getPropertyValue(nombre).trim();
    const [texto, suave, rejilla] = [estilo.color, color("--grafico-suave"), color("--grafico-rejilla")];
    p.font = `13px ${estilo.fontFamily}`;
    p.textBaseline = "middle";

    const izquierda = 74;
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
    p.fillStyle = suave;
    for (const s of [10, 5, 0]) {
      p.textAlign = s === 10 ? "left" : s === 0 ? "right" : "center";
      p.fillText(s ? `hace ${s} s` : "ahora", xDe(this.ahora - s * 1000), alto - 8);
    }
    p.textAlign = "left";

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
    const cerca =
      this.#cursor === null
        ? null
        : lista.reduce(
            (mejor, m) => {
              const d = Math.abs(xDe(m.t) - this.#cursor);
              return d < mejor.d ? { d, m } : mejor;
            },
            { d: 24, m: null },
          ).m;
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
