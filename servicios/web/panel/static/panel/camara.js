// Pantalla principal: cámara, resultado, mediciones y examen de la mano.
import { actualizarAjustes, prepararAjustes } from "./ajustes.js";
import { Animo } from "./animo.js";
import { COLOR_DEDO, dibujarCapas } from "./capas.js";
import { $, medida, mostrarLista, NO_DISPONIBLE, numero, pedir, pedirInterpretacion, porcentaje, recordarCasilla } from "./comun.js";
import { crearFichaCara, PanelesCara } from "./cara.js";
import { PanelEstados } from "./estados.js";
import { agrupar, contar, orientaciones } from "./frases.js";
import { PanelGeometria } from "./geometria.js";
import { crearElemento, Historial } from "./historial.js";
import { LineaDeTiempo } from "./linea.js";
import { LineaDeCara } from "./linea_cara.js";
import { PanelVoz } from "./panel_voz.js";
import { TablaPuntos } from "./puntos.js";
import { Seleccion } from "./seleccion.js";
import { TestManejo } from "./manejo.js";
import { Narrador } from "./narrador.js";
import { Temporizador } from "./temporizador.js";
import { Visor } from "./visor.js";

const memoria = (usada, total) =>
  usada === null ? NO_DISPONIBLE : `${numero(usada / 1024, 1)} de ${numero(total / 1024, 1)} GiB`;

// --- Qué reconocer -----------------------------------------------------------

let ver = localStorage.getItem("ver") ?? "todo"; // todo, manos o cara
const veManos = () => ver !== "cara";
const veCara = () => ver !== "manos";

// --- Paneles -----------------------------------------------------------------

const linea = new LineaDeTiempo($("linea"), $("linea-leyenda"));
const historial = new Historial((eventos) => {
  $("historial").replaceChildren(...eventos.map(crearElemento));
  describir(); // cada cambio estable renueva el texto preparado para la voz
});
const geometria = new PanelGeometria((id) => tabla.elegir(id));
const cara = new PanelesCara(() => dibujarSobreImagen());
const lineaCara = new LineaDeCara($("cara-linea"), $("cara-linea-leyenda"));
const tabla = new TablaPuntos([new PanelEstados($("estados-cuerpo")), geometria, linea], () => dibujarSobreImagen());

// Al pulsar se lee la descripción completa; en automático, una frase corta.
const voz = new PanelVoz(
  async () => (await describir()).texto,
  () => narrador.reiniciar(),
);
const narrador = new Narrador(voz, async () => (await describir()).narracion);

async function describir() {
  try {
    const descripcion = await pedirInterpretacion(ver);
    $("voz-texto").textContent = descripcion.texto;
    return descripcion;
  } catch (error) {
    $("voz-aviso").textContent = error.message;
    return {};
  }
}

const visor = new Visor({
  conectar: () => visor.analizarCara(veCara() || manejo.activo),
  anatomia(anatomia) {
    tabla.definirAnatomia(anatomia);
    cara.definirAnatomia(anatomia);
    geometria.definirAnatomia(anatomia);
  },
  fotograma() {
    linea.anotar(visor.manos);
    lineaCara.anotar(visor.cara);
    tabla.actualizar(visor.ultimo, visor.manos);
    cara.actualizar(visor.ultimo, visor.estado?.rostro);
    dibujarSobreImagen();
    mostrarResultado();
    manejo.observar(visor.cara);
    if (!manejo.activo) narrador.observar(veManos() ? visor.manos : [], veCara() ? visor.cara : null);
  },
  estado() {
    if (visor.ultimo) tabla.actualizar(visor.ultimo, visor.manos, true); // coincide con la imagen en pausa
    seleccion.actualizar();
    animo.actualizar();
    manejo.actualizar();
    cara.actualizar(visor.ultimo, visor.estado?.rostro, true);
    if (visor.estado) {
      historial.actualizar(visor.estado);
      lineaCara.exigencias = visor.estado.rostro.exigencias;
    }
    mostrarResultado();
    mostrarMediciones();
  },
  borrar() {
    tabla.actualizar(null, [], true);
    cara.actualizar(null, null, true);
    linea.borrar();
    lineaCara.borrar();
    voz.callar();
    narrador.reiniciar();
  },
  espejo: aplicarEspejo,
});

