// Lectura en voz alta con Piper. El audio suena en este navegador.
//
// Solo hay una lectura a la vez: empezar otra detiene la anterior. Si mientras se prepara
// un audio se pide otro, el primero se descarta.
//
// La voz y la velocidad se guardan en el servidor y valen para todos los equipos. En
// cambio, encenderla y el volumen dependen de cada equipo.
import { pedirAudio } from "./comun.js";

const LARGO_FRAGMENTO = 400;
const ENCENDIDA = "voz-encendida";
const VOLUMEN = "voz-volumen";

/** Divide un texto largo por frases, para empezar a sonar antes y no superar el máximo. */
export function fragmentar(texto, maximo = LARGO_FRAGMENTO) {
  const frases = texto.replace(/[^\S\n]+/g, " ").match(/[^.!?…\n]+(?:[.!?…]+["»)\]]*|\n|$)/g) ?? [];
  const trozos = frases.flatMap((frase) => {
    const partes = [];
    let resto = frase.trim();
    while (resto.length > maximo) {
      const corte = resto.lastIndexOf(" ", maximo);
      partes.push(resto.slice(0, corte > 0 ? corte : maximo));
      resto = resto.slice(corte > 0 ? corte : maximo).trim();
    }
    return resto ? [...partes, resto] : partes;
  });
  const fragmentos = [];
  for (const trozo of trozos) {
    const previo = fragmentos.at(-1);
    if (previo && previo.length + trozo.length < maximo) fragmentos[fragmentos.length - 1] = `${previo} ${trozo}`;
    else fragmentos.push(trozo);
  }
  return fragmentos;
}

export class Voz {
  #contexto = null;
  #volumen = null; // nodo de ganancia
  #fuente = null; // lo que está sonando
  #turno = 0; // aumenta con cada lectura: identifica la vigente
  #terminar = null;
  #sonando = false; // también en pausa

  /**
   * «al» contiene funciones opcionales:
   *   sonar(suena): empieza o termina la lectura · aviso(texto): algo que mostrar
   *   avance(actual, total): fragmento que se está leyendo
   */
  constructor(al = {}) {
    this.al = al;
  }

  get encendida() {
    return localStorage.getItem(ENCENDIDA) !== "no";
  }

  set encendida(si) {
    localStorage.setItem(ENCENDIDA, si ? "si" : "no");
    if (si) this.despertar();
    else this.callar();
  }

  /** De 0 a 1. */
  get volumen() {
    const v = Number(localStorage.getItem(VOLUMEN) ?? 1);
    return v >= 0 && v <= 1 ? v : 1;
  }

  set volumen(v) {
    localStorage.setItem(VOLUMEN, v);
    if (this.#volumen) this.#volumen.gain.value = v; // se nota también en lo que ya suena
  }

  /** Los navegadores solo permiten sonido después de que la persona toque la página. */
  despertar() {
    if (!this.#contexto) {
      this.#contexto = new AudioContext();
      this.#volumen = this.#contexto.createGain();
      this.#volumen.connect(this.#contexto.destination);
    }
    this.#volumen.gain.value = this.volumen;
    return this.#contexto.resume();
  }

  /** Detiene la lectura donde está. «continuar» la reanuda; «callar» la descarta. */
  pausar() {
    return this.#contexto?.suspend();
  }

  continuar() {
    return this.#contexto?.resume();
  }

  get sonando() {
    return this.#sonando;
  }

  callar() {
    this.#sonando = false;
    this.#turno++;
    this.#fuente?.stop();
    this.#fuente = null;
    this.#terminar?.();
    this.al.sonar?.(false);
  }

  /**
   * Lee un texto de cualquier largo. Devuelve true si llegó a sonar.
   *   vigente(): permite descartarlo si, al estar listo, ya no describe lo que se ve
   *   ajustes: { voz, velocidad } para usar otros sin guardarlos
   *   alTerminar(): sonó entero; no se llama si otra lectura lo interrumpe
   */
  async decir(texto, { vigente = () => true, ajustes = {}, alTerminar } = {}) {
    if (!this.encendida) {
      this.al.aviso?.("La voz está apagada.");
      return false;
    }
    if (globalThis.navigator?.userActivation && !navigator.userActivation.hasBeenActive) {
      this.al.aviso?.("Toca la página una vez para permitir el sonido.");
      return false;
    }
    this.callar();
    const turno = this.#turno;
    const fragmentos = fragmentar(texto);
    const preparar = async (i) => {
      const datos = await pedirAudio(fragmentos[i], ajustes);
      await this.despertar();
      return this.#contexto.decodeAudioData(datos);
    };
    let sono = false;
    try {
      let siguiente = fragmentos.length ? preparar(0) : null;
      for (let i = 0; siguiente; i++) {
        const audio = await siguiente;
        if (turno !== this.#turno || (!sono && !vigente())) return sono;
        // El próximo se prepara mientras suena este, para que no haya pausas.
        siguiente = i + 1 < fragmentos.length ? preparar(i + 1) : null;
        siguiente?.catch(() => {}); // si falla, se informa al esperarlo
        this.al.aviso?.("");
        this.al.sonar?.(true);
        this.al.avance?.(i + 1, fragmentos.length);
        this.#sonando = true;
        const terminado = this.#reproducir(audio);
        sono = true;
        if (!siguiente) {
          terminado.then(() => {
            if (turno !== this.#turno) return;
            this.#sonando = false;
            this.al.sonar?.(false);
            alTerminar?.();
          });
          return true; // no hace falta esperar a que acabe
        }
        await terminado;
      }
      return sono;
    } catch (error) {
      if (turno === this.#turno) {
        this.al.aviso?.(error.message);
        this.al.sonar?.(false);
      }
      return sono;
    }
  }

  /** Marca los segundos de una cuenta atrás; «fuerte» suena más agudo y largo, al terminar. */
  pitido(fuerte = false) {
    if (!this.encendida || !this.#contexto) return;
    const c = this.#contexto;
    const [tono, nivel] = [c.createOscillator(), c.createGain()];
    tono.frequency.value = fuerte ? 1320 : 660;
    nivel.gain.value = 0.2;
    tono.connect(nivel).connect(this.#volumen);
    tono.start();
    tono.stop(c.currentTime + (fuerte ? 0.25 : 0.09));
  }

  /** Descarga y prepara un texto, para que pueda sonar sin espera. */
  async preparar(texto) {
    const datos = await pedirAudio(texto);
    await this.despertar();
    return this.#contexto.decodeAudioData(datos);
  }

  /**
   * Dos tonos y, si está preparada, una frase. Suena aunque la lectura esté apagada: solo se
   * usa cuando la persona ha pedido que se la avise.
   */
  alarma(audio) {
    this.callar();
    const c = this.#contexto;
    [0, 0.18].forEach((retraso) => {
      const tono = c.createOscillator();
      const nivel = c.createGain();
      tono.frequency.value = 880;
      nivel.gain.value = 0.35;
      tono.connect(nivel).connect(this.#volumen);
      tono.start(c.currentTime + retraso);
      tono.stop(c.currentTime + retraso + 0.12);
    });
    if (!audio) return;
    const fuente = c.createBufferSource();
    fuente.buffer = audio;
    fuente.connect(this.#volumen);
    fuente.start(c.currentTime + 0.35);
    this.#fuente = fuente;
  }

  #reproducir(audio) {
    return new Promise((terminar) => {
      const fuente = this.#contexto.createBufferSource();
      fuente.buffer = audio;
      fuente.connect(this.#volumen);
      fuente.onended = terminar;
      this.#terminar = terminar;
      this.#fuente = fuente;
      fuente.start();
    });
  }
}
