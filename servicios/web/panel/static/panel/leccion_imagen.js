// Etapas 1 y 2: qué es una imagen. Lupa, últimas imágenes, un píxel y sus vecinos, y qué se pierde
// al reducir. Todo se lee de la imagen que ya se está viendo y vive solo en esta página.
import { $, numero } from "./comun.js";
import { Retos } from "./retos.js";

const AUMENTOS = [1, 2, 4, 8, 16, 24, 40];
const ANCHOS = [1280, 640, 320, 192, 128, 64, 32];
const VECINOS = 8;
const IMAGENES = 6;
const ENTRE_IMAGENES_MS = 120; // con las 30 por segundo no se distinguiría el movimiento
const CANALES = [["Rojo", "#e5484d"], ["Verde", "#30a46c"], ["Azul", "#3e63dd"]];
const MOVIMIENTO = 18; // diferencia media entre dos imágenes, de 0 a 255
const crear = (etiqueta, propiedades) => Object.assign(document.createElement(etiqueta), propiedades);

/** Diferencia media entre dos imágenes del mismo tamaño, de 0 a 255. */
export function diferencia(a, b) {
  let suma = 0;
  for (let i = 0; i < a.length; i += 4) suma += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
  return suma / ((a.length / 4) * 3);
}

/** Zona de «ancho» × «alto» centrada en un punto, sin salirse de la imagen. */
export function zonaAlrededor([x, y], ancho, alto, imagen) {
  const [w, h] = [Math.min(ancho, imagen.ancho), Math.min(alto, imagen.alto)];
  const dentro = (v, tamano, total) => Math.max(0, Math.min(total - tamano, Math.round(v - tamano / 2)));
  return { x: dentro(x, w, imagen.ancho), y: dentro(y, h, imagen.alto), ancho: w, alto: h };
}

export class LeccionImagen {
  #punto = null; // en píxeles de la imagen original; null es el centro
  #canal = 0;
  #tira = [];
  #anotada = 0;
  #movimiento = 0;
  #lector = document.createElement("canvas").getContext("2d", { willReadFrequently: true });

