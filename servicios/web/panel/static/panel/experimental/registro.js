// «Registro de rostros»: capturar, revisar y confirmar muestras de personas voluntarias.
import { $, numero } from "../comun.js";
import { crear } from "../tablas.js";
import { Cancelada, Temporizador } from "../temporizador.js";
import { Voz } from "../voz.js";
import { api, mostrarMedidas, tituloDe, VisorRostros } from "./comun.js";

const TOMAS = {
  "de frente": "Mira a la cámara, a un metro.",
  "de frente, otra expresión": "Mira a la cámara y sonríe un poco.",
  "giro a la izquierda": "Gira la cabeza un poco a tu izquierda, unos 20 grados.",
  "giro a la derecha": "Gira la cabeza un poco a tu derecha, unos 20 grados.",
  lejos: "Aléjate a unos dos metros y mira a la cámara.",
  "otra luz": "Cambia la luz: enciende o apaga una lámpara.",
  "con lentes": "Solo si usas lentes.",
  "sin lentes": "Solo si usas lentes: quítatelos.",
};
const RECOMENDADAS = 5;
const POCO_PARECIDA = 0.363;
const PARECIDA = 0.45;

let toma = "de frente";
let pendiente = null; // muestra por revisar
let ocupado = false;

const vista = new VisorRostros({
  resultado: (r) => {
    $("ahora").textContent = !r?.rostros.length ? "No se ve ningún rostro." : r.rostros.map(tituloDe).join(" · ");
  },
  estado: (e) => mostrarGaleria(e.galeria),
  camara: actualizar,
});
const { visor } = vista;
const temporizador = new Temporizador(visor, new Voz());

async function intentar(accion) {
  visor.avisar("");
  try {
    return await accion();
  } catch (error) {
    if (!(error instanceof Cancelada)) visor.avisar(error.message);
    return null;
  }
}

const alias = () => $("alias").value.trim();
const buscar = (nombre) => vista.estado?.galeria.personas.find((p) => p.alias.toLowerCase() === nombre.toLowerCase());

function actualizar() {
  $("capturar").disabled = ocupado || pendiente !== null || !alias() || !$("autorizo").checked || !visor.estado?.camaras.length;
  $("capturar").textContent = alias() ? `Capturar a ${alias()}` : "Escribe un nombre";
  mostrarTomas();
}
$("alias").addEventListener("input", actualizar);
$("autorizo").addEventListener("change", actualizar);

function mostrarTomas() {
  const hechas = buscar(alias())?.referencias.map((r) => r.etiqueta) ?? [];
  $("tomas").replaceChildren(
    ...Object.keys(TOMAS).map((t) => {
      const n = hechas.filter((h) => h === t).length;
      const boton = Object.assign(crear("button", t), { type: "button" });
      boton.setAttribute("aria-pressed", t === toma);
      if (n) boton.append(crear("small", ` ✓${n > 1 ? n : ""}`));
      boton.addEventListener("click", () => {
        toma = t;
        actualizar();
      });
      return boton;
    }),
  );
  $("toma-nota").textContent = TOMAS[toma];
}

$("capturar").addEventListener("click", () =>
  intentar(async () => {
    temporizador.voz.despertar(); // dentro del toque: después, el navegador podría impedir el sonido
    ocupado = true;
    $("resultado").textContent = "";
    $("cancelar").hidden = false;
    actualizar();
    try {
      temporizador.cancelado = false;
      await vista.encender();
      await temporizador.contar(TOMAS[toma]);
      pendiente = await api("POST", "muestras", { etiqueta: toma });
      await mostrarMuestra();
    } finally {
      ocupado = false;
      temporizador.mostrar("");
      $("cancelar").hidden = true;
      actualizar();
    }
  }),
);
$("cancelar").addEventListener("click", () => (temporizador.cancelado = true));

