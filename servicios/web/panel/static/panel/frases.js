// Textos en español a partir del estado de los dedos. Solo describe los datos recibidos.

const LISTA = new Intl.ListFormat("es", { type: "conjunction" });
export const enumerar = (nombres) => LISTA.format(nombres);

export const ESTADOS = ["extendido", "doblado", "parcialmente doblado", "indeterminado"];

/** Agrupa los nombres de los dedos por estado, siempre del pulgar al meñique. */
export function agrupar(mano) {
  const grupos = Object.fromEntries(ESTADOS.map((e) => [e, []]));
  for (const [dedo, { estado }] of Object.entries(mano.dedos)) grupos[estado].push(dedo);
  return grupos;
}

/** «2 dedos extendidos», sin ocultar los que no se pudieron determinar. */
export function contar(mano) {
  const { extendido, indeterminado } = agrupar(mano);
  const n = extendido.length;
  if (indeterminado.length === 5) return "no se puede determinar ningún dedo";
  const texto = n === 0 ? "ningún dedo extendido" : n === 1 ? "1 dedo extendido" : `${n} dedos extendidos`;
  return indeterminado.length ? `${texto} y ${indeterminado.length} sin determinar` : texto;
}

/** Qué dedos extendidos apuntan hacia arriba, abajo, etc. */
export function orientaciones(mano) {
  const grupos = new Map();
  for (const [dedo, { estado, orientacion }] of Object.entries(mano.dedos)) {
    if (estado !== "extendido" || !orientacion) continue;
    grupos.set(orientacion, [...(grupos.get(orientacion) ?? []), dedo]);
  }
  return [...grupos]
    .map(([hacia, dedos]) => `${enumerar(dedos)}, ${hacia}`)
    .join("; ");
}
