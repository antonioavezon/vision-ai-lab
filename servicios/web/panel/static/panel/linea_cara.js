// Línea de tiempo de la cara: la expresión y sus gestos, con y sin estabilizar.
import { ALTO_EJE, dibujarEje, DURACION_MS, masCercana, PERIODO_MS, prepararGrafico } from "./linea.js";
import { numero } from "./comun.js";

const GESTOS = {
  sonrisa: "Sonrisa",
  boca_abierta: "Boca abierta",
  cejas_arriba: "Cejas altas",
  cejas_abajo: "Cejas bajas",
  comisuras_abajo: "Comisuras",
  ojo_derecho_cerrado: "Ojo derecho",
  ojo_izquierdo_cerrado: "Ojo izq.",
};
const CLAVES = Object.keys(GESTOS);
const ALTO_EXPRESION = 30;
const ALTO_FILA = 30;
const IZQUIERDA = 96;

export class LineaDeCara {
  #muestras = [];
  #dibujada = 0;
  #cursor = null;
  exigencias = null; // límite de cada gesto

  constructor(lienzo, leyenda) {
    this.lienzo = lienzo;
    this.leyenda = leyenda;
    new ResizeObserver(() => this.#dibujar()).observe(lienzo);
    const mover = (x) => {
      this.#cursor = x;
      this.#dibujar();
    };
    lienzo.addEventListener("pointermove", (e) => mover(e.offsetX));
    lienzo.addEventListener("pointerleave", () => mover(null));
  }

  anotar(cara) {
    const t = (this.ahora = performance.now());
    if (cara) {
      this.#muestras.push({ t, expresion: cara.expresion, con: cara.gestos, sin: cara.gestos_imagen });
    }
    while (this.#muestras.length && this.#muestras[0].t < t - DURACION_MS) this.#muestras.shift();
    if (t - this.#dibujada >= PERIODO_MS) this.#dibujar();
  }

  borrar() {
    this.#muestras = [];
    this.#dibujar();
  }

  #dibujar() {
    this.#dibujada = performance.now();
    const alto = ALTO_EXPRESION + CLAVES.length * ALTO_FILA + ALTO_EJE;
    const grafico = prepararGrafico(this.lienzo, alto);
    if (!grafico) return;
    const { p, color, texto, ancho } = grafico;
    const [suave, rejilla] = [color("--grafico-suave"), color("--grafico-rejilla")];
    const util = ancho - IZQUIERDA - 6;
    const ahora = this.ahora ?? performance.now();
    const xDe = (t) => IZQUIERDA + util * (1 - (ahora - t) / DURACION_MS);
    const base = (fila) => ALTO_EXPRESION + (fila + 1) * ALTO_FILA - 2;
    const yDe = (fila, valor) => base(fila) - valor * (ALTO_FILA - 8);

    p.fillStyle = texto;
    p.fillText("Expresión", 0, ALTO_EXPRESION / 2);
    CLAVES.forEach((clave, fila) => {
      p.fillStyle = texto;
      p.fillText(GESTOS[clave], 0, base(fila) - ALTO_FILA / 2 + 4);
      p.fillStyle = rejilla;
      p.fillRect(IZQUIERDA, base(fila), util, 1);
      const limite = this.exigencias?.[clave];
      if (!(limite <= 1)) return;
      p.strokeStyle = suave;
      p.lineWidth = 1;
      p.setLineDash([3, 4]);
      p.beginPath();
      p.moveTo(IZQUIERDA, yDe(fila, limite));
      p.lineTo(IZQUIERDA + util, yDe(fila, limite));
      p.stroke();
      p.setLineDash([]);
    });
    dibujarEje(p, xDe, ahora, alto - 8, suave);
    this.#dibujarExpresion(p, xDe, texto, color("--grafico-con"));
    this.#trazar(p, xDe, yDe, "sin", color("--grafico-sin"), 1.2);
    this.#trazar(p, xDe, yDe, "con", color("--grafico-con"), 2.2);
    this.#mostrarCursor(p, xDe, alto, suave);
  }

  /** Una franja por cada tramo con la misma expresión, con su nombre si cabe. */
  #dibujarExpresion(p, xDe, texto, tinta) {
    const tramos = [];
    for (const m of this.#muestras) {
      const ultimo = tramos.at(-1);
      if (ultimo?.expresion === m.expresion && m.t - ultimo.hasta < 400) ultimo.hasta = m.t;
      else tramos.push({ expresion: m.expresion, desde: m.t, hasta: m.t });
    }
    for (const { expresion, desde, hasta } of tramos) {
      const [x, w] = [xDe(desde), Math.max(xDe(hasta) - xDe(desde) - 2, 2)];
      p.fillStyle = tinta;
      p.fillRect(x, 21, w, 3);
      p.fillStyle = texto;
      if (p.measureText(expresion).width <= w) p.fillText(expresion, x, 11);
    }
  }

  #trazar(p, xDe, yDe, serie, tinta, grosor) {
    p.strokeStyle = tinta;
    p.lineWidth = grosor;
    p.lineJoin = "round";
    CLAVES.forEach((clave, fila) => {
      p.beginPath();
      let previa = null;
      for (const m of this.#muestras) {
        const valor = m[serie][clave];
        // De lado no se leen los gestos, y sin rostro no hay muestras: la línea se interrumpe.
        if (valor === undefined) {
          previa = null;
          continue;
        }
        const punto = [xDe(m.t), yDe(fila, valor)];
        if (previa && m.t - previa < 400) p.lineTo(...punto);
        else p.moveTo(...punto);
        previa = m.t;
      }
      p.stroke();
    });
  }

  #mostrarCursor(p, xDe, alto, tinta) {
    const cerca = masCercana(this.#muestras, this.#cursor, xDe);
    if (!cerca) {
      this.leyenda.textContent = "Cada gesto va de 0, abajo, a 1, arriba. La línea de puntos es el límite desde el que cuenta.";
      return;
    }
    p.fillStyle = tinta;
    p.fillRect(xDe(cerca.t), 0, 1, alto - ALTO_EJE);
    const valores = CLAVES.filter((c) => c in cerca.con).map((c) => `${GESTOS[c].toLowerCase()} ${numero(cerca.con[c], 2)}`);
    this.leyenda.textContent = `Hace ${numero((this.ahora - cerca.t) / 1000, 1)} s: ${cerca.expresion}${valores.length ? `; ${valores.join(", ")}` : ""}.`;
  }
}
