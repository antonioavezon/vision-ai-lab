// Cuándo avisa el «Test de manejar».
import assert from "node:assert/strict";
import test from "node:test";
import { Alarma } from "../panel/static/panel/alarma.js";

/** Cada tramo es [qué se ve, milisegundos]: "abiertos", "cerrados" o null, a 30 imágenes por segundo. */
function ver(...tramos) {
  const alarma = new Alarma();
  const sonidos = [];
  let [t, desde] = [0, null];
  for (const [que, ms] of tramos) {
    for (const fin = t + ms; t < fin; t += 33) {
      if (que === "abiertos") desde = null;
      else desde ??= t;
      const vigilancia = que && { cerrados_s: desde === null ? 0 : (t - desde) / 1000 };
      const suena = alarma.observar(vigilancia, 0.7, t);
      if (suena) sonidos.push([suena, t]);
    }
  }
  return { sonidos, avisos: alarma.avisos };
}

test("un parpadeo normal no suena", () => {
  assert.deepEqual(ver(["abiertos", 1000], ["cerrados", 400], ["abiertos", 1000]).sonidos, []);
});

test("suena al superar el límite y se repite hasta abrir los ojos", () => {
  const { sonidos, avisos } = ver(["abiertos", 990], ["cerrados", 6000], ["abiertos", 3000]);
  assert.deepEqual(sonidos.map(([q]) => q), ["duerme", "duerme", "duerme"]);
  assert.ok(Math.abs(sonidos[0][1] - 1690) < 60);
  assert.equal(avisos, 1);
});

test("cada cierre largo cuenta como un aviso", () => {
  const { sonidos, avisos } = ver(["cerrados", 1000], ["abiertos", 500], ["cerrados", 1000]);
  assert.equal(sonidos.length, 2); // el segundo suena enseguida, sin esperar
  assert.equal(avisos, 2);
});

test("perder la cara un instante no repite el aviso antes de tiempo", () => {
  const { sonidos, avisos } = ver(["cerrados", 1000], [null, 66], ["cerrados", 900]);
  assert.equal(avisos, 1);
  assert.equal(sonidos.length, 1);
});

test("una cara que aparece un instante no cuenta como vista", () => {
  const { sonidos } = ver(["abiertos", 1000], [null, 1500], ["abiertos", 66], [null, 1500]);
  assert.deepEqual(sonidos.map(([q]) => q), ["sin cara"]);
});

test("si deja de ver la cara avisa, pero no por un instante", () => {
  assert.deepEqual(ver(["abiertos", 1000], [null, 1500], ["abiertos", 500]).sonidos, []);
  const { sonidos, avisos } = ver(["abiertos", 1000], [null, 11_000]);
  assert.deepEqual(sonidos.map(([q]) => q), ["sin cara", "sin cara"]);
  assert.equal(avisos, 0);
});
