// «Reconocimiento facial experimental»: modos, estrategias, explicación, medidas y ensayos.
import { $, medida, mostrarLista, NO_DISPONIBLE, numero, recordarCasilla } from "../comun.js";
import { crear, fila } from "../tablas.js";
import { Cancelada, Temporizador } from "../temporizador.js";
import { api, ESTADOS, mostrarMedidas, tituloDe, VisorRostros } from "./comun.js";
import { explicar } from "./explicar.js";

const NOTAS = {
  completa: "La red recorre todos los píxeles de la cámara. Es la que ve más lejos y no divide nada.",
  reducida: "Se detecta en una copia pequeña y el rostro se recorta de la original. Rápida, pero pierde las caras pequeñas.",
  "regiones 2x2": "Cuatro regiones que se pisan, sin ampliar nada. Las caras repetidas se eliminan.",
  "regiones 3x3": "Nueve regiones. Más pasadas de la red sobre los mismos píxeles.",
  hibrida: "Primero reducida. Busca por regiones si no ve a nadie, si pierde a alguien o si hay caras pequeñas.",
};
const SELECTORES = ["estrategia", "maximo", "fps", "hilos", "ancho_reducido", "solape"];
const LIMITES = [
  ["identidad", "conocido", "Conocido: similitud desde", 0.01],
  ["identidad", "descartado", "Sin coincidencia: similitud bajo", 0.001],
  ["identidad", "margen", "Ventaja sobre la segunda persona", 0.01],
  ["identidad", "observaciones", "Observaciones que deben coincidir", 1],
  ["identidad", "separacion_ms", "Separación entre ellas (ms)", 50],
  ["identidad", "repaso_ms", "Repasar lo ya resuelto cada (ms)", 100],
  ["calidad", "ancho_minimo_px", "Ancho mínimo (px)", 1],
  ["calidad", "nitidez_minima", "Nitidez mínima", 1],
  ["calidad", "brillo_minimo", "Brillo mínimo", 1],
  ["calidad", "brillo_maximo", "Brillo máximo", 1],
  ["calidad", "contraste_minimo", "Contraste mínimo", 1],
  ["calidad", "giro_maximo", "Giro máximo", 0.05],
  ["calidad", "inclinacion_maxima", "Inclinación máxima (°)", 1],
  ["calidad", "confianza_minima", "Confianza mínima del detector", 0.01],
  ["calidad", "ancho_para_descartar_px", "Para decir «sin coincidencia»: ancho (px)", 1],
  ["calidad", "nitidez_para_descartar", "Para decir «sin coincidencia»: nitidez", 1],
];

let iniciales = null; // límites con los que arrancó el servicio
const vista = new VisorRostros({
  resultado: mostrarResultado,
  estado(e) {
    iniciales ??= { identidad: e.ajustes.identidad, calidad: e.ajustes.calidad };
    mostrarAjustes(e.ajustes);
    mostrarOpciones(e);
    mostrarMedicion();
    mostrarEnsayos(e.ensayos);
  },
  camara: mostrarMedicion,
});
const { visor } = vista;
const temporizador = new Temporizador(visor);

async function intentar(accion) {
  visor.avisar("");
  try {
    return await accion();
  } catch (error) {
    if (!(error instanceof Cancelada)) visor.avisar(error.message);
    return null;
  }
}

for (const id of ["ver-medidas", "ver-calidad", "ver-puntos"]) {
  recordarCasilla($(id), `exp-${id}`, id === "ver-medidas", () => vista.dibujar());
}

// --- Ajustes -----------------------------------------------------------------

const cambiar = (cambios) =>
  intentar(async () => {
    vista.estado.ajustes = await api("PUT", "ajustes", cambios);
    mostrarAjustes(vista.estado.ajustes);
  });

