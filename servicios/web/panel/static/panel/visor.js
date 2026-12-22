// Visor de la cámara: conexión, imagen en vivo, mensajes y botones principales.
// Lo usan todas las páginas que muestran la cámara, a través de estas plantillas:
// partes/visor.html y partes/controles.html
import { Canal } from "./canal.js";
import { borrar } from "./capas.js";
import { $, pedir, preferencias, recordarCasilla } from "./comun.js";

const ESPERA_CAMARA_MS = 10_000;
const AJUSTE_DE_LUZ_MS = 1000; // recién encendida, la cámara aún regula el brillo
const EN_MARCHA = ["activa", "pausada", "iniciando", "reconectando"];

export class Visor {
  estado = null; // último estado recibido del servicio
  anatomia = null; // nombres de los puntos, huesos y límites
  ultimo = null; // datos de la imagen que se está viendo
  bytes = 0; // tamaño del JPEG de esa imagen
  lienzo = $("imagen");
  capas = $("capas");
  #pincel = this.lienzo.getContext("2d");
  #guardada = preferencias().video; // cámara y resolución elegidas
  #mostrados = []; // instantes de las últimas imágenes dibujadas

  /**
   * «al» contiene funciones opcionales:
   *   conectar(): se abrió la conexión · fotograma(): hay una imagen nueva · estado(): cambió el estado
   *   anatomia(anatomia) · borrar(): ya no hay imagen · espejo(): se activó o desactivó
   */
  constructor(al) {
    this.al = al;
    this.canal = new Canal(`ws://${location.host}/ws`, {
      conectar: () => {
        this.avisar("");
        al.conectar?.();
      },
      aviso: (texto) => this.avisar(texto),
      fotograma: (mensaje) => this.#dibujar(mensaje),
      anatomia: (anatomia) => {
        this.anatomia = anatomia;
        al.anatomia?.(anatomia);
      },
      estado: (nuevo) => {
        this.estado = nuevo;
        if (["detenida", "error"].includes(nuevo.camara.estado)) this.#borrar();
        this.#actualizar();
      },
      desconectar: () => {
        this.estado = null;
        this.#borrar();
        this.#actualizar();
      },
    });
    this.#prepararBotones();
  }

  get enMarcha() {
    return EN_MARCHA.includes(this.estado?.camara.estado);
  }

  /** Por orden de aparición: el identificador se conserva mientras se sigue la mano. */
  get manos() {
    return [...(this.ultimo?.manos ?? [])].sort((a, b) => a.id - b.id);
  }

  /** Rostro de la imagen que se está viendo, o null. */
  get cara() {
    return this.ultimo?.rostro ?? null;
  }

  /** Pide analizar el rostro mientras esta página esté abierta. */
  analizarCara(si) {
    this.enviar({ orden: "rostro", activo: si });
  }

  get espejo() {
    return $("espejo").checked;
  }

