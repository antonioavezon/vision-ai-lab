// Calibración y evaluación: ejemplos etiquetados, métricas y límites.
import { dibujarCapas } from "./capas.js";
import { Cancelada, Captura, DEDOS, describirPostura } from "./captura.js";
import { $, medida, NO_DISPONIBLE, numero, porcentaje, recordarCasilla } from "./comun.js";
import { contar } from "./frases.js";
import { Visor } from "./visor.js";

const CAPAS = { recuadro: true, lado: true, huesos: true, puntos: true };
const LETRAS = { E: "extendido", D: "doblado" };
const POSTURAS = ["DDDDD", "DEDDD", "DEEDD", "DEEED", "DEEEE", "EEEEE", "EDDDD"].map((p) =>
  [...p].map((letra) => LETRAS[letra]),
);
const LIMITES = [
  ["alejamiento", "bajo", "Dedos largos: doblado hasta"],
  ["alejamiento", "alto", "Dedos largos: extendido desde"],
  ["rectitud_minima", null, "Dedos largos: rectitud mínima"],
  ["pulgar_alejamiento", "bajo", "Pulgar: alejamiento, doblado hasta"],
  ["pulgar_alejamiento", "alto", "Pulgar: alejamiento, extendido desde"],
  ["pulgar_rectitud", "bajo", "Pulgar: rectitud, doblado hasta"],
  ["pulgar_rectitud", "alto", "Pulgar: rectitud, extendido desde"],
];

let umbrales = null; // los que se están usando

// --- Visor -------------------------------------------------------------------

const visor = new Visor({
  fotograma() {
    captura.anotar();
    dibujar();
    $("ahora").textContent = visor.manos.length
      ? visor.manos.map((m) => `Mano ${m.lado}: ${contar(m)}.`).join(" ")
      : "No se detecta ninguna mano.";
  },
  borrar: () => ($("ahora").textContent = ""),
  espejo: aplicarEspejo,
});
const captura = new Captura(visor);

function dibujar() {
  if (visor.ultimo && visor.anatomia) {
    dibujarCapas(visor.capas, visor.ultimo, visor.anatomia, { capas: CAPAS, espejo: visor.espejo });
  }
}

function aplicarEspejo() {
  visor.lienzo.classList.toggle("espejado", visor.espejo);
  dibujar();
}
aplicarEspejo();

// --- Servidor ----------------------------------------------------------------

async function pedir(metodo, ruta, datos) {
  const csrf = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? "";
  const respuesta = await fetch(ruta, {
    method: metodo,
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
    body: datos === undefined ? undefined : JSON.stringify(datos),
  });
  const cuerpo = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) throw new Error(cuerpo.error ?? "No se pudo completar la operación.");
  return cuerpo;
}

/** Ejecuta una acción y muestra el error, si lo hay, en el aviso de la página. */
async function intentar(accion) {
  visor.avisar("");
  try {
    return await accion();
  } catch (error) {
    visor.avisar(error.message);
  }
}

// --- Registro ----------------------------------------------------------------

const esperados = [...document.querySelectorAll("[data-esperado]")];

function alAutorizar() {
  $("formulario").disabled = !$("autorizo").checked;
}
recordarCasilla($("autorizo"), "autorizo-ejemplos", false, alAutorizar);
alAutorizar();

async function guardar(lado, estados, medido) {
  const condiciones = [...document.querySelectorAll("[name=condicion]:checked")].map((c) => c.value);
  return pedir("POST", "/api/ejemplos", {
    autorizo: $("autorizo").checked,
    conjunto: $("conjunto").value,
    lado,
    estados,
    condiciones,
    ...medido,
  });
}

function explicar({ estados, lado, resultado: r }) {
  if (!r.detectada) return "No se vio la mano.";
  const fallos = DEDOS.flatMap((d, i) =>
    r.dedos[i] === "acierto" ? [] : [`${d}: esperabas ${estados[i]} y obtuvo ${r.obtenidos[i]}`],
  );
  if (!r.acierta_lado) fallos.push(`creyó que era la ${r.lado}, no la ${lado}`);
  return fallos.length ? fallos.join("; ") : "Todo coincide.";
}

