// A quién se saluda y cuándo. Se ejecuta con «node --test».
import assert from "node:assert/strict";
import test from "node:test";
import { enumerarNombres, Saludador } from "../panel/static/panel/experimental/saludador.js";

const ANTONIO = { persona: 1, alias: "Antonio" };
const MARIA = { persona: 2, alias: "María" };

test("saluda una vez, aunque se le siga viendo", () => {
  const s = new Saludador();
  assert.deepEqual(s.llegan([ANTONIO], 0), ["Antonio"]);
  for (let t = 200; t < 120_000; t += 200) assert.deepEqual(s.llegan([ANTONIO], t), []);
});

test("perderle un momento no es que se haya ido", () => {
  const s = new Saludador();
  s.llegan([ANTONIO], 0);
  s.llegan([], 5000);
  assert.deepEqual(s.llegan([ANTONIO], 20_000), []);
  assert.deepEqual(s.llegan([ANTONIO], 55_000), ["Antonio"]);
});

test("cada persona se saluda por separado", () => {
  const s = new Saludador();
  s.llegan([ANTONIO], 0);
  assert.deepEqual(s.llegan([ANTONIO, MARIA], 1000), ["María"]);
  assert.deepEqual(new Saludador().llegan([ANTONIO, MARIA], 0), ["Antonio", "María"]);
});

test("tras registrarse se vuelve a saludar", () => {
  const s = new Saludador();
  s.llegan([ANTONIO], 0);
  s.olvidar();
  assert.deepEqual(s.llegan([ANTONIO], 100), ["Antonio"]);
});

test("enumera los nombres como se dicen", () => {
  assert.equal(enumerarNombres([]), "");
  assert.equal(enumerarNombres(["Antonio"]), "Antonio");
  assert.equal(enumerarNombres(["Antonio", "María"]), "Antonio y María");
  assert.equal(enumerarNombres(["Antonio", "María", "Inés"]), "Antonio, María e Inés");
  assert.equal(enumerarNombres(["Ana", "Hilario"]), "Ana e Hilario");
  assert.equal(enumerarNombres(["Ana", "Ian"]), "Ana y Ian");
});