  get fps() {
    const ahora = performance.now();
    const m = (this.#mostrados = this.#mostrados.filter((t) => ahora - t < 2000));
    return m.length < 2 ? 0 : ((m.length - 1) * 1000) / (m.at(-1) - m[0]);
  }

  enviar(mensaje) {
    this.canal.enviar(mensaje);
  }

  avisar(texto) {
    $("aviso").textContent = texto;
    $("aviso").hidden = !texto;
  }

  /** Sin argumentos usa la última cámara y resolución elegidas. */
  iniciar(seleccion) {
    if (seleccion) this.recordar(seleccion);
    this.enviar({ orden: "iniciar", ...(seleccion ?? this.preferida()) });
  }

  /** Enciende la cámara, o la reanuda, y espera a que haya imágenes analizadas. */
  async encender(alEsperar = () => {}) {
    const pausa = (ms) => new Promise((listo) => setTimeout(listo, ms));
    const lista = () => this.estado?.camara.estado === "activa" && this.ultimo?.manos;
    if (lista()) return;
    const estaba = this.estado?.camara.estado;
    alEsperar();
    if (estaba === "pausada") this.enviar({ orden: "reanudar" });
    else if (!this.enMarcha) this.iniciar();
    for (const inicio = performance.now(); !lista(); await pausa(100)) {
      const ahora = this.estado?.camara;
      if (ahora?.estado === "error" && performance.now() - inicio > 1000) throw new Error(ahora.mensaje);
      if (performance.now() - inicio > ESPERA_CAMARA_MS) throw new Error("La cámara no respondió. Vuelve a intentarlo.");
    }
    if (estaba !== "pausada") await pausa(AJUSTE_DE_LUZ_MS);
  }

  /** Se guarda en el servidor: vale para todos los equipos. */
  recordar(seleccion) {
    if (JSON.stringify(seleccion) === JSON.stringify(this.#guardada)) return;
    this.#guardada = seleccion;
    pedir("POST", "/api/preferencias/video", seleccion).catch((error) => this.avisar(error.message));
  }

  /** Convierte un toque en coordenadas de la imagen, descontando los bordes laterales. */
  posicion(evento) {
    const { capas } = this;
    const caja = capas.getBoundingClientRect();
    const escala = Math.max(capas.width / caja.width, capas.height / caja.height);
    return [
      (evento.clientX - caja.left - caja.width / 2) * escala + capas.width / 2,
      (evento.clientY - caja.top - caja.height / 2) * escala + capas.height / 2,
    ];
  }

  /** La última elegida, si sigue existiendo; si no, 720p. */
  preferida() {
    const { camaras } = this.estado;
    const existe = (s) =>
      camaras.some((c) => c.ruta === s?.camara && c.modos.some((m) => m.ancho === s.ancho && m.alto === s.alto));
    if (existe(this.#guardada)) return this.#guardada;
    const [{ ruta, modos }] = camaras;
    const { ancho, alto } = modos.find((m) => m.ancho === 1280 && m.alto === 720) ?? modos[0];
    return { camara: ruta, ancho, alto };
  }

  async #dibujar({ datos, jpeg }) {
    let imagen;
    try {
      imagen = await createImageBitmap(new Blob([jpeg], { type: "image/jpeg" }));
    } catch {
      return this.enviar({ mostrado: datos.id }); // JPEG dañado: se omite y se pide otro
    }
    // Mientras se descomprimía, el usuario pudo detener la cámara.
    if (this.estado?.camara.estado !== "detenida") {
      if (this.lienzo.width !== datos.ancho || this.lienzo.height !== datos.alto) {
        this.lienzo.width = datos.ancho;
        this.lienzo.height = datos.alto;
      }
      this.#pincel.drawImage(imagen, 0, 0);
      this.ultimo = datos;
      this.bytes = jpeg.length;
      this.al.fotograma?.();
      this.#mostrados.push(performance.now());
    }
    imagen.close();
    this.enviar({ mostrado: datos.id });
  }

  #borrar() {
    borrar(this.lienzo);
    borrar(this.capas);
    this.ultimo = null;
    this.#mostrados = [];
    this.al.borrar?.();
  }

  #mensaje() {
    const { estado } = this;
    if (!estado) return "Sin conexión con el servicio de visión. Reintentando…";
    if (!estado.camaras.length) return "No se encontró ninguna cámara compatible.";
    const { estado: camara, mensaje } = estado.camara;
    if (camara === "activa" && estado.proteccion.nivel === "pausa") {
      return "En pausa para proteger el equipo: la CPU está demasiado caliente.";
    }
    return {
      detenida: "Cámara apagada",
      iniciando: "Encendiendo la cámara…",
      activa: "",
      pausada: "En pausa",
      reconectando: `${mensaje} Reintentando…`,
      error: mensaje,
    }[camara];
  }

  #actualizar() {
    const mensaje = this.#mensaje();
    $("visor-mensaje").textContent = mensaje;
    $("visor-mensaje").hidden = !mensaje;
    const camara = this.estado?.camara.estado;
    $("iniciar").disabled = !this.estado?.camaras.length || this.enMarcha;
    $("pausar").disabled = !["activa", "pausada"].includes(camara);
    $("pausar").textContent = camara === "pausada" ? "Reanudar" : "Pausar";
    $("detener").disabled = !this.enMarcha;
    this.al.estado?.();
  }

  #prepararBotones() {
    const alPulsar = (id, accion) =>
      $(id).addEventListener("click", () => {
        this.avisar("");
        accion();
      });
    alPulsar("iniciar", () => this.iniciar());
    alPulsar("detener", () => this.enviar({ orden: "detener" }));
    alPulsar("pausar", () =>
      this.enviar({ orden: this.estado.camara.estado === "pausada" ? "reanudar" : "pausar" }),
    );
    recordarCasilla($("espejo"), "espejo", true, () => this.al.espejo?.());
  }
}

