// Etapa 3, de las manos y de la cara: dónde está, qué queda de ella en la imagen que recibe la red
// y a partir de cuándo se pierde.
import { $, numero } from "./comun.js";
import { Retos } from "./retos.js";
import { Trazo } from "./trazo.js";

const ENTRADA = { manos: 192, cara: 128 };
const MINIMO_CARA = 16; // por debajo, más o menos, no la encuentra (docs/07)
const CENTRO = 0.5;
const ZONAS = [CENTRO, 0, 1]; // centro, izquierda y derecha: el orden de mediapipe_rostro.py

/** Los tres cuadrados donde se busca una cara, y cuál es el primero que la contiene entera. */
export function cuadrados({ ancho, alto }, recuadro) {
  const lado = Math.min(ancho, alto);
  const inicios = ZONAS.map((z) => Math.round((ancho - lado) * z));
  const contiene = (x) => recuadro && recuadro.x0 * ancho >= x && recuadro.x1 * ancho <= x + lado;
  return { lado, inicios, elegido: inicios.findIndex(contiene) };
}

export class LeccionDeteccion {
  #vistos = new Set(); // cuadrados que ya encontraron la cara

  constructor(visor) {
    this.visor = visor;
    const opciones = (tope) => ({ escala: [0, tope], unidad: " px" });
    this.trazos = { manos: new Trazo($("e3-trazo"), opciones(100)), cara: new Trazo($("e3c-trazo"), opciones(80)) };
    this.trazos.cara.marcas = [[MINIMO_CARA, "se pierde"]];
    this.retos = {
      manos: new Retos($("retos-manos-3"), [
        ["Acerca la mano hasta que mida más de 60 píxeles para la red.", (d) => d.px > 60],
        ["Aléjala hasta que mida menos de 20.", (d) => d.px < 20],
        ["Enseña las dos manos a la vez.", (d) => d.cuantas === 2],
      ]),
      cara: new Retos($("retos-cara-3"), [
        ["Muévete a un lado hasta que te contenga otro cuadrado.", (d) => d.lados > 1],
        ["Aléjate hasta que tu cara mida menos de 25 píxeles para la red.", (d) => d.px < 25],
      ]),
    };
  }

  /** Ancho con el que llega a la red, en píxeles de la imagen reducida. */
  #ancho(tema, recuadro) {
    const { ancho, alto } = this.visor.ultimo;
    const base = tema === "manos" ? Math.max(ancho, alto) : Math.min(ancho, alto);
    return ((recuadro.x1 - recuadro.x0) * ancho * ENTRADA[tema]) / base;
  }

  actualizar(tema) {
    const { visor } = this;
    if (tema === "manos") {
      const [mano] = visor.manos;
      const px = mano ? this.#ancho("manos", mano.recuadro) : null;
      this.trazos.manos.anotar(px);
      if (mano) this.retos.manos.actualizar({ px, cuantas: visor.manos.length });
      return px;
    }
    const px = visor.cara ? this.#ancho("cara", visor.cara.recuadro) : null;
    this.trazos.cara.anotar(px);
    if (px === null) return null;
    const { elegido } = cuadrados(visor.ultimo, visor.cara.recuadro);
    if (elegido >= 0) this.#vistos.add(elegido);
    this.retos.cara.actualizar({ px, lados: this.#vistos.size });
    return px;
  }
}

/** Ancho y alto junto a cada recuadro, y los tres cuadrados de la cara. */
export function dibujarDeteccion(lienzo, datos, { partes, tema, espejo }) {
  const p = lienzo.getContext("2d");
  const e = lienzo.width / 1280;
  const { ancho, alto } = datos;
  const enX = (x) => (espejo ? ancho - x : x);
  p.textBaseline = "middle";
  const etiqueta = (texto, x, y, color) => {
    p.font = `600 ${20 * e}px system-ui, sans-serif`;
    const [w, h] = [p.measureText(texto).width + 14 * e, 29 * e];
    const [tx, ty] = [Math.min(Math.max(x - w / 2, 0), ancho - w), Math.min(Math.max(y - h / 2, 0), alto - h)];
    p.fillStyle = color;
    p.fillRect(tx, ty, w, h);
    p.fillStyle = "#101616";
    p.fillText(texto, tx + 7 * e, ty + h / 2);
  };
  if (partes.has("cuadrados")) {
    const { lado, inicios, elegido } = cuadrados(datos, datos.rostro?.recuadro);
    inicios.forEach((x, i) => {
      const suyo = i === elegido;
      p.setLineDash(suyo ? [] : [14 * e, 12 * e]);
      p.strokeStyle = suyo ? "#ffd43b" : "rgb(255 255 255 / .7)";
      p.lineWidth = (suyo ? 6 : 3) * e;
      const m = (3 + i * 5) * e; // separados un poco, para que no se dibujen uno sobre otro
      p.strokeRect((espejo ? ancho - x - lado : x) + m, m, lado - 2 * m, alto - 2 * m);
    });
    p.setLineDash([]);
  }
  if (!partes.has("medidas")) return;
  const cajas = tema === "cara" ? (datos.rostro ? [[datos.rostro.recuadro, "#c4f1be"]] : []) : (datos.manos ?? []).map((m) => [m.recuadro, m.lado === "derecha" ? "#5ad1ff" : "#ffb454"]);
  for (const [{ x0, y0, x1, y1 }, color] of cajas) {
    etiqueta(`${numero((x1 - x0) * ancho)} px`, enX(((x0 + x1) / 2) * ancho), y1 * alto + 20 * e, color);
    const borde = espejo ? enX(x0 * ancho) : x1 * ancho; // el lado derecho de lo que se ve
    etiqueta(`${numero((y1 - y0) * alto)} px`, borde + 46 * e, ((y0 + y1) / 2) * alto, color);
  }
}
