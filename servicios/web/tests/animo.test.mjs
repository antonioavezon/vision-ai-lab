// Qué preguntas escritas en «Consulta» activan el análisis del rostro.
import assert from "node:assert/strict";
import test from "node:test";
import { preguntaPorAnimo } from "../panel/static/panel/animo.js";

for (const si of ["¿Cómo me siento?", "como me siento", "¿Cómo me veo hoy?", "¿Estoy triste?", "¿Qué cara tengo?", "¿Parezco enojada?"]) {
  test(`sí: ${si}`, () => assert.ok(preguntaPorAnimo(si)));
}
for (const no of ["¿Qué estás viendo?", "¿Cuántas manos detectas?", "¿Es mi mano izquierda o derecha?", "¿Cómo está mi pulgar?", "¿Qué dedos tengo doblados?"]) {
  test(`no: ${no}`, () => assert.ok(!preguntaPorAnimo(no)));
}
