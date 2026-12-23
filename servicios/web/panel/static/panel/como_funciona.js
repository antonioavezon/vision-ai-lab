// Cómo funciona: las etapas del reconocimiento, una por una y con datos en vivo.
import { Animo } from "./animo.js";
import { actualizarAjustes, prepararAjustes } from "./ajustes.js";
import { borrar, dibujarCapas } from "./capas.js";
import { $, medida, mostrarLista, NO_DISPONIBLE, numero, pedirInterpretacion, porcentaje } from "./comun.js";
import { PanelesCara } from "./cara.js";
import { PanelEstados } from "./estados.js";
import { PanelGeometria } from "./geometria.js";
import { Guia } from "./guia.js";
import "./codigo.js";
import { barra, barrasDeDistancia, traducirRasgo } from "./distancias.js";
import { cuadrados, dibujarDeteccion, LeccionDeteccion } from "./leccion_deteccion.js";
import { LeccionDedo } from "./leccion_dedo.js";
import { dibujarZona, LeccionImagen } from "./leccion_imagen.js";
import { LineaDeTiempo } from "./linea.js";
import { LineaDeCara } from "./linea_cara.js";
import { VistaMalla } from "./malla3d.js";
import { PanelMedidores } from "./medidores.js";
import { PanelVoz } from "./panel_voz.js";
import { TablaPuntos } from "./puntos.js";
import { dibujarSenales } from "./senales.js";
import { Temporizador } from "./temporizador.js";
import { Visor } from "./visor.js";

const ETAPAS = [1, 2, 3, 4, 5, 6, 7, 8, 10]; // la 9 tiene su propia página
const PERIODO_MS = 200; // las miniaturas y textos no necesitan 30 cambios por segundo
const ANCHO_MINIATURA = 240;
// Qué se dibuja sobre la imagen en cada etapa. Las dos primeras muestran la original, sin espejar.
const CAPAS = {
  manos: {
    1: ["zona"],
    2: ["zona"],
    3: ["recuadro", "lado", "medidas"],
    4: ["huesos", "puntos", "numeros"],
    5: ["huesos", "puntos", "dedo", "vectores", "arco"],
    6: ["huesos", "puntos", "dedo", "punta", "media", "estado"],
    7: ["huesos", "puntos", "estados"],
    8: ["recuadro", "lado", "estados"],
    10: ["huesos", "puntos", "postura"],
  },
  cara: {
    1: ["zona"],
    2: ["zona"],
    3: ["caraRecuadro", "medidas", "cuadrados"],
    4: ["caraMalla", "caraNumeros"],
    5: ["caraRasgos", "caraPuntos"],
    6: ["caraRasgos", "caraGestos"],
    7: ["caraRasgos", "caraExpresion"],
    8: ["caraRecuadro", "caraExpresion"],
    10: ["caraRasgos", "caraExpresion"],
  },
};

// Otras que se pueden añadir. Las que faltan en NOMBRE_CAPA no se ofrecen en esa etapa.
const CAPAS_EXTRA = {
  manos: { 1: [], 2: [], 3: ["puntos"], 4: ["dedos", "coordenadas"], 5: ["articulaciones", "angulos", "distancias"], 6: ["recta", "estados"], 7: ["lado"], 8: ["puntos"], 10: ["lado"] },
  cara: { 1: [], 2: [], 3: ["caraRasgos"], 4: ["caraRasgos", "caraPuntos"], 5: ["caraMalla", "caraGestos"], 6: ["caraExpresion"], 7: ["caraGestos"], 8: ["caraGestos"], 10: ["caraGestos"] },
};
const NOMBRE_CAPA = {
  zona: "Zona elegida",
  medidas: "Ancho y alto",
  cuadrados: "Los tres cuadrados",
  recuadro: "Recuadro",
  lado: "Qué mano es",
  huesos: "Huesos",
  puntos: "Puntos",
  numeros: "Números",
  dedos: "Nombres",
  coordenadas: "Coordenadas",
  angulos: "Todos los ángulos",
  distancias: "Largo de los huesos",
  estados: "Estado de todos",
  postura: "Postura enseñada",
  dedo: "Dedo elegido",
  articulaciones: "Articulaciones",
  vectores: "Direcciones",
  arco: "Ángulo",
  punta: "Distancia a la punta",
  media: "Distancia al medio",
  recta: "Línea recta",
  estado: "Su estado",
  caraRecuadro: "Recuadro",
  caraRasgos: "Zonas",
  caraMalla: "Malla",
  caraPuntos: "Los 478 puntos",
  caraNumeros: "Números",
  caraGestos: "Gestos",
  caraExpresion: "Expresión",
};
const DE_LECCION = ["dedo", "articulaciones", "vectores", "arco", "punta", "media", "recta", "estado"];

