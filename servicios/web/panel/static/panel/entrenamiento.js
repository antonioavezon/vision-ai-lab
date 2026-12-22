// Entrenamiento: las etapas del reconocimiento, una por una y con datos en vivo.
import { actualizarAjustes, prepararAjustes } from "./ajustes.js";
import { borrar, dibujarCapas } from "./capas.js";
import { $, medida, mostrarLista, NO_DISPONIBLE, numero, pedirInterpretacion, porcentaje } from "./comun.js";
import { PanelEstados } from "./estados.js";
import { PanelGeometria } from "./geometria.js";
import { LineaDeTiempo } from "./linea.js";
import { PanelMedidores } from "./medidores.js";
import { PanelVoz } from "./panel_voz.js";
import { TablaPuntos } from "./puntos.js";
import { Visor } from "./visor.js";

const TOTAL = 8;
const PERIODO_MS = 200; // las miniaturas y textos no necesitan 30 cambios por segundo
const ANCHO_MINIATURA = 240;
// Qué se dibuja sobre la imagen en cada etapa. Las dos primeras muestran la original.
const CAPAS = {
  3: ["recuadro", "lado"],
  4: ["huesos", "puntos", "numeros"],
  5: ["huesos", "puntos", "angulos"],
  6: ["huesos", "puntos", "estados"],
  7: ["huesos", "puntos", "estados"],
  8: ["recuadro", "lado", "estados"],
};

let etapa = 1;
let actualizada = 0;

const linea = new LineaDeTiempo($("linea"), $("linea-leyenda"));
const geometria = new PanelGeometria((id) => tabla.elegir(id));
const medidores = new PanelMedidores();
const tabla = new TablaPuntos(
  [new PanelEstados($("estados-cuerpo")), geometria, medidores, linea],
  () => dibujarSobreImagen(),
);

const visor = new Visor({
  anatomia(anatomia) {
    for (const panel of [tabla, geometria]) panel.definirAnatomia(anatomia);
  },
  fotograma() {
    linea.anotar(visor.manos);
    tabla.actualizar(visor.ultimo, visor.manos);
    dibujarSobreImagen();
    actualizar();
  },
  estado() {
    if (visor.ultimo) tabla.actualizar(visor.ultimo, visor.manos, true);
    if (visor.estado) {
      actualizarAjustes(visor.estado);
      medidores.definirLimites(visor.estado.umbrales);
    }
    actualizar(true);
  },
  borrar() {
    tabla.actualizar(null, [], true);
    linea.borrar();
  },
  espejo: aplicarEspejo,
});
prepararAjustes(visor);

// --- Imagen ------------------------------------------------------------------

function dibujarSobreImagen() {
  if (!CAPAS[etapa]) return borrar(visor.capas);
  if (!visor.ultimo || !visor.anatomia) return;
  const capas = Object.fromEntries(CAPAS[etapa].map((c) => [c, true]));
  dibujarCapas(visor.capas, visor.ultimo, visor.anatomia, { capas, espejo: visor.espejo, elegido: tabla.elegido });
}

/** En las etapas 1 y 2 se ve lo que recibe el programa, así que nunca se espeja. */
function aplicarEspejo() {
  const original = !CAPAS[etapa];
  visor.lienzo.classList.toggle("espejado", visor.espejo && !original);
  $("espejo").disabled = original;
  $("nota-imagen").textContent = original
    ? "En esta etapa se ve la imagen original, sin espejar ni dibujos."
    : "El análisis usa siempre la imagen original; el espejo solo cambia cómo la ves.";
  dibujarSobreImagen();
}

$("capas").addEventListener("click", (evento) => {
  if (CAPAS[etapa]?.includes("puntos")) tabla.elegirCerca(...visor.posicion(evento), visor.capas, visor.espejo);
});

// --- Contenido de cada etapa -------------------------------------------------

function preparar(id, ancho, alto) {
  const lienzo = $(id);
  if (lienzo.width !== ancho || lienzo.height !== alto) {
    lienzo.width = ancho;
    lienzo.height = alto;
  }
  return lienzo.getContext("2d", { willReadFrequently: true });
}

function captura() {
  const { ultimo, estado } = visor;
  $("e1-resolucion").textContent = ultimo ? `${ultimo.ancho} × ${ultimo.alto} píxeles` : NO_DISPONIBLE;
  $("e1-formato").textContent = ultimo ? "JPEG (MJPG)" : NO_DISPONIBLE;
  $("e1-tamano").textContent = ultimo ? `${numero(visor.bytes / 1024)} KiB` : NO_DISPONIBLE;
  $("e1-fps").textContent = visor.enMarcha ? medida(estado.ritmo.capturados_fps, "FPS", 1) : NO_DISPONIBLE;
}

