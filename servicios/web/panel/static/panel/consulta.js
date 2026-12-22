// Consulta: preguntas en español sobre la imagen actual, la congelada o un resultado anterior.
import { Animo, preguntaPorAnimo } from "./animo.js";
import { dibujarCapas } from "./capas.js";
import { $, pedir } from "./comun.js";
import { PanelVoz } from "./panel_voz.js";
import { Historial } from "./historial.js";
import { Visor } from "./visor.js";

const CAPAS = { recuadro: true, lado: true, huesos: true, puntos: true, caraRecuadro: true, caraRasgos: true };
const MAXIMO = 30;

// --- Visor -------------------------------------------------------------------

const historial = new Historial(mostrarMomentos);
const visor = new Visor({
  conectar: () => visor.analizarCara(true),
  fotograma: dibujar,
  estado() {
    animo.actualizar();
    if (!visor.estado) return;
    const congelada = visor.estado.camara.estado === "pausada";
    $("momento").options[0].text = congelada ? "La imagen congelada" : "La imagen actual";
    historial.actualizar(visor.estado);
  },
  espejo: aplicarEspejo,
});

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

/** Añade los resultados anteriores al menú, sin perder el elegido. */
function mostrarMomentos(eventos) {
  const menu = $("momento");
  const elegido = menu.value;
  const grupo = Object.assign(document.createElement("optgroup"), { label: "Resultados anteriores" });
  grupo.append(...eventos.map((e) => new Option(`${e.hora} · ${e.texto}`, e.id)));
  menu.querySelector("optgroup")?.remove();
  if (eventos.length) menu.append(grupo);
  menu.value = elegido;
  if (menu.selectedIndex < 0) menu.value = ""; // el elegido era tan antiguo que se descartó
}

let ultimaRespuesta = "";
const voz = new PanelVoz(() => ultimaRespuesta);
const animo = new Animo(visor, {
  alPulsar: () => voz.despertar(),
  alResponder: (r) => mostrarAnimo("¿Cómo me siento?", r),
});

const mostrarAnimo = (pregunta, r) =>
  mostrarRespuesta(pregunta, {
    texto: r.texto,
    origen: "Cálculo",
    momento: "Expresión del rostro",
    datos: r.motivo,
    entendida: true,
  });

// --- Preguntas ---------------------------------------------------------------

const crear = (etiqueta, clase, texto) =>
  Object.assign(document.createElement(etiqueta), { className: clase, textContent: texto });

function mostrarRespuesta(pregunta, r) {
  const li = document.createElement("li");
  if (!r.entendida) li.className = "sin-respuesta";
  li.append(crear("p", "pregunta", pregunta), crear("p", "respuesta", r.texto));
  const pie = crear("p", "nota", "");
  const origen = crear("span", "origen", r.origen);
  origen.dataset.origen = r.origen;
  pie.append(origen, r.momento);
  li.append(pie);
  if (r.datos) {
    const detalle = document.createElement("details");
    detalle.append(crear("summary", "", "Datos usados"), crear("p", "nota", r.datos));
    li.append(detalle);
  }
  ultimaRespuesta = r.texto;
  if (voz.modo !== "no") voz.decir(r.texto);
  $("sin-respuestas").hidden = true;
  $("respuestas").prepend(li);
  li.scrollIntoView({ block: "nearest", behavior: "smooth" }); // en el móvil puede quedar más abajo
  while ($("respuestas").children.length > MAXIMO) $("respuestas").lastChild.remove();
}

async function preguntar(pregunta) {
  voz.despertar(); // dentro del toque: después, el navegador podría impedir el sonido
  visor.avisar("");
  const evento = $("momento").value ? Number($("momento").value) : null;
  if (evento === null && preguntaPorAnimo(pregunta)) {
    const r = await animo.preguntar();
    if (r) mostrarAnimo(pregunta, r);
    else visor.avisar($("animo-texto").textContent);
    return;
  }
  try {
    mostrarRespuesta(pregunta, await pedir("POST", "/api/consulta", { pregunta, evento }));
  } catch (error) {
    mostrarRespuesta(pregunta, { texto: error.message, origen: "Sistema", momento: "Sin datos", entendida: false });
  }
}

$("preguntar").addEventListener("submit", (e) => {
  e.preventDefault();
  const texto = $("pregunta").value.trim();
  if (!texto) return;
  $("pregunta").value = "";
  preguntar(texto);
});
for (const boton of document.querySelectorAll("[data-pregunta]")) {
  boton.addEventListener("click", () => {
    $("pregunta").value = boton.dataset.pregunta;
    // Se enfoca el botón y no el campo, que en el móvil abriría el teclado.
    $("enviar").focus({ preventScroll: true });
    $("preguntar").scrollIntoView({ block: "nearest", behavior: "smooth" });
  });
}
