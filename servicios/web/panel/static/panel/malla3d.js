// El rostro en seis vistas: de la imagen a una superficie que se puede girar.
//
// Los puntos son los que entrega la red. Los triángulos no llegan hechos: se deducen de las
// uniones de la malla, y son tres puntos unidos entre sí.
import { COLOR_ZONA } from "./capas.js";
import { numero } from "./comun.js";

const LADO = 640;
const MARGEN = 1.35; // la malla necesita sitio alrededor de la cara
const [OJO_D, OJO_I, NARIZ, BOCA_D, BOCA_I] = [468, 473, 1, 61, 291];
const VISTAS = [
  ["original", "Original"],
  ["puntos", "Puntos"],
  ["figuras", "Figuras"],
  ["malla", "Malla"],
  ["sola", "Solo la malla"],
  ["volumen", "En 3D"],
];
const NOTAS = {
  original: "Lo que ve la cámara: solo colores. Aquí todavía no hay ninguna cara para la máquina.",
  puntos: "Los 478 puntos que sitúa la red. Cada uno es siempre el mismo lugar de la cara.",
  figuras: "Al unir unos pocos aparecen figuras que se pueden medir: el triángulo de los ojos y la nariz, y la línea de la boca.",
  malla: "Uniendo cada punto con sus vecinos se cubre la cara de triángulos. Sonríe o abre la boca y verás cómo se estiran.",
  sola: "La misma malla sin la foto. La red que lee tus gestos trabaja así: con posiciones, sin colores.",
  volumen: "Cada punto tiene también profundidad. Arrastra para girarla; más claro es más cerca. Es una estimación hecha con una sola cámara.",
};
const crear = (etiqueta, propiedades) => Object.assign(document.createElement(etiqueta), propiedades);

/** Tríos de puntos unidos entre sí. */
export function triangulos(uniones) {
  const vecinos = new Map();
  const de = (id) => vecinos.get(id) ?? vecinos.set(id, new Set()).get(id);
  for (const [a, b] of uniones) {
    de(a).add(b);
    de(b).add(a);
  }
  return uniones.flatMap(([a, b]) => [...de(a)].filter((c) => c > a && c > b && de(b).has(c)).map((c) => [a, b, c]));
}

export class VistaMalla {
  #vista = "malla";
  #giro = [0.5, 0.1]; // horizontal y vertical, en radianes
  #triangulos = [];
  #dibujada = 0;

