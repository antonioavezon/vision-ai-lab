// Dibuja sobre la mano aquello que se está explicando: un dedo, dos direcciones, un arco…
// Las posiciones son las de la imagen y los números, los que calculó el servicio.
import { COLOR_DEDO, enPantalla } from "./capas.js";
import { numero } from "./comun.js";

const TINTA = "#101616";
/** Los mismos colores identifican cada medida en la imagen y en el panel. */
export const COLOR = { u: "#5ad1ff", v: "#ffb454", punta: "#c4f1be", media: "#ff9ec4", recta: "#ffffff" };

/** Puntos que intervienen en las medidas de un dedo: igual que en geometria.py. */
export function referencias(anatomia, dedo) {
  const ids = anatomia.puntos.filter((p) => p.dedo === dedo).map((p) => p.id);
  const nudilloMenique = anatomia.puntos.find((p) => p.dedo === "meñique").id;
  return { ids, base: ids[0], media: ids[1], punta: ids.at(-1), desde: dedo === "pulgar" ? nudilloMenique : 0 };
}

/**
 * «partes»: conjunto con lo que se dibuja: dedo, estado, articulaciones, vectores (o vectorU y
 * vectorV), arco, punta, media, recta.
 */
export function dibujarSenales(lienzo, anatomia, { mano, dedo, articulacion, partes, espejo }) {
  const p = lienzo.getContext("2d");
  const e = lienzo.width / 1280;
  const en = (id) => enPantalla(mano.puntos_imagen[id], lienzo, espejo);
  const r = referencias(anatomia, dedo);
  const ocupadas = [];
  p.lineCap = p.lineJoin = "round";
  p.textBaseline = "middle";

  const trazar = (puntos, color, grosor, discontinua = []) => {
    p.setLineDash(discontinua.map((d) => d * e));
    for (const [tinta, ancho] of [[TINTA, grosor + 4], [color, grosor]]) {
      p.strokeStyle = tinta;
      p.lineWidth = ancho * e;
      p.beginPath();
      puntos.forEach((q, i) => (i ? p.lineTo(...q) : p.moveTo(...q)));
      p.stroke();
    }
    p.setLineDash([]);
  };
  const etiqueta = (texto, [x, y], color, tamano = 19) => {
    p.font = `600 ${tamano * e}px system-ui, sans-serif`;
    const [w, h] = [p.measureText(texto).width + tamano * 0.8 * e, tamano * 1.45 * e];
    const tx = Math.min(Math.max(x - w / 2, 0), lienzo.width - w);
    let ty = Math.min(Math.max(y - h / 2, 0), lienzo.height - h);
    for (const o of ocupadas.sort((a, b) => a.y - b.y)) {
      if (tx < o.x + o.w && o.x < tx + w && ty < o.y + o.h && o.y < ty + h) ty = o.y + o.h + 2 * e;
    }
    ocupadas.push({ x: tx, y: ty, w, h });
    p.fillStyle = color;
    p.fillRect(tx, ty, w, h);
    p.fillStyle = TINTA;
    p.fillText(texto, tx + tamano * 0.4 * e, ty + h / 2);
  };
  const medio = ([ax, ay], [bx, by]) => [(ax + bx) / 2, (ay + by) / 2];
  const distancia = (a, b) => 100 * Math.hypot(...mano.puntos_metros[a].map((v, i) => v - mano.puntos_metros[b][i]));

  if (partes.has("dedo")) trazar(r.ids.map(en), COLOR_DEDO[dedo], 8);
  if (partes.has("recta")) {
    trazar([en(r.base), en(r.punta)], COLOR.recta, 4, [12, 10]);
    etiqueta(`rectitud ${numero(mano.dedos[dedo].rectitud ?? 0, 2)}`, medio(en(r.base), en(r.punta)), COLOR.recta);
  }
  // Como cotas de un plano: cada una a un lado, porque con el dedo recto coinciden.
  for (const [parte, id, lado] of [["media", r.media, -1], ["punta", r.punta, 1]]) {
    if (!partes.has(parte)) continue;
    const [a, b] = [en(r.desde), en(id)];
    const largo = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const normal = [(-(b[1] - a[1]) / largo) * lado, ((b[0] - a[0]) / largo) * lado];
    const junto = ([x, y], d) => [x + normal[0] * d * e, y + normal[1] * d * e];
    trazar([a, junto(a, 16), junto(b, 16), b], COLOR[parte], 5);
    etiqueta(`${numero(distancia(r.desde, id), 1)} cm`, junto(medio(a, b), 62), COLOR[parte]);
  }

  const vecinos = anatomia.articulaciones[articulacion];
  const angulo = mano.dedos[dedo].angulos[articulacion];
  if (vecinos) {
    const [a, b, c] = [vecinos[0], articulacion, vecinos[1]].map(en);
    const hacia = ([x, y]) => Math.atan2(y - b[1], x - b[0]);
    if (partes.has("arco") && typeof angulo === "number") {
      const lados = [a, c].map(([x, y]) => Math.hypot(x - b[0], y - b[1]));
      const radio = Math.min(Math.max(Math.min(...lados) * 0.6, 22 * e), 70 * e);
      let abertura = hacia(c) - hacia(a);
      while (abertura > Math.PI) abertura -= 2 * Math.PI;
      while (abertura < -Math.PI) abertura += 2 * Math.PI;
      p.beginPath();
      p.moveTo(...b);
      p.arc(...b, radio, hacia(a), hacia(a) + abertura, abertura < 0);
      p.closePath();
      p.fillStyle = "rgb(255 255 255 / .35)";
      p.fill();
      p.strokeStyle = "#fff";
      p.lineWidth = 3 * e;
      p.stroke();
      const libre = hacia(a) + abertura / 2 + Math.PI; // al otro lado del arco
      etiqueta(`${numero(angulo)}°`, [b[0] + 55 * e * Math.cos(libre), b[1] + 40 * e * Math.sin(libre)], "#fff", 26);
    }
    for (const [parte, fin] of [["U", a], ["V", c]]) {
      if (!partes.has("vectores") && !partes.has(`vector${parte}`)) continue;
      const color = COLOR[parte.toLowerCase()];
      trazar([b, fin], color, 5);
      const giro = hacia(fin);
      const ala = (d) => [fin[0] - 16 * e * Math.cos(giro + d), fin[1] - 16 * e * Math.sin(giro + d)];
      trazar([ala(0.5), fin, ala(-0.5)], color, 5);
      etiqueta(parte.toLowerCase(), [fin[0] + 20 * e * Math.cos(giro), fin[1] + 20 * e * Math.sin(giro)], color);
    }
  }
  if (partes.has("articulaciones")) {
    for (const { id, articulacion: nombre } of anatomia.puntos.filter((q) => q.dedo === dedo)) {
      const [x, y] = en(id);
      p.beginPath();
      p.arc(x, y, 9 * e, 0, 2 * Math.PI);
      p.fillStyle = COLOR_DEDO[dedo];
      p.fill();
      p.strokeStyle = TINTA;
      p.lineWidth = 3 * e;
      p.stroke();
      etiqueta(nombre, [x + 95 * e, y], COLOR_DEDO[dedo], 17);
    }
  }
  if (partes.has("estado")) {
    const [x, y] = en(r.punta);
    etiqueta(`${dedo}: ${mano.dedos[dedo].estado}`, [x, y - 34 * e], COLOR_DEDO[dedo], 21);
  }
}
