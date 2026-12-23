// Una sola medida durante los últimos diez segundos.
import { numero } from "./comun.js";
import { ALTO_EJE, dibujarEje, DURACION_MS, PERIODO_MS, prepararGrafico } from "./linea.js";

const ALTO = 130;
const HUECO_MS = 600; // si faltan datos más tiempo, la línea se corta
const [IZQUIERDA, DERECHA, ARRIBA] = [44, 50, 12];

export class Trazo {
  #muestras = [];
  #serie = null;
  #dibujado = 0;

  /** «escala» es [mínimo, máximo]. «marcas» son valores con línea y nombre: [[valor, texto]]. */
  constructor(lienzo, { escala, decimales = 0, unidad = "" }) {
    Object.assign(this, { lienzo, escala, decimales, unidad, marcas: [] });
    new ResizeObserver(() => this.dibujar(true)).observe(lienzo);
  }

  /** «serie» identifica qué se mide: al cambiar, empieza una línea nueva. */
  anotar(valor, serie = "") {
    const t = performance.now();
    if (serie !== this.#serie) {
      this.#serie = serie;
      this.#muestras = [];
    }
    if (valor !== null && valor !== undefined) this.#muestras.push({ t, valor });
    this.#muestras = this.#muestras.filter((m) => t - m.t <= DURACION_MS);
    this.dibujar();
  }

  borrar() {
    this.#muestras = [];
    this.dibujar(true);
  }

  dibujar(yaMismo = false) {
    const ahora = performance.now();
    if (!yaMismo && ahora - this.#dibujado < PERIODO_MS) return;
    const g = prepararGrafico(this.lienzo, ALTO);
    if (!g) return;
    this.#dibujado = ahora;
    const { p, color, texto, ancho } = g;
    const [min, max] = this.escala;
    const abajo = ALTO - ALTO_EJE - 6;
    const xDe = (t) => ancho - DERECHA - ((ahora - t) / DURACION_MS) * (ancho - IZQUIERDA - DERECHA);
    const yDe = (v) => abajo - ((Math.min(max, Math.max(min, v)) - min) / (max - min)) * (abajo - ARRIBA);
    const escribir = (v) => `${numero(v, this.decimales)}${this.unidad}`;
    p.lineWidth = 1;
    p.strokeStyle = color("--grafico-rejilla");
    p.fillStyle = color("--grafico-suave");
    for (const v of [min, (min + max) / 2, max]) {
      p.beginPath();
      p.moveTo(IZQUIERDA, yDe(v));
      p.lineTo(ancho - DERECHA, yDe(v));
      p.stroke();
      p.fillText(escribir(v), 0, yDe(v));
    }
    p.setLineDash([4, 4]);
    p.strokeStyle = color("--grafico-suave");
    for (const [valor, nombre] of this.marcas) {
      p.beginPath();
      p.moveTo(IZQUIERDA, yDe(valor));
      p.lineTo(ancho - DERECHA, yDe(valor));
      p.stroke();
      p.fillText(nombre, IZQUIERDA + 4, yDe(valor) - 9);
    }
    p.setLineDash([]);
    dibujarEje(p, xDe, ahora, ALTO - ALTO_EJE / 2, color("--grafico-suave"));
    if (!this.#muestras.length) return;
    p.strokeStyle = color("--grafico-con");
    p.lineWidth = 2;
    p.lineJoin = "round";
    p.beginPath();
    let previa = null;
    for (const m of this.#muestras) {
      if (previa && m.t - previa.t < HUECO_MS) p.lineTo(xDe(m.t), yDe(m.valor));
      else p.moveTo(xDe(m.t), yDe(m.valor));
      previa = m;
    }
    p.stroke();
    if (ahora - previa.t > HUECO_MS) return;
    p.fillStyle = color("--grafico-con");
    p.beginPath();
    p.arc(xDe(previa.t), yDe(previa.valor), 4, 0, 2 * Math.PI);
    p.fill();
    p.fillStyle = texto;
    p.fillText(escribir(previa.valor), xDe(previa.t) + 8, yDe(previa.valor));
  }
}
