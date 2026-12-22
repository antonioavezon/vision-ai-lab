// Registro de los cambios relevantes. Vive solo en esta página: no se guarda.
import { agrupar, contar, enumerar } from "./frases.js";

const MAXIMO = 20;
const REPOSO_MS = 400; // al abrir la mano, evita anotar cada dedo por separado

export class Historial {
  #anotado = "";
  #candidato = "";
  #desde = 0;

  constructor(lista) {
    this.lista = lista;
  }

  observar(manos) {
    const texto = manos.length ? manos.map(describir).join(" ") : "Sin manos a la vista.";
    const ahora = performance.now();
    if (texto !== this.#candidato) {
      this.#candidato = texto;
      this.#desde = ahora;
    }
    if (texto === this.#anotado || ahora - this.#desde < REPOSO_MS) return;
    this.#anotado = texto;
    const li = document.createElement("li");
    const hora = document.createElement("time");
    hora.textContent = new Date().toLocaleTimeString("es", { hour12: false });
    li.append(hora, ` ${texto}`);
    this.lista.prepend(li);
    while (this.lista.children.length > MAXIMO) this.lista.lastChild.remove();
  }

  reiniciar() {
    this.#anotado = this.#candidato = "";
  }
}

function describir(mano) {
  const { extendido } = agrupar(mano);
  const cuales = extendido.length && extendido.length < 5 ? ` (${enumerar(extendido)})` : "";
  return `Mano ${mano.lado}: ${contar(mano)}${cuales}.`;
}
