// Lectura automática: habla solo cuando el resultado cambió y se mantuvo un tiempo.

/** Resume lo que se ve. No incluye medidas, que varían en cada imagen. */
const firmar = (manos, cara) =>
  JSON.stringify([manos.map((m) => [m.lado, m.postura?.nombre ?? "", Object.values(m.dedos).map((d) => d.estado)]).sort(), cara?.expresion]);

export class Narrador {
  #firma = null;
  #desde = 0;
  #resuelta = null; // firma que ya se leyó o se decidió no leer
  #dicho = null; // último texto leído
  #ocupado = false;

  /** «redactar» devuelve una promesa con el texto de lo que se ve en este momento. */
  constructor(voz, redactar, ahora = () => performance.now()) {
    this.voz = voz;
    this.redactar = redactar;
    this.ahora = ahora;
  }

  reiniciar() {
    this.#firma = this.#resuelta = this.#dicho = null;
  }

  /** Se llama con cada imagen nueva. «cara» es null si no se ve o no interesa. */
  async observar(manos, cara = null) {
    if (this.voz.modo !== "auto") return;
    const firma = firmar(manos, cara);
    const t = this.ahora();
    if (firma !== this.#firma) {
      this.#firma = firma;
      this.#desde = t;
      return;
    }
    if (firma === this.#resuelta || this.#ocupado || t - this.#desde < this.voz.espera) return;
    this.#resuelta = firma;
    if (!manos.length && !cara) {
      // Sin nada que ver no se habla, pero lo próximo se anuncia aunque sea igual a lo anterior.
      this.#dicho = null;
      return;
    }
    this.#ocupado = true;
    try {
      const vigente = () => this.#firma === firma;
      const texto = await this.redactar();
      if (!texto || texto === this.#dicho || !vigente()) return;
      if (await this.voz.decir(texto, vigente)) this.#dicho = texto;
    } finally {
      this.#ocupado = false;
    }
  }
}