const seleccion = new Seleccion(visor);
const manejo = new TestManejo(visor, voz.voz, () => {
  visor.analizarCara(veCara() || manejo.activo);
  narrador.reiniciar();
});
const animo = new Animo(visor, new Temporizador(visor, voz.voz), {
  alPulsar: () => voz.despertar(),
  alResponder: (r) => voz.modo !== "no" && voz.decir(r.texto),
});

// --- Resultado ---------------------------------------------------------------

/** Frase con el resultado. Distingue «no hay manos» de «no se ha analizado». */
function resultado() {
  const { ultimo } = visor;
  if (!ultimo) return "Sin resultado: la cámara no está entregando imágenes.";
  if (!ultimo.manos) {
    return visor.estado?.modelo === "error"
      ? "El modelo no está disponible, así que la imagen no se analiza."
      : "Cargando el modelo…";
  }
  if (!ultimo.manos.length) return "No se detecta ninguna mano.";
  return ultimo.manos.length === 1 ? "Se detecta una mano." : "Se detectan dos manos.";
}

function resultadoCara() {
  const { ultimo, estado } = visor;
  if (!ultimo) return veManos() ? "" : "Sin resultado: la cámara no está entregando imágenes.";
  if (estado && !estado.rostro.disponible) return "El modelo de rostros no está disponible.";
  if (!ultimo.rostro_analizado) return "Preparando el análisis de la cara…";
  return ultimo.rostro ? "Se detecta un rostro." : "No se detecta ningún rostro.";
}

/** Resumen de una mano: conteo, estado de cada dedo y orientación. */
function crearFicha(mano) {
  const ficha = document.createElement("li");
  ficha.dataset.lado = mano.lado;
  const crear = (etiqueta, clase, texto) => {
    const e = document.createElement(etiqueta);
    e.className = clase;
    e.textContent = texto;
    ficha.append(e);
    return e;
  };
  crear("h3", "conteo", `Mano ${mano.lado}: ${mano.postura ? `«${mano.postura.nombre}», ` : ""}${contar(mano)}`);
  const dedos = crear("ul", "dedos", "");
  for (const [dedo, { estado }] of Object.entries(mano.dedos)) {
    const li = document.createElement("li");
    li.dataset.estado = estado;
    li.style.setProperty("--dedo", COLOR_DEDO[dedo]);
    const nombre = document.createElement("b");
    nombre.textContent = dedo;
    li.append(nombre, ` ${estado}`);
    dedos.append(li);
  }
  const grupos = agrupar(mano);
  crear(
    "p",
    "nota",
    `Extendidos: ${grupos.extendido.length} · Doblados: ${grupos.doblado.length} · ` +
      `Parcialmente doblados: ${grupos["parcialmente doblado"].length} · Indeterminados: ${grupos.indeterminado.length}`,
  );
  const hacia = orientaciones(mano);
  if (hacia) crear("p", "nota", `Los extendidos apuntan así: ${hacia}.`);
  crear(
    "p",
    "nota",
    mano.lado === mano.lado_modelo
      ? `Confianza del modelo en que es la ${mano.lado}: ${porcentaje(mano.confianza_lado)}.`
      : `En esta imagen el modelo cree que es la ${mano.lado_modelo}, pero venía siendo la ${mano.lado}.`,
  );
  crear("p", "nota", `En seguimiento desde hace ${numero(mano.segundos, 0)} s.`);
  return ficha;
}

