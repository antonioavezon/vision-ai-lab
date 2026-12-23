// Decide a quién saludar: una vez al llegar, y no cada vez que se le reconoce.
const AUSENCIA_MS = 30_000; // al volver después de este tiempo se le saluda de nuevo

/** «Antonio», «Antonio y María» o «Antonio, María e Inés». */
export function enumerarNombres(nombres) {
  if (nombres.length < 2) return nombres.join("");
  const ultimo = nombres.at(-1);
  // Ante sonido de «i» se dice «e», salvo en diptongos como «Ian» o «Hiel».
  const union = /^h?[ií](?![aeouáéóú])/i.test(ultimo) ? "e" : "y";
  return `${nombres.slice(0, -1).join(", ")} ${union} ${ultimo}`;
}

export class Saludador {
  #vistos = new Map(); // persona → última vez que se la reconoció

  /** «conocidos» es [{ persona, alias }]. Devuelve los nombres de quienes acaban de llegar. */
  llegan(conocidos, ahora) {
    const nuevos = conocidos.filter(({ persona }) => ahora - (this.#vistos.get(persona) ?? -Infinity) > AUSENCIA_MS);
    for (const { persona } of conocidos) this.#vistos.set(persona, ahora);
    return nuevos.map((c) => c.alias);
  }

  /** Al registrarse de nuevo se le vuelve a saludar. */
  olvidar() {
    this.#vistos.clear();
  }
}
