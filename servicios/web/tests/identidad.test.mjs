// Medidas y preguntas del tema «Identificación». Se ejecuta con «node --test».
import assert from "node:assert/strict";
import test from "node:test";
import { medirCinco, preguntasIdentidad, razon } from "../panel/static/panel/experimental/geometria5.js";

const AJUSTES = {
  identidad: { conocido: 0.45, descartado: 0.363, margen: 0.1, observaciones: 3 },
  calidad: { ancho_para_descartar_px: 60, nitidez_para_descartar: 40 },
};
const buena = { ancho_px: 120, nitidez: 300, motivos: [] };
const rostro = (cambios) => ({ calidad: buena, similitud: 0.8, segunda: null, estado: "conocido", alias: "P", observaciones: 5, ...cambios });
const respuestas = (r, hay = true) => preguntasIdentidad(r, AJUSTES, hay).map((p) => p.respuesta);

test("medidas de cinco puntos conocidos", () => {
  const m = medirCinco([[0, 0], [30, 0], [15, 15], [5, 30], [25, 30]]);
  assert.equal(m.ojos, 30);
  assert.equal(m.boca, 20);
  assert.equal(m.narizboca, 15);
  assert.ok(Math.abs(m.triangulo - 90) < 1e-9);
  assert.equal(m.inclinacion, 0);
  assert.ok(Math.abs(medirCinco([[0, 0], [10, 10], [5, 9], [0, 20], [10, 20]]).inclinacion - 45) < 1e-9);
});

test("quien se parece con ventaja sigue el camino del sí", () => {
  assert.deepEqual(respuestas(rostro()), [true, true, true, true, null, true]);
  assert.deepEqual(respuestas(rostro({ segunda: 0.75, estado: "identidad ambigua" })), [true, true, true, false, null, null]);
});

test("entre los dos límites no se vota", () => {
  assert.deepEqual(respuestas(rostro({ similitud: 0.4, estado: "analizando" })), [true, true, false, null, false, null]);
});

test("para decir que no está registrada hace falta más detalle", () => {
  const lejos = { similitud: 0.05, estado: "sin coincidencia" };
  assert.deepEqual(respuestas(rostro(lejos)), [true, true, false, null, true, true]);
  const pequena = { ...lejos, estado: "analizando", calidad: { ...buena, ancho_px: 45 } };
  assert.deepEqual(respuestas(rostro(pequena)), [true, true, false, null, true, null]);
});

test("con mala calidad o sin registrados no se sigue preguntando", () => {
  const mala = rostro({ calidad: { ...buena, motivos: ["Está borrosa"] }, estado: "calidad insuficiente" });
  assert.deepEqual(respuestas(mala), [false, null, null, null, null, null]);
  assert.match(razon(mala, AJUSTES), /No significa que sea un desconocido/);
  assert.deepEqual(respuestas(rostro({ estado: "sin referencias", similitud: null }), false), [true, false, null, null, null, null]);
});
