// Nombres en español de los gestos del rostro, y sus colores en los gráficos.

/** Los que consultan las reglas; ver expresion.py en el servicio de visión. */
export const NOMBRE_GESTO = {
  sonrisa: "sonrisa",
  comisuras_abajo: "comisuras hacia abajo",
  cejas_abajo: "ceño fruncido",
  cejas_juntas_arriba: "centro de las cejas alto",
  cejas_arriba: "cejas altas",
  ojos_abiertos: "ojos muy abiertos",
  ojo_izquierdo_cerrado: "ojo izquierdo cerrado",
  ojo_derecho_cerrado: "ojo derecho cerrado",
  boca_abierta: "boca abierta",
  labio_inferior_arriba: "labio inferior alto",
  dientes: "dientes a la vista",
};

/** Qué expresión puede provocar cada uno. */
export const PROVOCA = {
  sonrisa: "feliz",
  comisuras_abajo: "triste",
  cejas_abajo: "enojado; con la boca abierta basta mucho menos",
  cejas_juntas_arriba: "triste o sorprendido",
  cejas_arriba: "sorprendido, con la boca abierta",
  ojos_abiertos: "sorprendido, con la boca abierta",
  ojo_izquierdo_cerrado: "ojos cerrados o guiño",
  ojo_derecho_cerrado: "ojos cerrados o guiño",
  boca_abierta: "sorprendido, con las cejas altas; enojado, con el ceño fruncido",
  labio_inferior_arriba: "triste",
  dientes: "enojado, solo si además frunces el ceño",
};

const PARTES = {
  browDown: "Ceja baja",
  browInnerUp: "Centro de las cejas alto",
  browOuterUp: "Extremo de la ceja alto",
  cheekPuff: "Mejillas infladas",
  cheekSquint: "Mejilla levantada",
  eyeBlink: "Ojo cerrado",
  eyeLookDown: "Mirada hacia abajo, ojo",
  eyeLookIn: "Mirada hacia la nariz, ojo",
  eyeLookOut: "Mirada hacia fuera, ojo",
  eyeLookUp: "Mirada hacia arriba, ojo",
  eyeSquint: "Ojo entrecerrado",
  eyeWide: "Ojo muy abierto",
  jawForward: "Mandíbula hacia delante",
  jawOpen: "Mandíbula abierta",
  jaw: "Mandíbula hacia la",
  mouthClose: "Labios juntos con la mandíbula abierta",
  mouthDimple: "Hoyuelo",
  mouthFrown: "Comisura hacia abajo",
  mouthFunnel: "Labios en embudo",
  mouthLowerDown: "Labio inferior hacia abajo",
  mouthPress: "Labios apretados",
  mouthPucker: "Labios de beso",
  mouthRollLower: "Labio inferior hacia dentro",
  mouthRollUpper: "Labio superior hacia dentro",
  mouthShrugLower: "Labio inferior alto",
  mouthShrugUpper: "Labio superior alto",
  mouthSmile: "Sonrisa",
  mouthStretch: "Boca estirada",
  mouthUpperUp: "Labio superior levantado",
  mouth: "Boca hacia la",
  noseSneer: "Nariz arrugada",
  tongueOut: "Lengua fuera",
};

/** «mouthSmileLeft» → «Sonrisa, izquierda». Si falta la traducción, deja el original. */
export function traducirGesto(nombre) {
  if (PARTES[nombre]) return PARTES[nombre];
  const [, base, lado] = nombre.match(/^(.+?)(Left|Right)$/) ?? [];
  if (!PARTES[base]) return nombre;
  const cual = lado === "Left" ? "izquierda" : "derecha";
  if (base === "jaw" || base === "mouth") return `${PARTES[base]} ${cual}`;
  const masculino = /[Oo]jo|Hoyuelo|Labio|Extremo/.test(PARTES[base]);
  return `${PARTES[base]}${PARTES[base].endsWith(", ojo") ? "" : ","} ${masculino ? cual.replace(/a$/, "o") : cual}`;
}
