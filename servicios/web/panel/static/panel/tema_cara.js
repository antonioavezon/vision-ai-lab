// Lo propio de la cara en «Calibración y evaluación». Las manos están en tema_manos.js.
import { $, numero } from "./comun.js";
import { crear, fila } from "./tablas.js";

const EXPRESIONES = ["serio", "feliz", "contento", "triste", "enojado", "sorprendido", "guiño", "ojos cerrados"];
// Siete, como las posturas de la mano. «Contento» queda fuera: cuesta ponerlo a propósito.
const SESION = EXPRESIONES.filter((e) => e !== "contento");
const COMO = {
  serio: "Serio: ni alegre ni triste, relaja la cara",
  feliz: "Feliz: sonríe",
  contento: "Contento: sonríe un poco",
  triste: "Triste: baja las comisuras",
  enojado: "Enojado: frunce el ceño, con o sin dientes",
  sorprendido: "Sorprendido: abre la boca y sube las cejas",
  guiño: "Guiño: cierra un solo ojo",
  "ojos cerrados": "Ojos cerrados, hasta que cambie el aviso",
};

export const CARA = {
  api: "/api/cara",
  analizarCara: true,
  capas: { caraRecuadro: true, caraRasgos: true, caraExpresion: true },
  noVista: "No se vio la cara.",
  limites: [
    ["sonrisa_clara", null, "Feliz: sonrisa desde"],
    ["sonrisa_leve", null, "Contento: sonrisa desde"],
    ["sonrisa_leve_aumento", null, "Contento: sobre tu cara seria"],
    ["sorpresa_boca", null, "Sorprendido: boca abierta desde"],
    ["sorpresa_cejas", null, "Sorprendido: cejas altas desde"],
    ["sorpresa_ojos", null, "Sorprendido: ojos muy abiertos desde"],
    ["ojos_cerrados", null, "Ojos cerrados desde"],
    ["guino_diferencia", null, "Guiño: diferencia entre ojos"],
    ["enojo_cejas", null, "Enojado, sin cara seria: ceño desde"],
    ["enojo_cejas_aumento", null, "Enojado: ceño sobre tu cara seria"],
    ["enojo_boca", null, "Enojado con la boca abierta: boca desde"],
    ["enojo_boca_cejas", null, "Enojado con la boca abierta: ceño desde"],
    ["enojo_dientes", null, "Enojado con dientes: dientes desde"],
    ["enojo_dientes_cejas", null, "Enojado con dientes: ceño desde"],
    ["alegria_segura", null, "Siempre feliz: sonrisa desde"],
    ["tristeza_comisuras", null, "Triste, sin cara seria: comisuras desde"],
    ["tristeza_comisuras_aumento", null, "Triste: comisuras sobre tu cara seria"],
    ["tristeza_labio", null, "Triste, sin cara seria: labio inferior desde"],
    ["tristeza_labio_aumento", null, "Triste: labio sobre tu cara seria"],
    ["tristeza_cejas_aumento", null, "Triste: centro de las cejas sobre tu cara seria"],
    ["giro_maximo", null, "Giro máximo de la cabeza (1,1 son unos 45°)"],
  ],

  ahora: ({ cara }) => (cara ? `Expresión: ${cara.expresion}.` : "No se detecta ningún rostro."),

  sesion: () => SESION.map((expresion) => ({ expresion })),
  unico: () => ({ expresion: $("expresion").value }),
  describir: ({ expresion }) => COMO[expresion],

  cuadro: ({ cara }) => (cara ? { gestos: cara.gestos_imagen, giro: cara.giro } : null),
  medidas: () => ({}),
  inferencia: (ritmo) => ritmo.rostro_ms,

  correcto: ({ resultado }) => resultado.acierta,
  explicar({ expresion, resultado: r }) {
    if (!r.detectada) return "No se vio la cara.";
    return r.acierta ? "Coincide." : `Esperabas ${expresion} y obtuvo ${r.obtenida}.`;
  },

  criterio: "Una prueba es correcta si la expresión coincide.",
  datos: (m) => ({ "Cara no detectada o de lado": numero(m.sin_cara) }),
  mostrarDetalle(m) {
    $("metricas-expresiones").replaceChildren(
      ...EXPRESIONES.map((e) => [e, m.por_expresion[e]]).flatMap(([e, t]) =>
        Object.keys(t).length ? [fila(e, t.acierto ?? 0, (t.duda ?? 0) + (t["sin cara"] ?? 0), t.contrario ?? 0)] : [],
      ),
    );
    const respuestas = [...new Set(EXPRESIONES.flatMap((e) => Object.keys(m.confusion[e])))];
    const cabecera = document.createElement("tr");
    cabecera.append(crear("th", "Pusiste"), ...respuestas.map((r) => crear("th", r)));
    $("confusion-cabecera").replaceChildren(cabecera);
    $("confusion").replaceChildren(
      ...EXPRESIONES.filter((e) => Object.keys(m.confusion[e]).length).map((e) => {
        const tr = fila(e, ...respuestas.map((r) => m.confusion[e][r] ?? "·"));
        respuestas.forEach((r, i) => tr.children[i + 1].classList.toggle("acierto", r === e));
        return tr;
      }),
    );
  },
  grupos: (m) => Object.entries(m.por_condicion),
  comparacion: (a, p) => [
    fila("En duda", a.tipos.duda ?? 0, p.tipos.duda ?? 0),
    fila("Otra expresión", a.tipos.contrario ?? 0, p.tipos.contrario ?? 0),
  ],
};
