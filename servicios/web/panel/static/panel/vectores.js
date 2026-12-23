// Operaciones con listas de números. Sirven igual en 3 dimensiones que en 128.
export const restar = (a, b) => a.map((v, i) => v - b[i]);
export const escalar = (u, v) => u.reduce((suma, x, i) => suma + x * v[i], 0);
export const largo = (v) => Math.sqrt(escalar(v, v));
export const aGrados = (coseno) => (Math.acos(Math.min(1, Math.max(-1, coseno))) * 180) / Math.PI;

/** Ángulo entre dos direcciones, en grados, o null si alguna no tiene longitud. */
export function anguloEntre(u, v) {
  const producto = largo(u) * largo(v);
  return producto ? aGrados(escalar(u, v) / producto) : null;
}