// Tercer tema: solo existe si la prueba de concepto de identificación está activada.
const PARTE_IDENTIDAD = document.querySelector('[data-tema="identidad"]') && (await import("./experimental/identidad.js"));
if (PARTE_IDENTIDAD) {
  CAPAS.identidad = PARTE_IDENTIDAD.CAPAS;
  CAPAS_EXTRA.identidad = PARTE_IDENTIDAD.CAPAS_EXTRA;
  Object.assign(NOMBRE_CAPA, PARTE_IDENTIDAD.NOMBRES);
}

const esOriginal = () => tema !== "identidad" && etapa <= 2;

let tema = "manos";
let etapa = 1;
let actualizada = 0;
let senalado = null; // partes que se están explicando; mandan sobre las capas elegidas

const linea = new LineaDeTiempo($("linea"), $("linea-leyenda"));
const geometria = new PanelGeometria((id) => tabla.elegir(id));
const medidores = new PanelMedidores();
const leccion = new LeccionDedo((id) => tabla.fijar(id));
const tabla = new TablaPuntos(
  [new PanelEstados($("estados-cuerpo")), geometria, medidores, linea, leccion],
  () => dibujarSobreImagen(),
);

const cara = new PanelesCara(() => dibujarSobreImagen());
const lineaCara = new LineaDeCara($("cara-linea"), $("cara-linea-leyenda"));

const visor = new Visor({
  conectar: () => (tema === "identidad" ? identidad.entrar(etapa) : visor.analizarCara(tema === "cara")),
  anatomia(anatomia) {
    for (const panel of [tabla, geometria, leccion, cara]) panel.definirAnatomia(anatomia);
  },
  fotograma() {
    linea.anotar(visor.manos);
    lineaCara.anotar(visor.cara);
    tabla.actualizar(visor.ultimo, visor.manos);
    cara.actualizar(visor.ultimo, visor.estado?.rostro);
    dibujarSobreImagen();
    imagen.fotograma();
    for (const m of mallas) m.pintar();
    identidad?.actualizar();
    identidad?.animar();
    actualizar();
  },
  estado() {
    if (visor.ultimo) tabla.actualizar(visor.ultimo, visor.manos, true);
    cara.actualizar(visor.ultimo, visor.estado?.rostro, true);
    animo.actualizar();
    if (visor.estado) {
      lineaCara.exigencias = visor.estado.rostro.exigencias;
      actualizarAjustes(visor.estado);
      medidores.definirLimites(visor.estado.umbrales);
      leccion.definirLimites(visor.estado.umbrales);
    }
    actualizar(true);
  },
  borrar() {
    tabla.actualizar(null, [], true);
    cara.actualizar(null, null, true);
    linea.borrar();
    lineaCara.borrar();
    identidad?.actualizar(true);
  },
  espejo: aplicarEspejo,
});
prepararAjustes(visor);
const mallas = [...document.querySelectorAll("[data-malla]")].map((caja) => new VistaMalla(caja, visor));

const voz = new PanelVoz(() => $("e8-texto").textContent);
const animo = new Animo(visor, new Temporizador(visor, voz.voz), {
  alPulsar: () => voz.despertar(),
  alResponder: (r) => voz.modo !== "no" && voz.decir(r.texto),
});

const imagen = new LeccionImagen(visor, dibujarSobreImagen);
const deteccionVista = new LeccionDeteccion(visor);
const guias = [...document.querySelectorAll(".guia")].map((caja) => new Guia(caja, voz.voz, senalar));
// Pasar por un número o por un paso del cálculo señala en la imagen de dónde sale.
for (const e of document.querySelectorAll(".etapa")) {
  e.addEventListener("pointerover", ({ target }) => {
    if (guias.some((g) => g.activa)) return;
    const suyo = target.closest("[data-senal]");
    if (suyo) senalar(suyo.dataset.senal.split(" "));
    else if (senalado) senalar(null);
  });
  e.addEventListener("pointerleave", () => !guias.some((g) => g.activa) && senalado && senalar(null));
}

