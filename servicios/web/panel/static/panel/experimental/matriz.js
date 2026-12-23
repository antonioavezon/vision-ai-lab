// Un vector a la vista: cuadrícula de colores, barras o lista. Los tres muestran los mismos números.
import { numero } from "../comun.js";

const COLUMNAS = 16;
const LIMITE = 0.25; // valores mayores se ven igual de intensos; el número exacto está escrito
const VISTAS = [["matriz", "Cuadrícula"], ["barras", "Barras"], ["lista", "Lista"]];
const crear = (etiqueta, propiedades) => Object.assign(document.createElement(etiqueta), propiedades);

export class Matriz {
  #vector = null;
  #vista = "matriz";
  #elegido = null;

  /** Con «simple», solo la cuadrícula. «alElegir» recibe la posición, para señalarla en otra. */
  constructor(caja, { simple = false, alElegir = () => {} } = {}) {
    this.alElegir = alElegir;
    this.lienzo = crear("canvas", { className: "vector" });
    this.lienzo.role = "img";
    this.lista = crear("ol", { className: "vector-lista", hidden: true });
    this.texto = crear("p", { className: "nota vector-texto" });
    const elegir = (e) => {
      const caja = this.lienzo.getBoundingClientRect();
      const [x, y] = [(e.clientX - caja.left) / caja.width, (e.clientY - caja.top) / caja.height];
      const i = this.#vista === "barras" ? Math.floor(x * 128) : Math.floor(y * 8) * COLUMNAS + Math.floor(x * COLUMNAS);
      if (i >= 0 && i < 128) this.alElegir(i), this.senalar(i);
    };
    this.lienzo.addEventListener("pointermove", elegir);
    this.lienzo.addEventListener("pointerdown", elegir);
    if (!simple) {
      const grupo = crear("div", { className: "fichas" });
      grupo.role = "group";
      grupo.ariaLabel = "Cómo ver los números";
      this.botones = VISTAS.map(([clave, texto]) => {
        const boton = crear("button", { type: "button", textContent: texto });
        boton.addEventListener("click", () => {
          this.#vista = clave;
          this.#mostrar();
        });
        grupo.append(boton);
        return [clave, boton];
      });
      caja.append(grupo);
    }
    caja.append(this.lienzo, this.lista, this.texto);
    this.#mostrar();
  }

  pintar(vector) {
    if (vector === this.#vector) return;
    this.#vector = vector;
    this.#dibujar();
  }

  senalar(i) {
    this.#elegido = i;
    this.#dibujar();
  }

  #mostrar() {
    for (const [clave, boton] of this.botones ?? []) boton.setAttribute("aria-pressed", clave === this.#vista);
    this.lienzo.hidden = this.#vista === "lista";
    this.lista.hidden = this.#vista !== "lista";
    this.#dibujar();
  }

  #dibujar() {
    const v = this.#vector;
    if (!v) return;
    this.lienzo.ariaLabel = `${v.length} números entre ${numero(Math.min(...v), 2)} y ${numero(Math.max(...v), 2)}`;
    const i = this.#elegido;
    this.texto.textContent = i === null ? "Azul, positivo; naranja, negativo; gris, cerca de cero. Pasa por una celda para leer su valor." : `Número ${i + 1} de ${v.length}: ${numero(v[i], 4)}`;
    if (this.#vista === "lista") {
      if (this.lista.children.length !== v.length) this.lista.replaceChildren(...v.map(() => crear("li")));
      v.forEach((x, k) => (this.lista.children[k].textContent = numero(x, 3)));
      return;
    }
    const barras = this.#vista === "barras";
    const [w, h] = barras ? [1024, 300] : [COLUMNAS * 40, 8 * 40];
    if (this.lienzo.width !== w || this.lienzo.height !== h) Object.assign(this.lienzo, { width: w, height: h });
    const p = this.lienzo.getContext("2d");
    const estilo = getComputedStyle(this.lienzo);
    const color = (x) => {
      const parte = Math.min(Math.abs(x) / LIMITE, 1) * 100;
      return `color-mix(in oklab, ${estilo.getPropertyValue(x < 0 ? "--negativo" : "--positivo")} ${parte}%, ${estilo.getPropertyValue("--neutro")})`;
    };
    p.clearRect(0, 0, w, h);
    v.forEach((x, k) => {
      if (barras) {
        const alto = (Math.min(Math.abs(x), 0.3) / 0.3) * (h / 2 - 6);
        p.fillStyle = estilo.getPropertyValue(x < 0 ? "--negativo" : "--positivo");
        p.fillRect(k * 8 + 1, x < 0 ? h / 2 : h / 2 - alto, 6, Math.max(alto, 1));
      } else {
        p.fillStyle = color(x);
        p.fillRect((k % COLUMNAS) * 40 + 1, Math.floor(k / COLUMNAS) * 40 + 1, 38, 38);
      }
      if (k === i) {
        p.strokeStyle = estilo.color;
        p.lineWidth = 4;
        if (barras) p.strokeRect(k * 8 - 1, 2, 10, h - 4);
        else p.strokeRect((k % COLUMNAS) * 40 + 2, Math.floor(k / COLUMNAS) * 40 + 2, 36, 36);
      }
    });
  }
}
