// Menús de cámara y resolución (partes/seleccion.html).
import { $ } from "./comun.js";

export class Seleccion {
  #mostradas = "";

  constructor(visor) {
    this.visor = visor;
    $("camara").addEventListener("change", () => {
      this.#mostrarModos($("resolucion").value);
      this.#alCambiar();
    });
    $("resolucion").addEventListener("change", () => this.#alCambiar());
    $("buscar").addEventListener("click", () => visor.enviar({ orden: "buscar_camaras" }));
  }

  /** Se llama con cada estado. No toca los menús si nada cambió: podrían estar abiertos. */
  actualizar() {
    const { estado } = this.visor;
    $("camara").disabled = $("resolucion").disabled = !estado?.camaras.length;
    $("buscar").disabled = !estado;
    if (!estado) return;
    const { camaras, camara } = estado;
    const texto = JSON.stringify([camaras, camara.seleccion]);
    if (texto === this.#mostradas) return;
    this.#mostradas = texto;
    $("camara").replaceChildren(...camaras.map((c) => new Option(`${c.nombre} (${c.ruta})`, c.ruta)));
    if (!camaras.length) return $("resolucion").replaceChildren();
    const elegida = camara.seleccion ?? this.visor.preferida();
    $("camara").value = elegida.camara;
    this.#mostrarModos(`${elegida.ancho}x${elegida.alto}`);
  }

  #mostrarModos(preferido) {
    const modos = this.visor.estado.camaras.find((c) => c.ruta === $("camara").value)?.modos ?? [];
    $("resolucion").replaceChildren(
      ...modos.map((m) => new Option(`${m.ancho} × ${m.alto} · ${m.fps} FPS`, `${m.ancho}x${m.alto}`)),
    );
    const valores = modos.map((m) => `${m.ancho}x${m.alto}`);
    const valor = [preferido, "1280x720"].find((v) => valores.includes(v));
    if (valor) $("resolucion").value = valor;
  }

  #alCambiar() {
    const [ancho, alto] = $("resolucion").value.split("x").map(Number);
    const seleccion = { camara: $("camara").value, ancho, alto };
    // Con la cámara en marcha se aplica de inmediato; si no, al pulsar «Iniciar».
    if (this.visor.enMarcha) this.visor.iniciar(seleccion);
    else this.visor.recordar(seleccion);
  }
}