/** Explica cada etapa con los datos reales de la última imagen. */
function pasos() {
  if (!visor.ultimo) return [];
  const { ancho, alto, manos, entrada, ganancia, rostro } = visor.ultimo;
  const sinComprimir = ancho * alto * 3;
  const lista = [
    ["Cámara", `Entrega un JPEG de ${numero(visor.bytes / 1024)} KiB, ${numero(sinComprimir / visor.bytes)} veces menor que la imagen sin comprimir.`],
  ];
  if (!manos) return lista;
  lista.push(
    [
      "Cálculo",
      `Se descomprime en una imagen de ${entrada[0]} × ${entrada[1]}, con tres valores por píxel: rojo, verde y azul.` +
        (ganancia > 1 ? ` Como hay poca luz, se aclara ${numero(ganancia, 1)} veces.` : ""),
    ],
  );
  return [...lista, ...(veManos() ? pasosManos(manos) : []), ...(veCara() ? pasosCara(rostro) : [])];
}

function pasosCara(rostro) {
  const lista = [["IA", "Una red neuronal busca un rostro. No sabe de quién es."]];
  if (rostro) {
    lista.push(
      ["IA", "Otra red sitúa 478 puntos en la cara."],
      ["IA", "Una tercera lee esos puntos y mide 52 gestos, de 0 a 1."],
      ["Interpretación", "Unas reglas comparan once de ellos con sus límites y eligen la expresión."],
      ["Cálculo", "De cada gesto se usa el valor central de los últimos instantes, para que un parpadeo no se note."],
    );
  }
  return lista;
}

function pasosManos(manos) {
  const lista = [
    ["IA", "Una red neuronal busca palmas de manos. Cuando encuentra una, la sigue en las imágenes siguientes sin volver a buscarla."],
  ];
  if (manos.length) {
    lista.push(
      ["IA", "Otra red sitúa 21 puntos en cada mano e indica si es izquierda o derecha."],
      ["Convención", "Cada punto tiene un número fijo, del 0 al 20. Los nombres de los dedos salen de ese número, no de la IA."],
      ["Cálculo", "Con esos puntos se miden, en tres dimensiones, los huesos y los ángulos de cada articulación."],
      ["Interpretación", "Un dedo está extendido si su punta se aleja de la mano. No influye hacia dónde apunta."],
      ["Cálculo", "Se elige el estado más repetido en los últimos instantes, para que un error breve no se note."],
      ["Cálculo", "El recuadro es el menor rectángulo que contiene esos puntos, con un pequeño margen."],
    );
  }
  return lista;
}

function mostrarResultado() {
  $("resultado").textContent = resultado();
  $("manos").replaceChildren(...visor.manos.map(crearFicha));
  $("resultado-cara").textContent = resultadoCara();
  $("cara").replaceChildren(...(visor.cara ? [crearFichaCara(visor.cara)] : []));
  mostrarLista($("pasos"), pasos());
}

// --- Mediciones --------------------------------------------------------------

const NIVELES = {
  normal: "Temperatura normal.",
  aviso: "La CPU se está calentando.",
  reduccion: "CPU caliente: se procesa una de cada dos imágenes.",
  pausa: "Procesamiento en pausa hasta que la CPU se enfríe.",
};

