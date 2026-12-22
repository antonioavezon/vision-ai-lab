// Cuándo habla la lectura automática. Se ejecuta con «node --test», sin navegador.
import assert from "node:assert/strict";
import test from "node:test";
import { Narrador } from "../panel/static/panel/narrador.js";

const mano = (n, lado = "derecha") => ({
  lado,
  confianza_lado: Math.random(), // varía en cada imagen y no debe influir
  dedos: Object.fromEntries([0, 1, 2, 3, 4].map((i) => [i, { estado: i < n ? "extendido" : "doblado" }])),
});

function crear({ modo = "auto", espera = 1500, demora = 0, suena = true } = {}) {
  const escena = { t: 0, manos: [], dichos: [], redactados: 0 };
  const voz = {
    modo,
    espera,
    decir: async (texto, vigente) => {
      if (demora) await escena.durante?.();
      if (!vigente() || !suena) return false;
      escena.dichos.push([escena.t, texto]);
      return true;
    },
  };
  const redactar = async () => {
    escena.redactados++;
    return `${escena.manos.length} mano, ${Object.values(escena.manos[0].dedos).filter((d) => d.estado === "extendido").length} dedos`;
  };
  const narrador = new Narrador(voz, redactar, () => escena.t);
  /** Muestra lo mismo durante un tiempo, a 30 imágenes por segundo. */
  escena.ver = async (crearManos, ms) => {
    for (const fin = escena.t + ms; escena.t < fin; escena.t += 33) {
      escena.manos = crearManos();
      await narrador.observar(escena.manos);
    }
  };
  return Object.assign(escena, { voz, narrador });
}
const textos = (e) => e.dichos.map(([, texto]) => texto);

test("habla una sola vez, cuando el resultado se mantiene", async () => {
  const e = crear();
  await e.ver(() => [mano(3)], 10_000);
  assert.deepEqual(textos(e), ["1 mano, 3 dedos"]);
  assert.ok(e.dichos[0][0] >= 1500 && e.dichos[0][0] < 1600);
  assert.equal(e.redactados, 1);
});

test("no habla de lo que solo está de paso", async () => {
  const e = crear();
  for (let i = 0; i < 6; i++) await e.ver(() => [mano(i)], 1000);
  assert.deepEqual(textos(e), []);
});

test("anuncia cada cambio que se mantiene", async () => {
  const e = crear();
  for (const n of [3, 5, 3]) await e.ver(() => [mano(n)], 2000);
  assert.deepEqual(textos(e), ["1 mano, 3 dedos", "1 mano, 5 dedos", "1 mano, 3 dedos"]);
});

test("una interrupción breve no hace que repita", async () => {
  const e = crear();
  await e.ver(() => [mano(3)], 2000);
  await e.ver(() => [mano(2)], 200);
  await e.ver(() => [mano(3)], 5000);
  assert.deepEqual(textos(e), ["1 mano, 3 dedos"]);
});

test("sin manos calla, y la siguiente se anuncia aunque sea igual", async () => {
  const e = crear();
  await e.ver(() => [mano(3)], 2000);
  await e.ver(() => [], 3000);
  await e.ver(() => [mano(3)], 2000);
  assert.deepEqual(textos(e), ["1 mano, 3 dedos", "1 mano, 3 dedos"]);
});

test("descarta el mensaje si la mano cambió mientras se preparaba el audio", async () => {
  const e = crear({ demora: 1 });
  e.durante = () => e.narrador.observar([mano(5)]);
  await e.ver(() => [mano(3)], 1600);
  assert.deepEqual(textos(e), []);
});

test("en los demás modos no hace nada", async () => {
  for (const modo of ["no", "manual"]) {
    const e = crear({ modo });
    await e.ver(() => [mano(3)], 3000);
    assert.equal(e.redactados, 0);
  }
});

test("si el sonido falla, no insiste con cada imagen", async () => {
  const e = crear({ suena: false });
  await e.ver(() => [mano(3)], 5000);
  assert.equal(e.redactados, 1);
});

test("también habla de la cara, y solo cuando cambia la expresión", async () => {
  const dichos = [];
  let [t, cara] = [0, null];
  const voz = { modo: "auto", espera: 1000, decir: async (texto) => dichos.push(texto) };
  const narrador = new Narrador(voz, async () => `Cara ${cara.expresion}`, () => t);
  const ver = async (nueva, ms) => {
    cara = nueva;
    // Los valores de los gestos varían en cada imagen y no deben influir.
    for (const fin = t + ms; t < fin; t += 33) await narrador.observar([], cara && { ...cara, gestos: { sonrisa: Math.random() } });
  };
  await ver({ expresion: "serio" }, 3000);
  await ver({ expresion: "feliz" }, 3000);
  await ver({ expresion: "triste" }, 300); // de paso
  await ver(null, 2000);
  assert.deepEqual(dichos, ["Cara serio", "Cara feliz"]);
});
