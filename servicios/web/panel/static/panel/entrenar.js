// Entrenamiento: enseñar estados de la cara o de las manos, y confirmar cada ejemplo.
import { dibujarCapas } from "./capas.js";
import { Cancelada, Captura } from "./captura.js";
import { $, pedir } from "./comun.js";
import { barrasDeDistancia } from "./distancias.js";
import { contar } from "./frases.js";
import { crear } from "./tablas.js";
import { Visor } from "./visor.js";
import { Voz } from "./voz.js";

const MINIMO = 3;
const CONTRAEJEMPLO = "ninguno de estos";
const ANCHO_CAPTURA = 640;
const SUGERIDOS = JSON.parse($("sugeridos").textContent);

/** Lo propio de cada tema: qué se guarda de una imagen y cómo se nombra lo que se ve. */
const TEMAS = {
  manos: {
    capas: { recuadro: true, huesos: true, puntos: true, lado: true },
    noVista: "No se vio la mano.",
    colocate: "Muestra una sola mano",
    normal: null,
    cuadro({ manos }) {
      if (manos.length > 1) throw new Error("Hay dos manos a la vista. Deja solo una.");
      return manos.length ? { lado: manos[0].lado, puntos_metros: manos[0].puntos_metros } : null;
    },
    visto: ({ manos }) => manos[0] ?? null,
    aprendido: (mano) => mano?.postura?.nombre ?? null,
    describir: (mano) => (mano ? `una mano ${mano.lado} con ${contar(mano)}` : "ninguna mano"),
  },
  cara: {
    capas: { caraRecuadro: true, caraRasgos: true },
    noVista: "No se vio la cara.",
    colocate: "Mira a la cámara",
    normal: "serio",
    cuadro: ({ cara }) =>
      cara ? { gestos: cara.gestos_modelo, medidas: cara.medidas, apariencia: cara.apariencia } : null,
    visto: ({ cara }) => cara,
    aprendido: (cara) => cara?.aprendido?.nombre ?? null,
    describir: (cara) => (cara ? `«${cara.expresion}»` : "ninguna cara"),
  },
};

let clave = location.hash === "#manos" ? "manos" : "cara";
let elegido = null; // nombre del estado que se va a enseñar
let datos = { estados: [], contraejemplos: [] };
let pendiente = null; // captura a la espera de «Sí» o «No»: { cuadros, objetivo, reconocido }
let ocupado = false;
const tema = () => TEMAS[clave];
const api = (ruta) => `/api/${clave}/${ruta}`;

// --- Visor -------------------------------------------------------------------

const visor = new Visor({
  conectar: () => visor.analizarCara(clave === "cara"),
  fotograma() {
    captura.anotar();
    dibujar();
    mostrarAhora();
  },
  estado: actualizarBotones,
  borrar: mostrarAhora,
  espejo: aplicarEspejo,
});
const voz = new Voz();
// Captura consulta siempre el tema vigente.
const captura = new Captura(visor, { cuadro: (v) => tema().cuadro(v), medidas: () => ({}), inferencia: () => null });
captura.temporizador.voz = voz;

function dibujar() {
  if (!visor.ultimo || !visor.anatomia) return;
  // Solo lo que se está enseñando, para no distraer con lo demás.
  const { ultimo } = visor;
  const vista = clave === "cara" ? { ...ultimo, manos: [] } : { ...ultimo, rostro: null };
  dibujarCapas(visor.capas, vista, visor.anatomia, { capas: tema().capas, espejo: visor.espejo });
}

function aplicarEspejo() {
  visor.lienzo.classList.toggle("espejado", visor.espejo);
  dibujar();
}

function mostrarAhora() {
  const visto = tema().visto(visor);
  const nombre = tema().aprendido(visto);
  $("ahora").textContent = !visor.ultimo ? "—" : nombre ? nombre : visto ? "nada de lo que me has enseñado" : tema().describir(null);
  $("ahora").classList.toggle("si", Boolean(nombre));
  $("distancias").replaceChildren(...barrasDeDistancia(visto?.parecidos ?? {}, visor.estado?.aprendido[clave].radios ?? {}));
}

