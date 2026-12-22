// Barras que muestran lo aprendido: distancias a cada estado y rasgos que más pesan.
import { numero } from "./comun.js";
import { traducirGesto } from "./gestos.js";

const RASGOS = {
  boca: "Boca: alto entre ancho",
  ancho_boca: "Ancho de la boca",
  comisuras: "Altura de las comisuras",
  ceja_derecha: "Altura de la ceja derecha",
  ceja_izquierda: "Altura de la ceja izquierda",
  lengua: "Color bajo el labio: la lengua",
  dientes_claros: "Claridad dentro de la boca: los dientes",
  entrecejo: "Arrugas del entrecejo",
  frente: "Arrugas de la frente",
};
const mayuscula = (t) => t[0].toUpperCase() + t.slice(1);

/** Nombre en español de un rasgo. Los de la mano ya llegan escritos. */
export const traducirRasgo = (rasgo) => RASGOS[rasgo] ?? (/^[a-z]+[A-Z]/.test(rasgo) || rasgo.startsWith("cheek") ? traducirGesto(rasgo) : mayuscula(rasgo));

/** «parte» va de 0 a 1. */
export function barra(texto, valor, parte, clase = "") {
  const li = document.createElement("li");
  li.className = clase;
  li.style.setProperty("--valor", `${Math.min(parte, 1) * 100}%`);
  const nombre = Object.assign(document.createElement("span"), { textContent: texto });
  li.append(nombre, Object.assign(document.createElement("b"), { textContent: valor }));
  return li;
}

/** Cada estado con su distancia, de 0 al triple de su límite. */
export function barrasDeDistancia(parecidos, radios) {
  return Object.entries(radios)
    .sort(([a], [b]) => (parecidos[a] ?? 9) - (parecidos[b] ?? 9))
    .map(([nombre, radio]) => {
      const d = parecidos[nombre];
      const texto = d === undefined ? "—" : `${numero(d, 2)}, hasta ${numero(radio, 2)}`;
      return barra(nombre, texto, d === undefined ? 0 : d / (3 * radio), d <= radio ? "cerca" : "");
    });
}
