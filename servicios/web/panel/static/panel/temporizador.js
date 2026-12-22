// Cuenta atrás sobre la imagen: da tiempo a prepararse a quien está solo ante la cámara.
import { $ } from "./comun.js";

const ESPERA = "espera-pregunta";
const INICIAL_S = 3;

export class Cancelada extends Error {}

export class Temporizador {
  cancelado = false;

  /** «voz» es opcional: marca cada segundo con un pitido, por si no se ve la pantalla. */
  constructor(visor, voz = null) {
    this.visor = visor;
    this.voz = voz;
    this.letrero = Object.assign(document.createElement("div"), { className: "letrero", hidden: true });
    this.letrero.setAttribute("role", "status");
    $("visor-mensaje").before(this.letrero);
    if (!$("espera")) return;
    $("espera").value = localStorage.getItem(ESPERA) ?? INICIAL_S;
    if ($("espera").selectedIndex < 0) $("espera").value = INICIAL_S;
    $("espera").addEventListener("change", () => localStorage.setItem(ESPERA, $("espera").value));
  }

  /** Los segundos elegidos en la página. */
  get segundos() {
    return Number($("espera")?.value ?? INICIAL_S);
  }

  mostrar(texto, detalle = "", clase = "") {
    this.letrero.className = `letrero ${clase}`;
    this.letrero.hidden = !texto && !detalle;
    this.letrero.replaceChildren(texto, Object.assign(document.createElement("b"), { textContent: detalle }));
  }

  async pausa(ms) {
    const fin = performance.now() + ms;
    while (performance.now() < fin) {
      if (this.cancelado) throw new Cancelada();
      if (this.visor.estado?.camara.estado !== "activa") throw new Error("La cámara dejó de funcionar.");
      await new Promise((f) => setTimeout(f, 50));
    }
  }

  /** 3, 2, 1… Antes hay que poner «cancelado» a false. Lanza Cancelada si se interrumpe. Al terminar queda escrito «Quieto». */
  async contar(texto, segundos = this.segundos) {
    try {
      for (let s = segundos; s > 0; s--) {
        this.mostrar(texto, s);
        this.voz?.pitido();
        await this.pausa(1000);
      }
      if (segundos) this.voz?.pitido(true);
      this.mostrar(texto, "Quieto");
    } catch (error) {
      this.mostrar("");
      throw error;
    }
  }
}
