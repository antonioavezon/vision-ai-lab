// Piezas que comparten las dos páginas experimentales: cámara propia, resultados y dibujo.
import { $, numero, pedir } from "../comun.js";
import { Visor } from "../visor.js";

const REINTENTO_MS = 2000;
const VIGENCIA_MS = 1500; // un resultado más viejo ya no corresponde a lo que se ve
const RESOLUCION = "exp-resolucion";
const TINTA = "#101616";

/** Color y texto de cada estado. El color nunca va solo. */
export const ESTADOS = {
  conocido: { color: "#5fd38a", texto: "Conocido", tono: "verde" },
  "identidad ambigua": { color: "#ffb454", texto: "Identidad ambigua", tono: "naranja" },
  "sin coincidencia": { color: "#ff7b72", texto: "Sin coincidencia", tono: "rojo" },
  "calidad insuficiente": { color: "#c3cac8", texto: "Calidad insuficiente", tono: "gris" },
  analizando: { color: "#5ad1ff", texto: "Analizando", tono: "azul" },
  detectado: { color: "#5ad1ff", texto: "Detectado", tono: "azul" },
  "sin referencias": { color: "#5ad1ff", texto: "Nadie registrado", tono: "azul" },
};
export const tituloDe = (r) => (r.alias ? r.alias : ESTADOS[r.estado].texto);

export const api = (metodo, ruta, datos) => pedir(metodo, `/api/experimental/${ruta}`, datos);

/** Resultados del módulo experimental. Mientras está abierta, el módulo trabaja. */
export class Resultados {
  #ws = null;
  #visible = true;
  #cerrado = false; // a propósito: no se reabre

  constructor(al) {
    this.al = al;
    this.#conectar();
    addEventListener("pagehide", () => this.#ocultar());
    addEventListener("pageshow", ({ persisted }) => {
      if (!persisted || this.#cerrado) return;
      this.#visible = true;
      this.#conectar();
    });
  }

  #ocultar() {
    this.#visible = false;
    this.#ws.close();
  }

  cerrar() {
    this.#cerrado = true;
    this.#ocultar();
  }

  #conectar() {
    const ws = (this.#ws = new WebSocket(`ws://${location.host}/ws/experimental`));
    ws.onmessage = ({ data }) => {
      const mensaje = JSON.parse(data);
      this.al[mensaje.tipo]?.(mensaje);
    };
    ws.onclose = () => {
      if (this.#visible) setTimeout(() => this.#conectar(), REINTENTO_MS);
    };
  }
}

/** Visor con los rostros dibujados encima. «al»: resultado(r), estado(e), camara(). */
export class VisorRostros {
  resultado = null; // el último análisis
  estado = null; // ajustes, ritmo, galería y ensayos
  elegido = null; // id del rostro seleccionado
  #recibido = 0;

  constructor(al) {
    this.al = al;
    this.visor = new Visor({
      fotograma: () => this.dibujar(),
      estado: () => {
        this.#mostrarResoluciones();
        al.camara?.();
      },
      borrar: () => {
        this.resultado = null;
        al.resultado?.(null);
      },
      espejo: () => this.#aplicarEspejo(),
    });
    // La resolución de aquí no debe cambiar la que el usuario eligió para el resto.
    const habitual = this.visor.preferida.bind(this.visor);
    this.visor.preferida = () => {
      const { camara } = habitual();
      const [ancho, alto] = $("exp-resolucion").value.split("x").map(Number);
      return { camara, ancho, alto };
    };
    $("exp-resolucion").addEventListener("change", () => {
      localStorage.setItem(RESOLUCION, $("exp-resolucion").value);
      if (this.visor.enMarcha) this.visor.enviar({ orden: "iniciar", ...this.visor.preferida() });
    });
    this.#aplicarEspejo();
    this.canal = new Resultados({
      resultado: (r) => {
        this.resultado = r;
        this.#recibido = performance.now();
        this.dibujar();
        al.resultado?.(r);
      },
      estado: (e) => {
        this.estado = e;
        $("exp-error").textContent = e.error;
        $("exp-error").hidden = !e.error;
        al.estado?.(e);
      },
    });
  }

  get vigente() {
    return this.resultado && performance.now() - this.#recibido < VIGENCIA_MS ? this.resultado : null;
  }

  #mostrarResoluciones() {
    const camara = this.visor.estado?.camaras[0];
    if (!camara || $("exp-resolucion").options.length) return;
    const modos = camara.modos.filter((m) => m.ancho >= 640);
    $("exp-resolucion").append(...modos.map((m) => new Option(`${m.ancho} × ${m.alto}`, `${m.ancho}x${m.alto}`)));
    const guardada = localStorage.getItem(RESOLUCION);
    const mayor = modos.reduce((a, b) => (b.ancho * b.alto > a.ancho * a.alto ? b : a));
    $("exp-resolucion").value = guardada ?? `${mayor.ancho}x${mayor.alto}`;
    if ($("exp-resolucion").selectedIndex < 0) $("exp-resolucion").selectedIndex = 0;
  }

  #aplicarEspejo() {
    this.visor.lienzo.classList.toggle("espejado", this.visor.espejo);
    this.dibujar();
  }