function mostrarAjustes(a) {
  for (const o of document.querySelectorAll("[name=modo]")) o.checked = o.value === a.modo;
  for (const id of SELECTORES) if (document.activeElement !== $(id)) $(id).value = a[id];
  $("estrategia-nota").textContent = a.modo === "mediapipe" ? "El modelo actual usa siempre su propia estrategia." : NOTAS[a.estrategia];
  $("estrategia").disabled = a.modo === "mediapipe";
  if (!$("limites").contains(document.activeElement)) rellenarLimites(a);
}

for (const o of document.querySelectorAll("[name=modo]")) o.addEventListener("change", () => cambiar({ modo: o.value }));
for (const id of SELECTORES) {
  $(id).addEventListener("change", () => {
    cambiar({ [id]: id === "estrategia" ? $(id).value : Number($(id).value) });
    $(id).blur();
  });
}

const campos = LIMITES.map(([grupo, clave, texto, paso]) => {
  const etiqueta = crear("label", texto);
  const entrada = Object.assign(document.createElement("input"), { type: "number", step: paso, min: 0, max: 60000, required: true });
  etiqueta.append(entrada);
  $("limites").append(etiqueta);
  return { grupo, clave, entrada };
});
let tocados = false; // no se pisa lo que se está escribiendo
$("limites").addEventListener("input", () => (tocados = true));
$("limites").addEventListener("submit", (e) => e.preventDefault());
function rellenarLimites(a, aLaFuerza = false) {
  if (tocados && !aLaFuerza) return;
  for (const { grupo, clave, entrada } of campos) entrada.value = a[grupo][clave];
}
$("aplicar-limites").addEventListener("click", async () => {
  if (!$("limites").reportValidity()) return;
  const cambios = { identidad: {}, calidad: {} };
  for (const { grupo, clave, entrada } of campos) cambios[grupo][clave] = entrada.valueAsNumber;
  await cambiar(cambios);
  tocados = false;
});
$("reponer-limites").addEventListener("click", async () => {
  tocados = false;
  await cambiar(iniciales);
  rellenarLimites(vista.estado.ajustes, true);
});

// --- Rostros -----------------------------------------------------------------

function mostrarResultado(r) {
  const rostros = r?.rostros ?? [];
  const contar = (estado) => rostros.filter((c) => c.estado === estado).length;
  $("n-detectados").textContent = r?.hallados ?? 0;
  $("n-conocidos").textContent = contar("conocido");
  $("n-sin").textContent = contar("sin coincidencia");
  $("n-calidad").textContent = contar("calidad insuficiente");
  $("exp-resumen").textContent = !r
    ? "Enciende la cámara para empezar."
    : !rostros.length
      ? "No se ve ningún rostro."
      : r.hallados > rostros.length
        ? `Se ven ${r.hallados} rostros y se analizan los ${rostros.length} mayores.`
        : rostros.length === 1 ? "Se ve un rostro." : `Se ven ${rostros.length} rostros.`;
  if (!rostros.some((c) => c.id === vista.elegido)) vista.elegido = rostros[0]?.id ?? null;
  mostrarFichas(rostros);
  mostrarExplicacion(rostros.find((c) => c.id === vista.elegido), r);
  $("comparacion").hidden = !r?.comparacion;
  if (r?.comparacion) {
    $("comparacion-cuerpo").replaceChildren(
      ...r.comparacion.map((f) =>
        fila(f.nombre === "mediapipe" ? "MediaPipe (actual)" : f.nombre, f.rostros, f.menor_px === null ? "—" : `${f.menor_px} px`, `${numero(f.ms, 1)} ms`, f.pasadas, numero(f.megapixeles, 2), f.duplicados),
      ),
    );
  }
}

