// Utilidades compartidas por todas las páginas.

export const $ = (id) => document.getElementById(id);
export const NO_DISPONIBLE = "No disponible";

/** «negative» evita mostrar «-0,000» cuando el valor redondeado es cero. */
export const numero = (n, decimales = 0) =>
  n.toLocaleString("es", {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
    signDisplay: "negative",
  });

export const medida = (n, unidad, decimales) =>
  n === null || n === undefined ? NO_DISPONIBLE : `${numero(n, decimales)} ${unidad}`;

/** Un 99,8 % no se redondea a 100 %: el modelo nunca está completamente seguro. */
export const porcentaje = (n) =>
  n < 1 && n >= 0.995 ? "más del 99 %" : `${numero(n * 100)} %`;

/** Recuerda en este navegador si una casilla está marcada. */
export function recordarCasilla(casilla, clave, inicial, alCambiar) {
  const guardada = localStorage.getItem(clave);
  casilla.checked = guardada ? guardada === "si" : inicial;
  casilla.addEventListener("change", () => {
    localStorage.setItem(clave, casilla.checked ? "si" : "no");
    alCambiar();
  });
}

/** Lista de [origen, texto]. Solo cambia lo que varía, para poder leerla y seleccionarla. */
export function mostrarLista(ol, lista) {
  while (ol.children.length > lista.length) ol.lastChild.remove();
  lista.forEach(([origen, texto], i) => {
    let li = ol.children[i];
    if (!li) {
      li = document.createElement("li");
      li.append(document.createElement("span"), document.createTextNode(""));
      li.firstChild.className = "origen";
      ol.append(li);
    }
    li.firstChild.textContent = li.firstChild.dataset.origen = origen;
    if (li.lastChild.data !== texto) li.lastChild.data = texto;
  });
}

/** Petición a la API. Lanza un Error con el mensaje del servidor si algo falla. */
export async function pedir(metodo, ruta, datos) {
  const respuesta = await fetch(ruta, {
    method: metodo,
    headers: cabeceras(),
    body: datos === undefined ? undefined : JSON.stringify(datos),
  });
  const cuerpo = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) throw new Error(cuerpo.error ?? "No se pudo completar la operación.");
  return cuerpo;
}

function cabeceras() {
  const csrf = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? "";
  return { "Content-Type": "application/json", "X-CSRFToken": csrf };
}

/**
 * Pide a Piper el audio de un texto, con la voz configurada o con { voz, velocidad }.
 * Lanza un Error con el mensaje si no está disponible.
 */
export async function pedirAudio(texto, ajustes = {}) {
  const respuesta = await fetch("/api/voz", {
    method: "POST",
    headers: cabeceras(),
    body: JSON.stringify({ texto, ...ajustes }),
  });
  if (!respuesta.ok) {
    const { error } = await respuesta.json().catch(() => ({}));
    throw new Error(error ?? "No se pudo preparar el audio.");
  }
  return respuesta.arrayBuffer();
}

/** Ajustes guardados en «Configurar», incluidos en cada página. */
export const preferencias = () => JSON.parse($("preferencias").textContent);

/** Descripción en español de «todo», «manos» o «cara»: { texto, narracion, frases, fotograma }. */
export const pedirInterpretacion = (ver = "todo") => pedir("GET", `/api/interpretacion?ver=${ver}`);
