// Dibuja sobre la imagen lo que se sabe de cada mano y de la cara.
//
// Va en un lienzo propio que nunca se espeja con CSS, porque los textos saldrían
// al revés. En su lugar, se reflejan las coordenadas.
import { numero } from "./comun.js";
import { NOMBRE_GESTO } from "./gestos.js";

const COLOR_LADO = { izquierda: "#ffb454", derecha: "#5ad1ff" };
export const COLOR_DEDO = {
  pulgar: "#ff6b6b",
  índice: "#ffd43b",
  medio: "#69db7c",
  anular: "#7c93ff",
  meñique: "#e07cf5",
};
const COLOR_ROSTRO = "#c4f1be";
export const COLOR_ZONA = {
  contorno: "#dfe7e4",
  "ceja derecha": "#ffb454",
  "ceja izquierda": "#ffb454",
  "ojo derecho": "#5ad1ff",
  "ojo izquierdo": "#5ad1ff",
  nariz: "#ffd43b",
  boca: "#ff8fa3",
};
const COLOR_PALMA = "#f1f3f5";
const TINTA = "#101616";

const colorDe = (punto) => COLOR_DEDO[punto.dedo] ?? COLOR_PALMA;

/** Convierte un punto del modelo (de 0 a 1) en píxeles del lienzo. */
export function enPantalla([x, y], lienzo, espejo) {
  return [(espejo ? 1 - x : x) * lienzo.width, y * lienzo.height];
}

/**
 * «opciones»: { capas, espejo, elegido, puntoCara }
 *   capas: qué se dibuja, por nombre: recuadro, lado, huesos, puntos,
 *     numeros, dedos, coordenadas, angulos, distancias, estados
 *     y de la cara: caraRecuadro, caraExpresion, caraRasgos, caraMalla, caraPuntos,
 *     caraNumeros, caraGestos
 *   elegido: { mano, punto } resaltado, o null; puntoCara: número del resaltado, o null
 */
