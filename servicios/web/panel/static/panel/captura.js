// Registro de un ejemplo: cuenta atrás y un segundo de imágenes analizadas.
import { $ } from "./comun.js";

const CUADROS = 10;
const MINIMO_VISTOS = 3;
const DURACION_MS = 1000;

const esperar = (ms) => new Promise((f) => setTimeout(f, ms));

export class Cancelada extends Error {}

export class Captura {
  #cuadros = null; // solo mientras se registra
  #vistos = 0;
  #impedimento = null; // por qué no sirve lo registrado
  cancelada = false;

  /** «tema» es MANOS o CARA: indica qué se guarda de cada imagen. */
  constructor(visor, tema) {
    this.visor = visor;
    this.tema = tema;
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
    try {
      const cuadro = this.tema.cuadro(this.visor);
      if (cuadro) this.#cuadros.push(cuadro);
    } catch (error) {
      this.#impedimento = error;
    }
  }

  async #pausa(ms) {
    const fin = performance.now() + ms;
    while (performance.now() < fin) {
      if (this.cancelada) throw new Cancelada();
      if (this.visor.estado?.camara.estado !== "activa") throw new Error("La cámara dejó de funcionar.");
      await esperar(50);
    }
  }

  /** Devuelve los datos medidos. «cuadros» queda vacío si el modelo no vio nada. */
  async registrar(postura, segundos) {
    for (let s = segundos; s > 0; s--) {
      this.mostrar(postura, s);
      await this.#pausa(1000);
    }
    this.mostrar(postura, "Quieto");
    this.#cuadros = [];
    this.#vistos = 0;
    this.#impedimento = null;
    let tomados;
    try {
      await this.#pausa(DURACION_MS);
    } finally {
      tomados = this.#cuadros;
      this.#cuadros = null;
    }
    if (!this.#vistos) throw new Error("No llegaron imágenes de la cámara.");
    if (this.#impedimento) throw this.#impedimento;
    if (tomados.length < MINIMO_VISTOS) tomados = [];
    // Una muestra repartida a lo largo del segundo basta para medir la estabilidad.
    const paso = Math.max(1, tomados.length / CUADROS);
    const cuadros = [];
    for (let i = 0; i < tomados.length && cuadros.length < CUADROS; i += paso) cuadros.push(tomados[Math.floor(i)]);
    const { ritmo } = this.visor.estado;
    return {
      ...this.tema.medidas(this.visor.ultimo),
      inferencia_ms: this.tema.inferencia(ritmo),
      retardo_ms: ritmo.retardo_ms,
      cuadros,
    };
  }
}