const fichas = new Map(); // se reutilizan para no perder el foco ni el toque
function mostrarFichas(rostros) {
  for (const [id, { li }] of fichas) {
    if (!rostros.some((r) => r.id === id)) {
      li.remove();
      fichas.delete(id);
    }
  }
  for (const r of rostros) {
    let ficha = fichas.get(r.id);
    if (!ficha) {
      const li = document.createElement("li");
      const boton = Object.assign(document.createElement("button"), { type: "button" });
      const [titulo, detalle] = [crear("b"), crear("span")];
      boton.append(titulo, detalle);
      boton.addEventListener("click", () => {
        vista.elegido = r.id;
        mostrarResultado(vista.resultado);
        vista.dibujar();
      });
      li.append(boton);
      $("rostros").append(li);
      fichas.set(r.id, (ficha = { li, boton, titulo, detalle }));
    }
    ficha.li.dataset.color = ESTADOS[r.estado].tono;
    ficha.boton.setAttribute("aria-pressed", r.id === vista.elegido);
    ficha.titulo.textContent = `${r.nombre}: ${tituloDe(r)}`;
    const partes = [ESTADOS[r.estado].texto, `${numero(r.ancho)} × ${numero(r.alto)} px`];
    if (r.similitud !== null) partes.push(`similitud ${numero(r.similitud, 2)}`);
    if (r.estabilidad !== null) partes.push(`${r.observaciones} observaciones`);
    if (r.estado === "calidad insuficiente" && r.calidad) partes.push(r.calidad.motivos[0]);
    ficha.detalle.textContent = partes.join(" · ");
  }
}

function mostrarExplicacion(r, resultado) {
  $("explicacion").hidden = !r || !vista.estado;
  if (!r || !vista.estado) return;
  $("t-explicacion").textContent = `Cómo se llegó a esto: ${r.nombre}`;
  mostrarLista($("pasos"), explicar(r, resultado, vista.estado.ajustes));
}

// --- Medidas -----------------------------------------------------------------

function mostrarMedicion() {
  const { estado: e, vigente: r } = vista;
  if (!e) return;
  const { ritmo: m, ajustes: a } = e;
  const modelos = { mediapipe: "MediaPipe", deteccion: "YuNet", identidad: "YuNet y SFace", comparacion: "YuNet y MediaPipe" };
  const q = r?.recursos ?? {};
  const ms = (v, d = 1) => (r ? medida(v, "ms", d) : NO_DISPONIBLE);
  const identifica = a.modo === "identidad";
  mostrarMedidas($("medidas"), [
    ["Modelo", modelos[a.modo]],
    ["Estrategia", a.modo === "mediapipe" ? "La habitual" : a.estrategia],
    ["Resolución de captura", r ? `${r.ancho} × ${r.alto}` : NO_DISPONIBLE],
    ["Píxeles que recorre la red", r ? `${numero(r.megapixeles, 2)} millones en ${r.pasadas} ${r.pasadas === 1 ? "pasada" : "pasadas"}` : NO_DISPONIBLE],
    ["Captura", r ? medida(visor.estado?.ritmo.capturados_fps, "FPS", 1) : NO_DISPONIBLE],
    ["Imágenes mostradas", r ? medida(visor.fps, "FPS", 1) : NO_DISPONIBLE],
    ["Análisis", r ? medida(m.analizados_fps, "FPS", 1) : NO_DISPONIBLE],
    ["Descomprimir la imagen", ms(m.decodificar_ms)],
    ["Detectar", ms(m.detectar_ms)],
    ...(identifica
      ? [
          ["Afinar puntos y alinear, por rostro", ms(m.alinear_ms, 2)],
          ["Medir la calidad, por rostro", ms(m.calidad_ms, 2)],
          ["Extraer los 128 números, por rostro", ms(m.extraer_ms)],
          ["Comparar con el registro, por rostro", ms(m.comparar_ms, 2)],
        ]
      : []),
    ["Análisis completo", ms(m.total_ms)],
    ["Latencia desde la captura", r ? `${medida(m.latencia_ms, "ms", 0)}; p95, ${medida(m.latencia_p95_ms, "ms", 0)}` : NO_DISPONIBLE],
    ["CPU de todo el equipo", medida(q.cpu_pct, "%")],
    ["CPU de este servicio", q.proceso_nucleos === undefined ? NO_DISPONIBLE : `${numero(q.proceso_nucleos, 2)} núcleos`],
    ["RAM de este servicio", medida(q.proceso_ram_mib, "MiB")],
    ["GPU", `No la usa${q.gpu_pct === undefined || q.gpu_pct === null ? "" : ` (${numero(q.gpu_pct)} % por otros programas)`}`],
    ["Temperatura de CPU", medida(q.cpu_c, "°C")],
    ["Asociaciones dudosas", numero(e.asociaciones_dudosas)],
  ]);
}

