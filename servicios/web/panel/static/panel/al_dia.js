// Si la aplicación se reinicia mientras una página está abierta, esa página se queda con el menú y
// el código anteriores: el video se reconecta solo y nada lo delata. Aquí se nota y se recarga.
const inicio = document.querySelector('meta[name="inicio"]').content;
const PERIODO_MS = 10_000;
let avisado = false;

/** Lo escrito y no enviado se perdería al recargar. */
const hayTextoEscrito = () =>
  [...document.querySelectorAll("textarea, input:not([type]), input[type=text], input[type=password]")].some((c) => c.value !== c.defaultValue);

function avisar() {
  if (avisado) return;
  avisado = true;
  const aviso = Object.assign(document.createElement("p"), { className: "actualizada", textContent: "La aplicación se ha actualizado. " });
  aviso.setAttribute("role", "status");
  const boton = Object.assign(document.createElement("button"), { type: "button", textContent: "Recargar la página" });
  boton.addEventListener("click", () => location.reload());
  aviso.append(boton);
  document.querySelector(".cabecera").after(aviso);
}

async function comprobar() {
  if (document.hidden || avisado) return;
  try {
    const respuesta = await fetch("/health", { cache: "no-store" });
    const { inicio: actual } = await respuesta.json();
    if (!actual || actual === inicio) return;
    if (hayTextoEscrito()) avisar();
    else location.reload();
  } catch {
    // La aplicación está cerrada o arrancando: se volverá a mirar.
  }
}

setInterval(comprobar, PERIODO_MS);
document.addEventListener("visibilitychange", comprobar);
addEventListener("reconectado", comprobar); // lo emite canal.js: es cuando suele ocurrir
