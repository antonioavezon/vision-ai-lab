// Historial de cambios. Lo lleva el servicio, así que es el mismo en todos los equipos.

export class Historial {
  eventos = []; // del más reciente al más antiguo: { id, hora, texto }
  #ultimo = -1;

  /** «alCambiar» se llama con la lista cuando hay eventos nuevos. */
  constructor(alCambiar) {
    this.alCambiar = alCambiar;
  }

  /** Se llama con cada estado; solo pide la lista si hay algo nuevo. */
  async actualizar({ ultimo_evento: ultimo }) {
    if (ultimo === this.#ultimo) return;
    const anterior = this.#ultimo;
    this.#ultimo = ultimo;
    try {
      const respuesta = await fetch("/api/historial", { signal: AbortSignal.timeout(4000) });
      if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
      this.eventos = (await respuesta.json()).eventos;
      this.alCambiar(this.eventos);
    } catch {
      this.#ultimo = anterior; // se vuelve a intentar con el siguiente estado
    }
  }
}

export function crearElemento({ hora, texto }) {
  const li = document.createElement("li");
  const cuando = document.createElement("time");
  cuando.textContent = hora;
  li.append(cuando, ` ${texto}`);
  return li;
}
