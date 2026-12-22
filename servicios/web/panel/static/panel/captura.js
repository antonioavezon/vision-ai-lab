// Registro de un ejemplo: cuenta atrás y un segundo de imágenes analizadas.
import { Cancelada, Temporizador } from "./temporizador.js";

const CUADROS = 10;
const MINIMO_VISTOS = 3;
const DURACION_MS = 1000;

export { Cancelada };

export class Captura {
  #cuadros = null; // solo mientras se registra
  #vistos = 0;
  #impedimento = null; // por qué no sirve lo registrado

  /** «tema» es MANOS o CARA: indica qué se guarda de cada imagen. */
  constructor(visor, tema) {
    this.visor = visor;
    this.tema = tema;
    this.temporizador = new Temporizador(visor);
  }

  /** Interrumpe la cuenta atrás o el registro. */
  set cancelada(si) {
    this.temporizador.cancelado = si;
  }

  mostrar(...textos) {
    this.temporizador.mostrar(...textos);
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

  /** Devuelve los datos medidos. «cuadros» queda vacío si el modelo no vio nada. */
  async registrar(postura, segundos) {
    await this.temporizador.contar(postura, segundos);
    this.#cuadros = [];
    this.#vistos = 0;
    this.#impedimento = null;
    let tomados;
    try {
      await this.temporizador.pausa(DURACION_MS);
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
