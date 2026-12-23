// Sigue las mismas preguntas que «vision» (clasificacion.py) para poder mostrarlas una a una.
// El resultado que vale es siempre el del servicio: esto solo lo explica.
import { numero } from "./comun.js";

const n = (v) => numero(v, 2);
const zona = (valor, { bajo, alto }) => (valor >= alto ? 1 : valor <= bajo ? -1 : 0);

/**
 * Devuelve { pasos, estado }. Cada paso es { pregunta, respuesta, estado }: «respuesta» vale
 * null si no hizo falta preguntarlo, y «estado» es lo que se concluye ahí, si se concluye.
 */
export function decidir(dedo, { alejamiento, rectitud }, umbrales) {
  if (alejamiento === null || rectitud === null) return { pasos: [], estado: "indeterminado" };
  return dedo === "pulgar" ? pulgar(alejamiento, rectitud, umbrales) : dedoLargo(alejamiento, rectitud, umbrales);
}

function dedoLargo(alejamiento, rectitud, { alejamiento: limite, rectitud_minima: minima }) {
  const z = zona(alejamiento, limite);
  const lejos = z === 1;
  const recto = lejos ? rectitud >= minima : null;
  const cerca = lejos ? null : z === -1;
  const pasos = [
    { pregunta: `¿El alejamiento llega a ${n(limite.alto)}?`, respuesta: lejos, estado: null },
    { pregunta: `Si llega: ¿está recto, con rectitud de ${n(minima)} o más?`, respuesta: recto, estado: lejos ? (recto ? "extendido" : "parcialmente doblado") : null },
    { pregunta: `Si no llega: ¿el alejamiento es de ${n(limite.bajo)} o menos?`, respuesta: cerca, estado: lejos ? null : cerca ? "doblado" : "parcialmente doblado" },
  ];
  return { pasos, estado: pasos.find((p) => p.estado).estado };
}

function pulgar(alejamiento, rectitud, { pulgar_alejamiento: a, pulgar_rectitud: r }) {
  const [separado, recto] = [zona(alejamiento, a), zona(rectitud, r)];
  const preguntas = [
    [`¿Está separado (${n(a.alto)} o más) y recto (${n(r.alto)} o más)?`, separado === 1 && recto === 1, "extendido"],
    [`¿Está junto a la palma (${n(a.bajo)} o menos) y doblado (${n(r.bajo)} o menos)?`, separado === -1 && recto === -1, "doblado"],
    ["¿Una medida dice extendido y la otra doblado?", separado * recto === -1, "indeterminado"],
  ];
  const pasos = [];
  let estado = null;
  for (const [pregunta, si, conclusion] of preguntas) {
    const ultima = pregunta === preguntas.at(-1)[0];
    pasos.push({ pregunta, respuesta: estado ? null : si, estado: estado ? null : si ? conclusion : ultima ? "parcialmente doblado" : null });
    if (si) estado ??= conclusion;
  }
  return { pasos, estado: estado ?? "parcialmente doblado" };
}
