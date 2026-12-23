// «Reconóceme»: una captura con nombre y, desde entonces, un saludo al reconocer a esa persona.
import { $ } from "../comun.js";
import { PanelVoz } from "../panel_voz.js";
import { crear } from "../tablas.js";
import { Cancelada, Temporizador } from "../temporizador.js";
import { api, imagenDe, VisorRostros } from "./comun.js";
import { enumerarNombres, Saludador } from "./saludador.js";

// Varias posturas en una sola captura: con una foto se reconocería peor.
const TOMAS = [
  ["de frente", "Mira a la cámara"],
  ["de frente, otra expresión", "Sonríe un poco"],
  ["giro a la izquierda", "Gira un poco a tu izquierda"],
  ["giro a la derecha", "Gira un poco a tu derecha"],
  ["de frente", "Mira otra vez a la cámara"],
];
const ENTRE_TOMAS_MS = 1600;
const INTENTOS = 4;
const ENTRE_INTENTOS_MS = 900; // da tiempo a leer el motivo y corregir
const MINIMAS = 3;
const PARECIDA = 0.45;
const POCO_PARECIDA = 0.363;

let muestras = []; // a la espera de que la persona las acepte
let ocupado = false;
let modoPedido = false;
let ultimoSaludo = "";
const saludador = new Saludador();

const vista = new VisorRostros({ resultado: mostrarResultado, estado: mostrarEstado, camara: actualizar }, { flechas: true });
const { visor } = vista;
const voz = new PanelVoz(() => ultimoSaludo || $("saludo").textContent);
const temporizador = new Temporizador(visor, voz.voz);
$("iniciar").addEventListener("click", () => voz.despertar()); // después el navegador ya permite hablar

async function intentar(accion) {
  visor.avisar("");
  try {
    return await accion();
  } catch (error) {
    if (!(error instanceof Cancelada)) visor.avisar(error.message);
    return null;
  }
}

// --- Reconocer y saludar -------------------------------------------------------

function mostrarResultado(r) {
  const rostros = r?.rostros ?? [];
  const conocidos = rostros.filter((c) => c.estado === "conocido");
  const [texto, detalle] = describir(r, rostros, conocidos);
  if ($("saludo").textContent !== texto) $("saludo").textContent = texto;
  if ($("saludo-detalle").textContent !== detalle) $("saludo-detalle").textContent = detalle;
  $("saludo").classList.toggle("conocido", conocidos.length > 0);
  if (ocupado || muestras.length) return; // durante una captura no se interrumpe
  if (voz.modo !== "no" && navigator.userActivation && !navigator.userActivation.hasBeenActive) {
    // El navegador no deja sonar nada hasta que se toque la página: el saludo espera.
    if (conocidos.length) $("voz-aviso").textContent = "Toca la página una vez para que pueda saludarte en voz alta.";
    return;
  }
  const llegan = saludador.llegan(conocidos, performance.now());
  if (!llegan.length) return;
  ultimoSaludo = `¡Hola, ${enumerarNombres(llegan)}!`;
  if (voz.modo !== "no") voz.decir(ultimoSaludo);
}

function describir(r, rostros, conocidos) {
  if (!r) return ["Enciende la cámara", "Pulsa «Iniciar» para que pueda verte."];
  if (!rostros.length) return ["No veo a nadie", "Ponte delante de la cámara."];
  const otros = rostros.length - conocidos.length;
  if (conocidos.length) {
    return [`¡Hola, ${enumerarNombres(conocidos.map((c) => c.alias))}!`, otros ? `También ${otros === 1 ? "hay otra persona que no reconozco" : `hay otras ${otros} personas que no reconozco`}.` : "Te he reconocido."];
  }
  const [c] = rostros;
  return {
    "sin referencias": ["Todavía no conozco a nadie", "Escribe tu nombre y captura tu cara."],
    "sin coincidencia": ["No te conozco", "Si quieres que te salude, escribe tu nombre y captura tu cara."],
    "calidad insuficiente": ["No te veo bien", `${c.calidad?.motivos[0] ?? "Acércate y mira a la cámara"}.`],
    "identidad ambigua": ["No estoy seguro", "Te pareces a alguien que conozco. Mira a la cámara un momento."],
  }[c.estado] ?? ["Un momento…", "Te estoy mirando."];
}

function mostrarEstado(e) {
  if (e.ajustes.modo !== "identidad" && !modoPedido) {
    modoPedido = true; // otra página pudo dejarlo en un modo que no compara
    intentar(() => api("PUT", "ajustes", { modo: "identidad" }));
  }
  mostrarPersonas(e.galeria);
}

// --- Captura con nombre -------------------------------------------------------------

const nombre = () => $("nombre").value.trim().replace(/\s+/g, " ");
const buscar = (alias) => vista.estado?.galeria.personas.find((p) => p.alias.toLowerCase() === alias.toLowerCase());

function actualizar() {
  const listo = nombre() && $("autorizo").checked && visor.estado?.camaras.length;
  $("capturar").disabled = ocupado || muestras.length > 0 || !listo;
  $("capturar").textContent = nombre() ? `Capturar a ${nombre()}` : "Capturar";
  $("nombre").disabled = ocupado || muestras.length > 0;
}
$("nombre").addEventListener("input", actualizar);
$("autorizo").addEventListener("change", actualizar);
$("captura").addEventListener("submit", (e) => {
  e.preventDefault();
  if (!$("capturar").disabled) intentar(capturar);
});
$("cancelar").addEventListener("click", () => (temporizador.cancelado = true));

