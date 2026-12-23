// Dos direcciones que salen de un punto y el arco que las separa, con su valor real.
// Lo usan el ángulo de un dedo y, en la identificación, el que forman dos rostros.
import { numero } from "./comun.js";

const SVG = "http://www.w3.org/2000/svg";
const LARGO = 78;
const RADIO = 34;
const CENTRO = [100, 96];

const crear = (etiqueta, atributos = {}) => {
  const e = document.createElementNS(SVG, etiqueta);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  return e;
};
/** 0° apunta hacia abajo y se gira hacia la izquierda. */
const punto = (grados, radio) => {
  const r = (grados * Math.PI) / 180;
  return [CENTRO[0] - radio * Math.sin(r), CENTRO[1] + radio * Math.cos(r)];
};

export class DibujoAngulo {
  /** «colores» y «nombres» son los de cada dirección. */
  constructor(caja, { colores, nombres, titulo }) {
    this.titulo = titulo;
    this.svg = crear("svg", { viewBox: "0 0 200 200", role: "img", class: "dibujo-angulo" });
    this.arco = crear("path", { class: "arco" });
    this.brazos = colores.map((color) => crear("line", { x1: CENTRO[0], y1: CENTRO[1], stroke: color, "stroke-width": 7, "stroke-linecap": "round" }));
    this.puntas = colores.map((color) => crear("circle", { r: 6, fill: color }));
    this.nombres = nombres.map((texto) => Object.assign(crear("text", { "text-anchor": "middle", "dominant-baseline": "middle" }), { textContent: texto }));
    this.valor = crear("text", { class: "valor", "text-anchor": "middle" });
    this.svg.append(this.arco, ...this.brazos, ...this.puntas, crear("circle", { cx: CENTRO[0], cy: CENTRO[1], r: 6, class: "vertice" }), ...this.nombres, this.valor);
    caja.append(this.svg);
  }

  /** Con null no se sabe el ángulo: no se dibuja ninguno. */
  pintar(grados) {
    this.svg.classList.toggle("sin-dato", grados === null);
    this.svg.setAttribute("aria-label", grados === null ? `${this.titulo}: no disponible` : `${this.titulo}: ${numero(grados)} grados`);
    const g = grados ?? 180;
    [0, g].forEach((direccion, i) => {
      const [x, y] = punto(direccion, LARGO);
      this.brazos[i].setAttribute("x2", x);
      this.brazos[i].setAttribute("y2", y);
      this.puntas[i].setAttribute("cx", x);
      this.puntas[i].setAttribute("cy", y);
      const [tx, ty] = punto(direccion + (i ? 12 : -12), LARGO + 6);
      this.nombres[i].setAttribute("x", tx);
      this.nombres[i].setAttribute("y", ty);
    });
    const [[ax, ay], [bx, by]] = [punto(0, RADIO), punto(g, RADIO)];
    this.arco.setAttribute("d", `M ${CENTRO} L ${ax} ${ay} A ${RADIO} ${RADIO} 0 0 1 ${bx} ${by} Z`);
    // El número va en el lado libre, enfrente del arco.
    const [vx, vy] = punto(g / 2 + 180, 46);
    this.valor.setAttribute("x", vx);
    this.valor.setAttribute("y", vy + 8);
    this.valor.textContent = grados === null ? "—" : `${numero(grados)}°`;
  }
}