  /** Enciende la cámara y espera a que haya resultados. */
  async encender() {
    const { visor } = this;
    if (visor.estado?.camara.estado === "pausada") visor.enviar({ orden: "reanudar" });
    else if (!visor.enMarcha) visor.iniciar();
    for (const fin = performance.now() + 12_000; !(visor.estado?.camara.estado === "activa" && this.vigente); ) {
      if (performance.now() > fin) throw new Error(this.estado?.error || "La cámara no respondió. Vuelve a intentarlo.");
      await new Promise((f) => setTimeout(f, 100));
    }
  }

  dibujar() {
    const { capas, espejo, ultimo } = this.visor;
    const datos = this.vigente;
    const p = capas.getContext("2d");
    if (!ultimo) return;
    if (capas.width !== ultimo.ancho || capas.height !== ultimo.alto) {
      capas.width = ultimo.ancho;
      capas.height = ultimo.alto;
    }
    p.clearRect(0, 0, capas.width, capas.height);
    if (!datos) return;
    const e = capas.width / 1280;
    // Se reflejan las coordenadas y no el lienzo, para que los textos no salgan al revés.
    const enX = (x) => (espejo ? capas.width - x : x);
    for (const r of datos.rostros) {
      const { color } = ESTADOS[r.estado];
      const x = espejo ? enX(r.x + r.ancho) : r.x;
      p.strokeStyle = color;
      p.lineWidth = (r.id === this.elegido ? 6 : 3) * e;
      p.strokeRect(x, r.y, r.ancho, r.alto);
      const lineas = [`${r.nombre} · ${tituloDe(r)}`];
      if ($("ver-medidas")?.checked) lineas.push(`${numero(r.ancho)} × ${numero(r.alto)} px`);
      if ($("ver-calidad")?.checked && r.calidad) lineas.push(r.calidad.motivos[0] ?? "Buena calidad");
      if ($("ver-puntos")?.checked) {
        p.fillStyle = color;
        for (const [px, py] of r.puntos) {
          p.beginPath();
          p.arc(enX(px), py, 3 * e, 0, 2 * Math.PI);
          p.fill();
        }
      }
      p.font = `600 ${17 * e}px system-ui, sans-serif`;
      p.textBaseline = "middle";
      const alto = 25 * e;
      const w = Math.max(...lineas.map((l) => p.measureText(l).width)) + 14 * e;
      const tx = Math.min(Math.max(x, 0), capas.width - w);
      // Encima del rostro si cabe; si no, debajo.
      const arriba = r.y - lineas.length * alto - 4 * e;
      const ty = arriba >= 0 ? arriba : Math.min(r.y + r.alto + 4 * e, capas.height - lineas.length * alto);
      p.fillStyle = color;
      p.fillRect(tx, ty, w, lineas.length * alto);
      p.fillStyle = TINTA;
      lineas.forEach((l, i) => p.fillText(l, tx + 7 * e, ty + (i + 0.5) * alto));
    }
  }
}

/** Lista de medidas: [[texto, valor], …]. */
export function mostrarMedidas(dl, pares) {
  dl.replaceChildren(
    ...pares.map(([texto, valor]) => {
      const div = document.createElement("div");
      div.append(
        Object.assign(document.createElement("dt"), { textContent: texto }),
        Object.assign(document.createElement("dd"), { textContent: valor }),
      );
      return div;
    }),
  );
}