// --- Estados -----------------------------------------------------------------

const buscar = (nombre) => datos.estados.find((e) => e.nombre === nombre);

async function intentar(accion) {
  visor.avisar("");
  try {
    return await accion();
  } catch (error) {
    if (!(error instanceof Cancelada)) visor.avisar(error.message);
    return null;
  }
}

function mostrar(nuevos) {
  datos = nuevos;
  mostrarFichas();
  mostrarAprendidos();
  mostrarConsejo();
  actualizarBotones();
}

function mostrarFichas() {
  const nombres = [...new Set([...datos.estados.map((e) => e.nombre), ...SUGERIDOS[clave]])];
  if (elegido && !nombres.includes(elegido)) elegido = null;
  $("estados").replaceChildren(
    ...nombres.map((nombre) => {
      const n = buscar(nombre)?.muestras.length ?? 0;
      const boton = Object.assign(crear("button", nombre), { type: "button" });
      boton.setAttribute("aria-pressed", nombre === elegido);
      if (n) boton.append(crear("small", ` ${n}`));
      boton.addEventListener("click", () => {
        elegido = nombre;
        mostrarFichas();
        mostrarConsejo();
        actualizarBotones();
      });
      return boton;
    }),
  );
}

function mostrarConsejo() {
  const { normal } = tema();
  const falta = normal && elegido && elegido !== normal && (buscar(normal)?.muestras.length ?? 0) < MINIMO;
  $("consejo").textContent = falta
    ? `Enseña también «${normal}», con tu cara normal. Sin ella no sé cómo eres cuando no haces nada, y puedo ver «${elegido}» donde no está.`
    : "";
}

function resumenDe(e) {
  const n = e.muestras.length;
  const cuantos = n === 1 ? "1 ejemplo" : `${n} ejemplos`;
  if (e.faltan) return `${cuantos}; ${e.faltan === 1 ? "falta 1" : `faltan ${e.faltan}`} para usarlo.`;
  if (!e.prueba) return `${cuantos}. En uso. Con uno más podré medir cuánto acierto.`;
  const total = Object.values(e.prueba).reduce((a, b) => a + b, 0);
  const otros = Object.entries(e.prueba).filter(([k]) => k !== e.nombre);
  const detalle = otros.map(([k, v]) => `${v} como ${k === "ninguno" ? "nada" : `«${k}»`}`).join(", ");
  return `${cuantos}. En uso. Apartando cada uno y entrenando sin él, acierto ${e.prueba[e.nombre] ?? 0} de ${total}${detalle ? ` (${detalle})` : ""}.`;
}

function mostrarAprendidos() {
  $("sin-estados").hidden = datos.estados.length > 0;
  $("olvidar").hidden = !datos.estados.length && !datos.contraejemplos.length;
  $("aprendidos").replaceChildren(
    ...datos.estados.map((e) => {
      const li = document.createElement("li");
      li.className = e.faltan ? "" : "bien";
      const borrar = Object.assign(crear("button", "Olvidar"), { type: "button" });
      borrar.setAttribute("aria-label", `Olvidar el estado ${e.nombre}`);
      borrar.addEventListener("click", () => {
        if (e.muestras.length && !confirm(`¿Olvidar «${e.nombre}» y sus ejemplos? No se pueden recuperar.`)) return;
        intentar(async () => mostrar(await pedir("DELETE", api(`estados/${e.id}`))));
      });
      const texto = document.createElement("div");
      texto.append(crear("b", e.nombre), crear("p", resumenDe(e)));
      if (e.muestras.length) texto.append(crearMuestras(e));
      li.append(texto, borrar);
      return li;
    }),
  );
  const n = datos.contraejemplos.length;
  $("contra").hidden = !n;
  $("contra-texto").textContent = `Además, ${n === 1 ? "1 corrección" : `${n} correcciones`} de lo que no es ninguno de estos.`;
}

