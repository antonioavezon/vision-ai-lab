// Calibración y evaluación: ejemplos etiquetados, métricas y límites, de las manos o de la cara.
import { dibujarCapas } from "./capas.js";
import { Cancelada, Captura } from "./captura.js";
import { $, medida, NO_DISPONIBLE, numero, pedir, porcentaje, recordarCasilla } from "./comun.js";
import { crear, fila } from "./tablas.js";
import { CARA } from "./tema_cara.js";
import { MANOS } from "./tema_manos.js";
import { Visor } from "./visor.js";

const TEMA = document.querySelector("[data-tema-pagina]").dataset.temaPagina === "cara" ? CARA : MANOS;

let umbrales = null; // los que se están usando

// --- Visor -------------------------------------------------------------------

const visor = new Visor({
  conectar: () => visor.analizarCara(TEMA.analizarCara),
  fotograma() {
    captura.anotar();
    dibujar();
    $("ahora").textContent = TEMA.ahora(visor);
  },
  borrar: () => ($("ahora").textContent = ""),
  espejo: aplicarEspejo,
});
const captura = new Captura(visor, TEMA);

function dibujar() {
  if (visor.ultimo && visor.anatomia) {
    dibujarCapas(visor.capas, visor.ultimo, visor.anatomia, { capas: TEMA.capas, espejo: visor.espejo });
  }
}

function aplicarEspejo() {
  visor.lienzo.classList.toggle("espejado", visor.espejo);
  dibujar();
}
aplicarEspejo();

// --- Servidor ----------------------------------------------------------------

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

function alAutorizar() {
  $("formulario").disabled = !$("autorizo").checked;
}
recordarCasilla($("autorizo"), `autorizo-ejemplos-${TEMA === CARA ? "cara" : "manos"}`, false, alAutorizar);
alAutorizar();

async function guardar(esperado, medido) {
  const condiciones = [...document.querySelectorAll("[name=condicion]:checked")].map((c) => c.value);
  return pedir("POST", `${TEMA.api}/ejemplos`, {
    autorizo: $("autorizo").checked,
    conjunto: $("conjunto").value,
    ...esperado,
    condiciones,
    ...medido,
  });
}

/** Registra varios ejemplos seguidos. Si no se ve lo que se busca, repite una vez. */
async function sesion(esperados, segundos) {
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
    for (const [i, esperado] of esperados.entries()) {
      const titulo = TEMA.describir(esperado);
      $("registro").textContent = `${i + 1} de ${esperados.length}. ${titulo}.`;
      let medido = await captura.registrar(titulo, segundos);
      if (!medido.cuadros.length) {
        captura.mostrar(`${TEMA.noVista} Se repite una vez.`, "", "mal");
        await new Promise((f) => setTimeout(f, 1500));
        medido = await captura.registrar(titulo, segundos);
      }
      const ejemplo = await guardar(esperado, medido);
      hechos++;
      aciertos += ejemplo.resultado.acierta;
      const bien = TEMA.correcto(ejemplo);
      captura.mostrar(TEMA.explicar(ejemplo), "", bien ? "bien" : "mal");
      await new Promise((f) => setTimeout(f, bien ? 900 : 2200));
    }
    $("registro").textContent = `Terminado: ${aciertos} de ${hechos} correctas.`;
  } catch (error) {
    $("registro").textContent = `Se guardaron ${hechos} de ${esperados.length} ejemplos.`;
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
  boton.addEventListener("click", () => sesion(TEMA.sesion(boton.dataset.guiada), 4));
}
$("registrar").addEventListener("click", () => sesion([TEMA.unico()], 3));
$("cancelar").addEventListener("click", () => (captura.cancelada = true));

// --- Resultados --------------------------------------------------------------

const opcional = (n) => (n === null ? NO_DISPONIBLE : porcentaje(n));

