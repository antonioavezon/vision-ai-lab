// «¿Cómo me siento?»: enciende la cámara si hace falta, analiza el rostro y responde.
// Lo usan «Cámara» y «Consulta», con la plantilla partes/animo.html
import { $, numero, pedir, preferencias } from "./comun.js";

const ESPERA_CAMARA_MS = 10_000;
const AJUSTE_DE_LUZ_MS = 1000; // recién encendida, la cámara aún regula el brillo

const pausa = (ms) => new Promise((listo) => setTimeout(listo, ms));

/** ¿Pregunta por su expresión? Así «Consulta» también lo entiende escrito. */
export function preguntaPorAnimo(texto) {
  const t = texto
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{Mn}/gu, "")
    .replace(/[^a-z ]/g, " ");
  return (
    /\bcomo (me|te) (siento|sientes|veo|ves)\b|\bcomo (estoy|es mi cara)\b/.test(t) ||
    /\bque (cara|expresion|animo) (tengo|pongo)\b|\bestado de animo\b/.test(t) ||
    /\b(estoy|me veo|parezco) (muy )?(feliz|content[oa]|triste|seri[oa]|enojad[oa]|enfadad[oa]|sorprendid[oa])\b/.test(t)
  );
}

export class Animo {
  #visor;
  #ocupado = false;

  /**
   *   alPulsar(): dentro del toque, para que el navegador permita el sonido
   *   alResponder(respuesta): { texto, motivo, … }
   */
  constructor(visor, { alPulsar, alResponder }) {
    this.#visor = visor;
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
      await this.#encender(salida);
      salida.textContent = "Mírame a la cámara…";
      const respuesta = await pedir("POST", ruta);
      alTerminar(respuesta);
      return respuesta;
    } catch (error) {
      salida.textContent = error.message;
      return null;
    } finally {
      this.#ocupado = false;
      this.actualizar();
    }
  }

  async #encender(salida) {
    const visor = this.#visor;
    const lista = () => visor.estado?.camara.estado === "activa" && visor.ultimo?.manos;
    if (lista()) return;
    const estaba = visor.estado?.camara.estado;
    salida.textContent = "Encendiendo la cámara…";
    if (estaba === "pausada") visor.enviar({ orden: "reanudar" });
    else if (!visor.enMarcha) visor.iniciar();
    for (const inicio = performance.now(); !lista(); await pausa(100)) {
      const ahora = visor.estado?.camara;
      if (ahora?.estado === "error" && performance.now() - inicio > 1000) throw new Error(ahora.mensaje);
      if (performance.now() - inicio > ESPERA_CAMARA_MS) throw new Error("La cámara no respondió. Vuelve a intentarlo.");
    }
    if (estaba !== "pausada") await pausa(AJUSTE_DE_LUZ_MS);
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