async function mostrarMuestra() {
  const { vista: png, calidad: c, parecida_a: parecida, similitud } = pendiente;
  const bytes = Uint8Array.from(atob(png), (l) => l.charCodeAt(0));
  $("muestra").getContext("2d").drawImage(await createImageBitmap(new Blob([bytes], { type: "image/png" })), 0, 0);
  mostrarMedidas($("muestra-calidad"), [
    ["Ancho", `${numero(c.ancho_px)} px`],
    ["Nitidez", numero(c.nitidez)],
    ["Brillo", numero(c.brillo)],
    ["Giro", numero(c.giro, 2)],
    ["Confianza del detector", numero(c.confianza, 2)],
  ]);
  const esOtra = parecida && parecida.toLowerCase() !== alias().toLowerCase();
  $("muestra-aviso").textContent =
    esOtra && similitud >= PARECIDA
      ? `Atención: se parece a «${parecida}» (similitud ${numero(similitud, 2)}). Comprueba el nombre antes de añadirla.`
      : buscar(alias()) && (esOtra || similitud < POCO_PARECIDA)
        ? `Se parece poco a las otras muestras de ${alias()}. ¿Seguro que es la misma persona y se ve bien?`
        : "";
  $("revision").hidden = false;
  $("t-revision").focus({ preventScroll: true });
  $("revision").scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function cerrarRevision() {
  pendiente = null;
  $("revision").hidden = true;
  $("muestra").getContext("2d").clearRect(0, 0, 112, 112);
  actualizar();
}

$("confirmar").addEventListener("click", () =>
  intentar(async () => {
    const galeria = await api("POST", `muestras/${pendiente.id}`, { alias: alias(), autorizo: $("autorizo").checked });
    vista.estado.galeria = galeria;
    cerrarRevision();
    mostrarGaleria(galeria);
    const n = buscar(alias()).referencias.length;
    const tomas = Object.keys(TOMAS);
    toma = tomas.find((t) => !buscar(alias()).referencias.some((r) => r.etiqueta === t)) ?? toma;
    $("resultado").textContent =
      n < RECOMENDADAS ? `Añadida. ${alias()} tiene ${n} de las ${RECOMENDADAS} muestras recomendadas.` : `Añadida. ${alias()} ya tiene ${n}: puedes probar en «Reconocimiento» o añadir más.`;
    actualizar();
  }),
);
$("descartar").addEventListener("click", () =>
  intentar(async () => {
    await api("DELETE", `muestras/${pendiente.id}`);
    cerrarRevision();
    $("resultado").textContent = "Descartada: no se guardó nada.";
  }),
);

// --- Galería -----------------------------------------------------------------

let mostrada = "";
function mostrarGaleria(g) {
  $("guardada").checked = g.guardada;
  $("guardada").disabled = !g.se_puede_guardar;
  $("galeria-aviso").textContent = g.aviso;
  $("galeria-aviso").hidden = !g.aviso;
  $("galeria-vacia").hidden = g.personas.length > 0;
  const firma = JSON.stringify(g.personas);
  if (firma === mostrada) return; // no se cierran los detalles abiertos
  mostrada = firma;
  const abiertas = new Set([...document.querySelectorAll("#galeria details[open]")].map((d) => d.dataset.persona));
  $("galeria").replaceChildren(
    ...g.personas.map((p) => {
      const li = Object.assign(document.createElement("li"), { className: p.referencias.length >= RECOMENDADAS ? "bien" : "" });
      const texto = document.createElement("div");
      const n = p.referencias.length;
      texto.append(crear("b", p.alias), crear("p", `${n} ${n === 1 ? "referencia" : "referencias"}${n < RECOMENDADAS ? `; se recomiendan ${RECOMENDADAS} o más` : ""}.`));
      const detalle = document.createElement("details");
      detalle.dataset.persona = p.id;
      detalle.open = abiertas.has(String(p.id));
      const lista = document.createElement("ul");
      lista.append(
        ...p.referencias.map((r) => {
          const item = crear("li", `${r.etiqueta || "sin etiqueta"}: ${numero(r.ancho_px)} px, nitidez ${numero(r.nitidez)} `);
          item.append(boton("Borrar", `Borrar la referencia ${r.etiqueta} de ${p.alias}`, () => api("DELETE", `referencias/${r.id}`)));
          return item;
        }),
      );
      detalle.append(crear("summary", "Referencias"), lista);
      texto.append(detalle);
      li.append(texto, boton("Eliminar", `Eliminar a ${p.alias}`, () => api("DELETE", `personas/${p.id}`), `¿Eliminar a ${p.alias} y todas sus referencias?`));
      return li;
    }),
  );
  mostrarTomas();
}

function boton(texto, descripcion, accion, pregunta) {
  const b = Object.assign(crear("button", texto), { type: "button" });
  b.setAttribute("aria-label", descripcion);
  b.addEventListener("click", () => {
    if (pregunta && !confirm(pregunta)) return;
    intentar(async () => {
      vista.estado.galeria = await accion();
      mostrarGaleria(vista.estado.galeria);
    });
  });
  return b;
}

$("guardada").addEventListener("change", () => {
  const activar = $("guardada").checked;
  if (activar && !confirm("Se guardarán en este equipo los datos biométricos de todas las personas registradas. ¿Lo autorizan?")) {
    $("guardada").checked = false;
    return;
  }
  intentar(async () => mostrarGaleria(await api("PUT", "galeria/guardada", { activar, autorizo: activar })));
});
$("vaciar").addEventListener("click", () => {
  if (!confirm("¿Borrar a todas las personas y el archivo guardado? No se puede recuperar.")) return;
  intentar(async () => mostrarGaleria(await api("DELETE", "galeria")));
});
actualizar();
