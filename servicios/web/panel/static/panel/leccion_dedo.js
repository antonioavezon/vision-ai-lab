// Lección del dedo doblado: etapas 5 (qué ángulo forma) y 6 (cómo se decide su estado).
import { DibujoAngulo } from "./angulo.js";
import { COLOR_DEDO } from "./capas.js";
import { $, NO_DISPONIBLE, numero } from "./comun.js";
import { decidir } from "./decision.js";
import { nombreDe } from "./puntos.js";
import { Retos } from "./retos.js";
import { COLOR, referencias } from "./senales.js";
import { Trazo } from "./trazo.js";
import { anguloEntre, restar } from "./vectores.js";

const NUDILLO_MEDIO = 9;
const GIRO_DE_MANO = 40; // grados que hay que girarla para que el reto valga
const CAMBIO_ADMITIDO = 15; // del ángulo mientras tanto

const crear = (etiqueta, texto = "", clase = "") =>
  Object.assign(document.createElement(etiqueta), { textContent: texto, className: clase });

export class LeccionDedo {
  #anatomia = null;
  #limites = null;
  #dedo = "índice";
  #punto = null;
  #prueba = null; // límite que se está probando, sin guardarlo
  #firme = null; // orientación y ángulo al empezar a girar la mano

  /** «alElegir» recibe el punto de la articulación del medio del dedo elegido. */
  constructor(alElegir) {
    this.angulo = new DibujoAngulo($("dedo-angulo"), {
      titulo: "Ángulo de la articulación",
      colores: [COLOR.u, COLOR.v],
      nombres: ["u", "v"],
    });
    this.trazo = new Trazo($("dedo-trazo"), { escala: [0, 180], unidad: "°" });
    this.botones = Object.entries(COLOR_DEDO).map(([dedo, color]) => {
      const boton = Object.assign(crear("button", dedo), { type: "button" });
      boton.style.setProperty("--dedo", color);
      boton.addEventListener("click", () => alElegir(referencias(this.#anatomia, dedo).media));
      $("dedos").append(boton);
      return [dedo, boton];
    });
    this.retosAngulo = new Retos($("retos-angulo"), [
      ["Dobla el dedo hasta que el ángulo baje de 120°.", (c) => c.grados < 120],
      ["Estíralo hasta pasar de 155°.", (c) => c.grados > 155],
      ["Gira toda la mano sin mover el dedo: el ángulo casi no cambia.", (c) => this.#girada(c)],
    ]);
    this.retosEstado = new Retos($("retos-estado"), [
      ["Dobla el dedo del todo.", (c) => c.estado === "doblado"],
      ["Déjalo a medio camino.", (c) => c.estado === "parcialmente doblado"],
      ["Estíralo apuntando hacia abajo: sigue extendido.", (c) => c.estado === "extendido" && c.orientacion === "hacia abajo"],
      ["Sin mover el dedo, cambia la respuesta moviendo el límite.", (c) => this.#prueba !== null && c.probado !== c.sinProbar],
    ]);
    $("limite-prueba").addEventListener("input", () => {
      this.#prueba = $("limite-prueba").valueAsNumber;
    });
    $("limite-reponer").addEventListener("click", () => {
      this.#prueba = null;
      this.#ajustarPrueba();
    });
  }

  definirAnatomia(anatomia) {
    this.#anatomia = anatomia;
  }

  definirLimites(umbrales) {
    if (JSON.stringify(umbrales) === JSON.stringify(this.#limites)) return;
    this.#limites = umbrales;
    this.#ajustarPrueba();
  }

  /** Dedo elegido y articulación que se mide: la del medio si no se eligió otra. */
  get seleccion() {
    return { dedo: this.#dedo, articulacion: this.#articulacion() };
  }

  #articulacion() {
    const { ids, media, punta } = referencias(this.#anatomia, this.#dedo);
    return ids.includes(this.#punto) && this.#punto !== punta ? this.#punto : media;
  }

  get #clave() {
    return this.#dedo === "pulgar" ? "pulgar_alejamiento" : "alejamiento";
  }

  #ajustarPrueba() {
    if (!this.#limites) return;
    const { bajo, alto } = this.#limites[this.#clave];
    const barra = $("limite-prueba");
    barra.min = bajo + 0.01;
    barra.max = 1.6;
    barra.value = this.#prueba ?? alto;
  }

  /** Lo llama la tabla de puntos, que es quien sabe qué mano y qué punto se eligieron. */
  pintar(mano, punto) {
    const dedo = this.#anatomia.puntos[punto ?? 6].dedo ?? "índice";
    this.#punto = punto;
    if (dedo !== this.#dedo) {
      this.#dedo = dedo;
      this.#prueba = this.#firme = null;
      this.#ajustarPrueba();
    }
    for (const [nombre, boton] of this.botones) boton.setAttribute("aria-pressed", nombre === dedo);
    const datos = mano.dedos[dedo];
    const articulacion = this.#articulacion();
    const grados = datos.angulos[articulacion];
    $("dedo-articulacion").textContent = nombreDe(this.#anatomia.puntos[articulacion]);
    this.angulo.pintar(grados);
    this.trazo.anotar(grados, `${mano.id}-${articulacion}`);
    const direccion = restar(mano.puntos_metros[NUDILLO_MEDIO], mano.puntos_metros[0]);
    if (grados !== null) this.retosAngulo.actualizar({ grados, direccion });
    if (this.#limites) this.#pintarDecision(mano, datos, grados);
  }

  /** La mano cambió de orientación y el ángulo se mantuvo todo el tiempo. */
  #girada({ grados, direccion }) {
    if (!this.#firme || Math.abs(grados - this.#firme.grados) > CAMBIO_ADMITIDO) this.#firme = { grados, direccion };
    return anguloEntre(direccion, this.#firme.direccion) > GIRO_DE_MANO;
  }

  #pintarDecision(mano, datos, grados) {
    const dedo = this.#dedo;
    const { punta, media, desde } = referencias(this.#anatomia, dedo);
    const cm = (id) => 100 * Math.hypot(...restar(mano.puntos_metros[id], mano.puntos_metros[desde]));
    const [lejos, cerca] = [cm(punta), cm(media)];
    const mayor = Math.max(lejos, cerca);
    for (const [clave, valor] of [["punta", lejos], ["media", cerca]]) {
      $(`barra-${clave}`).style.setProperty("--valor", `${(valor / mayor) * 100}%`);
      $(`barra-${clave}`).querySelector("b").textContent = `${numero(valor, 1)} cm`;
    }
    $("barra-media").querySelector("span").textContent = dedo === "pulgar" ? "Hasta su nudillo" : "Hasta la articulación del medio";
    $("fraccion-desde").textContent = dedo === "pulgar" ? "el nudillo del meñique" : "la muñeca";
    const { alejamiento, rectitud } = datos;
    $("fraccion").textContent =
      alejamiento === null ? NO_DISPONIBLE : `${numero(lejos, 1)} ÷ ${numero(cerca, 1)} = ${numero(alejamiento, 2)}`;
    $("dedo-rectitud").textContent = rectitud === null ? NO_DISPONIBLE : numero(rectitud, 2);
    $("dedo-grados").textContent = grados === null ? NO_DISPONIBLE : `${numero(grados)}°`;

    const real = decidir(dedo, datos, this.#limites);
    const camino = $("camino");
    if (camino.children.length !== real.pasos.length) {
      camino.replaceChildren(...real.pasos.map(() => {
        const li = crear("li");
        li.append(crear("span"), crear("b"));
        return li;
      }));
    }
    real.pasos.forEach(({ pregunta, respuesta, estado }, i) => {
      const li = camino.children[i];
      li.dataset.respuesta = respuesta === null ? "omitida" : respuesta ? "si" : "no";
      li.firstChild.textContent = pregunta;
      li.lastChild.textContent = respuesta === null ? "No hace falta" : (respuesta ? "Sí" : "No") + (estado ? `: ${estado}` : "");
    });
    $("camino-final").textContent = `Tu ${dedo} está ${datos.estado_imagen}.`;
    // Manda el servicio: también comprueba que la mano se vea bien y entera.
    $("camino-motivo").textContent = real.estado === datos.estado_imagen ? "" : datos.motivo;

    const vigentes = this.#limites[this.#clave];
    const alto = this.#prueba ?? vigentes.alto;
    const probado = decidir(dedo, datos, { ...this.#limites, [this.#clave]: { ...vigentes, alto } }).estado;
    $("limite-valor").textContent = numero(alto, 2);
    $("limite-resultado").textContent =
      this.#prueba === null ? `Es el límite que usa la aplicación.` : `Con este límite, tu ${dedo} sería «${probado}».`;
    this.retosEstado.actualizar({ estado: datos.estado_imagen, orientacion: datos.orientacion, probado, sinProbar: real.estado });
  }
}
