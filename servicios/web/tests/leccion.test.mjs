// Las explicaciones deben coincidir con lo que calcula «vision». Se ejecuta con «node --test».
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { decidir } from "../panel/static/panel/decision.js";
import { triangulos } from "../panel/static/panel/malla3d.js";
import { aGrados, anguloEntre } from "../panel/static/panel/vectores.js";

const U = {
  alejamiento: { bajo: 1.03, alto: 1.17 },
  rectitud_minima: 0.87,
  pulgar_alejamiento: { bajo: 1.05, alto: 1.1 },
  pulgar_rectitud: { bajo: 0.92, alto: 0.95 },
};
const estado = (dedo, alejamiento, rectitud) => decidir(dedo, { alejamiento, rectitud }, U).estado;

test("un dedo largo se decide por alejamiento y, si está lejos, por rectitud", () => {
  assert.equal(estado("índice", 1.17, 0.87), "extendido");
  assert.equal(estado("índice", 1.3, 0.86), "parcialmente doblado");
  assert.equal(estado("índice", 1.1, 0.99), "parcialmente doblado");
  assert.equal(estado("índice", 1.03, 0.99), "doblado");
});

test("el pulgar exige que sus dos medidas coincidan", () => {
  assert.equal(estado("pulgar", 1.1, 0.95), "extendido");
  assert.equal(estado("pulgar", 1.05, 0.92), "doblado");
  assert.equal(estado("pulgar", 1.2, 0.9), "indeterminado");
  assert.equal(estado("pulgar", 1.0, 0.99), "indeterminado");
  assert.equal(estado("pulgar", 1.07, 0.99), "parcialmente doblado");
});

test("solo un paso concluye, y después no se pregunta más", () => {
  for (const dedo of ["índice", "pulgar"]) {
    for (let a = 0.8; a < 1.4; a += 0.03) {
      for (let r = 0.6; r <= 1; r += 0.03) {
        const { pasos, estado: final } = decidir(dedo, { alejamiento: a, rectitud: r }, U);
        const conclusiones = pasos.filter((p) => p.estado);
        assert.equal(conclusiones.length, 1);
        assert.equal(conclusiones[0].estado, final);
        assert.notEqual(conclusiones[0].respuesta, null);
      }
    }
  }
});

test("sin medidas no se inventa un estado", () => {
  assert.deepEqual(decidir("índice", { alejamiento: null, rectitud: null }, U), { pasos: [], estado: "indeterminado" });
});

test("ángulos conocidos, en tres dimensiones y en 128", () => {
  const cerca = (a, b) => assert.ok(Math.abs(a - b) < 1e-4, `${a} no es ${b}`);
  cerca(anguloEntre([1, 0, 0], [0, 5, 0]), 90);
  cerca(anguloEntre([2, 0, 0], [-3, 0, 0]), 180);
  const u = Array.from({ length: 128 }, (_, i) => Math.sin(i));
  cerca(anguloEntre(u, u.map((v) => v * 7)), 0);
  cerca(aGrados(0.5), 60);
  assert.equal(anguloEntre([0, 0, 0], [1, 0, 0]), null);
});

test("los triángulos salen de las uniones de la malla", () => {
  // Un cuadrado con una diagonal son dos triángulos; una punta suelta no forma ninguno.
  assert.deepEqual(triangulos([[0, 1], [1, 2], [2, 3], [3, 0], [0, 2], [3, 4]]), [[0, 1, 2], [2, 3, 0]].map((t) => t.sort((a, b) => a - b)));
});

test("la malla real tiene 854, y ninguno se repite", () => {
  const uniones = JSON.parse(readFileSync(new URL("../../vision/vision_app/analisis/malla_rostro.json", import.meta.url)));
  const hallados = triangulos(uniones).map((t) => t.toSorted((a, b) => a - b).join());
  assert.equal(hallados.length, 854);
  assert.equal(new Set(hallados).size, 854);
});