  constructor(caja, visor) {
    this.visor = visor;
    const grupo = crear("div", { className: "fichas" });
    grupo.role = "group";
    grupo.ariaLabel = "Vista del rostro";
    this.botones = VISTAS.map(([clave, texto]) => {
      const boton = crear("button", { type: "button", textContent: texto });
      boton.addEventListener("click", () => {
        this.#vista = clave;
        this.#elegir();
      });
      grupo.append(boton);
      return [clave, boton];
    });
    this.lienzo = crear("canvas", { width: LADO, height: LADO, className: "malla3d" });
    this.lienzo.role = "img";
    this.nota = crear("p", { className: "nota" });
    this.construir = crear("input", { type: "range", min: 0, max: 100, value: 100 });
    this.cuantos = crear("output");
    this.girar = crear("input", { type: "range", min: -90, max: 90, value: 29 });
    const deslizador = (texto, entrada, salida) => {
      const div = crear("div", { className: "deslizador" });
      const etiqueta = crear("label", { textContent: `${texto} ` });
      etiqueta.append(...(salida ? [salida] : []), entrada);
      div.append(etiqueta);
      return div;
    };
    this.bloqueConstruir = deslizador("Triángulos:", this.construir, this.cuantos);
    this.bloqueGirar = deslizador("Girar", this.girar);
    this.construir.addEventListener("input", () => this.pintar(true));
    this.girar.addEventListener("input", () => {
      this.#giro[0] = (this.girar.valueAsNumber * Math.PI) / 180;
      this.pintar(true);
    });
    this.lienzo.addEventListener("pointermove", (e) => {
      if (this.#vista !== "volumen" || !e.buttons) return;
      this.#giro[0] = Math.max(-1.57, Math.min(1.57, this.#giro[0] + e.movementX / 120));
      this.#giro[1] = Math.max(-1, Math.min(1, this.#giro[1] + e.movementY / 160));
      this.girar.value = (this.#giro[0] * 180) / Math.PI;
      this.pintar(true);
    });
    caja.append(grupo, this.lienzo, this.nota, this.bloqueConstruir, this.bloqueGirar);
    this.#elegir();
  }

  #elegir() {
    for (const [clave, boton] of this.botones) boton.setAttribute("aria-pressed", clave === this.#vista);
    this.nota.textContent = NOTAS[this.#vista];
    this.lienzo.ariaLabel = `Tu rostro: ${VISTAS.find(([c]) => c === this.#vista)[1]}`;
    this.lienzo.classList.toggle("girable", this.#vista === "volumen");
    this.bloqueConstruir.hidden = !["malla", "sola", "volumen"].includes(this.#vista);
    this.bloqueGirar.hidden = this.#vista !== "volumen";
    this.pintar(true);
  }

  /** Se llama con cada imagen; solo trabaja si está a la vista. */
  pintar(yaMismo = false) {
    const { cara, anatomia, ultimo, espejo } = this.visor;
    const ahora = performance.now();
    if (!cara || !anatomia || !this.lienzo.offsetParent || (!yaMismo && ahora - this.#dibujada < 40)) return;
    this.#dibujada = ahora;
    if (!this.#triangulos.length) this.#triangulos = triangulos(anatomia.rostro.malla);
    const p = this.lienzo.getContext("2d");
    const { ancho, alto } = ultimo;
    const { x0, y0, x1, y1 } = cara.recuadro;
    const lado = Math.max((x1 - x0) * ancho, (y1 - y0) * alto) * MARGEN;
    const [cx, cy] = [((x0 + x1) / 2) * ancho, ((y0 + y1) / 2) * alto];
    const e = LADO / lado;
    const s = espejo ? -1 : 1;
    // Centrados en la cara, en píxeles de este lienzo.
    let q = cara.puntos.map(([x, y, z]) => [s * (x * ancho - cx) * e, (y * alto - cy) * e, z * ancho * e]);
    if (this.#vista === "volumen") {
      const [[cg, sg], [ci, si]] = this.#giro.map((g) => [Math.cos(g), Math.sin(g)]);
      q = q.map(([x, y, z]) => {
        const [x2, z2] = [x * cg - z * sg, x * sg + z * cg];
        return [x2, y * ci - z2 * si, y * si + z2 * ci];
      });
    }
    const en = (id) => [q[id][0] + LADO / 2, q[id][1] + LADO / 2];
    const trazar = (ids, cerrar = false) => {
      p.beginPath();
      ids.forEach((id, i) => (i ? p.lineTo(...en(id)) : p.moveTo(...en(id))));
      if (cerrar) p.closePath();
    };

    p.fillStyle = "#0b0f0f";
    p.fillRect(0, 0, LADO, LADO);
    const conFoto = !["sola", "volumen"].includes(this.#vista);
    if (conFoto) {
      p.save();
      if (espejo) p.setTransform(-1, 0, 0, 1, LADO, 0);
      p.drawImage(this.visor.lienzo, cx - lado / 2, cy - lado / 2, lado, lado, 0, 0, LADO, LADO);
      p.restore();
    }
    p.lineJoin = "round";
    if (this.#vista === "puntos") {
      p.fillStyle = "#c4f1be";
      for (let id = 0; id < q.length; id++) {
        const [x, y] = en(id);
        p.fillRect(x - 2, y - 2, 4, 4);
      }
    } else if (this.#vista === "figuras") {
      p.lineWidth = 3;
      for (const [zona, cadenas] of Object.entries(anatomia.rostro.rasgos)) {
        p.strokeStyle = COLOR_ZONA[zona];
        for (const cadena of cadenas) {
          trazar(cadena);
          p.stroke();
        }
      }
      trazar([OJO_D, OJO_I, NARIZ], true);
      p.fillStyle = "rgb(255 255 255 / .25)";
      p.fill();
      p.strokeStyle = "#fff";
      p.lineWidth = 4;
      p.stroke();
      trazar([BOCA_D, BOCA_I]);
      p.stroke();
    } else if (this.#vista !== "original") this.#pintarTriangulos(p, q, trazar);
  }

  #pintarTriangulos(p, q, trazar) {
    const total = this.#triangulos.length;
    const cuantos = Math.round((total * this.construir.valueAsNumber) / 100);
    this.cuantos.textContent = `${numero(cuantos)} de ${numero(total)}`;
    const visibles = this.#triangulos.slice(0, cuantos);
    if (this.#vista !== "volumen") {
      p.strokeStyle = this.#vista === "sola" ? "#8fe0b0" : "rgb(196 241 190 / .8)";
      p.lineWidth = 1.2;
      for (const t of visibles) {
        trazar(t, true);
        p.stroke();
      }
      return;
    }
    // De atrás hacia delante, para que lo cercano tape lo lejano.
    const fondo = ([a, b, c]) => q[a][2] + q[b][2] + q[c][2];
    const zs = q.map((v) => v[2]);
    const [cerca, lejos] = [Math.min(...zs), Math.max(...zs)];
    p.strokeStyle = "rgb(11 15 15 / .6)";
    p.lineWidth = 1;
    for (const { t, z } of visibles.map((t) => ({ t, z: fondo(t) })).sort((a, b) => b.z - a.z)) {
      const claro = 78 - (50 * (z / 3 - cerca)) / (lejos - cerca || 1);
      trazar(t, true);
      p.fillStyle = `hsl(165 32% ${claro}%)`;
      p.fill();
      p.stroke();
    }
  }
}