function preprocesamiento() {
  const { ultimo, estado } = visor;
  const [w0, h0] = ultimo?.entrada ?? [0, 0]; // la imagen que recibió el modelo
  const datos = w0 * h0 * 3;
  $("e2-matriz").textContent = datos ? `${h0} × ${w0} × 3` : NO_DISPONIBLE;
  $("e2-ganancia").textContent = !datos ? NO_DISPONIBLE : ultimo.ganancia > 1 ? `×${numero(ultimo.ganancia, 1)}` : "No hizo falta";
  $("e2-tamano").textContent = datos ? `${numero(datos / 2 ** 20, 1)} MiB` : NO_DISPONIBLE;
  $("e2-tiempo").textContent = ultimo ? medida(estado?.ritmo.preproceso_ms, "ms", 1) : NO_DISPONIBLE;
  if (!ultimo) {
    $("e2-pixel").textContent = NO_DISPONIBLE;
    for (const id of ["rojo", "verde", "azul", "cambiados", "reducida"]) borrar($(`e2-${id}`));
    return;
  }

  const alto = Math.round((ANCHO_MINIATURA * ultimo.alto) / ultimo.ancho);
  const base = preparar("e2-cambiados", ANCHO_MINIATURA, alto);
  base.drawImage(visor.lienzo, 0, 0, ANCHO_MINIATURA, alto);
  const { data } = base.getImageData(0, 0, ANCHO_MINIATURA, alto);
  // Cada miniatura elige de qué canal toma su rojo, su verde y su azul.
  const canales = { rojo: [0, 0, 0], verde: [1, 1, 1], azul: [2, 2, 2], cambiados: [2, 1, 0] };
  for (const [id, [r, g, b]] of Object.entries(canales)) {
    const pincel = preparar(`e2-${id}`, ANCHO_MINIATURA, alto);
    const salida = pincel.createImageData(ANCHO_MINIATURA, alto);
    for (let i = 0; i < data.length; i += 4) {
      salida.data[i] = data[i + r];
      salida.data[i + 1] = data[i + g];
      salida.data[i + 2] = data[i + b];
      salida.data[i + 3] = 255;
    }
    pincel.putImageData(salida, 0, 0);
  }

  const centro = preparar("e2-reducida", 192, 192);
  const escala = 192 / Math.max(ultimo.ancho, ultimo.alto);
  const [w, h] = [ultimo.ancho * escala, ultimo.alto * escala];
  centro.fillStyle = "#000";
  centro.fillRect(0, 0, 192, 192);
  centro.drawImage(visor.lienzo, (192 - w) / 2, (192 - h) / 2, w, h);
  const [r, g, b] = centro.getImageData(96, 96, 1, 1).data;
  $("e2-pixel").textContent = `${r}, ${g}, ${b}`;
}

function deteccion() {
  const { ultimo, manos } = visor;
  $("e3-resultado").textContent = !ultimo
    ? "La cámara no está entregando imágenes."
    : !ultimo.manos
      ? "La imagen no se ha analizado."
      : ["No se detecta ninguna mano.", "Se detecta una mano.", "Se detectan dos manos."][manos.length];
  $("e3-manos").replaceChildren(
    ...manos.map((m) => {
      const li = document.createElement("li");
      const { x0, y0, x1, y1 } = m.recuadro;
      const [ancho, alto] = [(x1 - x0) * ultimo.ancho, (y1 - y0) * ultimo.alto];
      li.textContent = `Mano ${m.lado}: ocupa ${numero(ancho)} × ${numero(alto)} píxeles, el ${porcentaje((x1 - x0) * (y1 - y0))} de la imagen.`;
      return li;
    }),
  );
}

function puntos() {
  const { mano } = tabla;
  if (!mano) return;
  const { ancho, alto } = visor.ultimo;
  const { x0, y0, x1, y1 } = mano.recuadro;
  const lado = Math.max((x1 - x0) * ancho, (y1 - y0) * alto);
  const pincel = preparar("e4-recorte", 224, 224);
  pincel.fillStyle = "#000";
  pincel.fillRect(0, 0, 224, 224);
  pincel.drawImage(
    visor.lienzo,
    ((x0 + x1) / 2) * ancho - lado / 2,
    ((y0 + y1) / 2) * alto - lado / 2,
    lado,
    lado,
    0,
    0,
    224,
    224,
  );
  $("e4-lado").textContent =
    `El modelo cree que es la mano ${mano.lado_modelo} (confianza: ${porcentaje(mano.confianza_lado)}). ` +
    "Es la única confianza que entrega: no hay una por punto ni por dedo.";
}

new PanelVoz(() => $("e8-texto").textContent);

let interpretando = false;
async function interpretacion() {
  if (interpretando) return; // una petición a la vez
  interpretando = true;
  try {
    const { texto, frases } = await pedirInterpretacion();
    if ($("e8-texto").textContent !== texto) $("e8-texto").textContent = texto;
    mostrarLista($("e8-frases"), frases.map((f) => [f.origen, f.texto]));
  } catch {
    $("e8-texto").textContent = "No se pudo obtener la descripción.";
    $("e8-frases").replaceChildren();
  } finally {
    interpretando = false;
  }
}

// Las etapas 5, 6 y 7 se actualizan con los paneles que comparten con «Cámara».
const CONTENIDO = { 1: captura, 2: preprocesamiento, 3: deteccion, 4: puntos, 8: interpretacion };

function actualizar(yaMismo = false) {
  const ahora = performance.now();
  if (!yaMismo && ahora - actualizada < PERIODO_MS) return;
  actualizada = ahora;
  CONTENIDO[etapa]?.();
}

// --- Navegación --------------------------------------------------------------

function irA(numeroEtapa, enfocar) {
  etapa = numeroEtapa;
  for (let i = 1; i <= TOTAL; i++) $(`etapa-${i}`).hidden = i !== etapa;
  for (const a of document.querySelectorAll(".etapas-nav a")) {
    if (a.dataset.etapa === String(etapa)) a.setAttribute("aria-current", "step");
    else a.removeAttribute("aria-current");
  }
  $("etapa-anterior").hidden = etapa === 1;
  $("etapa-anterior").href = `#${etapa - 1}`;
  // Tras la última, sigue la calibración, que tiene su propia página.
  $("etapa-siguiente").href = etapa < TOTAL ? `#${etapa + 1}` : "calibracion/";
  aplicarEspejo();
  actualizar(true);
  if (enfocar) $(`t-etapa-${etapa}`).focus({ preventScroll: true });
}

const etapaDeLaDireccion = () => Math.min(Math.max(parseInt(location.hash.slice(1), 10) || 1, 1), TOTAL);
addEventListener("hashchange", () => irA(etapaDeLaDireccion(), true));
irA(etapaDeLaDireccion(), false);
