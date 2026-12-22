// Pantalla principal: cámara, resultado, mediciones y examen de la mano.
import { actualizarAjustes, prepararAjustes } from "./ajustes.js";
import { COLOR_DEDO, dibujarCapas } from "./capas.js";
import { $, medida, mostrarLista, NO_DISPONIBLE, numero, pedirInterpretacion, porcentaje, recordarCasilla } from "./comun.js";
import { PanelEstados } from "./estados.js";
import { agrupar, contar, orientaciones } from "./frases.js";
import { PanelGeometria } from "./geometria.js";
import { crearElemento, Historial } from "./historial.js";
import { LineaDeTiempo } from "./linea.js";
import { TablaPuntos } from "./puntos.js";
import { Narrador } from "./narrador.js";
import { Visor } from "./visor.js";
import { Voz } from "./voz.js";

const memoria = (usada, total) =>
  usada === null ? NO_DISPONIBLE : `${numero(usada / 1024, 1)} de ${numero(total / 1024, 1)} GiB`;

let camarasMostradas = "";

// --- Paneles -----------------------------------------------------------------

const linea = new LineaDeTiempo($("linea"), $("linea-leyenda"));
const historial = new Historial((eventos) => {
  $("historial").replaceChildren(...eventos.map(crearElemento));
  describir(); // cada cambio estable renueva el texto preparado para la voz
});
const geometria = new PanelGeometria((id) => tabla.elegir(id));
const tabla = new TablaPuntos([new PanelEstados($("estados-cuerpo")), geometria, linea], () => dibujarSobreImagen());

// Al pulsar se lee la descripción completa; en automático, una frase corta.
const voz = new Voz(
  async () => (await describir()).texto,
  () => narrador.reiniciar(),
);
const narrador = new Narrador(voz, async () => (await describir()).narracion);

async function describir() {
  try {
    const descripcion = await pedirInterpretacion();
    $("voz-texto").textContent = descripcion.texto;
    return descripcion;
  } catch (error) {
    $("voz-aviso").textContent = error.message;
    return {};
  }
}

const visor = new Visor({
  anatomia(anatomia) {
    tabla.definirAnatomia(anatomia);
    geometria.definirAnatomia(anatomia);
  },
  fotograma() {
    linea.anotar(visor.manos);
    tabla.actualizar(visor.ultimo, visor.manos);
    dibujarSobreImagen();
    mostrarResultado();
    narrador.observar(visor.manos);
  },
  estado() {
    if (visor.ultimo) tabla.actualizar(visor.ultimo, visor.manos, true); // coincide con la imagen en pausa
    if (visor.estado) {
      mostrarCamaras();
      historial.actualizar(visor.estado);
    }
    mostrarResultado();
    mostrarMediciones();
  },
  borrar() {
    tabla.actualizar(null, [], true);
    linea.borrar();
    voz.callar();
    narrador.reiniciar();
  },
  espejo: aplicarEspejo,
});

// --- Selectores --------------------------------------------------------------

function mostrarModos(preferido) {
  const modos = visor.estado.camaras.find((c) => c.ruta === $("camara").value)?.modos ?? [];
  $("resolucion").replaceChildren(
    ...modos.map((m) => new Option(`${m.ancho} × ${m.alto} · ${m.fps} FPS`, `${m.ancho}x${m.alto}`)),
  );
  const valores = modos.map((m) => `${m.ancho}x${m.alto}`);
  const valor = [preferido, "1280x720"].find((v) => valores.includes(v));
  if (valor) $("resolucion").value = valor;
}

function mostrarCamaras() {
  const { camaras, camara } = visor.estado;
  const texto = JSON.stringify([camaras, camara.seleccion]);
  if (texto === camarasMostradas) return; // no se toca el menú si el usuario lo tiene abierto
  camarasMostradas = texto;
  $("camara").replaceChildren(...camaras.map((c) => new Option(`${c.nombre} (${c.ruta})`, c.ruta)));
  if (!camaras.length) return $("resolucion").replaceChildren();
  const elegida = camara.seleccion ?? visor.preferida();
  $("camara").value = elegida.camara;
  mostrarModos(`${elegida.ancho}x${elegida.alto}`);
}