export function dibujarCapas(lienzo, datos, anatomia, { capas, espejo, elegido, puntoCara = null }) {
  if (lienzo.width !== datos.ancho || lienzo.height !== datos.alto) {
    lienzo.width = datos.ancho;
    lienzo.height = datos.alto;
  }
  const p = lienzo.getContext("2d");
  const { width: ancho, height: alto } = lienzo;
  const escala = ancho / 1280; // mismo tamaño aparente en cualquier resolución
  p.clearRect(0, 0, ancho, alto);
  p.lineCap = "round";
  p.textBaseline = "middle";

  const ocupadas = []; // rectángulos de los textos ya dibujados

  /** Con «cerca», el texto se omite si no cabe junto a lo que describe. */
  function etiqueta(texto, x, y, color, tamano = 20, cerca = false) {
    p.font = `600 ${tamano * escala}px system-ui, sans-serif`;
    const w = p.measureText(texto).width + tamano * 0.8 * escala;
    const h = tamano * 1.45 * escala;
    const tx = Math.min(Math.max(x, 0), ancho - w);
    let ty = Math.max(y, 0);
    // Con los dedos juntos los textos se taparían: cada uno baja hasta encontrar sitio.
    ocupadas.sort((a, b) => a.y - b.y);
    for (const o of ocupadas) {
      const seTapan = tx < o.x + o.w && o.x < tx + w && ty < o.y + o.h && o.y < ty + h;
      if (seTapan) ty = o.y + o.h + 2 * escala;
    }
    if (cerca && ty - y > h * 1.2) return;
    ty = Math.min(ty, alto - h);
    ocupadas.push({ x: tx, y: ty, w, h });
    p.fillStyle = color;
    p.fillRect(tx, ty, w, h);
    p.fillStyle = TINTA;
    p.fillText(texto, tx + tamano * 0.4 * escala, ty + h / 2);
  }

  function circulo([x, y], radio, relleno, borde) {
    p.beginPath();
    p.arc(x, y, radio * escala, 0, 2 * Math.PI);
    if (relleno) {
      p.fillStyle = relleno;
      p.fill();
    }
    p.strokeStyle = borde;
    p.stroke();
  }

  if (datos.rostro) dibujarCara(datos.rostro);

  function dibujarCara(cara) {
    const { x0, y0, x1, y1 } = cara.recuadro;
    const [x, y] = enPantalla([espejo ? x1 : x0, y0], lienzo, espejo);
    const enSitio = (id) => enPantalla(cara.puntos[id], lienzo, espejo);
    const trazar = (cadenas) => {
      p.beginPath();
      for (const cadena of cadenas) {
        cadena.forEach((id, i) => (i ? p.lineTo(...enSitio(id)) : p.moveTo(...enSitio(id))));
      }
      p.stroke();
    };
    if (capas.caraMalla) {
      p.strokeStyle = "rgb(196 241 190 / .45)";
      p.lineWidth = 1.2 * escala;
      trazar(anatomia.rostro.malla);
    }
    if (capas.caraRasgos) {
      p.lineWidth = 3 * escala;
      for (const [zona, cadenas] of Object.entries(anatomia.rostro.rasgos)) {
        p.strokeStyle = COLOR_ZONA[zona];
        trazar(cadenas);
      }
    }
    if (capas.caraPuntos) {
      p.fillStyle = COLOR_ROSTRO;
      for (let id = 0; id < cara.puntos.length; id++) {
        const [px, py] = enSitio(id);
        p.fillRect(px - 1.5 * escala, py - 1.5 * escala, 3 * escala, 3 * escala);
      }
    }
    if (capas.caraNumeros) {
      p.font = `700 ${14 * escala}px system-ui, sans-serif`;
      p.lineWidth = 3 * escala;
      const escritos = [];
      for (const { id, zona } of anatomia.rostro.puntos) {
        const [px, py] = enSitio(id);
        // Con la cara lejos no caben todos: se omiten los que taparían a otro.
        if (escritos.some(([ox, oy]) => Math.abs(ox - px) < 26 * escala && Math.abs(oy - py) < 13 * escala)) continue;
        escritos.push([px, py]);
        p.strokeStyle = TINTA;
        p.strokeText(id, px + 5 * escala, py);
        p.fillStyle = COLOR_ZONA[zona];
        p.fillText(id, px + 5 * escala, py);
      }
    }
    if (capas.caraRecuadro) {
      p.strokeStyle = COLOR_ROSTRO;
      p.lineWidth = 4 * escala;
      p.strokeRect(x, y, (x1 - x0) * ancho, (y1 - y0) * alto);
    }
    if (capas.caraExpresion) {
      etiqueta(`Cara: ${cara.expresion}`, x, y - 38 * escala, COLOR_ROSTRO, 26);
    }
    if (capas.caraGestos) {
      const derecha = x + (x1 - x0) * ancho + 10 * escala;
      cara.destacan.forEach((g, i) => {
        const texto = `${NOMBRE_GESTO[g]} ${numero(cara.gestos[g], 2)}`;
        etiqueta(texto, derecha, y + i * 28 * escala, COLOR_ROSTRO, 17);
      });
    }
    if (puntoCara !== null) {
      p.lineWidth = 3 * escala;
      circulo(enSitio(puntoCara), 9, null, "#fff");
      circulo(enSitio(puntoCara), 12, null, TINTA);
    }
  }

  for (const mano of datos.manos ?? []) {
    const puntos = mano.puntos_imagen.map((q) => enPantalla(q, lienzo, espejo));
    const { x0, y0, x1, y1 } = mano.recuadro;
    const [x, y] = enPantalla([espejo ? x1 : x0, y0], lienzo, espejo);

    if (capas.recuadro) {
      p.strokeStyle = COLOR_LADO[mano.lado];
      p.lineWidth = 4 * escala;
      p.strokeRect(x, y, (x1 - x0) * ancho, (y1 - y0) * alto);
    }
    if (capas.huesos) {
      p.lineWidth = 5 * escala;
      for (const [a, b] of anatomia.huesos) {
        // Dentro de la palma los huesos unen dedos distintos: van en color neutro.
        const mismoDedo = anatomia.puntos[a].dedo === anatomia.puntos[b].dedo;
        p.strokeStyle = mismoDedo ? colorDe(anatomia.puntos[b]) : COLOR_PALMA;
        p.beginPath();
        p.moveTo(...puntos[a]);
        p.lineTo(...puntos[b]);
        p.stroke();
      }
    }
    if (capas.puntos) {
      p.lineWidth = 2 * escala;
      for (const { id } of anatomia.puntos) circulo(puntos[id], 6, colorDe(anatomia.puntos[id]), TINTA);
    }
    if (capas.numeros) {
      p.font = `700 ${17 * escala}px system-ui, sans-serif`;
      p.lineWidth = 4 * escala;
      for (const { id } of anatomia.puntos) {
        const [px, py] = [puntos[id][0] + 10 * escala, puntos[id][1] - 10 * escala];
        p.strokeStyle = TINTA;
        p.strokeText(id, px, py);
        p.fillStyle = "#fff";
        p.fillText(id, px, py);
      }
    }
    if (capas.dedos || capas.coordenadas || capas.estados) {
      for (const punto of anatomia.puntos.filter((q) => q.sigla === "TIP")) {
        const [ix, iy] = mano.puntos_imagen[punto.id];
        const partes = [];
        if (capas.dedos) partes.push(punto.dedo);
        if (capas.estados) partes.push(mano.dedos[punto.dedo].estado);
        // Coordenadas de la imagen original, aunque se vea espejada.
        if (capas.coordenadas) partes.push(`${Math.round(ix * ancho)}, ${Math.round(iy * alto)}`);
        const [px, py] = puntos[punto.id];
        etiqueta(partes.join(" · "), px + 12 * escala, py - 34 * escala, colorDe(punto), 17);
      }
    }
    if (capas.angulos) {
      for (const punto of anatomia.puntos) {
        const angulo = mano.dedos[punto.dedo]?.angulos[punto.id];
        if (angulo === undefined || angulo === null) continue;
        const [px, py] = puntos[punto.id];
        etiqueta(`${Math.round(angulo)}°`, px + 9 * escala, py - 11 * escala, colorDe(punto), 15, true);
      }
    }
    if (capas.distancias) {
      for (const [dedo, medidas] of Object.entries(mano.dedos)) {
        const ids = anatomia.puntos.filter((q) => q.dedo === dedo).map((q) => q.id);
        medidas.huesos_cm.forEach((cm, i) => {
          const [a, b] = [puntos[ids[i]], puntos[ids[i + 1]]];
          const texto = cm.toLocaleString("es", { maximumFractionDigits: 1 });
          const [mx, my] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
          etiqueta(texto, mx - 14 * escala, my - 11 * escala, COLOR_DEDO[dedo], 15, true);
        });
      }
    }
    const nombre = mano.postura && (capas.lado || capas.postura) ? ` · ${mano.postura.nombre}` : "";
    if (capas.lado || nombre) etiqueta(`Mano ${mano.lado}${nombre}`, x, y - 38 * escala, COLOR_LADO[mano.lado], 26);

    if (elegido?.mano === mano) {
      p.lineWidth = 4 * escala;
      circulo(puntos[elegido.punto], 15, null, "#fff");
      circulo(puntos[elegido.punto], 19, null, TINTA);
    }
  }
}

export function borrar(lienzo) {
  lienzo.getContext("2d").clearRect(0, 0, lienzo.width, lienzo.height);
}
