// Medidas con los cinco puntos de YuNet, y las preguntas que llevan a una decisión.
// Son funciones puras: reciben lo que envía «vision» y no guardan nada.
import { numero } from "../comun.js";
import { aGrados, anguloEntre, restar } from "../vectores.js";

export const PUNTOS = [
  ["Ojo derecho", "#5ad1ff"],
  ["Ojo izquierdo", "#5ad1ff"],
  ["Nariz", "#ffd43b"],
  ["Comisura derecha", "#ff8fa3"],
  ["Comisura izquierda", "#ff8fa3"],
];
const entre = ([ax, ay], [bx, by]) => Math.hypot(ax - bx, ay - by);
const medio = ([ax, ay], [bx, by]) => [(ax + bx) / 2, (ay + by) / 2];

/** Distancias en píxeles de la imagen original, y ángulos en grados. */
export function medirCinco([ojoD, ojoI, nariz, bocaD, bocaI]) {
  const [dx, dy] = restar(ojoI, ojoD);
  return {
    ojos: entre(ojoD, ojoI),
    boca: entre(bocaD, bocaI),
    narizboca: entre(nariz, medio(bocaD, bocaI)),
    triangulo: anguloEntre(restar(ojoD, nariz), restar(ojoI, nariz)),
    inclinacion: (Math.atan2(dy, dx) * 180) / Math.PI,
  };
}

export { aGrados, medio };

/**
 * Preguntas que sigue «vision» con un rostro (identidad.py), con las respuestas de ahora.
 * Vale lo que diga el servicio: la última observación y el resultado acumulado pueden diferir.
 */
export function preguntasIdentidad(r, { identidad: i, calidad: c }, hayRegistrados) {
  const n = (v) => numero(v, 2);
  const buena = r.calidad ? r.calidad.motivos.length === 0 : null;
  const s = buena && hayRegistrados ? r.similitud : null;
  const llega = s === null ? null : s >= i.conocido;
  const aventaja = llega ? r.segunda === null || r.similitud - r.segunda >= i.margen : null;
  const lejos = s === null || llega ? null : s < i.descartado;
  // Para afirmar que alguien no está registrado se pide más detalle que para reconocerlo.
  const detallada = buena && r.calidad.ancho_px >= c.ancho_para_descartar_px && r.calidad.nitidez >= c.nitidez_para_descartar;
  const vota = aventaja || (lejos && detallada);
  const coinciden = vota ? r.estado === "conocido" || r.estado === "sin coincidencia" : null;
  return [
    ["¿Se ve bastante bien?", buena, r.calidad?.motivos.join(". ")],
    ["¿Hay alguien registrado con quien comparar?", buena ? hayRegistrados : null],
    [`¿La similitud llega a ${n(i.conocido)}?`, llega, s === null ? "" : `Ahora: ${n(s)}`],
    [`Si llega: ¿aventaja a la segunda persona en ${n(i.margen)} o más?`, aventaja, llega ? (r.segunda === null ? "Solo hay una persona registrada" : `Ventaja: ${n(r.similitud - r.segunda)}`) : ""],
    [`Si no llega: ¿queda por debajo de ${numero(i.descartado, 3)}?`, lejos, lejos === false ? "Está en la zona de duda: esta imagen no vota" : lejos && !detallada ? "Pero falta detalle para afirmar que no está registrada" : ""],
    [`¿Coinciden ${i.observaciones} observaciones?`, coinciden, vota ? `Lleva ${r.observaciones}` : ""],
  ].map(([pregunta, respuesta, detalle = ""]) => ({ pregunta, respuesta, detalle }));
}

/** Por qué la respuesta es la que es, en una frase. */
export function razon(r, { identidad: i }) {
  return {
    conocido: `Se parece lo suficiente a las referencias de ${r.alias}, con ventaja, y varias imágenes coinciden.`,
    "sin coincidencia": "Se ve bien y no se parece lo suficiente a nadie registrado.",
    "identidad ambigua": "Se parece a alguien, pero no con la claridad o la ventaja necesarias. Hace falta otra observación.",
    "calidad insuficiente": `No se opina: ${(r.calidad?.motivos ?? ["la imagen no sirve"]).join("; ").toLowerCase()}. No significa que sea un desconocido.`,
    analizando: `Todavía faltan observaciones: lleva ${r.observaciones} de ${i.observaciones}.`,
    "sin referencias": "No hay nadie registrado, así que no hay con quién comparar.",
    detectado: "El módulo está en un modo que solo detecta.",
  }[r.estado];
}