const identidad = PARTE_IDENTIDAD && new PARTE_IDENTIDAD.Identidad(visor, dibujarSobreImagen);

// --- Imagen ------------------------------------------------------------------

function dibujarSobreImagen() {
  if (tema === "identidad") return dibujarIdentidad(new Set(senalado ?? capasElegidas()));
  // Desde la etapa 4, el esqueleto acompaña a lo que se señala.
  const base = tema === "manos" && etapa >= 4 ? ["huesos", "puntos"] : [];
  const elegidas = senalado ? [...base, ...senalado] : [...capasElegidas()];
  if (!visor.ultimo || !visor.anatomia) return;
  const capas = Object.fromEntries(elegidas.map((c) => [c, true]));
  const elegidos = tema === "cara" ? { puntoCara: cara.punto } : { elegido: tabla.elegido };
  dibujarCapas(visor.capas, visor.ultimo, visor.anatomia, { capas, espejo: visor.espejo, ...elegidos });
  const todas = new Set(elegidas);
  if (esOriginal()) return todas.has("zona") && imagen.zona && dibujarZona(visor.capas, imagen.zona);
  if (etapa === 3) dibujarDeteccion(visor.capas, visor.ultimo, { partes: todas, tema, espejo: visor.espejo });
  const partes = new Set(elegidas.filter((c) => DE_LECCION.includes(c) || c.startsWith("vector")));
  if (tabla.mano && partes.size) {
    dibujarSenales(visor.capas, visor.anatomia, { mano: tabla.mano, ...leccion.seleccion, partes, espejo: visor.espejo });
  }
}

/** Los puntos y la malla son los de MediaPipe; lo demás, del canal de identificación. */
function dibujarIdentidad(partes) {
  const capas = { caraMalla: partes.has("malla"), caraRasgos: partes.has("zonas"), caraPuntos: partes.has("puntos478") };
  dibujarCapas(visor.capas, { ...visor.ultimo, manos: [] }, visor.anatomia, { capas, espejo: visor.espejo });
  identidad.dibujar(visor.capas, partes, visor.espejo);
}

// --- Qué se dibuja: lo elige la persona y, durante una explicación, la propia explicación ---

const elegidasPorEtapa = new Map(); // mientras la página esté abierta
function capasElegidas() {
  const clave = `${tema}-${etapa}`;
  if (!elegidasPorEtapa.has(clave)) elegidasPorEtapa.set(clave, new Set(CAPAS[tema][etapa] ?? []));
  return elegidasPorEtapa.get(clave);
}

function ofrecerCapas() {
  const disponibles = CAPAS[tema][etapa] ? [...CAPAS[tema][etapa], ...CAPAS_EXTRA[tema][etapa]] : [];
  $("capas-elegibles").hidden = !disponibles.length;
  const elegidas = capasElegidas();
  $("capas-elegibles").querySelector("div").replaceChildren(
    ...disponibles.map((capa) => {
      const etiqueta = Object.assign(document.createElement("label"), { className: "casilla" });
      const casilla = Object.assign(document.createElement("input"), { type: "checkbox", checked: elegidas.has(capa) });
      casilla.addEventListener("change", () => {
        elegidas[casilla.checked ? "add" : "delete"](capa);
        dibujarSobreImagen();
      });
      etiqueta.append(casilla, ` ${NOMBRE_CAPA[capa]}`);
      return etiqueta;
    }),
  );
}

/** Destaca unas partes en la imagen y en el panel; con null se vuelve a lo elegido. */
function senalar(partes) {
  senalado = partes;
  const paso = partes?.find((x) => x.startsWith("paso"));
  if (paso) identidad.irAlPaso(Number(paso.slice(4)));
  for (const e of document.querySelectorAll("[data-destaca]")) {
    e.classList.toggle("senalado", Boolean(partes?.includes(e.dataset.destaca)));
  }
  dibujarSobreImagen();
}

/** En las etapas 1 y 2 se ve lo que recibe el programa, así que nunca se espeja. */
function aplicarEspejo() {
  const original = esOriginal();
  visor.lienzo.classList.toggle("espejado", visor.espejo && !original);
  $("espejo").disabled = original;
  $("nota-imagen").textContent = original
    ? "En esta etapa se ve la imagen original, sin espejar. Toca un punto para examinarlo."
    : "El análisis usa siempre la imagen original; el espejo solo cambia cómo la ves.";
  dibujarSobreImagen();
}

