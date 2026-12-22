// «¿Cómo me siento?»: enciende la cámara si hace falta, analiza el rostro y responde.
// Lo usan «Cámara» y «Consulta», con la plantilla partes/animo.html
import { $, numero, pedir, preferencias } from "./comun.js";

/**
 * ¿Es la pregunta del botón? «Consulta» la responde igual: enciende la cámara y observa un
 * segundo. Las demás preguntas sobre la cara se contestan con la imagen que se ve.
 */
export function preguntaPorAnimo(texto) {
  const t = texto
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{Mn}/gu, "")
    .replace(/[^a-z ]/g, " ");
  return /\bcomo (me|te) (siento|sientes)\b|\bcomo estoy\b|\bestado de animo\b/.test(t);
}

export class Animo {
  #visor;
  #temporizador;
  #ocupado = false;

  /**
   *   alPulsar(): dentro del toque, para que el navegador permita el sonido
   *   alResponder(respuesta): { texto, motivo, … }
   */
  constructor(visor, temporizador, { alPulsar, alResponder }) {
    this.#visor = visor;
    this.#temporizador = temporizador;
    $("animo").addEventListener("click", () => {
      alPulsar();
      this.preguntar().then((r) => r && alResponder(r));
    });
    $("cara-guardar").addEventListener("click", () => this.#guardar());
    $("cara-borrar").addEventListener("click", () => this.#borrar());
    this.#mostrarCara(preferencias().cara_seria);
  }

  /** Se llama cada vez que cambia el estado del servicio. */
  actualizar() {
    const listo = Boolean(this.#visor.estado?.camaras.length) && !this.#ocupado;
    $("animo").disabled = $("cara-guardar").disabled = !listo;
  }

  /** Devuelve la respuesta, o null si no se pudo analizar (el motivo queda en pantalla). */
  preguntar() {
    return this.#analizar("/api/animo", $("animo-texto"), (r) => {
      $("animo-texto").textContent = r.texto;
      $("animo-motivo").textContent = r.motivo;
      $("animo-detalle").hidden = false;
      $("animo-gestos").hidden = !r.gestos.length;
      $("animo-gestos").tBodies[0].replaceChildren(
        ...r.gestos.map(({ nombre, valor, serio }) => {
          const fila = document.createElement("tr");
          for (const texto of [nombre, numero(valor, 2), typeof serio === "number" ? numero(serio, 2) : "—"]) {
            fila.append(Object.assign(document.createElement("td"), { textContent: texto }));
          }
          return fila;
        }),
      );
    });
  }

  async #analizar(ruta, salida, alTerminar) {
    if (this.#ocupado) return null;
    this.#ocupado = true;
    this.actualizar();
    $("animo-detalle").hidden = true;
    try {
      await this.#visor.encender(() => (salida.textContent = "Encendiendo la cámara…"));
      salida.textContent = "Mírame a la cámara…";
      this.#temporizador.cancelado = false;
      await this.#temporizador.contar("Mira a la cámara");
      const respuesta = await pedir("POST", ruta);
      alTerminar(respuesta);
      return respuesta;
    } catch (error) {
      salida.textContent = error.message;
      return null;
    } finally {
      this.#temporizador.mostrar("");
      this.#ocupado = false;
      this.actualizar();
    }
  }

  #guardar() {
    return this.#analizar("/api/animo/cara-seria", $("cara-estado"), () => this.#mostrarCara(true));
  }

  async #borrar() {
    try {
      await pedir("DELETE", "/api/animo/cara-seria");
      this.#mostrarCara(false);
    } catch (error) {
      $("cara-estado").textContent = error.message;
    }
  }

  #mostrarCara(guardada) {
    $("cara-guardar").textContent = guardada ? "Guardarla de nuevo" : "Guardar mi cara seria";
    $("cara-borrar").hidden = !guardada;
    $("cara-estado").textContent = guardada ? "Tu cara seria está guardada y se usa para comparar." : "";
  }
}
