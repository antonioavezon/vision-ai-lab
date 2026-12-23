// «Compruébalo tú»: tareas que se marcan solas cuando los datos reales las cumplen.
export class Retos {
  #retos;

  /** «lista» es [[texto, cumple(contexto)], …]. */
  constructor(ol, lista) {
    this.#retos = lista.map(([texto, cumple]) => {
      const li = document.createElement("li");
      const marca = Object.assign(document.createElement("span"), { className: "marca" });
      marca.ariaHidden = "true";
      const estado = Object.assign(document.createElement("span"), { className: "oculto" });
      li.append(marca, document.createTextNode(texto), estado);
      ol.append(li);
      return { li, estado, cumple, hecho: false };
    });
  }

  actualizar(contexto) {
    for (const r of this.#retos) {
      if (r.hecho || !r.cumple(contexto)) continue;
      r.hecho = true;
      r.li.classList.add("hecho");
      r.estado.textContent = " (hecho)";
    }
  }
}
