// Cuenta, con los datos reales de un rostro, cómo se llegó al resultado. Distingue lo que hace
// un modelo de IA, lo que es cálculo y lo que decide una regla escrita por personas.
import { numero } from "../comun.js";

export function explicar(r, resultado, ajustes) {
  const { identidad: i } = ajustes;
  const esMediapipe = ajustes.modo === "mediapipe";
  const pasos = [
    ["Cámara", `Imagen de ${resultado.ancho} × ${resultado.alto}, sin modificar.`],
    [
      "IA",
      esMediapipe
        ? "MediaPipe localiza un rostro, el mayor, en una copia reducida a la mitad. Es el modelo habitual de la aplicación."
        : `YuNet encontró un rostro de ${numero(r.ancho)} × ${numero(r.alto)} px con estrategia «${ajustes.estrategia}». Confianza del detector: ${numero(r.confianza, 2)}. Solo dice que es una cara, no de quién.`,
    ],
    ["Cálculo", `Se comparó su posición y tamaño con la imagen anterior: es el ${r.nombre}, a la vista desde hace ${numero(r.segundos, 0)} s.` + (r.reinicios ? ` Su identidad se reinició ${r.reinicios} ${r.reinicios === 1 ? "vez" : "veces"} por dudas al seguirlo.` : "")],
  ];
  if (ajustes.modo !== "identidad") return [...pasos, ["Regla", "Este modo solo detecta: no intenta saber quién es."]];
  const { calidad: c } = r;
  if (!c) return pasos;
  pasos.push(
    ["IA", "YuNet volvió a mirar solo el recorte, a un tamaño fijo, para situar con más precisión ojos, nariz y boca."],
    ["Cálculo", "Con esos cinco puntos se giró y escaló la cara a 112 × 112 píxeles, desde la imagen original."],
    [
      "Cálculo",
      `Calidad: nitidez ${numero(c.nitidez)}, brillo ${numero(c.brillo)}, contraste ${numero(c.contraste)}, giro ${numero(c.giro, 2)}, inclinación ${numero(c.inclinacion)}°. ` +
        (c.motivos.length ? `No sirve: ${c.motivos.join("; ")}.` : "Suficiente."),
    ],
  );
  if (r.estado === "sin referencias") return [...pasos, ["Regla", "No hay nadie registrado con quien comparar."]];
  if (c.motivos.length && !r.observaciones) {
    return [...pasos, ["Regla", "Sin una imagen útil no se opina. No verlo bien no significa que sea un desconocido."]];
  }
  if (r.similitud === null) return pasos;
  pasos.push(
    ["IA", "SFace convirtió la cara en 128 números. Dos fotos de la misma persona dan números parecidos."],
    [
      "Cálculo",
      `Similitud coseno con la persona registrada más parecida: ${numero(r.similitud, 3)}` +
        (r.segunda === null ? ". " : `; con la segunda, ${numero(r.segunda, 3)}. `) +
        "Va de −1 a 1 y no es una probabilidad.",
    ],
    [
      "Regla",
      r.similitud >= i.conocido
        ? r.segunda !== null && r.similitud - r.segunda < i.margen
          ? `Supera ${numero(i.conocido, 2)}, pero la ventaja sobre la segunda es menor que ${numero(i.margen, 2)}: no se decide.`
          : `Supera el límite de ${numero(i.conocido, 2)}: esta imagen vota por esa persona.`
        : r.similitud < i.descartado
          ? `Está por debajo de ${numero(i.descartado, 3)}: esta imagen vota «sin coincidencia», si se ve con bastante detalle.`
          : `Está entre ${numero(i.descartado, 3)} y ${numero(i.conocido, 2)}: zona de incertidumbre, no vota.`,
    ],
    [
      "Regla",
      `Hacen falta ${i.observaciones} observaciones que coincidan, separadas ${numero(i.separacion_ms / 1000, 1)} s. Lleva ${r.observaciones}` +
        (r.estabilidad === null ? "." : ` y el ${numero(r.estabilidad * 100)} % apoya la misma respuesta.`),
    ],
  );
  return pasos;
}
