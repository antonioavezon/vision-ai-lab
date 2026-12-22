// Lo propio de las manos en «Calibración y evaluación». La cara está en tema_cara.js.
import { $, numero } from "./comun.js";
import { contar, enumerar } from "./frases.js";
import { fila } from "./tablas.js";

const DEDOS = ["pulgar", "índice", "medio", "anular", "meñique"];
const LETRAS = { E: "extendido", D: "doblado" };
const POSTURAS = ["DDDDD", "DEDDD", "DEEDD", "DEEED", "DEEEE", "EEEEE", "EDDDD"].map((p) =>
  [...p].map((letra) => LETRAS[letra]),
);
const contarTipo = (m, tipo) => DEDOS.reduce((n, d) => n + (m.por_dedo[d][tipo] ?? 0), 0);

export const MANOS = {
  api: "/api/manos",
  analizarCara: false,
  capas: { recuadro: true, lado: true, huesos: true, puntos: true },
  noVista: "No se vio la mano.",
  // Clave, extremo si lo hay, y texto.
  limites: [
    ["alejamiento", "bajo", "Dedos largos: doblado hasta"],
    ["alejamiento", "alto", "Dedos largos: extendido desde"],
    ["rectitud_minima", null, "Dedos largos: rectitud mínima"],
    ["pulgar_alejamiento", "bajo", "Pulgar: alejamiento, doblado hasta"],
    ["pulgar_alejamiento", "alto", "Pulgar: alejamiento, extendido desde"],
    ["pulgar_rectitud", "bajo", "Pulgar: rectitud, doblado hasta"],
    ["pulgar_rectitud", "alto", "Pulgar: rectitud, extendido desde"],
  ],

  ahora: (visor) =>
    visor.manos.length
      ? visor.manos.map((m) => `Mano ${m.lado}: ${contar(m)}.`).join(" ")
      : "No se detecta ninguna mano.",

  /** Sesión guiada: «opcion» indica qué manos. */
  sesion: (opcion) => opcion.split(" ").flatMap((lado) => POSTURAS.map((estados) => ({ lado, estados }))),

  /** Un solo ejemplo, según el formulario. */
  unico: () => ({
    lado: $("lado").value,
    estados: [...document.querySelectorAll("[data-esperado]")].map((s) => s.value),
  }),

  describir({ lado, estados }) {
    const extendidos = DEDOS.filter((_, i) => estados[i] === "extendido");
    const parciales = DEDOS.filter((_, i) => estados[i] === "parcialmente doblado");
    const partes = [];
    if (extendidos.length === 5) partes.push("los cinco dedos extendidos");
    else if (extendidos.length) partes.push(`solo ${enumerar(extendidos)}`);
    else if (!parciales.length) partes.push("puño cerrado");
    if (parciales.length) partes.push(`a medio doblar: ${enumerar(parciales)}`);
    return `Mano ${lado}: ${partes.join("; ")}`;
  },

  /** Lo que se guarda de una imagen, o null si no se ve. */
  cuadro({ manos }) {
    if (manos.length > 1) throw new Error("Hay dos manos a la vista. Deja solo una.");
    if (!manos.length) return null;
    const [m] = manos;
    return { lado: m.lado_modelo, puntos_imagen: m.puntos_imagen, puntos_metros: m.puntos_metros };
  },
  medidas: ({ ancho, alto }) => ({ ancho, alto }),
  inferencia: (ritmo) => ritmo.inferencia_ms,

  correcto: ({ resultado: r }) => r.acierta && r.acierta_lado,
  explicar({ estados, lado, resultado: r }) {
    if (!r.detectada) return "No se vio la mano.";
    const fallos = DEDOS.flatMap((d, i) =>
      r.dedos[i] === "acierto" ? [] : [`${d}: esperabas ${estados[i]} y obtuvo ${r.obtenidos[i]}`],
    );
    if (!r.acierta_lado) fallos.push(`creyó que era la ${r.lado}, no la ${lado}`);
    return fallos.length ? fallos.join("; ") : "Todo coincide.";
  },

  criterio: "Una postura es correcta si aciertan los cinco dedos.",
  datos: (m) => ({
    "Izquierda o derecha correcta": `${m.lado_correcto} de ${m.pruebas}`,
    "Mano no detectada": numero(m.sin_mano),
  }),
  mostrarDetalle(m) {
    $("metricas-dedos").replaceChildren(
      ...DEDOS.map((d) => {
        const p = m.por_dedo[d];
        return fila(d, p.acierto ?? 0, (p.duda ?? 0) + (p["sin mano"] ?? 0), p.contrario ?? 0);
      }),
    );
  },
  grupos(m) {
    const extendidos = (n) => (n === "0" ? "ningún dedo" : n === "1" ? "1 dedo" : `${n} dedos`);
    return [
      ...Object.entries(m.por_extendidos).map(([k, g]) => [extendidos(k), g]),
      ...Object.entries(m.por_lado).map(([k, g]) => [`mano ${k}`, g]),
      ...Object.entries(m.por_condicion),
    ];
  },
  comparacion: (a, p) => [
    fila("Dedos en duda", contarTipo(a, "duda"), contarTipo(p, "duda")),
    fila("Dedos al revés", contarTipo(a, "contrario"), contarTipo(p, "contrario")),
  ],
};
