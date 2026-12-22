// Controles de voz de cada página (partes/voz.html). En «Consulta» no hay modos: con la
// voz encendida se leen todas las respuestas.
import { $, numero } from "./comun.js";
import { Voz } from "./voz.js";

export class PanelVoz {
  /** «alEscuchar» devuelve el texto que se lee al pulsar «Escuchar», o una promesa de él. */
  constructor(alEscuchar, alCambiar = () => {}) {
    this.voz = new Voz({
      sonar: (suena) => ($("voz-callar").hidden = !suena),
      aviso: (texto) => ($("voz-aviso").textContent = texto),
    });
    const recordar = (id, clave) => {
      if (!$(id)) return;
      const guardado = localStorage.getItem(clave);
      if (guardado) $(id).value = guardado;
      if (!$(id).value) $(id).value = "manual"; // valor de una versión anterior
      $(id).addEventListener("change", () => localStorage.setItem(clave, $(id).value));
    };
    recordar("voz-modo", "voz-modo");
    recordar("voz-espera", "voz-espera");
    $("voz-encendida").checked = this.voz.encendida;

    $("voz-encendida").addEventListener("change", () => {
      this.voz.encendida = $("voz-encendida").checked;
      $("voz-aviso").textContent = "";
      this.#mostrar();
      alCambiar();
    });
    $("voz-modo")?.addEventListener("change", () => {
      this.voz.despertar(); // elegirlo es un gesto: el navegador ya permite el audio
      this.#mostrar();
      alCambiar();
    });
    $("voz-espera")?.addEventListener("input", () => this.#mostrar());
    $("voz-callar").addEventListener("click", () => this.voz.callar());
    $("voz-escuchar").addEventListener("click", async () => {
      this.voz.despertar();
      const texto = await alEscuchar();
      if (texto) this.voz.decir(texto);
    });
    this.#mostrar();
  }

  /** no, manual o auto */
  get modo() {
    return this.voz.encendida ? ($("voz-modo")?.value ?? "auto") : "no";
  }

  get espera() {
    return Number($("voz-espera").value) * 1000;
  }

  decir(texto, vigente) {
    return this.voz.decir(texto, { vigente });
  }

  despertar() {
    if (this.voz.encendida) this.voz.despertar();
  }

  callar() {
    this.voz.callar();
  }

  #mostrar() {
    const { modo } = this;
    $("voz-escuchar").hidden = modo === "no";
    if (!$("voz-modo")) return;
    $("voz-modo-bloque").hidden = modo === "no";
    $("voz-espera-bloque").hidden = modo !== "auto";
    $("voz-espera-valor").textContent = `${numero(this.espera / 1000, 1)} s`;
  }
}