$("capas").addEventListener("click", (evento) => {
  if (esOriginal()) return visor.ultimo && imagen.elegir(visor.posicion(evento));
  if (CAPAS[tema][etapa] && capasElegidas().has("puntos")) tabla.elegirCerca(...visor.posicion(evento), visor.capas, visor.espejo);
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
  imagen.pintar();
  if (!ultimo) $("e1-sin").textContent = NO_DISPONIBLE;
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
  imagen.pintar();
  if (!ultimo) {
    for (const id of ["rojo", "verde", "azul", "cambiados"]) borrar($(`e2-${id}`));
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
  deteccionVista.actualizar("manos");
  if (!ultimo) return borrar($("e3-entrada"));
  const centro = preparar("e3-entrada", 192, 192);
  const escala = 192 / Math.max(ultimo.ancho, ultimo.alto);
  const [w, h] = [ultimo.ancho * escala, ultimo.alto * escala];
  centro.fillStyle = "#000";
  centro.fillRect(0, 0, 192, 192);
  centro.drawImage(visor.lienzo, (192 - w) / 2, (192 - h) / 2, w, h);
}

// --- Contenido de las etapas de la cara --------------------------------------

/** Recorta una zona cuadrada de la imagen original y la muestra a «tamano» píxeles. */
function recortar(id, x, y, lado, tamano) {
  const pincel = preparar(id, tamano, tamano);
  pincel.fillStyle = "#000";
  pincel.fillRect(0, 0, tamano, tamano);
  pincel.drawImage(visor.lienzo, x, y, lado, lado, 0, 0, tamano, tamano);
}

function deteccionCara() {
  const { ultimo } = visor;
  const c = visor.cara;
  $("e3c-resultado").textContent = !ultimo
    ? "La cámara no está entregando imágenes."
    : !ultimo.rostro_analizado
      ? "Todavía no se ha buscado el rostro en esta imagen."
      : c
        ? "Se detecta un rostro."
        : "No se detecta ningún rostro.";
  $("e3c-detalle").textContent = "";
  const px = deteccionVista.actualizar("cara");
  if (!ultimo) return borrar($("e3c-zona"));
  const { ancho, alto } = ultimo;
  const { lado, inicios, elegido } = cuadrados(ultimo, c?.recuadro);
  recortar("e3c-zona", inicios[Math.max(elegido, 0)], 0, lado, 128);
  if (!c) return;
  const { x0, y0, x1, y1 } = c.recuadro;
  const w = (x1 - x0) * ancho;
  $("e3c-detalle").textContent =
    `Tu cara ocupa ${numero(w)} × ${numero((y1 - y0) * alto)} píxeles de la imagen, y ${numero(px)} de ancho en la reducida. ` +
    "Con menos de 16, más o menos, deja de encontrarla.";
}

function puntosCara() {
  if (!visor.cara) return;
  const { ancho, alto } = visor.ultimo;
  const { x0, y0, x1, y1 } = visor.cara.recuadro;
  const lado = Math.max((x1 - x0) * ancho, (y1 - y0) * alto) * 1.5;
  recortar("e4c-recorte", ((x0 + x1) / 2) * ancho - lado / 2, ((y0 + y1) / 2) * alto - lado / 2, lado, 256);
}

function clasificacionCara() {
  if (!visor.cara) return;
  $("e6c-resultado").textContent = `Expresión: ${visor.cara.expresion}`;
  $("e6c-motivo").textContent = visor.cara.motivo;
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

let interpretando = false;
async function interpretacion() {
  if (interpretando) return; // una petición a la vez
  interpretando = true;
  try {
    const { texto, frases } = await pedirInterpretacion(tema);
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
/** Etapa 10: a qué distancia está lo que se ve de cada estado enseñado. */
function aprendizaje() {
  const info = visor.estado?.aprendido[tema];
  if (!info) return;
  const hay = Object.keys(info.radios).length > 0;
  const visto = tema === "cara" ? visor.cara : (tabla.mano ?? null);
  const nombre = tema === "cara" ? visto?.aprendido?.nombre : visto?.postura?.nombre;
  $("e10-resultado").textContent = !hay
    ? "Aún no has enseñado ningún estado con tres ejemplos."
    : !visto
      ? tema === "cara" ? "Mira a la cámara." : "Muestra una mano."
      : nombre
        ? `Reconozco «${nombre}».`
        : "No se parece lo suficiente a ninguno: deciden las reglas.";
  $("e10-distancias").replaceChildren(...barrasDeDistancia(visto?.parecidos ?? {}, info.radios));
  $("e10-pesos").replaceChildren(...info.pesos.map(({ rasgo, peso }) => barra(traducirRasgo(rasgo), numero(peso, 2), peso)));
}

const COMUN = { 1: captura, 2: preprocesamiento, 8: interpretacion, 10: aprendizaje };
const CONTENIDO = {
  manos: { ...COMUN, 3: deteccion, 4: puntos },
  cara: { ...COMUN, 3: deteccionCara, 4: puntosCara, 6: clasificacionCara },
};

function actualizar(yaMismo = false) {
  const ahora = performance.now();
  if (!yaMismo && ahora - actualizada < PERIODO_MS) return;
  actualizada = ahora;
  CONTENIDO[tema]?.[etapa]?.();
}

// --- Navegación --------------------------------------------------------------

/** «#3» es la etapa 3 de las manos y «#cara-3», la de la cara. */
const direccion = (t, n) => `#${t === "manos" ? "" : `${t}-`}${n}`;

const DIRECCION = /^#(?:(cara|identidad)-)?(\d+)$/;
const numerosDe = (t) => (t === "identidad" ? [1, 2, 3, 4, 5, 6, 7, 8, 9] : ETAPAS);

function leerDireccion() {
  const [, t = "manos", n] = location.hash.match(DIRECCION) ?? [];
  return CAPAS[t] ? [t, numerosDe(t).includes(Number(n)) ? Number(n) : 1] : ["manos", 1];
}

function irA([nuevoTema, numeroEtapa], enfocar) {
  for (const g of guias) g.detener();
  senalado = null;
  tema = nuevoTema;
  etapa = numeroEtapa;
  let visible;
  for (const seccion of document.querySelectorAll(".etapa")) {
    const suya = Number(seccion.dataset.numero) === etapa && (tema === "identidad" ? [tema] : ["ambos", tema]).includes(seccion.dataset.temaEtapa);
    seccion.hidden = !suya;
    if (suya) visible = seccion;
  }
  for (const a of document.querySelectorAll(".pestanas a")) {
    // Cambiar entre manos y cara conserva la etapa: son las mismas.
    a.href = direccion(a.dataset.tema, [a.dataset.tema, tema].includes("identidad") ? 1 : etapa);
    a.toggleAttribute("aria-current", a.dataset.tema === tema);
    if (a.dataset.tema === tema) a.setAttribute("aria-current", "true");
  }
  for (const nav of document.querySelectorAll("[data-etapas-de]")) nav.hidden = nav.dataset.etapasDe !== tema;
  for (const e of document.querySelectorAll("[data-tema-de]")) e.hidden = e.dataset.temaDe !== tema;
  for (const a of document.querySelectorAll(".etapas-nav [data-etapa]")) {
    if (a.dataset.etapa === String(etapa)) a.setAttribute("aria-current", "step");
    else a.removeAttribute("aria-current");
  }
  // Entre la 8 y la 10 está la calibración, que tiene su propia página.
  const ir = (n) => (n === 9 && tema !== "identidad" ? `calibracion/${tema}/` : direccion(tema, n));
  $("etapa-anterior").hidden = etapa === 1;
  $("etapa-anterior").href = ir(etapa - 1);
  $("etapa-siguiente").hidden = etapa === numerosDe(tema).at(-1);
  $("etapa-siguiente").href = ir(etapa + 1);
  if (tema === "identidad") identidad.entrar(etapa);
  else {
    identidad?.salir();
    visor.analizarCara(tema === "cara");
  }
  $("dedos-bloque").hidden = !(tema === "manos" && [5, 6].includes(etapa));
  ofrecerCapas();
  imagen.entrar(esOriginal() ? etapa : null);
  aplicarEspejo();
  actualizar(true);
  if (enfocar) visible.querySelector("h2").focus({ preventScroll: true });
}

addEventListener("hashchange", () => {
  // Los enlaces a otras partes de la página, como «#t-aprendizaje», no cambian de etapa.
  if (DIRECCION.test(location.hash)) irA(leerDireccion(), true);
});
irA(leerDireccion(), false);
