// Traducción de los gestos que entrega el modelo.
import assert from "node:assert/strict";
import test from "node:test";
import { NOMBRE_GESTO, PROVOCA, traducirGesto } from "../panel/static/panel/gestos.js";

const DEL_MODELO = `
  browDownLeft browDownRight browInnerUp browOuterUpLeft browOuterUpRight cheekPuff cheekSquintLeft
  cheekSquintRight eyeBlinkLeft eyeBlinkRight eyeLookDownLeft eyeLookDownRight eyeLookInLeft eyeLookInRight
  eyeLookOutLeft eyeLookOutRight eyeLookUpLeft eyeLookUpRight eyeSquintLeft eyeSquintRight eyeWideLeft
  eyeWideRight jawForward jawLeft jawOpen jawRight mouthClose mouthDimpleLeft mouthDimpleRight mouthFrownLeft
  mouthFrownRight mouthFunnel mouthLeft mouthLowerDownLeft mouthLowerDownRight mouthPressLeft mouthPressRight
  mouthPucker mouthRight mouthRollLower mouthRollUpper mouthShrugLower mouthShrugUpper mouthSmileLeft
  mouthSmileRight mouthStretchLeft mouthStretchRight mouthUpperUpLeft mouthUpperUpRight noseSneerLeft
  noseSneerRight
`.trim().split(/\s+/);

test("todos los gestos del modelo tienen un nombre distinto en español", () => {
  const textos = DEL_MODELO.map(traducirGesto);
  assert.deepEqual(DEL_MODELO.filter((g, i) => g === textos[i]), []);
  assert.equal(new Set(textos).size, DEL_MODELO.length);
});

test("concuerdan con su lado", () => {
  assert.equal(traducirGesto("mouthSmileLeft"), "Sonrisa, izquierda");
  assert.equal(traducirGesto("eyeBlinkRight"), "Ojo cerrado, derecho");
  assert.equal(traducirGesto("eyeLookInLeft"), "Mirada hacia la nariz, ojo izquierdo");
  assert.equal(traducirGesto("jawRight"), "Mandíbula hacia la derecha");
  assert.equal(traducirGesto("gestoNuevo"), "gestoNuevo");
});

test("cada gesto de las reglas indica qué puede provocar", () => {
  assert.deepEqual(Object.keys(NOMBRE_GESTO), Object.keys(PROVOCA));
});
