// Lectura en voz alta con Piper (partes/voz.html). El audio suena en este navegador.
//
// Solo hay una lectura a la vez: empezar otra detiene la anterior. Si mientras se prepara
// un audio se pide otro, el primero se descarta porque ya no describe lo que se ve.
import { $, numero, pedirAudio } from "./comun.js";

const recordar = (id, alCambiar) => {
  const guardado = localStorage.getItem(id);
  if (guardado !== null && [...($(id).options ?? [{ value: guardado }])].some((o) => o.value === guardado)) {
    $(id).value = guardado;
  }
  $(id).addEventListener("change", () => {
    localStorage.setItem(id, $(id).value);
    alCambiar();
  });
};

export class Voz {
  #contexto = null;
  #fuente = null; // lo que está sonando
  #turno = 0; // aumenta con cada petición: identifica la vigente

  /** «alEscuchar» devuelve el texto que se lee al pulsar «Escuchar», o una promesa de él. */
  constructor(alEscuchar, alCambiarModo = () => {}) {
    const mostrar = () => {
      $("voz-escuchar").hidden = this.modo === "no";
      $("voz-espera-bloque").hidden = this.modo !== "auto";
      $("voz-espera-valor").textContent = `${numero(this.espera / 1000, 1)} s`;
    };
    recordar("voz-modo", () => {
      if (this.modo === "no") this.callar();
      else this.#despertar(); // elegirlo es un gesto: el navegador ya permite el audio
      mostrar();
      alCambiarModo();
    });
    if (localStorage.getItem("voz-modo") === null) $("voz-modo").value = "manual";
    recordar("voz-nombre", () => this.callar());
    recordar("voz-espera", mostrar);
    $("voz-espera").addEventListener("input", mostrar);
    $("voz-callar").addEventListener("click", () => this.callar());
    $("voz-escuchar").addEventListener("click", async () => {
      this.#despertar();
      const texto = await alEscuchar();
      if (texto) this.decir(texto);
    });
    mostrar();
  }

  get modo() {
    return $("voz-modo").value;
  }

  get espera() {
    return Number($("voz-espera").value) * 1000;
  }

  get sonando() {
    return this.#fuente !== null;
  }

  /** Los navegadores solo permiten sonido después de que la persona toque la página. */
  #despertar() {
    this.#contexto ??= new AudioContext();
    return this.#contexto.resume();
  }

  callar() {
    this.#turno++;
    this.#fuente?.stop();
    this.#fuente = null;
    $("voz-callar").hidden = true;
  }

  /** Devuelve true si llegó a sonar. «vigente» permite descartar un texto ya obsoleto. */
  async decir(texto, vigente = () => true) {
    if (this.modo === "no") return false;
    if (navigator.userActivation && !navigator.userActivation.hasBeenActive) {
      $("voz-aviso").textContent = "Toca la página una vez para permitir el sonido.";
      return false;
    }
    this.callar();
    const turno = this.#turno;
    try {
      const datos = await pedirAudio(texto, $("voz-nombre").value);
      await this.#despertar();
      const audio = await this.#contexto.decodeAudioData(datos);
      if (turno !== this.#turno || !vigente()) return false;
      const fuente = this.#contexto.createBufferSource();
      fuente.buffer = audio;
      fuente.connect(this.#contexto.destination);
      fuente.onended = () => {
        if (this.#fuente !== fuente) return;
        this.#fuente = null;
        $("voz-callar").hidden = true;
      };
      this.#fuente = fuente;
      fuente.start();
      $("voz-callar").hidden = false;
      $("voz-aviso").textContent = "";
      return true;
    } catch (error) {
      if (turno === this.#turno) $("voz-aviso").textContent = error.message;
      return false;
    }
  }
}
