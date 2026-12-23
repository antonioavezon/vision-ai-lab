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

/** PNG en base64 → imagen. */
export const imagenDe = (base64) =>
  createImageBitmap(new Blob([Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))], { type: "image/png" }));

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

  constructor(al, { flechas = false } = {}) {
    this.al = al;
    this.flechas = flechas; // señala a cada persona con su nombre, sin recuadros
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
    if (this.flechas) return this.#dibujarNombres(p, datos.rostros, enX, e);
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

  /** Un óvalo en la cara y una flecha desde el nombre: ◯ ← ANTONIO */
  #dibujarNombres(p, rostros, enX, e) {
    const { width: ancho, height: alto } = p.canvas;
    const ocupadas = rostros.map((r) => ({ x: enX(r.x + r.ancho / 2) - r.ancho / 2, y: r.y, w: r.ancho, h: r.alto }));
    // Primero los nombres: si falta sitio, que falte para los demás.
    for (const r of rostros.toSorted((a, b) => (b.estado === "conocido") - (a.estado === "conocido"))) {
      const { color } = ESTADOS[r.estado];
      const conocido = r.estado === "conocido";
      const [cx, cy] = [enX(r.x + r.ancho / 2), r.y + r.alto / 2];
      const [rx, ry] = [r.ancho * 0.62, r.alto * 0.62];
      p.lineCap = p.lineJoin = "round";
      const trazar = (dibujar, grosor) => {
        for (const [tinta, w] of [[TINTA, grosor + 3], [color, grosor]]) {
          p.strokeStyle = tinta;
          p.lineWidth = w * e;
          p.beginPath();
          dibujar();
          p.stroke();
        }
      };
      trazar(() => p.ellipse(cx, cy, rx, ry, 0, 0, 2 * Math.PI), conocido ? 6 : 3);
      const texto = conocido ? r.alias.toLocaleUpperCase("es") : r.estado === "sin coincidencia" || r.estado === "sin referencias" ? "¿Quién eres?" : "…";
      const cuerpo = (conocido ? 40 : 24) * e;
      p.font = `700 ${cuerpo}px system-ui, sans-serif`;
      p.textBaseline = "middle";
      const [w, h] = [p.measureText(texto).width + cuerpo * 0.8, cuerpo * 1.5];
      // El primer sitio libre: a un lado, al otro, encima o debajo. Nunca sobre otra cara.
      const flecha = 70 * e;
      const sitios = [
        [cx + rx + flecha, cy - h / 2, 1, 0],
        [cx - rx - flecha - w, cy - h / 2, -1, 0],
        [cx - w / 2, cy - ry - flecha - h, 0, -1],
        [cx - w / 2, cy + ry + flecha, 0, 1],
      ];
      const libre = ([x, y]) =>
        x >= 0 && y >= 0 && x + w <= ancho && y + h <= alto && !ocupadas.some((o) => x < o.x + o.w && o.x < x + w && y < o.y + o.h && o.y < y + h);
      const [tx, ty, dx, dy] = sitios.find(libre) ?? [Math.min(Math.max(cx - w / 2, 0), ancho - w), Math.min(cy + ry, alto - h), 0, 0];
      ocupadas.push({ x: tx, y: ty, w, h });
      if (dx || dy) {
        const punta = [cx + dx * (rx + 8 * e), cy + dy * (ry + 8 * e)];
        const cola = [tx + w / 2 - (dx * w) / 2, ty + h / 2 - (dy * h) / 2];
        const ala = 18 * e;
        // Las alas de la flecha se abren hacia la cola, a ambos lados de su dirección.
        const lado = (s) => [punta[0] + dx * ala + dy * s * ala * 0.7, punta[1] + dy * ala + dx * s * ala * 0.7];
        trazar(() => {
          p.moveTo(...cola);
          p.lineTo(...punta);
          p.moveTo(...lado(1));
          p.lineTo(...punta);
          p.lineTo(...lado(-1));
        }, 5);
      }
      p.fillStyle = color;
      p.beginPath();
      p.roundRect(tx, ty, w, h, 8 * e);
      p.fill();
      p.fillStyle = TINTA;
      p.fillText(texto, tx + cuerpo * 0.4, ty + h / 2);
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