  /** «alMover» se llama al elegir otro punto, para redibujar la marca. */
  constructor(visor, alMover) {
    this.visor = visor;
    this.alMover = alMover;
    this.etapa = null;
    for (const id of ["lupa-aumento", "red-ancho"]) $(id).addEventListener("input", () => (this.pintar(), alMover()));
    this.botones = CANALES.map(([texto, color], i) => {
      const boton = crear("button", { type: "button", textContent: texto });
      boton.style.setProperty("--dedo", color);
      boton.addEventListener("click", () => {
        this.#canal = i;
        this.pintar();
      });
      $("canales").append(boton);
      return boton;
    });
    for (let f = 0; f < VECINOS; f++) {
      const fila = crear("tr");
      for (let c = 0; c < VECINOS; c++) {
        const celda = crear("td");
        celda.addEventListener("click", () => this.elegir([this.#esquina[0] + c, this.#esquina[1] + f]));
        fila.append(celda);
      }
      $("vecinos").append(fila);
    }
    // Con el teclado: las flechas mueven el píxel elegido.
    const pasos = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    $("vecinos").parentElement.addEventListener("keydown", (e) => {
      if (!pasos[e.key] || !this.#imagen) return;
      e.preventDefault();
      const [x, y] = this.#centro;
      this.elegir([x + pasos[e.key][0], y + pasos[e.key][1]]);
    });
    this.retos = {
      1: new Retos($("retos-1"), [
        ["Amplía hasta distinguir los cuadrados.", (d) => d.aumento >= 16],
        ["Mueve la mano deprisa delante de la cámara.", (d) => d.movimiento > MOVIMIENTO],
        ["Elige otra zona tocando la imagen.", () => this.#punto !== null],
      ]),
      2: new Retos($("retos-2"), [
        ["Encuentra un píxel muy rojo.", ({ r, g, b }) => r > 130 && r > 1.8 * Math.max(g, b)],
        ["Encuentra uno casi negro.", ({ r, g, b }) => Math.max(r, g, b) < 30],
        ["Baja la resolución hasta que no reconozcas lo que hay.", (d) => d.reducida <= 64],
      ]),
    };
  }

  #esquina = [0, 0];

  get #imagen() {
    return this.visor.ultimo;
  }

  get #centro() {
    const { ancho, alto } = this.#imagen;
    const [x, y] = this.#punto ?? [ancho / 2, alto / 2];
    return [Math.min(Math.max(Math.floor(x), 0), ancho - 1), Math.min(Math.max(Math.floor(y), 0), alto - 1)];
  }

  /** Lo que hay que marcar sobre la imagen: la zona que se amplía. */
  get zona() {
    if (!this.#imagen) return null;
    if (this.etapa === 2) return { ...this.#zonaReducida(), pixel: this.#centro };
    const aumento = AUMENTOS[$("lupa-aumento").valueAsNumber];
    return zonaAlrededor(this.#centro, this.#imagen.ancho / aumento, this.#imagen.alto / aumento, this.#imagen);
  }

  #zonaReducida() {
    const { ancho, alto } = this.#imagen;
    return zonaAlrededor(this.#centro, Math.round(ancho / 3), Math.round(alto / 3), this.#imagen);
  }

  elegir(punto) {
    this.#punto = punto;
    this.pintar();
    this.alMover();
  }

  /** Con cada imagen nueva. Guarda una copia pequeña para la tira, y solo mientras se mira. */
  fotograma() {
    if (this.etapa !== 1) return;
    const ahora = performance.now();
    if (ahora - this.#anotada < ENTRE_IMAGENES_MS) return;
    this.#anotada = ahora;
    const { ancho, alto } = this.#imagen;
    const copia = crear("canvas", { width: 160, height: Math.round((160 * alto) / ancho) });
    const p = copia.getContext("2d", { willReadFrequently: true });
    p.drawImage(this.visor.lienzo, 0, 0, copia.width, copia.height);
    const datos = p.getImageData(0, 0, copia.width, copia.height).data;
    const previa = this.#tira.at(-1);
    this.#movimiento = previa?.datos.length === datos.length ? diferencia(previa.datos, datos) : 0;
    this.#tira = [...this.#tira, { copia, datos, t: ahora }].slice(-IMAGENES);
  }

  entrar(etapa) {
    this.etapa = etapa;
    if (etapa !== 1) this.#tira = [];
    this.pintar();
  }

  pintar() {
    if (![1, 2].includes(this.etapa)) return;
    if (!this.#imagen) {
      this.#tira = [];
      $("tira").replaceChildren();
      for (const id of ["lupa", "red-antes", "red-despues"]) $(id).getContext("2d").clearRect(0, 0, $(id).width, $(id).height);
      $("lupa-texto").textContent = $("e2-pixel").textContent = "Enciende la cámara para ver tus propios píxeles.";
      return;
    }
    if (this.etapa === 1) this.#pintarCaptura();
    else this.#pintarPixel();
  }

  #pintarCaptura() {
    const aumento = AUMENTOS[$("lupa-aumento").valueAsNumber];
    const z = this.zona;
    const lupa = $("lupa");
    const p = lupa.getContext("2d");
    p.imageSmoothingEnabled = false; // cada píxel, un cuadrado
    p.drawImage(this.visor.lienzo, z.x, z.y, z.ancho, z.alto, 0, 0, lupa.width, lupa.height);
    $("lupa-valor").textContent = $("lupa-aumento").ariaValueText = `×${aumento}`;
    $("lupa-texto").textContent = `${numero(z.ancho)} × ${numero(z.alto)} píxeles: ${numero(z.ancho * z.alto)} cuadraditos, cada uno de un solo color.`;
    const { ancho, alto } = this.#imagen;
    $("e1-sin").textContent = `${numero((ancho * alto * 3) / 2 ** 20, 1)} MiB, ${numero((ancho * alto * 3) / this.visor.bytes)} veces más`;
    const ahora = this.#tira.at(-1)?.t;
    $("tira").replaceChildren(
      ...this.#tira.map(({ copia, t }) => {
        const li = crear("li");
        li.append(copia, crear("span", { textContent: t === ahora ? "ahora" : `−${numero((ahora - t) / 1000, 2)} s` }));
        return li;
      }),
    );
    this.retos[1].actualizar({ aumento, movimiento: this.#movimiento });
  }

  #leer(x, y, ancho, alto) {
    const { canvas } = this.#lector;
    if (canvas.width !== ancho || canvas.height !== alto) Object.assign(canvas, { width: ancho, height: alto });
    this.#lector.drawImage(this.visor.lienzo, x, y, ancho, alto, 0, 0, ancho, alto);
    return this.#lector.getImageData(0, 0, ancho, alto).data;
  }

  #pintarPixel() {
    const [px, py] = this.#centro;
    const z = zonaAlrededor([px + 0.5, py + 0.5], VECINOS, VECINOS, this.#imagen);
    this.#esquina = [z.x, z.y];
    const datos = this.#leer(z.x, z.y, VECINOS, VECINOS);
    const en = (c, f) => datos.subarray((f * VECINOS + c) * 4, (f * VECINOS + c) * 4 + 3);
    const elegido = [px - z.x, py - z.y];
    const [r, g, b] = en(...elegido);
    $("pixel-color").style.background = `rgb(${r} ${g} ${b})`;
    $("pixel-barras").replaceChildren(
      ...[r, g, b].map((v, i) => {
        const li = crear("li");
        li.style.setProperty("--valor", `${(v / 255) * 100}%`);
        li.style.setProperty("--color", CANALES[i][1]);
        li.append(crear("span", { textContent: CANALES[i][0] }), crear("b", { textContent: v }));
        return li;
      }),
    );
    $("e2-pixel").textContent = `Columna ${numero(px)}, fila ${numero(py)}: (${r}, ${g}, ${b}). El 0 es nada de ese color y el 255, el máximo.`;
    this.botones.forEach((boton, i) => boton.setAttribute("aria-pressed", i === this.#canal));
    [...$("vecinos").rows].forEach((fila, f) =>
      [...fila.cells].forEach((celda, c) => {
        const v = en(c, f)[this.#canal];
        celda.textContent = v;
        const color = [0, 0, 0].with(this.#canal, v);
        celda.style.background = `rgb(${color.join(" ")})`;
        celda.classList.toggle("elegida", c === elegido[0] && f === elegido[1]);
      }),
    );
    const reducida = this.#pintarReduccion();
    this.retos[2].actualizar({ r, g, b, reducida });
  }

  /** La misma zona, original y pasada por una imagen de menos píxeles. */
  #pintarReduccion() {
    const { ancho } = this.#imagen;
    const nuevo = Math.min(ANCHOS[$("red-ancho").valueAsNumber], ancho);
    const z = this.#zonaReducida();
    const [w, h] = [Math.max(1, Math.round((z.ancho * nuevo) / ancho)), Math.max(1, Math.round((z.alto * nuevo) / ancho))];
    for (const [id, a, b] of [["red-antes", z.ancho, z.alto], ["red-despues", w, h]]) {
      if ($(id).width !== a || $(id).height !== b) Object.assign($(id), { width: a, height: b });
      const p = $(id).getContext("2d");
      p.imageSmoothingQuality = "high"; // promedia, como al reducir de verdad
      p.drawImage(this.visor.lienzo, z.x, z.y, z.ancho, z.alto, 0, 0, a, b);
    }
    const queda = (nuevo / ancho) ** 2;
    $("red-valor").textContent = $("red-ancho").ariaValueText = `${numero(nuevo)} píxeles`;
    $("red-pie").textContent = nuevo === ancho ? "Sin reducir" : `Queda 1 de cada ${numero(1 / queda)} píxeles`;
    return nuevo;
  }
}

/** Marca la zona que se está examinando. «espejo» no se aplica: en estas etapas se ve la original. */
export function dibujarZona(lienzo, zona) {
  const p = lienzo.getContext("2d");
  const e = lienzo.width / 1280;
  for (const [color, grosor] of [["#101616", 7], ["#ffffff", 3]]) {
    p.strokeStyle = color;
    p.lineWidth = grosor * e;
    const minimo = 14 * e; // con mucho aumento, la zona real sería invisible
    const [w, h] = [Math.max(zona.ancho, minimo), Math.max(zona.alto, minimo)];
    p.strokeRect(zona.x + zona.ancho / 2 - w / 2, zona.y + zona.alto / 2 - h / 2, w, h);
    if (!zona.pixel) continue;
    // Una mira alrededor del píxel, sin taparlo.
    const [x, y] = zona.pixel;
    p.beginPath();
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      p.moveTo(x + dx * 7 * e, y + dy * 7 * e);
      p.lineTo(x + dx * 20 * e, y + dy * 20 * e);
    }
    p.stroke();
  }
}

