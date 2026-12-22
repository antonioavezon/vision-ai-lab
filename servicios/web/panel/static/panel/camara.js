// Pantalla de la cámara: muestra los fotogramas, los controles y las mediciones.
import { Canal } from "./canal.js";
import { borrar, COLOR_DEDO, dibujarCapas } from "./capas.js";
import { PanelEstados } from "./estados.js";
import { agrupar, contar, orientaciones } from "./frases.js";
import { Historial } from "./historial.js";
import { LineaDeTiempo } from "./linea.js";
import { PanelGeometria } from "./geometria.js";
import { TablaPuntos } from "./puntos.js";

const $ = (id) => document.getElementById(id);
const lienzo = $("imagen");
const pincel = lienzo.getContext("2d");
const NO_DISPONIBLE = "No disponible";

let estado = null; // último estado recibido del servicio
let camarasMostradas = "";
let anatomia = null; // nombres de los puntos y huesos que los unen
let ultimo = null; // datos del fotograma que se está viendo
let bytesPorImagen = 0;
let mostrados = []; // instantes de los fotogramas dibujados

const numero = (n, decimales = 0) =>
  n.toLocaleString("es", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
const medida = (n, unidad, decimales) =>
  n === null || n === undefined ? NO_DISPONIBLE : `${numero(n, decimales)} ${unidad}`;
const memoria = (usada, total) =>
  usada === null ? NO_DISPONIBLE : `${numero(usada / 1024, 1)} de ${numero(total / 1024, 1)} GiB`;

// --- Imagen ------------------------------------------------------------------

async function dibujar({ datos, jpeg }) {
  let imagen;
  try {
    imagen = await createImageBitmap(new Blob([jpeg], { type: "image/jpeg" }));
  } catch {
    return canal.enviar({ mostrado: datos.id }); // JPEG dañado: se omite y se pide otro
  }
  // Mientras se descomprimía, el usuario pudo detener la cámara.
  if (estado?.camara.estado !== "detenida") {
    if (lienzo.width !== datos.ancho || lienzo.height !== datos.alto) {
      lienzo.width = datos.ancho;
      lienzo.height = datos.alto;
    }
    pincel.drawImage(imagen, 0, 0);
    bytesPorImagen = jpeg.length;
    ultimo = datos;
    linea.anotar(datos.manos ?? []);
    historial.observar(manosOrdenadas());
    tabla.actualizar(datos, manosOrdenadas());
    actualizarCapas();
    mostrarResultado();
    mostrados.push(performance.now());
  }
  imagen.close();
  canal.enviar({ mostrado: datos.id });
}

function fpsMostrados() {
  const ahora = performance.now();
  mostrados = mostrados.filter((t) => ahora - t < 2000);
  if (mostrados.length < 2) return 0;
  return ((mostrados.length - 1) * 1000) / (mostrados.at(-1) - mostrados[0]);
}

function borrarImagen() {
  borrar(lienzo);
  borrar($("capas"));
  ultimo = null;
  tabla.actualizar(null, [], true);
  linea.borrar();
  historial.reiniciar();
  mostrados = [];
}

// --- Selectores --------------------------------------------------------------

const camaraElegida = () => estado?.camaras.find((c) => c.ruta === $("camara").value);

function mostrarModos(preferido) {
  const modos = camaraElegida()?.modos ?? [];
  $("resolucion").replaceChildren(
    ...modos.map((m) => new Option(`${m.ancho} × ${m.alto} · ${m.fps} FPS`, `${m.ancho}x${m.alto}`)),
  );
  const valores = modos.map((m) => `${m.ancho}x${m.alto}`);
  const valor = [preferido, "1280x720"].find((v) => valores.includes(v));
  if (valor) $("resolucion").value = valor;
}

function mostrarCamaras() {
  const texto = JSON.stringify(estado.camaras);
  if (texto === camarasMostradas) return; // no se toca el menú si el usuario lo tiene abierto
  camarasMostradas = texto;
  const anterior = $("camara").value;
  $("camara").replaceChildren(...estado.camaras.map((c) => new Option(`${c.nombre} (${c.ruta})`, c.ruta)));
  const enUso = estado.camara.seleccion;
  const ruta = enUso?.camara ?? anterior;
  if (estado.camaras.some((c) => c.ruta === ruta)) $("camara").value = ruta;
  mostrarModos(enUso ? `${enUso.ancho}x${enUso.alto}` : $("resolucion").value);
}

function iniciar() {
  const [ancho, alto] = $("resolucion").value.split("x").map(Number);
  canal.enviar({ orden: "iniciar", camara: $("camara").value, ancho, alto });
}

// Si la cámara está en marcha, el cambio se aplica de inmediato.
function alCambiarSeleccion() {
  if (["activa", "pausada", "iniciando", "reconectando"].includes(estado?.camara.estado)) iniciar();
}

// --- Textos ------------------------------------------------------------------

function mensajeDelVisor() {
  if (!estado) return "Sin conexión con el servicio de visión. Reintentando…";
  if (!estado.camaras.length) return "No se encontró ninguna cámara compatible.";
  const { estado: camara, mensaje } = estado.camara;
  if (camara === "activa" && estado.proteccion.nivel === "pausa") {
    return "En pausa para proteger el equipo: la CPU está demasiado caliente.";
  }
  return {
    detenida: "Cámara apagada",
    iniciando: "Encendiendo la cámara…",
    activa: "",
    pausada: "En pausa",
    reconectando: `${mensaje} Reintentando…`,
    error: mensaje,
  }[camara];
}

/** Por orden de aparición: el identificador se conserva mientras se sigue la mano. */
const manosOrdenadas = () =>
  [...(ultimo?.manos ?? [])].sort((a, b) => a.id - b.id);
const porcentaje = (n) => `${numero(n * 100)} %`;

/** Frase con el resultado. Distingue «no hay manos» de «no se ha analizado». */
function resultado() {
  if (!ultimo) return "Sin resultado: la cámara no está entregando imágenes.";
  if (!ultimo.manos) {
    return estado?.modelo === "error"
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
  if (!ultimo) return [];
  const { ancho, alto, manos } = ultimo;
  const sinComprimir = ancho * alto * 3;
  const lista = [
    ["Cámara", `Entrega un JPEG de ${numero(bytesPorImagen / 1024)} KiB, ${numero(sinComprimir / bytesPorImagen)} veces menor que la imagen sin comprimir.`],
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
  $("manos").replaceChildren(...manosOrdenadas().map(crearFicha));
  const lista = pasos();
  // Se actualiza solo el texto que cambia, para poder leerlo y seleccionarlo.
  while ($("pasos").children.length > lista.length) $("pasos").lastChild.remove();
  lista.forEach(([origen, texto], i) => {
    let li = $("pasos").children[i];
    if (!li) {
      li = document.createElement("li");
      li.append(document.createElement("span"), document.createTextNode(""));
      li.firstChild.className = "origen";
      $("pasos").append(li);
    }
    li.firstChild.textContent = li.firstChild.dataset.origen = origen;
    if (li.lastChild.data !== texto) li.lastChild.data = texto;
  });
}

const NIVELES = {
  normal: "Temperatura normal.",
  aviso: "La CPU se está calentando.",
  reduccion: "CPU caliente: se procesa una de cada dos imágenes.",
  pausa: "Procesamiento en pausa hasta que la CPU se enfríe.",
};

// --- Actualización ------------------------------------------------------------

function mostrar() {
  const mensaje = mensajeDelVisor();
  $("visor-mensaje").textContent = mensaje;
  $("visor-mensaje").hidden = !mensaje;

  const camara = estado?.camara.estado;
  const enMarcha = ["activa", "pausada", "iniciando", "reconectando"].includes(camara);
  const hayCamaras = Boolean(estado?.camaras.length);
  $("iniciar").disabled = !hayCamaras || enMarcha;
  $("pausar").disabled = !["activa", "pausada"].includes(camara);
  $("pausar").textContent = camara === "pausada" ? "Reanudar" : "Pausar";
  $("detener").disabled = !enMarcha;
  $("camara").disabled = $("resolucion").disabled = !hayCamaras;
  $("buscar").disabled = !estado;
  if (!estado) return mostrarResultado();

  const { ritmo, recursos: r, proteccion } = estado;
  const s = enMarcha ? estado.camara.seleccion : null;
  const activa = camara === "activa";
  mostrarResultado();
  $("m-formato").textContent = s ? `${s.ancho} × ${s.alto}, JPEG` : NO_DISPONIBLE;
  $("m-capturados").textContent = enMarcha ? medida(ritmo.capturados_fps, "FPS", 1) : NO_DISPONIBLE;
  $("m-procesados").textContent = enMarcha ? medida(ritmo.procesados_fps, "FPS", 1) : NO_DISPONIBLE;
  $("m-mostrados").textContent = enMarcha ? medida(fpsMostrados(), "FPS", 1) : NO_DISPONIBLE;
  $("m-preproceso").textContent = activa ? medida(ritmo.preproceso_ms, "ms", 1) : NO_DISPONIBLE;
  $("m-inferencia").textContent = activa ? medida(ritmo.inferencia_ms, "ms", 1) : NO_DISPONIBLE;
  $("m-calculo").textContent = activa ? medida(ritmo.calculo_ms, "ms", 1) : NO_DISPONIBLE;
  $("m-retardo").textContent = activa ? medida(ritmo.retardo_ms, "ms", 0) : NO_DISPONIBLE;

  $("m-cpu").textContent = medida(r.cpu_pct, "%");
  $("m-cpu-c").textContent = medida(r.cpu_c, "°C");
  $("m-ram").textContent = memoria(r.ram_usada_mib, r.ram_total_mib);
  $("m-gpu").textContent = medida(r.gpu_pct, "%");
  $("m-gpu-c").textContent = medida(r.gpu_c, "°C");
  $("m-vram").textContent = memoria(r.vram_usada_mib, r.vram_total_mib);

  if (document.activeElement !== $("limite")) $("limite").value = proteccion.limite_c;
  const e = estado.estabilizacion;
  $("cambios-sin").textContent = numero(e.cambios_sin);
  $("cambios-con").textContent = numero(e.cambios_con);
  for (const [id, valor] of [["ventana", e.ventana_ms], ["memoria", e.memoria_lado_ms]]) {
    if (document.activeElement !== $(id)) $(id).value = valor;
    mostrarAjuste(id);
  }
  $("proteccion-nivel").textContent =
    r.cpu_c === null ? "Sin sensor de temperatura: la protección no puede actuar." : NIVELES[proteccion.nivel];
  $("proteccion-nivel").dataset.nivel = proteccion.nivel;
}

function mostrarAjuste(id) {
  const ms = $(id).valueAsNumber;
  $(`${id}-valor`).textContent = ms ? `${numero(ms)} ms` : "desactivada";
}

function avisar(texto) {
  $("aviso").textContent = texto;
  $("aviso").hidden = !texto;
}

const canal = new Canal(`ws://${location.host}/ws`, {
  conectar: () => avisar(""),
  fotograma: dibujar,
  aviso: avisar,
  anatomia(recibida) {
    anatomia = recibida;
    tabla.definirAnatomia(recibida);
    geometria.definirAnatomia(recibida);
  },
  estado(nuevo) {
    estado = nuevo;
    if (["detenida", "error"].includes(nuevo.camara.estado)) borrarImagen();
    if (ultimo) tabla.actualizar(ultimo, manosOrdenadas(), true); // la tabla coincide con la imagen en pausa
    mostrarCamaras();
    mostrar();
  },
  desconectar() {
    estado = null;
    borrarImagen();
    mostrar();
  },
});

// --- Capas -------------------------------------------------------------------

const geometria = new PanelGeometria(
  {
    cuerpo: $("geometria-cuerpo"),
    palma: $("geometria-palma"),
    titulo: $("calculo-titulo"),
    pasos: $("calculo-pasos"),
    lectura: $("calculo-lectura"),
  },
  (id) => tabla.elegir(id),
);

const linea = new LineaDeTiempo($("linea"), $("linea-leyenda"));
const historial = new Historial($("historial"));
const estados = new PanelEstados($("estados-cuerpo"));

const tabla = new TablaPuntos(
  {
    cuerpo: $("puntos-cuerpo"),
    mano: $("puntos-mano"),
    unidad: $("puntos-unidad"),
    ayuda: $("puntos-ayuda"),
    vacio: $("puntos-vacio"),
    contenido: $("puntos-contenido"),
  },
  [estados, geometria, linea],
  () => actualizarCapas(),
);

$("capas").addEventListener("click", (evento) => {
  const lienzoCapas = $("capas");
  const caja = lienzoCapas.getBoundingClientRect();
  // La imagen puede no llenar el lienzo: se descuentan los bordes laterales.
  const escala = Math.max(lienzoCapas.width / caja.width, lienzoCapas.height / caja.height);
  const x = (evento.clientX - caja.left - caja.width / 2) * escala + lienzoCapas.width / 2;
  const y = (evento.clientY - caja.top - caja.height / 2) * escala + lienzoCapas.height / 2;
  tabla.elegirCerca(x, y, lienzoCapas, espejo.checked);
});

const CAPAS_INICIALES = ["recuadro", "lado", "huesos", "puntos"];
const casillas = [...document.querySelectorAll("[data-capa]")];

function actualizarCapas() {
  if (!ultimo || !anatomia) return;
  const capas = Object.fromEntries(casillas.map((c) => [c.dataset.capa, c.checked]));
  dibujarCapas($("capas"), ultimo, anatomia, {
    capas,
    espejo: espejo.checked,
    elegido: tabla.elegido,
  });
}

for (const casilla of casillas) {
  const clave = `capa-${casilla.dataset.capa}`;
  const guardada = localStorage.getItem(clave);
  casilla.checked = guardada ? guardada === "si" : CAPAS_INICIALES.includes(casilla.dataset.capa);
  casilla.addEventListener("change", () => {
    localStorage.setItem(clave, casilla.checked ? "si" : "no");
    actualizarCapas(); // también con la imagen en pausa
  });
}

// En pantallas estrechas las opciones empiezan plegadas, para ver antes el resultado.
$("opciones").open = matchMedia("(min-width: 60rem)").matches;

// --- Controles ---------------------------------------------------------------

function ordenar(boton, crear) {
  $(boton).addEventListener("click", () => {
    avisar("");
    crear();
  });
}
ordenar("iniciar", iniciar);
ordenar("detener", () => canal.enviar({ orden: "detener" }));
ordenar("pausar", () =>
  canal.enviar({ orden: estado.camara.estado === "pausada" ? "reanudar" : "pausar" }),
);
ordenar("buscar", () => canal.enviar({ orden: "buscar_camaras" }));

$("camara").addEventListener("change", () => {
  mostrarModos($("resolucion").value);
  alCambiarSeleccion();
});
$("resolucion").addEventListener("change", alCambiarSeleccion);

$("proteccion").addEventListener("submit", (evento) => {
  evento.preventDefault();
  avisar("");
  canal.enviar({ orden: "limite", grados: $("limite").valueAsNumber });
  $("limite").blur();
});

for (const id of ["ventana", "memoria"]) {
  $(id).addEventListener("input", () => mostrarAjuste(id));
  $(id).addEventListener("change", () => {
    canal.enviar({
      orden: "estabilizacion",
      ventana_ms: $("ventana").valueAsNumber,
      memoria_lado_ms: $("memoria").valueAsNumber,
    });
    $(id).blur();
  });
}

// El espejo solo cambia cómo se ve. El servicio siempre trabaja con la imagen original,
// porque espejarla haría que el modelo confundiera la mano izquierda con la derecha.
const espejo = $("espejo");
espejo.checked = localStorage.getItem("espejo") !== "no";
const aplicarEspejo = () => {
  lienzo.classList.toggle("espejado", espejo.checked);
  localStorage.setItem("espejo", espejo.checked ? "si" : "no");
  actualizarCapas();
};
espejo.addEventListener("change", aplicarEspejo);
aplicarEspejo();
