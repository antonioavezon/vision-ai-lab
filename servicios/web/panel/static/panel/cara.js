// Paneles de la cara: gestos, medidas, reglas, puntos y ficha. Equivalen a los de la mano
// (estados.js, geometria.js, medidores.js y puntos.js) y los usan «Cámara» y «Entrenamiento».
import { COLOR_ZONA } from "./capas.js";
import { $, numero } from "./comun.js";
import { NOMBRE_GESTO, PROVOCA, traducirGesto } from "./gestos.js";

const PERIODO_MS = 200; // más rápido no se alcanza a leer
const CUANTOS_GESTOS = 8;
const mayuscula = (t) => t[0].toUpperCase() + t.slice(1);
const crear = (etiqueta, texto = "", clase = "") =>
  Object.assign(document.createElement(etiqueta), { textContent: texto, className: clase });

// Medida, texto, gesto de la red con el que se compara y cómo combinar sus dos lados.
const MEDIDAS = [
  ["boca", "Boca: alto entre ancho", ["jawOpen"]],
  ["ancho_boca", "Boca: ancho respecto de la cara", ["mouthSmileLeft", "mouthSmileRight"]],
  ["comisuras", "Comisuras: altura sobre los labios", ["mouthSmileLeft", "mouthSmileRight"]],
  ["ojo_derecho", "Ojo derecho: alto entre ancho", ["eyeBlinkRight"]],
  ["ojo_izquierdo", "Ojo izquierdo: alto entre ancho", ["eyeBlinkLeft"]],
  ["ceja_derecha", "Ceja derecha: distancia al párpado", ["browOuterUpRight"]],
  ["ceja_izquierda", "Ceja izquierda: distancia al párpado", ["browOuterUpLeft"]],
  ["inclinacion", "Inclinación de la cabeza", []],
];

/** Medidores de los diez gestos frente a su límite. */
class Medidores {
  #filas = {};

  constructor(caja) {
    caja.replaceChildren(
      ...Object.keys(NOMBRE_GESTO).map((gesto) => {
        const medidor = crear("div", "", "medidor uno");
        const titulo = crear("p");
        const pista = crear("div", "", "pista");
        const marca = document.createElement("i");
        pista.append(marca);
        medidor.append(titulo, pista, crear("p", `Puede indicar: ${PROVOCA[gesto]}`, "limites"));
        this.#filas[gesto] = { medidor, titulo, marca };
        return medidor;
      }),
    );
  }

  pintar(cara, desde) {
    for (const [gesto, { medidor, titulo, marca }] of Object.entries(this.#filas)) {
      const valor = cara.gestos[gesto];
      medidor.style.setProperty("--alto", `${Math.min(desde[gesto], 1) * 100}%`);
      medidor.classList.toggle("destaca", cara.destacan.includes(gesto));
      titulo.replaceChildren(crear("b", mayuscula(NOMBRE_GESTO[gesto])));
      titulo.append(valor === undefined ? " · de lado no se lee" : ` · ${numero(valor, 2)}, cuenta desde ${numero(desde[gesto], 2)}`);
      marca.hidden = valor === undefined;
      if (valor !== undefined) marca.style.left = `${valor * 100}%`;
    }
  }
}

/** Reúne los paneles de la cara que existan en la página. */
export class PanelesCara {
  #actualizada = 0;
  #punto = null;
  #filas = [];
  #medidores = $("cara-medidores") && new Medidores($("cara-medidores"));

  /** «alElegir» se llama al elegir un punto de la tabla. */
  constructor(alElegir) {
    this.alElegir = alElegir;
    this.con = document.querySelectorAll("[data-con-cara]");
    this.sin = document.querySelectorAll("[data-sin-cara]");
  }

  get punto() {
    return this.#punto;
  }

  definirAnatomia({ rostro }) {
    this.#filas = rostro.puntos.map(({ id, zona, nombre }) => {
      const fila = document.createElement("tr");
      const boton = Object.assign(crear("button", `${zona}, ${nombre}`), { type: "button" });
      boton.addEventListener("click", () => {
        this.#punto = this.#punto === id ? null : id;
        this.#marcar();
        this.alElegir();
      });
      const celdas = Array.from({ length: 5 }, () => document.createElement("td"));
      celdas[0].textContent = id;
      celdas[1].append(boton);
      fila.style.setProperty("--dedo", COLOR_ZONA[zona]);
      fila.append(...celdas);
      return { id, fila, boton, valores: celdas.slice(2) };
    });
    $("cara-puntos-cuerpo").replaceChildren(...this.#filas.map((f) => f.fila));
  }