// --- Ensayos -----------------------------------------------------------------

let opciones = "";
function mostrarOpciones({ galeria }) {
  const firma = JSON.stringify(galeria.personas.map((p) => [p.id, p.alias]));
  if (firma === opciones) return;
  opciones = firma;
  const casilla = (texto, valor) => {
    const label = Object.assign(document.createElement("label"), { className: "casilla" });
    label.append(Object.assign(document.createElement("input"), { type: "checkbox", value: valor }), ` ${texto}`);
    return label;
  };
  $("e-esperadas").replaceChildren(
    ...(galeria.personas.length ? galeria.personas.map((p) => casilla(p.alias, p.id)) : [Object.assign(crear("span", "No hay nadie registrado."), { className: "nota" })]),
  );
}
intentar(async () => {
  const { opciones: o } = await api("GET", "estado");
  $("e-condiciones").replaceChildren(
    ...o.condiciones.map((c) => {
      const label = Object.assign(document.createElement("label"), { className: "casilla" });
      label.append(Object.assign(document.createElement("input"), { type: "checkbox", value: c }), ` ${c}`);
      return label;
    }),
  );
});

const marcados = (id) => [...$(id).querySelectorAll("input:checked")].map((c) => c.value);
const tasa = (v) => (v === null ? "—" : `${numero(v * 100)} %`);
let preparando = false;

$("ensayo").addEventListener("submit", (evento) => {
  evento.preventDefault();
  intentar(async () => {
    const datos = {
      distancia_m: $("e-distancia").value ? $("e-distancia").valueAsNumber : null,
      personas: $("e-personas").valueAsNumber,
      esperadas: marcados("e-esperadas").map(Number),
      condiciones: marcados("e-condiciones"),
      conjunto: $("e-conjunto").value,
      duracion_s: Number($("e-duracion").value),
    };
    preparando = true;
    try {
      temporizador.cancelado = false;
      await vista.encender();
      await temporizador.contar("Colócate en tu sitio");
      await api("POST", "ensayos", datos);
    } finally {
      preparando = false;
      temporizador.mostrar("");
    }
  });
});

function mostrarEnsayos({ faltan_s: faltan, terminados }) {
  $("e-empezar").disabled = faltan !== null || preparando || !visor.estado?.camaras.length;
  $("e-estado").textContent = faltan === null ? "" : `Midiendo… quedan ${numero(faltan, 0)} s. No cambies nada.`;
  $("ensayos").replaceChildren(
    ...terminados.toReversed().map((t) =>
      fila(
        t.id,
        t.distancia_m === null ? "—" : `${numero(t.distancia_m, 1)} m`,
        `${t.personas} (${t.registradas} reg.)`,
        t.ancho_px_mediana === null ? "—" : `${numero(t.ancho_px_mediana)} px`,
        tasa(t.tasa_deteccion),
        tasa(t.tasa_identificacion),
        t.coincidencias_falsas,
        t.registradas_rechazadas,
        t.sin_evidencia,
        `${t.modo === "mediapipe" ? "MediaPipe" : t.estrategia}, ${t.resolucion}`,
      ),
    ),
  );
}
$("e-borrar").addEventListener("click", () => {
  if (confirm("¿Borrar todos los ensayos? Expórtalos antes si los necesitas.")) intentar(() => api("DELETE", "ensayos"));
});