async function mostrarMetricas() {
  const m = await pedir("GET", `${TEMA.api}/metricas/${$("metricas-conjunto").value}`);
  $("metricas").hidden = !m.pruebas;
  if (!m.pruebas) {
    $("exactitud").textContent = "Todavía no hay ejemplos.";
    $("intervalo").textContent = "";
    return;
  }
  $("exactitud").textContent = `${m.aciertos} de ${m.pruebas} pruebas correctas (${porcentaje(m.exactitud)})`;
  $("intervalo").textContent =
    `${TEMA.criterio} Con ${m.pruebas === 1 ? "una prueba" : `${m.pruebas} pruebas`}, ` +
    `la exactitud real podría estar entre el ${porcentaje(m.intervalo[0])} y el ${porcentaje(m.intervalo[1])}; cuantas más registres, más se estrecha.`;
  const datos = {
    ...TEMA.datos(m),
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
  TEMA.mostrarDetalle(m);
  $("metricas-grupos").replaceChildren(...TEMA.grupos(m).map(([k, g]) => fila(k, g.aciertos, g.pruebas)));
}
$("metricas-conjunto").addEventListener("change", () => intentar(mostrarMetricas));

// --- Límites -----------------------------------------------------------------

const campos = TEMA.limites.map(([clave, extremo, texto]) => {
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
          mostrarConfiguraciones(await pedir("POST", `${TEMA.api}/configuraciones/${c.id}/activar`));
          rellenar(umbrales);
          await actualizar();
        });
        if (c.id) boton("Borrar", async () => mostrarConfiguraciones(await pedir("DELETE", `${TEMA.api}/configuraciones/${c.id}`)));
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
    const { activos: a, propuestos: p } = await pedir("POST", `${TEMA.api}/comparar`, { umbrales: propuestos });
    if (!a.pruebas) throw new Error("Registra antes algún ejemplo de calibración.");
    comparados = propuestos;
    $("comparacion").hidden = false;
    $("comparacion-cuerpo").replaceChildren(
      fila("Correctas", ...[a, p].map((m) => `${m.aciertos} de ${m.pruebas}`)),
      ...TEMA.comparacion(a, p),
    );
  }),
);
// Se guarda exactamente lo que se comparó: si cambia algo, hay que comparar otra vez.
$("limites").addEventListener("input", () => ($("comparacion").hidden = true));
$("limites").addEventListener("submit", (e) => e.preventDefault());
$("guardar").addEventListener("submit", (e) => {
  e.preventDefault();
  intentar(async () => {
    mostrarConfiguraciones(await pedir("POST", `${TEMA.api}/configuraciones`, { nombre: $("nombre").value, umbrales: comparados }));
    $("nombre").value = "";
    $("comparacion").hidden = true;
  });
});

// --- Ejemplos ----------------------------------------------------------------

async function mostrarEjemplos() {
  const { ejemplos } = await pedir("GET", `${TEMA.api}/ejemplos`);
  $("borrar-todos").disabled = !ejemplos.length;
  $("ejemplos").replaceChildren(
    ...ejemplos.map((e) => {
      const li = document.createElement("li");
      const bien = TEMA.correcto(e);
      li.className = bien ? "bien" : "mal";
      const texto = document.createElement("div");
      texto.append(crear("b", TEMA.describir(e)), crear("p", TEMA.explicar(e)));
      const conjunto = e.conjunto === "calibracion" ? "Calibración" : "Evaluación";
      texto.append(crear("small", [conjunto, new Date(e.creado).toLocaleString("es"), ...e.condiciones].join(" · ")));
      const borrar = Object.assign(crear("button", "Borrar"), { type: "button" });
      borrar.setAttribute("aria-label", `Borrar el ejemplo ${e.id}`);
      borrar.addEventListener("click", () =>
        intentar(async () => {
          await pedir("DELETE", `${TEMA.api}/ejemplos/${e.id}`);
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
    await pedir("DELETE", `${TEMA.api}/ejemplos`);
    await actualizar();
  });
});

async function actualizar() {
  $("comparacion").hidden = true;
  await intentar(() => Promise.all([mostrarMetricas(), mostrarEjemplos()]));
}

intentar(async () => {
  mostrarConfiguraciones(await pedir("GET", `${TEMA.api}/configuraciones`));
  rellenar(umbrales);
  await actualizar();
});