function crearMuestras(e) {
  const detalle = document.createElement("details");
  const lista = document.createElement("ul");
  lista.append(
    ...e.muestras.map((m, i) => {
      const li = crear("li", `Ejemplo ${i + 1}, del ${new Date(m.creada).toLocaleString("es", { dateStyle: "short", timeStyle: "short" })} `);
      const boton = Object.assign(crear("button", "Borrar"), { type: "button" });
      boton.setAttribute("aria-label", `Borrar el ejemplo ${i + 1} de ${e.nombre}`);
      boton.addEventListener("click", () => intentar(async () => mostrar(await pedir("DELETE", api(`muestras/${m.id}`)))));
      li.append(boton);
      return li;
    }),
  );
  detalle.append(crear("summary", "Ejemplos"), lista);
  return detalle;
}

$("crear").addEventListener("submit", (e) => {
  e.preventDefault();
  intentar(async () => {
    const nombre = $("nombre").value.toLowerCase().trim().replace(/\s+/g, " ");
    if (!buscar(nombre)) mostrar(await pedir("POST", api("estados"), { nombre }));
    elegido = nombre;
    $("nombre").value = "";
    mostrar(datos);
  });
});
$("olvidar").addEventListener("click", () => {
  if (!confirm("¿Olvidar todo lo aprendido de este tema? No se puede recuperar.")) return;
  intentar(async () => mostrar(await pedir("DELETE", api("estados"))));
});
$("contra-borrar").addEventListener("click", () => intentar(async () => mostrar(await pedir("DELETE", api("contraejemplos")))));

// --- Capturar ----------------------------------------------------------------

function actualizarBotones() {
  const lista = Boolean(visor.estado?.camaras.length) && !ocupado;
  $("capturar").disabled = !lista || !elegido;
  $("capturar").textContent = elegido ? `Capturar «${elegido}»` : "Elige un estado";
  $("revisar").disabled = !lista || !Object.keys(visor.estado?.aprendido[clave].radios ?? {}).length;
}

async function capturar(objetivo) {
  voz.despertar(); // dentro del toque: después, el navegador podría impedir el sonido
  cerrarRevision();
  $("resultado").textContent = "";
  ocupado = true;
  $("cancelar").hidden = false;
  actualizarBotones();
  await intentar(async () => {
    captura.cancelada = false;
    await visor.encender(() => ($("resultado").textContent = "Encendiendo la cámara…"));
    $("resultado").textContent = "";
    visor.lienzo.scrollIntoView({ block: "nearest", behavior: "smooth" });
    const titulo = objetivo ? `Haz «${objetivo}»` : tema().colocate;
    const { cuadros } = await captura.registrar(titulo, captura.temporizador.segundos);
    if (!cuadros.length) throw new Error(`${tema().noVista} Vuelve a intentarlo.`);
    fotografiar();
    const visto = tema().visto(visor);
    pendiente = { cuadros, objetivo, reconocido: tema().aprendido(visto), descripcion: tema().describir(visto) };
    abrirRevision();
  });
  captura.mostrar("");
  ocupado = false;
  $("cancelar").hidden = true;
  actualizarBotones();
}

/** Copia la imagen y sus dibujos, tal como se ven. Solo existe en esta página. */
function fotografiar() {
  const lienzo = $("captura");
  lienzo.width = ANCHO_CAPTURA;
  lienzo.height = Math.round((ANCHO_CAPTURA * visor.lienzo.height) / visor.lienzo.width);
  const p = lienzo.getContext("2d");
  p.save();
  if (visor.espejo) {
    p.translate(lienzo.width, 0);
    p.scale(-1, 1);
  }
  p.drawImage(visor.lienzo, 0, 0, lienzo.width, lienzo.height);
  p.restore();
  p.drawImage(visor.capas, 0, 0, lienzo.width, lienzo.height);
}

