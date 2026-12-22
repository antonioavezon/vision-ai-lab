// Configurar: video, imagen y voz.
import { dibujarCapas } from "./capas.js";
import { $, numero, pedir, porcentaje, preferencias } from "./comun.js";
import { Seleccion } from "./seleccion.js";
import { Visor } from "./visor.js";
import { Voz } from "./voz.js";

const CAPAS = { recuadro: true, huesos: true, puntos: true };

// --- Video -------------------------------------------------------------------

const visor = new Visor({
  fotograma: dibujar,
  estado() {
    seleccion.actualizar();
    if (!visor.estado) return;
    if (document.activeElement !== $("limite")) $("limite").value = visor.estado.proteccion.limite_c;
    cargarImagen();
  },
  espejo: aplicarEspejo,
});
const seleccion = new Seleccion(visor);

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

/** Ejecuta una acción y muestra el error, si lo hay. */
async function intentar(accion) {
  visor.avisar("");
  try {
    return await accion();
  } catch (error) {
    visor.avisar(error.message);
  }
}

$("temperatura").addEventListener("submit", (e) => {
  e.preventDefault();
  $("limite").blur();
  intentar(() => pedir("POST", "/api/preferencias/temperatura", { grados: $("limite").valueAsNumber }));
});

// --- Imagen ------------------------------------------------------------------

const RUTA_IMAGEN = "/api/preferencias/imagen";
let camaraMostrada = null;

/** Muestra los ajustes de la cámara elegida. Solo los pide si cambió de cámara. */
async function cargarImagen() {
  const camara = $("camara").value || null;
  if (camara === camaraMostrada) return;
  camaraMostrada = camara;
  if (!camara) return mostrarControles([]);
  try {
    const { controles } = await pedir("GET", `${RUTA_IMAGEN}?camara=${encodeURIComponent(camara)}`);
    mostrarControles(controles);
  } catch (error) {
    mostrarControles([]);
    $("imagen-vacio").textContent = error.message;
  }
}

function mostrarControles(controles) {
  $("imagen-vacio").hidden = controles.length > 0;
  $("imagen-vacio").textContent = "Esta cámara no ofrece ajustes de imagen.";
  $("imagen-restablecer").hidden = !controles.length;
  const enfocado = document.activeElement?.id;
  $("controles-imagen").replaceChildren(...controles.map(crearControl));
  if (enfocado?.startsWith("imagen-")) $(enfocado)?.focus(); // para seguir con el teclado
}

function cambiar(id, valor) {
  return intentar(async () => {
    const datos = { camara: camaraMostrada, valores: { [id]: valor } };
    // La respuesta trae todos: un modo automático puede bloquear o liberar a otros.
    mostrarControles((await pedir("POST", RUTA_IMAGEN, datos)).controles);
  });
}

function crearControl(c) {
  const id = `imagen-${c.id}`;
  const caja = document.createElement("div");
  caja.className = "deslizador";
  const etiqueta = Object.assign(document.createElement("label"), { htmlFor: id, textContent: c.nombre });
  let entrada;
  if (c.tipo === "si_no") {
    entrada = Object.assign(document.createElement("input"), { type: "checkbox", checked: c.valor === 1 });
    entrada.addEventListener("change", () => cambiar(c.id, entrada.checked ? 1 : 0));
    etiqueta.className = "casilla";
    etiqueta.prepend(entrada, " ");
    caja.append(etiqueta);
  } else if (c.tipo === "opciones") {
    entrada = document.createElement("select");
    entrada.append(...Object.entries(c.opciones).map(([v, texto]) => new Option(texto, v)));
    entrada.value = c.valor;
    entrada.addEventListener("change", () => cambiar(c.id, Number(entrada.value)));
    caja.append(etiqueta, entrada);
  } else {
    entrada = Object.assign(document.createElement("input"), { type: "range", min: c.minimo, max: c.maximo, step: c.paso });
    entrada.value = c.valor;
    const valor = Object.assign(document.createElement("output"), { textContent: ` ${numero(c.valor)}` });
    etiqueta.append(":", valor);
    entrada.addEventListener("input", () => (valor.textContent = ` ${numero(entrada.valueAsNumber)}`));
    entrada.addEventListener("change", () => cambiar(c.id, entrada.valueAsNumber));
    caja.append(etiqueta, entrada);
  }
  entrada.id = id;
  entrada.disabled = !c.activo;
  if (!c.activo) caja.append(Object.assign(document.createElement("p"), { className: "nota", textContent: "Lo decide la cámara mientras esté en automático." }));
  return caja;
}

$("imagen-restablecer").addEventListener("click", () =>
  intentar(async () => mostrarControles((await pedir("DELETE", RUTA_IMAGEN, { camara: camaraMostrada })).controles)),
);

// --- Voz ---------------------------------------------------------------------

const voz = new Voz({
  sonar(suena) {
    $("callar").hidden = !suena;
    if (!suena) $("avance").textContent = "";
  },
  aviso: (texto) => ($("voz-aviso").textContent = texto),
  avance: (actual, total) => ($("avance").textContent = total > 1 ? `Parte ${actual} de ${total}` : ""),
});
const opciones = [...document.querySelectorAll("[name=voz]")];
const guardada = preferencias().voz;

function mostrarVoz() {
  $("voz-encendida").checked = voz.encendida;
  $("voz-encendida-texto").textContent = voz.encendida ? "Voz encendida" : "Voz apagada";
  $("voz-ajustes").inert = !voz.encendida;
  $("voz-volumen-valor").textContent = porcentaje($("voz-volumen").value / 100);
  $("voz-velocidad-valor").textContent = `${numero($("voz-velocidad").valueAsNumber, 1)}×`;
}

const guardarVoz = (cambio) => intentar(() => pedir("POST", "/api/preferencias/voz", cambio));

$("voz-volumen").value = voz.volumen * 100;
$("voz-velocidad").value = guardada.velocidad;
for (const o of opciones) o.checked = o.value === guardada.id;
mostrarVoz();

$("voz-encendida").addEventListener("change", () => {
  voz.encendida = $("voz-encendida").checked;
  $("voz-aviso").textContent = "";
  mostrarVoz();
});
$("voz-volumen").addEventListener("input", () => {
  voz.volumen = $("voz-volumen").value / 100;
  mostrarVoz();
});
$("voz-velocidad").addEventListener("input", mostrarVoz);
$("voz-velocidad").addEventListener("change", () => guardarVoz({ velocidad: $("voz-velocidad").valueAsNumber }));
for (const o of opciones) o.addEventListener("change", () => guardarVoz({ id: o.value }));

/** Usa los valores que se ven en la página, aunque todavía se estén guardando. */
const decir = (texto, id) => voz.decir(texto, { ajustes: { voz: id, velocidad: $("voz-velocidad").valueAsNumber } });

for (const boton of document.querySelectorAll("[data-probar]")) {
  boton.addEventListener("click", () => decir($("frase").textContent, boton.dataset.probar));
}
$("leer").addEventListener("click", () => {
  const texto = $("texto-libre").value.trim();
  if (!texto) return $("texto-libre").focus();
  decir(texto, opciones.find((o) => o.checked).value);
});
$("callar").addEventListener("click", () => voz.callar());