function mostrarMediciones() {
  const { estado, enMarcha } = visor;
  if (!estado) return;

  const { ritmo, recursos: r, proteccion } = estado;
  const s = enMarcha ? estado.camara.seleccion : null;
  const activa = estado.camara.estado === "activa";
  const si = (condicion, ...valor) => (condicion ? medida(...valor) : NO_DISPONIBLE);
  const textos = {
    formato: s ? `${s.ancho} × ${s.alto}, JPEG` : NO_DISPONIBLE,
    capturados: si(enMarcha, ritmo.capturados_fps, "FPS", 1),
    procesados: si(enMarcha, ritmo.procesados_fps, "FPS", 1),
    mostrados: si(enMarcha, visor.fps, "FPS", 1),
    preproceso: si(activa, ritmo.preproceso_ms, "ms", 1),
    inferencia: si(activa, ritmo.inferencia_ms, "ms", 1),
    rostro: si(activa && veCara(), ritmo.rostro_ms, "ms", 1),
    calculo: si(activa, ritmo.calculo_ms, "ms", 1),
    retardo: si(activa, ritmo.retardo_ms, "ms", 0),
    cpu: medida(r.cpu_pct, "%"),
    "cpu-c": medida(r.cpu_c, "°C"),
    ram: memoria(r.ram_usada_mib, r.ram_total_mib),
    gpu: medida(r.gpu_pct, "%"),
    "gpu-c": medida(r.gpu_c, "°C"),
    vram: memoria(r.vram_usada_mib, r.vram_total_mib),
  };
  for (const [id, texto] of Object.entries(textos)) $(`m-${id}`).textContent = texto;

  actualizarAjustes(estado);
  if (document.activeElement !== $("limite")) $("limite").value = proteccion.limite_c;
  $("proteccion-nivel").textContent =
    r.cpu_c === null ? "Sin sensor de temperatura: la protección no puede actuar." : NIVELES[proteccion.nivel];
  $("proteccion-nivel").dataset.nivel = proteccion.nivel;
}

prepararAjustes(visor);
$("proteccion").addEventListener("submit", (evento) => {
  evento.preventDefault();
  visor.avisar("");
  $("limite").blur();
  pedir("POST", "/api/preferencias/temperatura", { grados: $("limite").valueAsNumber }).catch((error) =>
    visor.avisar(error.message),
  );
});

// --- Capas sobre la imagen ---------------------------------------------------

const CAPAS_INICIALES = ["recuadro", "lado", "huesos", "puntos", "caraRecuadro", "caraExpresion", "caraRasgos"];
const casillas = [...document.querySelectorAll("[data-capa]")];

function dibujarSobreImagen() {
  if (!visor.ultimo || !visor.anatomia) return;
  const capas = Object.fromEntries(casillas.map((c) => [c.dataset.capa, c.checked]));
  const { ultimo } = visor;
  const datos = { ...ultimo, manos: veManos() ? ultimo.manos : [], rostro: veCara() ? ultimo.rostro : null };
  dibujarCapas(visor.capas, datos, visor.anatomia, {
    capas,
    espejo: visor.espejo,
    elegido: veManos() ? tabla.elegido : null,
    puntoCara: cara.punto,
  });
}

for (const casilla of casillas) {
  const { capa } = casilla.dataset;
  recordarCasilla(casilla, `capa-${capa}`, CAPAS_INICIALES.includes(capa), dibujarSobreImagen);
}

/** Muestra solo lo elegido. Sin la cara, tampoco se analiza. */
function aplicarVer() {
  for (const e of document.querySelectorAll("[data-ver]")) e.hidden = ver !== "todo" && e.dataset.ver !== ver;
  visor.analizarCara(veCara() || manejo.activo);
  narrador.reiniciar();
  mostrarResultado();
  dibujarSobreImagen();
}
for (const opcion of document.querySelectorAll("[name=ver]")) {
  opcion.checked = opcion.value === ver;
  opcion.addEventListener("change", () => {
    ver = opcion.value;
    localStorage.setItem("ver", ver);
    aplicarVer();
  });
}
aplicarVer();

$("capas").addEventListener("click", (evento) => {
  if (veManos()) tabla.elegirCerca(...visor.posicion(evento), visor.capas, visor.espejo);
});

// El espejo solo cambia cómo se ve. El servicio siempre trabaja con la imagen original,
// porque espejarla haría que el modelo confundiera la mano izquierda con la derecha.
function aplicarEspejo() {
  visor.lienzo.classList.toggle("espejado", visor.espejo);
  dibujarSobreImagen();
}
aplicarEspejo();

// En pantallas estrechas las opciones empiezan plegadas, para ver antes el resultado.
$("opciones").open = matchMedia("(min-width: 60rem)").matches;