function abrirRevision() {
  const { objetivo, reconocido, descripcion } = pendiente;
  $("revision-texto").textContent = objetivo
    ? `¿Es un buen ejemplo de «${objetivo}»?`
    : reconocido
      ? `Creo que es «${reconocido}». ¿Acierto?`
      : "No reconozco ninguno de tus estados. ¿Acierto?";
  $("revision-detalle").textContent = `Vi ${descripcion}.` + (objetivo && reconocido && reconocido !== objetivo ? ` Hasta ahora lo tomaba por «${reconocido}».` : "");
  $("si").textContent = objetivo || reconocido ? "Sí, guardar y entrenar" : "Sí";
  $("no").textContent = objetivo ? "No, repetir" : "No";
  $("revision-botones").hidden = false;
  $("correccion").hidden = true;
  $("revision").hidden = false;
  $("t-revision").focus({ preventScroll: true });
  $("revision").scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function cerrarRevision() {
  pendiente = null;
  $("revision").hidden = true;
  $("captura").width = $("captura").height = 0; // la imagen deja de existir
}

async function guardar(nombre) {
  const { cuadros } = pendiente;
  const cuerpo = { confirmado: true, cuadros };
  $("si").disabled = $("corregir").disabled = true;
  await intentar(async () => {
    if (nombre === CONTRAEJEMPLO) {
      mostrar(await pedir("POST", api("contraejemplos"), cuerpo));
      $("resultado").textContent = "Corrección guardada. He vuelto a entrenar con ella.";
    } else {
      if (!buscar(nombre)) mostrar(await pedir("POST", api("estados"), { nombre }));
      mostrar(await pedir("POST", api(`estados/${buscar(nombre).id}/muestras`), cuerpo));
      $("resultado").textContent = `Guardado. «${nombre}»: ${resumenDe(buscar(nombre))}`;
    }
    cerrarRevision();
  });
  $("si").disabled = $("corregir").disabled = false;
}

$("capturar").addEventListener("click", () => capturar(elegido));
$("revisar").addEventListener("click", () => capturar(null));
$("cancelar").addEventListener("click", () => (captura.cancelada = true));
$("si").addEventListener("click", () => {
  const nombre = pendiente.objetivo ?? pendiente.reconocido;
  if (nombre) return void guardar(nombre);
  cerrarRevision();
  $("resultado").textContent = "Bien. No hacía falta guardar nada.";
});
$("no").addEventListener("click", () => {
  const { objetivo, reconocido } = pendiente;
  if (objetivo) return void capturar(objetivo);
  const opciones = datos.estados.map((e) => e.nombre).filter((n) => n !== reconocido);
  if (reconocido) opciones.push(CONTRAEJEMPLO);
  $("correcto").replaceChildren(...opciones.map((n) => new Option(n)));
  $("revision-botones").hidden = true;
  $("correccion").hidden = false;
});
$("corregir").addEventListener("click", () => guardar($("correcto").value));
$("descartar").addEventListener("click", () => {
  cerrarRevision();
  $("resultado").textContent = "Descartado: no se guardó nada.";
});

// --- Tema --------------------------------------------------------------------

function elegirTema(nueva) {
  clave = nueva;
  elegido = null;
  cerrarRevision();
  $("resultado").textContent = "";
  for (const a of document.querySelectorAll(".pestanas a")) {
    if (a.dataset.tema === clave) a.setAttribute("aria-current", "true");
    else a.removeAttribute("aria-current");
  }
  $("nombre").placeholder = clave === "cara" ? "burla" : "cuernos";
  $("explicacion").href = $("explicacion").href.replace(/#.*/, clave === "cara" ? "#cara-10" : "#10");
  visor.analizarCara(clave === "cara");
  datos = { estados: [], contraejemplos: [] };
  mostrar(datos);
  intentar(async () => {
    const recibidos = await pedir("GET", api("estados"));
    if (clave === nueva) mostrar(recibidos);
  });
}
addEventListener("hashchange", () => {
  const nueva = location.hash.slice(1);
  if (TEMAS[nueva] && nueva !== clave) {
    captura.cancelada = true;
    elegirTema(nueva);
  }
});
aplicarEspejo();
elegirTema(clave);
