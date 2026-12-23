// Explicación guiada: cada paso se lee en voz alta mientras se señala aquello de lo que habla.
// Sin voz avanza al ritmo de lectura, y siempre se puede recorrer con los botones.
const MS_POR_LETRA = 60;
const PAUSA_MS = 700; // entre un paso y el siguiente

export class Guia {
  #indice = -1; // -1: en reposo
  #turno = 0; // cambia al pasar de paso: descarta los avisos del anterior
  #espera = null;
  #pausada = false;

  /** «alSenalar» recibe las partes que hay que destacar, o null al terminar. */
  constructor(caja, voz, alSenalar) {
    this.voz = voz;
    this.alSenalar = alSenalar;
    this.pasos = [...caja.querySelectorAll(".guia-pasos li")];
    this.caja = caja;
    this.e = Object.fromEntries([...caja.querySelectorAll("[data-guia]")].map((b) => [b.dataset.guia, b]));
    this.cuenta = caja.querySelector(".guia-cuenta");
    this.e.empezar.addEventListener("click", () => this.#ir(0));
    this.e.anterior.addEventListener("click", () => this.#ir(this.#indice - 1));
    this.e.siguiente.addEventListener("click", () => this.#ir(this.#indice + 1));
    this.e.repetir.addEventListener("click", () => this.#ir(this.#indice));
    this.e.detener.addEventListener("click", () => {
      this.detener();
      this.e.empezar.focus();
    });
    this.e.pausar.addEventListener("click", () => this.#alternarPausa());
    this.#mostrar();
  }

  get activa() {
    return this.#indice >= 0;
  }

  detener() {
    if (!this.activa) return;
    this.#turno++;
    clearTimeout(this.#espera);
    this.voz.callar();
    this.#indice = -1;
    this.#pausada = false;
    this.#mostrar();
    this.alSenalar(null);
  }

  async #ir(indice) {
    const turno = ++this.#turno;
    clearTimeout(this.#espera);
    this.voz.despertar(); // cada botón es un gesto: el navegador ya permite el sonido
    this.voz.callar();
    this.#indice = indice;
    this.#pausada = false;
    this.#mostrar();
    const { textContent: texto, dataset } = this.pasos[indice];
    this.alSenalar(dataset.senal.split(" "));
    const alTerminar = () => turno === this.#turno && this.#programar(PAUSA_MS);
    const suena = this.voz.encendida && (await this.voz.decir(texto, { alTerminar }));
    // Sin voz, o si falló, se deja tiempo para leerlo.
    if (!suena && turno === this.#turno && !this.#pausada) this.#programar(texto.length * MS_POR_LETRA);
  }

  /** El último paso se queda a la vista hasta que la persona lo cierre. */
  #programar(ms) {
    if (this.#indice < this.pasos.length - 1) this.#espera = setTimeout(() => this.#ir(this.#indice + 1), ms);
  }

  #alternarPausa() {
    this.#pausada = !this.#pausada;
    if (this.#pausada) {
      clearTimeout(this.#espera);
      if (this.voz.sonando) this.voz.pausar();
      else {
        this.#turno++; // el audio aún se preparaba: se descarta
        this.voz.callar();
      }
    } else if (this.voz.sonando) this.voz.continuar();
    else return this.#ir(this.#indice);
    this.#mostrar();
  }

  #mostrar() {
    const { activa } = this;
    this.caja.classList.toggle("activa", activa);
    this.pasos.forEach((li, i) => (li.hidden = i !== this.#indice));
    for (const [nombre, boton] of Object.entries(this.e)) boton.hidden = (nombre === "empezar") === activa;
    this.cuenta.textContent = activa ? `Paso ${this.#indice + 1} de ${this.pasos.length}` : `${this.pasos.length} pasos`;
    this.e.anterior.disabled = this.#indice === 0;
    this.e.siguiente.disabled = this.#indice === this.pasos.length - 1;
    this.e.pausar.textContent = this.#pausada ? "Continuar" : "Pausar";
  }
}