  #marcar() {
    for (const { id, fila, boton } of this.#filas) {
      fila.classList.toggle("elegido", id === this.#punto);
      boton.setAttribute("aria-pressed", id === this.#punto);
    }
  }

  /** «rostro» es la parte del estado del servicio con los límites vigentes. */
  actualizar(datos, rostro, yaMismo = false) {
    const ahora = performance.now();
    if (!yaMismo && ahora - this.#actualizada < PERIODO_MS) return;
    this.#actualizada = ahora;
    const cara = datos?.rostro ?? null;
    for (const e of this.con) e.hidden = !cara;
    for (const e of this.sin) e.hidden = Boolean(cara);
    if (!cara) return;
    if (rostro) {
      this.#medidores?.pintar(cara, rostro.exigencias);
      $("cara-referencia").textContent = rostro.cara_seria
        ? "Los de las cejas, las comisuras y el labio se calculan a partir de tu cara seria."
        : "No has guardado tu cara seria, así que los de «triste» y «enojado» son muy exigentes.";
    }
    this.#pintarGestos(cara);
    this.#pintarMedidas(cara, datos);
    for (const { id, valores } of this.#filas) {
      const [x, y, z] = cara.puntos[id];
      [x * datos.ancho, y * datos.alto, z * datos.ancho].forEach((v, i) => (valores[i].textContent = numero(v)));
    }
  }

  #pintarGestos(cara) {
    const altos = Object.entries(cara.gestos_modelo)
      .filter(([nombre]) => nombre !== "_neutral")
      .sort((a, b) => b[1] - a[1])
      .slice(0, CUANTOS_GESTOS);
    $("cara-gestos").replaceChildren(
      ...altos.map(([nombre, valor]) => {
        const li = crear("li");
        li.style.setProperty("--valor", `${valor * 100}%`);
        const texto = crear("span", traducirGesto(nombre));
        texto.title = nombre;
        li.append(texto, crear("b", numero(valor, 2)));
        return li;
      }),
    );
  }

  #pintarMedidas(cara, datos) {
    $("cara-medidas").replaceChildren(
      ...MEDIDAS.map(([clave, texto, gestos]) => {
        const fila = document.createElement("tr");
        const valor = cara.medidas[clave];
        const media = gestos.reduce((s, g) => s + cara.gestos_modelo[g], 0) / gestos.length;
        const gesto = gestos.length ? `${traducirGesto(gestos[0]).replace(/,.*/, "").toLowerCase()} ${numero(media, 2)}` : "—";
        fila.append(
          Object.assign(crear("th", texto), { scope: "row" }),
          crear("td", clave === "inclinacion" ? `${numero(valor)}°` : numero(valor, 2)),
          crear("td", gesto),
        );
        return fila;
      }),
    );
    // Se repite aquí el cálculo que hace el servicio, para poder seguirlo con números reales.
    const en = (id) => {
      const [x, y, z] = cara.puntos[id];
      return [x * datos.ancho, y * datos.alto, z * datos.ancho];
    };
    const distancia = (a, b) => Math.hypot(...en(a).map((v, i) => v - en(b)[i]));
    const [alto, ancho] = [distancia(13, 14), distancia(61, 291)];
    $("cara-calculo").replaceChildren(
      crear("li", `Del labio superior al inferior, por dentro (puntos 13 y 14): ${numero(alto, 1)} píxeles.`),
      crear("li", `De una comisura a la otra (puntos 61 y 291): ${numero(ancho, 1)} píxeles.`),
      crear("li", `${numero(alto, 1)} ÷ ${numero(ancho, 1)} = ${numero(alto / ancho, 2)}. Al ser una proporción, no cambia si te acercas.`),
    );
  }
}

/** Resumen de la cara, equivalente al de cada mano. */
export function crearFichaCara(cara) {
  const ficha = crear("li");
  ficha.dataset.lado = "cara";
  const destacan = crear("ul", "", "dedos");
  for (const gesto of cara.destacan) {
    const li = crear("li");
    li.dataset.estado = "extendido";
    li.append(crear("b", NOMBRE_GESTO[gesto]), ` ${numero(cara.gestos[gesto], 2)}`);
    destacan.append(li);
  }
  ficha.append(crear("h3", `Cara: ${cara.expresion}`, "conteo"), destacan);
  const nota = (texto) => ficha.append(crear("p", texto, "nota"));
  nota(cara.motivo);
  const { giro, medidas } = cara;
  const partes = [];
  if (Math.abs(giro) >= 0.5) partes.push(`girada hacia tu ${giro > 0 ? "izquierda" : "derecha"}`);
  if (Math.abs(medidas.inclinacion) >= 10) partes.push(`inclinada hacia tu hombro ${medidas.inclinacion > 0 ? "izquierdo" : "derecho"}`);
  nota(`Cabeza: ${partes.length ? partes.join(" e ") : "de frente y recta"}.`);
  if (cara.expresion !== cara.expresion_imagen) nota(`Solo con esta imagen sería: ${cara.expresion_imagen}.`);
  nota(`A la vista desde hace ${numero(cara.segundos)} s.`);
  return ficha;
}
