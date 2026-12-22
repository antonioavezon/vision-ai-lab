// Cuándo avisa el «Test de manejar». No conoce el audio ni la página, para poder probarlo.

export const REPETIR_MS = 2500; // mientras los ojos sigan cerrados
export const SIN_CARA_MS = 2000;
export const REPETIR_SIN_CARA_MS = 8000;
const VISTA_MINIMA_MS = 300; // el modelo puede ver una cara donde no la hay, por un instante

export class Alarma {
  avisos = 0;
  #desde = null; // última vez que sonó durante este cierre
  #vista = null; // última vez que se vieron los ojos
  #sinCara = null;
  #aparecio = null; // desde cuándo se ve sin interrupción

  /**
   * Se llama con cada imagen. Devuelve "duerme", "sin cara" o null, según qué deba sonar.
   *   vigilancia: la del servicio, o null si no se ve el rostro · t: milisegundos
   */
  observar(vigilancia, limite_s, t) {
    this.#vista ??= t;
    if (!vigilancia) {
      this.#aparecio = null;
      if (t - this.#vista < SIN_CARA_MS || (this.#sinCara !== null && t - this.#sinCara < REPETIR_SIN_CARA_MS)) return null;
      this.#sinCara = t;
      this.#desde = null;
      return "sin cara";
    }
    this.#aparecio ??= t;
    if (t - this.#aparecio >= VISTA_MINIMA_MS) {
      this.#vista = t;
      this.#sinCara = null;
    }
    if (vigilancia.cerrados_s < limite_s) {
      this.#desde = null;
      return null;
    }
    if (this.#desde !== null && t - this.#desde < REPETIR_MS) return null;
    if (this.#desde === null) this.avisos++; // repetirlo no es otro aviso
    this.#desde = t;
    return "duerme";
  }
}