function alCambiarSeleccion() {
  const [ancho, alto] = $("resolucion").value.split("x").map(Number);
  const seleccion = { camara: $("camara").value, ancho, alto };
  // Con la cámara en marcha se aplica de inmediato; si no, al pulsar «Iniciar».
  if (visor.enMarcha) visor.iniciar(seleccion);
  else visor.recordar(seleccion);
}

$("camara").addEventListener("change", () => {
  mostrarModos($("resolucion").value);
  alCambiarSeleccion();
});
$("resolucion").addEventListener("change", alCambiarSeleccion);
$("buscar").addEventListener("click", () => visor.enviar({ orden: "buscar_camaras" }));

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
  crear("h3", "conteo", `Mano ${mano.lado}: ${contar(mano)}`);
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
  const { ancho, alto, manos } = visor.ultimo;
  const sinComprimir = ancho * alto * 3;
  const lista = [
    ["Cámara", `Entrega un JPEG de ${numero(visor.bytes / 1024)} KiB, ${numero(sinComprimir / visor.bytes)} veces menor que la imagen sin comprimir.`],
  ];
  if (!manos) return lista;
  lista.push(
    ["Cálculo", `Se descomprime en ${numero(ancho * alto)} píxeles, cada uno con tres valores: rojo, verde y azul.`],
    ["IA", "Una red neuronal busca palmas de manos. Cuando encuentra una, la sigue en las imágenes siguientes sin volver a buscarla."],
  );
  if (manos.length) {
    lista.push(
      ["IA", "Otra red sitúa 21 puntos en cada mano e indica si es izquierda o derecha."],
      ["Convención", "Cada punto tiene un número fijo, del 0 al 20. Los nombres de los dedos salen de ese número, no de la IA."],
      ["Cálculo", "Con esos puntos se miden, en tres dimensiones, los huesos y los ángulos de cada articulación."],
      ["Cálculo", "Un dedo está extendido si su punta se aleja de la mano. No influye hacia dónde apunta."],
      ["Cálculo", "Se elige el estado más repetido en los últimos instantes, para que un error breve no se note."],
      ["Cálculo", "El recuadro es el menor rectángulo que contiene esos puntos, con un pequeño margen."],
    );
  }
  return lista;
}

function mostrarResultado() {
  $("resultado").textContent = resultado();
  $("manos").replaceChildren(...visor.manos.map(crearFicha));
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
  $("camara").disabled = $("resolucion").disabled = !estado?.camaras.length;
  $("buscar").disabled = !estado;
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
  visor.enviar({ orden: "limite", grados: $("limite").valueAsNumber });
  $("limite").blur();
});

// --- Capas sobre la imagen ---------------------------------------------------

const CAPAS_INICIALES = ["recuadro", "lado", "huesos", "puntos"];
const casillas = [...document.querySelectorAll("[data-capa]")];

function dibujarSobreImagen() {
  if (!visor.ultimo || !visor.anatomia) return;
  const capas = Object.fromEntries(casillas.map((c) => [c.dataset.capa, c.checked]));
  dibujarCapas(visor.capas, visor.ultimo, visor.anatomia, { capas, espejo: visor.espejo, elegido: tabla.elegido });
}

for (const casilla of casillas) {
  const { capa } = casilla.dataset;
  recordarCasilla(casilla, `capa-${capa}`, CAPAS_INICIALES.includes(capa), dibujarSobreImagen);
}

$("capas").addEventListener("click", (evento) => {
  tabla.elegirCerca(...visor.posicion(evento), visor.capas, visor.espejo);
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
