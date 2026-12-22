// «Test de manejar»: vigila los ojos y avisa con la voz si se cierran demasiado tiempo.
// Es una demostración para hacer frente al equipo; no sirve para conducir.
import { Alarma } from "./alarma.js";
import { $, numero } from "./comun.js";

const FRASES = { duerme: "No te duermas", "sin cara": "No puedo verte, mírame a la cámara" };
const LIMITE = "manejo-limite";
const ESTADOS = {
  observando: "Observando tus ojos…",
  despierto: "Despierto",
  somnoliento: "Somnoliento: descansa",
  "ojos cerrados": "¡No te duermas!",
};

export class TestManejo {
  activo = false;
  #alarma = null;
  #audios = {};
  #inicio = 0;
  #pantalla = null;

  /** «alCambiar» se llama al empezar y al terminar. */
  constructor(visor, voz, alCambiar) {
    this.visor = visor;
    this.voz = voz;
    this.alCambiar = alCambiar;
    this.letrero = Object.assign(document.createElement("div"), { className: "letrero mal", hidden: true });
    this.letrero.setAttribute("role", "alert");
    $("visor-mensaje").before(this.letrero);
    $("manejo").addEventListener("click", () => (this.activo ? this.terminar() : this.#empezar()));
    $("manejo-limite").value = localStorage.getItem(LIMITE) ?? 700;
    $("manejo-limite").addEventListener("input", () => {
      localStorage.setItem(LIMITE, $("manejo-limite").value);
      this.#mostrarLimite();
    });
    $("manejo-limite").addEventListener("change", () => this.#enviarLimite());
    this.#mostrarLimite();
  }

  get #limite() {
    return $("manejo-limite").valueAsNumber / 1000;
  }

  #mostrarLimite() {
    $("manejo-limite-valor").textContent = `${numero(this.#limite, 1)} s`;
    // La barra llega a 2 segundos; la marca del límite se mueve con el deslizador.
    $("manejo-marca").closest(".medidor").style.setProperty("--alto", `${(this.#limite / 2) * 100}%`);
  }

  #enviarLimite() {
    this.visor.enviar({ orden: "parpadeo_largo", ms: $("manejo-limite").valueAsNumber });
  }

  /** Se llama cada vez que cambia el estado del servicio. */
  actualizar() {
    $("manejo").disabled = !this.visor.estado?.camaras.length;
    if (this.activo && !this.visor.enMarcha) this.terminar("La cámara se apagó, así que el test terminó.");
  }

  async #empezar() {
    const { voz, visor } = this;
    $("manejo").disabled = true;
    $("manejo-aviso").textContent = "Preparando…";
    voz.despertar(); // dentro del toque: después, el navegador podría impedir el sonido
    try {
      visor.analizarCara(true);
      const preparados = Promise.allSettled(Object.values(FRASES).map((f) => voz.preparar(f)));
      await visor.encender();
      const audios = await preparados;
      this.#audios = Object.fromEntries(Object.keys(FRASES).map((c, i) => [c, audios[i].value]));
      $("manejo-aviso").textContent = audios.some((a) => a.status === "rejected")
        ? "La voz no está disponible: avisaré solo con un tono."
        : voz.volumen === 0
          ? "El volumen está en cero: no oirás los avisos."
          : "Vigilando. Prueba a cerrar los ojos un segundo.";
    } catch (error) {
      $("manejo-aviso").textContent = error.message;
      $("manejo").disabled = false;
      this.alCambiar();
      return;
    }
    this.activo = true;
    this.#alarma = new Alarma();
    this.#inicio = performance.now();
    visor.enviar({ orden: "vigilia" });
    this.#enviarLimite();
    // Que la pantalla no se apague. Es opcional: fuera de este equipo el navegador lo impide.
    this.#pantalla = await navigator.wakeLock?.request("screen").catch(() => null);
    $("manejo").disabled = false;
    this.#mostrarBoton();
    this.alCambiar();
  }

  terminar(motivo) {
    this.activo = false;
    this.voz.callar();
    this.#pantalla?.release();
    this.letrero.hidden = true;
    this.visor.lienzo.parentElement.classList.remove("alerta");
    const { avisos } = this.#alarma;
    $("manejo-aviso").textContent =
      motivo ?? `Test terminado: ${this.#duracion()} y ${avisos === 1 ? "un aviso" : `${numero(avisos)} avisos`}.`;
    this.#mostrarBoton();
    this.alCambiar();
  }

  #mostrarBoton() {
    $("manejo").textContent = this.activo ? "Terminar el test" : "Test de manejar";
    $("manejo").setAttribute("aria-pressed", this.activo);
    $("manejo").classList.toggle("principal", this.activo);
    $("manejo-panel").hidden = !this.activo;
  }

  #duracion() {
    const s = Math.floor((performance.now() - this.#inicio) / 1000);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }

  /** Se llama con cada imagen nueva. */
  observar(cara) {
    if (!this.activo) return;
    const visible = cara && cara.expresion_imagen !== "de lado" ? cara.vigilancia : null;
    const suena = this.#alarma.observar(visible, this.#limite, performance.now());
    if (suena) this.voz.alarma(this.#audios[suena]);
    const cerrados = visible?.cerrados_s ?? 0;
    const duerme = cerrados >= this.#limite;
    this.letrero.hidden = !duerme;
    this.letrero.textContent = "¡No te duermas!";
    this.visor.lienzo.parentElement.classList.toggle("alerta", duerme);
    $("manejo-estado").textContent = visible ? ESTADOS[duerme ? "ojos cerrados" : visible.estado] : "No veo tus ojos";
    $("manejo-cerrados").textContent = `${numero(cerrados, 1)} s`;
    $("manejo-marca").style.left = `${Math.min(cerrados / 2, 1) * 100}%`;
    $("manejo-avisos").textContent = numero(this.#alarma.avisos);
    $("manejo-tiempo").textContent = this.#duracion();
    if (!visible) return;
    $("manejo-parpadeos").textContent = numero(visible.parpadeos);
    $("manejo-largos").textContent = numero(visible.largos);
    $("manejo-perclos").textContent = `${numero(visible.perclos * 100)} %`;
  }
}
