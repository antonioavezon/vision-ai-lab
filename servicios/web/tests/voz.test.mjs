// División de textos largos y lectura por partes. Se ejecuta con «node --test».
import assert from "node:assert/strict";
import test from "node:test";
import { fragmentar } from "../panel/static/panel/voz.js";

test("un texto corto queda entero", () => {
  assert.deepEqual(fragmentar("Hola. ¿Qué tal?"), ["Hola. ¿Qué tal?"]);
});

test("conserva la frase de prueba tal cual", () => {
  const frase = "Antonio, no me cambies la voz, por favor... elige la mía";
  assert.deepEqual(fragmentar(frase), [frase]);
});

test("divide por frases sin perder palabras ni superar el máximo", () => {
  const texto = Array.from({ length: 80 }, (_, i) => `Esta es la frase número ${i}.`).join(" ");
  const partes = fragmentar(texto);
  assert.ok(partes.length > 1);
  assert.ok(partes.every((p) => p.length <= 400));
  assert.equal(partes.join(" "), texto);
  assert.ok(partes.every((p) => p.endsWith(".")));
});

test("una frase interminable se corta entre palabras", () => {
  const texto = Array.from({ length: 300 }, () => "palabra").join(" ");
  const partes = fragmentar(texto);
  assert.ok(partes.every((p) => p.length <= 400 && !p.startsWith(" ")));
  assert.equal(partes.join(" "), texto);
});

test("una palabra más larga que el máximo también se divide", () => {
  assert.equal(fragmentar("a".repeat(1000)).join(""), "a".repeat(1000));
});

test("textos sin nada que leer", () => {
  for (const t of ["", "   ", "\n\n", "\t \n"]) assert.deepEqual(fragmentar(t), []);
});

test("respeta saltos de línea y signos sueltos", () => {
  assert.deepEqual(fragmentar("Título\n\nPrimer párrafo"), ["Título Primer párrafo"]);
  assert.equal(fragmentar("3.14 y 2.5").join(" ").replaceAll(" ", ""), "3.14y2.5");
});