/** Registra las posturas una tras otra. Si no se ve la mano, repite una vez. */
async function sesion(posturas, segundos) {
  if (visor.estado?.camara.estado !== "activa") {
    return visor.avisar("Primero enciende la cámara con «Iniciar».");
  }
  visor.avisar("");
  captura.cancelada = false;
  visor.lienzo.scrollIntoView({ block: "nearest", behavior: "smooth" }); // ahí aparece la cuenta atrás
  $("formulario").disabled = true;
  $("cancelar").hidden = false;
  let [aciertos, hechos] = [0, 0];
  try {
    for (const [i, { lado, estados }] of posturas.entries()) {
      const titulo = describirPostura(lado, estados);
      $("registro").textContent = `${i + 1} de ${posturas.length}. ${titulo}.`;
      let medido = await captura.registrar(titulo, segundos);
      if (!medido.cuadros.length) {
        captura.mostrar("No se vio la mano. Se repite una vez.", "", "mal");
        await new Promise((f) => setTimeout(f, 1500));
        medido = await captura.registrar(titulo, segundos);
      }
      const ejemplo = await guardar(lado, estados, medido);
      hechos++;
      aciertos += ejemplo.resultado.acierta;
      const bien = ejemplo.resultado.acierta && ejemplo.resultado.acierta_lado;
      captura.mostrar(explicar(ejemplo), "", bien ? "bien" : "mal");
      await new Promise((f) => setTimeout(f, bien ? 900 : 2200));
    }
    $("registro").textContent = `Terminado: ${aciertos} de ${hechos} posturas correctas.`;
  } catch (error) {
    $("registro").textContent = `Se guardaron ${hechos} de ${posturas.length} ejemplos.`;
    if (!(error instanceof Cancelada)) visor.avisar(error.message);
  } finally {
    captura.mostrar("");
    $("cancelar").hidden = true;
    alAutorizar();
    if (hechos) $("metricas-conjunto").value = $("conjunto").value;
    await actualizar();
  }
}

for (const boton of document.querySelectorAll("[data-guiada]")) {
  boton.addEventListener("click", () => {
    const lados = boton.dataset.guiada.split(" ");
    sesion(lados.flatMap((lado) => POSTURAS.map((estados) => ({ lado, estados }))), 4);
  });
}
$("registrar").addEventListener("click", () =>
  sesion([{ lado: $("lado").value, estados: esperados.map((s) => s.value) }], 3),
);
$("cancelar").addEventListener("click", () => (captura.cancelada = true));

// --- Resultados --------------------------------------------------------------

const crear = (etiqueta, texto) => Object.assign(document.createElement(etiqueta), { textContent: texto });
const fila = (titulo, ...valores) => {
  const tr = document.createElement("tr");
  tr.append(Object.assign(crear("th", titulo), { scope: "row" }), ...valores.map((v) => crear("td", v)));
  return tr;
};
const opcional = (n) => (n === null ? NO_DISPONIBLE : porcentaje(n));
const contarTipo = (m, tipo) => DEDOS.reduce((n, d) => n + (m.por_dedo[d][tipo] ?? 0), 0);

async function mostrarMetricas() {
  const m = await pedir("GET", `/api/metricas/${$("metricas-conjunto").value}`);
  $("metricas").hidden = !m.pruebas;
  if (!m.pruebas) {
    $("exactitud").textContent = "Todavía no hay ejemplos.";
    $("intervalo").textContent = "";
    return;
  }
  $("exactitud").textContent = `${m.aciertos} de ${m.pruebas} posturas correctas (${porcentaje(m.exactitud)})`;
  $("intervalo").textContent =
    `Una postura es correcta si aciertan los cinco dedos. Con ${m.pruebas === 1 ? "una prueba" : `${m.pruebas} pruebas`}, ` +
    `la exactitud real podría estar entre el ${porcentaje(m.intervalo[0])} y el ${porcentaje(m.intervalo[1])}; cuantas más registres, más se estrecha.`;
  const datos = {
    "Izquierda o derecha correcta": `${m.lado_correcto} de ${m.pruebas}`,
    "Mano no detectada": numero(m.sin_mano),
    "Estabilidad durante el segundo": opcional(m.estabilidad),
    "Inferencia (mediana)": medida(m.inferencia_ms, "ms", 1),
    "Retardo hasta la pantalla (mediana)": medida(m.retardo_ms, "ms", 0),
  };
  $("metricas-lista").replaceChildren(
    ...Object.entries(datos).map(([nombre, valor]) => {
      const div = document.createElement("div");
      div.append(crear("dt", nombre), crear("dd", valor));
      return div;
    }),
  );
  $("metricas-dedos").replaceChildren(
    ...DEDOS.map((d) => {
      const p = m.por_dedo[d];
      return fila(d, p.acierto ?? 0, (p.duda ?? 0) + (p["sin mano"] ?? 0), p.contrario ?? 0);
    }),
  );
  const extendidos = (n) => (n === "0" ? "ningún dedo" : n === "1" ? "1 dedo" : `${n} dedos`);
  const grupos = [
    ...Object.entries(m.por_extendidos).map(([k, g]) => [extendidos(k), g]),
    ...Object.entries(m.por_lado).map(([k, g]) => [`mano ${k}`, g]),
    ...Object.entries(m.por_condicion),
  ];
  $("metricas-grupos").replaceChildren(...grupos.map(([k, g]) => fila(k, g.aciertos, g.pruebas)));
}
$("metricas-conjunto").addEventListener("change", () => intentar(mostrarMetricas));

// --- Límites -----------------------------------------------------------------

