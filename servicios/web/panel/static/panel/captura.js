// Registro de una postura: cuenta atrás y un segundo de imágenes analizadas.
import { $ } from "./comun.js";
import { enumerar } from "./frases.js";

const CUADROS = 10;
const MINIMO_CON_MANO = 3;
const DURACION_MS = 1000;
export const DEDOS = ["pulgar", "índice", "medio", "anular", "meñique"];

const esperar = (ms) => new Promise((f) => setTimeout(f, ms));

export function describirPostura(lado, estados) {
  const extendidos = DEDOS.filter((_, i) => estados[i] === "extendido");
  const parciales = DEDOS.filter((_, i) => estados[i] === "parcialmente doblado");
  const partes = [];
  if (extendidos.length === 5) partes.push("los cinco dedos extendidos");
  else if (extendidos.length) partes.push(`solo ${enumerar(extendidos)}`);
  else if (!parciales.length) partes.push("puño cerrado");
  if (parciales.length) partes.push(`a medio doblar: ${enumerar(parciales)}`);
  return `Mano ${lado}: ${partes.join("; ")}`;
}

export class Cancelada extends Error {}

export class Captura {
  #cuadros = null; // solo mientras se registra
  #vistos = 0;
  cancelada = false;

  constructor(visor) {
    this.visor = visor;
    this.letrero = document.createElement("div");
    this.letrero.className = "letrero";
    this.letrero.hidden = true;
    this.letrero.setAttribute("role", "status");
    $("visor-mensaje").before(this.letrero);
  }

  mostrar(texto, detalle = "", clase = "") {
    this.letrero.className = `letrero ${clase}`;
    this.letrero.hidden = !texto;
    const grande = document.createElement("b");
    grande.textContent = detalle;
    this.letrero.replaceChildren(texto, grande);
  }

  /** Se llama con cada imagen nueva. */
  anotar() {
    if (this.#cuadros === null) return;
    this.#vistos++;
    const { manos } = this.visor;
    if (manos.length > 1) this.masDeUna = true;
    if (manos.length !== 1) return;
    const [m] = manos;
    this.#cuadros.push({ lado: m.lado_modelo, puntos_imagen: m.puntos_imagen, puntos_metros: m.puntos_metros });
  }

  async #pausa(ms) {
    const fin = performance.now() + ms;
    while (performance.now() < fin) {
      if (this.cancelada) throw new Cancelada();
      if (this.visor.estado?.camara.estado !== "activa") throw new Error("La cámara dejó de funcionar.");
      await esperar(50);
    }
  }

  /** Devuelve los datos medidos. «cuadros» queda vacío si el modelo no vio ninguna mano. */
  async registrar(postura, segundos) {
    for (let s = segundos; s > 0; s--) {
      this.mostrar(postura, s);
      await this.#pausa(1000);
    }
    this.mostrar(postura, "Quieto");
    this.#cuadros = [];
    this.#vistos = 0;
    this.masDeUna = false;
    let tomados;
    try {
      await this.#pausa(DURACION_MS);
    } finally {
      tomados = this.#cuadros;
      this.#cuadros = null;
    }
    if (!this.#vistos) throw new Error("No llegaron imágenes de la cámara.");
    if (this.masDeUna) throw new Error("Hay dos manos a la vista. Deja solo una.");
    if (tomados.length < MINIMO_CON_MANO) tomados = [];
    // Una muestra repartida a lo largo del segundo basta para medir la estabilidad.
    const paso = Math.max(1, tomados.length / CUADROS);
    const cuadros = [];
    for (let i = 0; i < tomados.length && cuadros.length < CUADROS; i += paso) cuadros.push(tomados[Math.floor(i)]);
    const { ancho, alto } = this.visor.ultimo;
    const { inferencia_ms, retardo_ms } = this.visor.estado.ritmo;
    return { ancho, alto, inferencia_ms, retardo_ms, cuadros };
  }
}