async function capturar() {
  voz.despertar();
  voz.callar();
  ocupado = true;
  $("cancelar").hidden = false;
  $("captura-resultado").textContent = "";
  actualizar();
  let motivo = "";
  try {
    temporizador.cancelado = false;
    await vista.encender();
    await temporizador.contar(TOMAS[0][1]);
    for (const [i, [etiqueta, indicacion]] of TOMAS.entries()) {
      if (i) {
        temporizador.mostrar(indicacion, `${i + 1} de ${TOMAS.length}`);
        await temporizador.pausa(ENTRE_TOMAS_MS);
      }
      for (let n = 0; n < INTENTOS; n++) {
        try {
          muestras.push(await api("POST", "muestras", { etiqueta }));
          voz.voz.pitido(true);
          break;
        } catch (error) {
          motivo = error.message; // borrosa, de lado, dos personas… se repite
          temporizador.mostrar(motivo, "Otra vez");
          await temporizador.pausa(ENTRE_INTENTOS_MS);
        }
      }
      if (!muestras.length) break; // si ni la primera sirve, insistir no lo arregla
    }
    if (muestras.length < MINIMAS) throw new Error(`No conseguí verte bien. ${motivo}`);
    await revisar();
  } catch (error) {
    await descartar();
    throw error;
  } finally {
    ocupado = false;
    temporizador.mostrar("");
    $("cancelar").hidden = true;
    actualizar();
  }
}

async function revisar() {
  $("revision-fotos").replaceChildren(
    ...(await Promise.all(
      muestras.map(async (m) => {
        const lienzo = Object.assign(document.createElement("canvas"), { width: 112, height: 112 });
        lienzo.getContext("2d").drawImage(await imagenDe(m.vista), 0, 0);
        return lienzo;
      }),
    )),
  );
  const alias = nombre();
  $("t-revision").textContent = `¿Está ok, ${alias}?`;
  const otra = muestras.find((m) => m.similitud >= PARECIDA && m.parecida_a.toLowerCase() !== alias.toLowerCase());
  const distinta = buscar(alias) && muestras.some((m) => m.similitud < POCO_PARECIDA || m.parecida_a.toLowerCase() !== alias.toLowerCase());
  $("revision-aviso").textContent = otra
    ? `Me parece que eres ${otra.parecida_a}. Comprueba el nombre antes de guardar.`
    : distinta
      ? `Ya conozco a alguien llamado ${alias} y no se parece. Si eres otra persona, pulsa «No» y usa otro nombre.`
      : "";
  $("revision").hidden = false;
  $("t-revision").focus({ preventScroll: true });
  $("revision").scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function cerrarRevision() {
  muestras = [];
  $("revision").hidden = true;
  $("revision-fotos").replaceChildren();
  actualizar();
}

async function descartar() {
  await Promise.allSettled(muestras.map((m) => api("DELETE", `muestras/${m.id}`)));
  cerrarRevision();
}

$("si").addEventListener("click", () =>
  intentar(async () => {
    const alias = nombre();
    $("si").disabled = true;
    try {
      let galeria;
      while (muestras.length) {
        galeria = await api("POST", `muestras/${muestras[0].id}`, { alias, autorizo: $("autorizo").checked });
        muestras.shift(); // si una falla, no se vuelven a enviar las anteriores
      }
      vista.estado.galeria = galeria;
      mostrarPersonas(galeria);
      cerrarRevision();
      saludador.olvidar();
      $("captura-resultado").textContent = `Listo, ${alias}. Desde ahora te saludo cuando te vea.`;
      $("nombre").value = "";
      $("autorizo").checked = false; // cada persona da su permiso
      actualizar();
    } finally {
      $("si").disabled = false;
    }
  }),
);
$("no").addEventListener("click", () =>
  intentar(async () => {
    await descartar();
    $("captura-resultado").textContent = "Descartada: no se guardó nada.";
  }),
);

// --- A quién conozco -------------------------------------------------------------------

let mostradas = "";
function mostrarPersonas(g) {
  $("recordar").checked = g.guardada;
  $("recordar").disabled = !g.se_puede_guardar;
  $("nadie").hidden = g.personas.length > 0;
  $("galeria-aviso").textContent = g.aviso;
  $("galeria-aviso").hidden = !g.aviso;
  const firma = JSON.stringify(g.personas.map((p) => [p.id, p.alias]));
  if (firma === mostradas) return;
  mostradas = firma;
  $("personas").replaceChildren(
    ...g.personas.map((p) => {
      const li = Object.assign(document.createElement("li"), { className: "bien" });
      const boton = Object.assign(crear("button", "Olvidar"), { type: "button", ariaLabel: `Olvidar a ${p.alias}` });
      boton.addEventListener("click", () => {
        if (!confirm(`¿Olvidar a ${p.alias}? Dejaré de reconocerle.`)) return;
        intentar(async () => {
          vista.estado.galeria = await api("DELETE", `personas/${p.id}`);
          mostrarPersonas(vista.estado.galeria);
        });
      });
      li.append(crear("b", p.alias), boton);
      return li;
    }),
  );
}

$("recordar").addEventListener("change", () => {
  const activar = $("recordar").checked;
  if (activar && !confirm("Se guardarán en este equipo los datos biométricos de todas las personas de la lista. ¿Lo autorizan?")) {
    $("recordar").checked = false;
    return;
  }
  intentar(async () => mostrarPersonas(await api("PUT", "galeria/guardada", { activar, autorizo: activar })));
});
actualizar();