const campos = LIMITES.map(([clave, extremo, texto]) => {
  const etiqueta = crear("label", texto);
  const entrada = Object.assign(document.createElement("input"), { type: "number", step: 0.01, min: 0, max: 3, required: true });
  etiqueta.append(entrada);
  $("limites").append(etiqueta);
  return { clave, extremo, entrada };
});

function rellenar(u) {
  for (const { clave, extremo, entrada } of campos) entrada.value = extremo ? u[clave][extremo] : u[clave];
}

function leerLimites() {
  if (!$("limites").reportValidity()) return null;
  const u = structuredClone(umbrales);
  for (const { clave, extremo, entrada } of campos) {
    if (extremo) u[clave][extremo] = entrada.valueAsNumber;
    else u[clave] = entrada.valueAsNumber;
  }
  return u;
}

function mostrarConfiguraciones({ configuraciones }) {
  umbrales = configuraciones.find((c) => c.activa).umbrales;
  $("configuraciones").replaceChildren(
    ...configuraciones.map((c) => {
      const li = document.createElement("li");
      li.append(crear("b", c.nombre));
      if (c.activa) li.append(crear("span", "En uso"));
      const boton = (texto, accion) => {
        const b = Object.assign(crear("button", texto), { type: "button" });
        b.setAttribute("aria-label", `${texto} la configuración ${c.nombre}`);
        b.addEventListener("click", () => intentar(accion));
        li.append(b);
      };
      if (!c.activa) {
        boton("Usar", async () => {
          mostrarConfiguraciones(await pedir("POST", `/api/configuraciones/${c.id}/activar`));
          rellenar(umbrales);
          await actualizar();
        });
        if (c.id) boton("Borrar", async () => mostrarConfiguraciones(await pedir("DELETE", `/api/configuraciones/${c.id}`)));
      }
      return li;
    }),
  );
}

let comparados = null;
$("comparar").addEventListener("click", () =>
  intentar(async () => {
    const propuestos = leerLimites();
    if (!propuestos) return;
    const { activos: a, propuestos: p } = await pedir("POST", "/api/comparar", { umbrales: propuestos });
    if (!a.pruebas) throw new Error("Registra antes algún ejemplo de calibración.");
    comparados = propuestos;
    $("comparacion").hidden = false;
    $("comparacion-cuerpo").replaceChildren(
      fila("Posturas correctas", ...[a, p].map((m) => `${m.aciertos} de ${m.pruebas}`)),
      fila("Dedos en duda", contarTipo(a, "duda"), contarTipo(p, "duda")),
      fila("Dedos al revés", contarTipo(a, "contrario"), contarTipo(p, "contrario")),
    );
  }),
);
// Se guarda exactamente lo que se comparó: si cambia algo, hay que comparar otra vez.
$("limites").addEventListener("input", () => ($("comparacion").hidden = true));
$("limites").addEventListener("submit", (e) => e.preventDefault());
$("guardar").addEventListener("submit", (e) => {
  e.preventDefault();
  intentar(async () => {
    mostrarConfiguraciones(await pedir("POST", "/api/configuraciones", { nombre: $("nombre").value, umbrales: comparados }));
    $("nombre").value = "";
    $("comparacion").hidden = true;
  });
});

// --- Ejemplos ----------------------------------------------------------------

async function mostrarEjemplos() {
  const { ejemplos } = await pedir("GET", "/api/ejemplos");
  $("borrar-todos").disabled = !ejemplos.length;
  $("ejemplos").replaceChildren(
    ...ejemplos.map((e) => {
      const li = document.createElement("li");
      const bien = e.resultado.acierta && e.resultado.acierta_lado;
      li.className = bien ? "bien" : "mal";
      const texto = document.createElement("div");
      texto.append(crear("b", describirPostura(e.lado, e.estados)), crear("p", explicar(e)));
      const conjunto = e.conjunto === "calibracion" ? "Calibración" : "Evaluación";
      texto.append(crear("small", [conjunto, new Date(e.creado).toLocaleString("es"), ...e.condiciones].join(" · ")));
      const borrar = Object.assign(crear("button", "Borrar"), { type: "button" });
      borrar.setAttribute("aria-label", `Borrar el ejemplo ${e.id}`);
      borrar.addEventListener("click", () =>
        intentar(async () => {
          await pedir("DELETE", `/api/ejemplos/${e.id}`);
          await actualizar();
        }),
      );
      li.append(texto, borrar);
      return li;
    }),
  );
}

$("borrar-todos").addEventListener("click", () => {
  if (!confirm("¿Borrar todos los ejemplos, de calibración y de evaluación? No se pueden recuperar.")) return;
  intentar(async () => {
    await pedir("DELETE", "/api/ejemplos");
    await actualizar();
  });
});

async function actualizar() {
  $("comparacion").hidden = true;
  await intentar(() => Promise.all([mostrarMetricas(), mostrarEjemplos()]));
}

intentar(async () => {
  mostrarConfiguraciones(await pedir("GET", "/api/configuraciones"));
  rellenar(umbrales);
  await actualizar();
});
