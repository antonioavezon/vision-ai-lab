// Tema «Identificación» de «Cómo funciona». Los rostros llegan por el canal experimental, que solo
// está abierto mientras se mira este tema; el recorte y el vector se piden aparte, y solo para el
// rostro elegido. Nada se guarda.
import { DibujoAngulo } from "../angulo.js";
import { $, numero, porcentaje } from "../comun.js";
import { Retos } from "../retos.js";
import { crear, fila } from "../tablas.js";
import { Trazo } from "../trazo.js";
import { api, ESTADOS, mostrarMedidas, Resultados, tituloDe } from "./comun.js";
import { aGrados, medio, medirCinco, preguntasIdentidad, PUNTOS, razon } from "./geometria5.js";
import { Matriz } from "./matriz.js";

const PERIODO_MS = 200;
const DETALLE_MS = 600;
const VIGENCIA_MS = 1500;
const CON_DETALLE = [5, 6, 7]; // etapas que enseñan el recorte o el vector
const CON_MEDIAPIPE = [2, 4];
const TINTA = "#101616";
// Reconocidas con ese ancho y el límite de 0,45, en LFW (docs/08). Son de laboratorio.
const LABORATORIO = [[80, null], [40, 98], [30, 95], [20, 70]];

/** Qué se dibuja en cada etapa, qué más se puede añadir y cómo se llama. */
export const CAPAS = {
  1: ["cajas", "medidas", "coordenadas"],
  2: ["cajas", "puntos5", "nombres"],
  3: ["puntos5", "ojos", "triangulo", "boca", "narizboca"],
  4: ["malla"],
  5: ["cajas", "puntos5", "ojos", "inclinacion"],
  6: ["cajas"],
  7: ["cajas"],
  8: ["cajas"],
  9: ["cajas", "medidas"],
};
export const CAPAS_EXTRA = { 1: ["puntos5"], 2: ["puntos478"], 3: ["cajas", "inclinacion"], 4: ["zonas", "puntos478"], 5: [], 6: ["puntos5"], 7: ["puntos5"], 8: ["medidas", "puntos5"], 9: ["puntos5"] };
export const NOMBRES = {
  cajas: "Recuadros",
  medidas: "Ancho y alto",
  coordenadas: "Coordenadas",
  puntos5: "Cinco puntos",
  nombres: "Sus nombres",
  puntos478: "Los 478 de MediaPipe",
  ojos: "Línea de los ojos",
  triangulo: "Triángulo",
  boca: "Ancho de la boca",
  narizboca: "De la nariz a la boca",
  inclinacion: "Inclinación",
  malla: "Malla",
  zonas: "Zonas",
};

const imagenDe = (base64) => createImageBitmap(new Blob([Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))], { type: "image/png" }));

export class Identidad {
  #etapa = null;
  #canal = null;
  #resultado = null;
  #recibido = 0;
  #estado = null;
  #elegido = null;
  #persona = 0; // 0: la más parecida
  #detalle = null;
  #pedido = 0;
  #pidiendo = false;
  #actualizada = 0;
  #paso = 3; // de la alineación
  #mezcla = null; // matriz dibujada, para animar el cambio de paso
  #modoPedido = false;
  #referencias = {}; // valores de partida de algunos retos

  constructor(visor, alRedibujar) {
    this.visor = visor;
    this.alRedibujar = alRedibujar;
    this.ancho = new Trazo($("i1-trazo"), { escala: [0, 600], unidad: " px" });
    this.vector = new Matriz($("i6-vector"));
    this.tuya = new Matriz($("i7-tuya"), { simple: true, alElegir: (i) => this.referencia.senalar(i) });
    this.referencia = new Matriz($("i7-referencia"), { simple: true, alElegir: (i) => this.tuya.senalar(i) });
    this.angulo = new DibujoAngulo($("i7-angulo"), { titulo: "Ángulo entre los dos vectores", colores: ["#5ad1ff", "#ffb454"], nombres: ["ahora", "ref."] });
    this.#prepararPasos();
    this.#prepararAjustes();
    this.#prepararRetos();
  }

  // --- Entrar y salir ------------------------------------------------------------

  entrar(etapa) {
    this.#etapa = etapa;
    $("identidad-controles").hidden = false;
    this.visor.analizarCara(CON_MEDIAPIPE.includes(etapa));
    this.#canal ??= new Resultados({
      resultado: (r) => {
        this.#resultado = r;
        this.#recibido = performance.now();
      },
      estado: (e) => {
        this.#estado = e;
        // Las lecciones necesitan el modo que compara. Es el inicial; otra página pudo cambiarlo.
        if (e.ajustes.modo !== "identidad" && !this.#modoPedido) {
          this.#modoPedido = true;
          this.#cambiar({ modo: "identidad" });
        }
      },
    });
    this.actualizar(true);
  }

  salir() {
    if (this.#etapa === null) return;
    this.#etapa = null;
    $("identidad-controles").hidden = true;
    this.#canal?.cerrar();
    this.#canal = this.#resultado = this.#detalle = null;
    this.#modoPedido = false;
  }

  get rostros() {
    return this.#resultado && performance.now() - this.#recibido < VIGENCIA_MS ? this.#resultado.rostros : [];
  }

  get elegido() {
    const { rostros } = this;
    const suyo = rostros.find((r) => r.id === this.#elegido) ?? rostros[0] ?? null;
    if (suyo) this.#elegido = suyo.id; // no salta a otro porque uno se acerque más
    return suyo;
  }

  async #cambiar(cambios) {
    try {
      const ajustes = await api("PUT", "ajustes", cambios);
      if (this.#estado) this.#estado.ajustes = ajustes;
    } catch (error) {
      this.visor.avisar(error.message);
    }
  }

  // --- Sobre la imagen --------------------------------------------------------------

  /** «partes»: capas elegidas o lo que señala la explicación. La malla la dibuja la página. */
  dibujar(lienzo, partes, espejo) {
    const p = lienzo.getContext("2d");
    const e = lienzo.width / 1280;
    const en = ([x, y]) => [espejo ? lienzo.width - x : x, y];
    p.lineCap = p.lineJoin = "round";
    p.textBaseline = "middle";
    const etiqueta = (texto, x, y, color, tamano = 18) => {
      p.font = `600 ${tamano * e}px system-ui, sans-serif`;
      const [w, h] = [p.measureText(texto).width + 14 * e, tamano * 1.45 * e];
      const [tx, ty] = [Math.min(Math.max(x, 0), lienzo.width - w), Math.min(Math.max(y, 0), lienzo.height - h)];
      p.fillStyle = color;
      p.fillRect(tx, ty, w, h);
      p.fillStyle = TINTA;
      p.fillText(texto, tx + 7 * e, ty + h / 2);
    };
    const linea = (puntos, color, grosor = 5, cerrar = false) => {
      for (const [tinta, ancho] of [[TINTA, grosor + 3], [color, grosor]]) {
        p.strokeStyle = tinta;
        p.lineWidth = ancho * e;
        p.beginPath();
        puntos.map(en).forEach((q, i) => (i ? p.lineTo(...q) : p.moveTo(...q)));
        if (cerrar) p.closePath();
        p.stroke();
      }
    };
    const actual = this.elegido;
    for (const r of this.rostros) {
      const { color } = ESTADOS[r.estado];
      const x = espejo ? lienzo.width - r.x - r.ancho : r.x;
      const suyo = r === actual;
      if (partes.has("cajas")) {
        p.strokeStyle = color;
        p.lineWidth = (suyo ? 6 : 3) * e;
        p.strokeRect(x, r.y, r.ancho, r.alto);
        etiqueta(this.#etapa >= 7 ? `${r.nombre} · ${tituloDe(r)}` : r.nombre, x, r.y - 30 * e, color);
      }
      if (partes.has("medidas")) {
        etiqueta(`${numero(r.ancho)} px`, x + r.ancho / 2 - 30 * e, r.y + r.alto + 6 * e, color);
        etiqueta(`${numero(r.alto)} px`, x + r.ancho + 6 * e, r.y + r.alto / 2, color);
      }
      if (!suyo) continue; // el resto se dibuja solo en el rostro elegido
      if (partes.has("coordenadas")) {
        const [ex, ey] = en([r.x, r.y]);
        p.fillStyle = color;
        p.beginPath();
        p.arc(ex, ey, 9 * e, 0, 2 * Math.PI);
        p.fill();
        etiqueta(`x ${numero(r.x)}, y ${numero(r.y)}`, ex + (espejo ? 14 : -170) * e, ey + 10 * e, color);
      }
      const [ojoD, ojoI, nariz, bocaD, bocaI] = r.puntos;
      const m = medirCinco(r.puntos);
      if (partes.has("triangulo")) linea([ojoD, ojoI, nariz], "#ffd43b", 4, true);
      if (partes.has("ojos")) linea([ojoD, ojoI], "#5ad1ff");
      if (partes.has("boca")) linea([bocaD, bocaI], "#ff8fa3");
      if (partes.has("narizboca")) linea([nariz, medio(bocaD, bocaI)], "#69db7c");
      if (partes.has("inclinacion")) {
        const [cx, cy] = medio(ojoD, ojoI);
        linea([[cx - m.ojos, cy], [cx + m.ojos, cy]], "#ffffff", 2);
        const [tx, ty] = en([cx, cy]);
        etiqueta(`${numero(m.inclinacion)}°`, tx + m.ojos + 8 * e, ty - 13 * e, "#ffffff", 22);
      }
      r.puntos.forEach((q, i) => {
        if (!partes.has("puntos5") && !partes.has(`p${i}`)) return;
        const [px, py] = en(q);
        p.fillStyle = PUNTOS[i][1];
        p.strokeStyle = TINTA;
        p.lineWidth = 3 * e;
        p.beginPath();
        p.arc(px, py, 8 * e, 0, 2 * Math.PI);
        p.fill();
        p.stroke();
        if (partes.has("nombres")) {
          const izquierda = en(q)[0] < en(nariz)[0];
          etiqueta(PUNTOS[i][0], px + (i === 2 ? 14 : izquierda ? -150 : 14) * e, py - 13 * e, PUNTOS[i][1], 16);
        }
      });
    }
  }

  // --- Panel -----------------------------------------------------------------------------

  actualizar(yaMismo = false) {
    const ahora = performance.now();
    if (this.#etapa === null || (!yaMismo && ahora - this.#actualizada < PERIODO_MS)) return;
    this.#actualizada = ahora;
    const r = this.elegido;
    for (const e of document.querySelectorAll("[data-con-rostro]")) e.hidden = !r;
    for (const e of document.querySelectorAll("[data-sin-rostro]")) e.hidden = Boolean(r);
    $("identidad-aviso").textContent = this.#aviso();
    this.#mostrarRostros();
    if (!r || !this.#estado) return;
    if (CON_DETALLE.includes(this.#etapa)) this.#pedirDetalle(r.id);
    const d = this.#detalle?.id === r.id ? this.#detalle : null;
    this[`_etapa${this.#etapa}`]?.(r, d);
  }

  #aviso() {
    if (this.#estado?.error) return this.#estado.error;
    if (!this.visor.enMarcha) return "";
    if (this.#estado && !this.#estado.galeria.personas.length && this.#etapa >= 7) return "Aún no hay nadie registrado: no hay con quién comparar.";
    return this.rostros.length || !this.#resultado ? "" : "No se ve ninguna cara.";
  }

  #mostrarRostros() {
    const caja = $("rostros-elegir");
    const { rostros } = this;
    const firma = rostros.map((r) => r.id).join();
    if (caja.dataset.firma !== firma) {
      caja.dataset.firma = firma;
      caja.replaceChildren(
        ...rostros.map((r) => {
          const boton = Object.assign(crear("button", r.nombre), { type: "button" });
          boton.addEventListener("click", () => {
            this.#elegido = r.id;
            this.actualizar(true);
            this.alRedibujar();
          });
          return boton;
        }),
      );
    }
    rostros.forEach((r, i) => {
      caja.children[i].setAttribute("aria-pressed", r === this.elegido);
      caja.children[i].textContent = r.alias && this.#etapa >= 7 ? `${r.nombre}: ${r.alias}` : r.nombre;
    });
  }

  async #pedirDetalle(id) {
    const ahora = performance.now();
    if (this.#pidiendo || ahora - this.#pedido < DETALLE_MS) return;
    this.#pedido = ahora;
    this.#pidiendo = true;
    try {
      const d = await api("GET", `detalle/${id}/${this.#persona}`);
      if (d.observacion) {
        [d.antes, d.despues] = await Promise.all([imagenDe(d.observacion.recorte), imagenDe(d.observacion.alineado)]);
        this.#detalle = d;
      }
    } catch {
      this.#detalle = null; // la cara salió de la imagen entre una consulta y otra
    } finally {
      this.#pidiendo = false;
    }
  }

  _etapa1(r) {
    const { ancho, alto } = this.#resultado;
    mostrarMedidas($("i1-medidas"), [
      ["Esquina superior izquierda", `x ${numero(r.x)}, y ${numero(r.y)}`],
      ["Ancho × alto", `${numero(r.ancho)} × ${numero(r.alto)} px`],
      ["Parte de la imagen que ocupa", porcentaje((r.ancho * r.alto) / (ancho * alto))],
      ["Confianza en que es una cara", numero(r.confianza, 2)],
    ]);
    this.ancho.anotar(r.ancho, r.id);
    this.retos[1].actualizar(r);
  }

  _etapa2(r) {
    $("i2-puntos").replaceChildren(
      ...r.puntos.map(([x, y], i) => {
        const tr = document.createElement("tr");
        tr.style.setProperty("--dedo", PUNTOS[i][1]);
        tr.dataset.senal = `p${i} nombres`;
        tr.append(...[i + 1, PUNTOS[i][0], numero(x), numero(y)].map((t) => crear("td", t)));
        return tr;
      }),
    );
  }

  _etapa3(r) {
    const m = medirCinco(r.puntos);
    const px = (v) => `${numero(v, 1)} px`;
    const razonDe = (v) => numero(v / m.ojos, 2);
    const filas = [
      ["ojos", "Entre los ojos", px(m.ojos), "1,00"],
      ["boca", "Ancho de la boca", px(m.boca), razonDe(m.boca)],
      ["narizboca", "De la nariz a la boca", px(m.narizboca), razonDe(m.narizboca)],
      ["triangulo", "Ángulo del triángulo en la nariz", `${numero(m.triangulo)}°`, "—"],
      ["inclinacion", "Inclinación de la cabeza", `${numero(m.inclinacion)}°`, "—"],
    ];
    const cuerpo = $("i3-medidas");
    if (!cuerpo.children.length) {
      cuerpo.append(...filas.map(([, texto]) => fila(texto, "", "")));
      filas.forEach(([senal], i) => (cuerpo.children[i].dataset.senal = senal));
    }
    filas.forEach(([, , valor, proporcion], i) => {
      cuerpo.children[i].children[1].textContent = valor;
      cuerpo.children[i].children[2].textContent = proporcion;
    });
    this.retos[3].actualizar(m);
  }

  _etapa5(r, d) {
    if (!d) return;
    const o = d.observacion;
    const final = $("i5-final").getContext("2d", { willReadFrequently: true });
    final.drawImage(d.despues, 0, 0);
    const [rojo] = final.getImageData(56, 72, 1, 1).data;
    mostrarMedidas($("i5-medidas"), [
      ["Giro aplicado", `${numero(o.giro, 1)}°`],
      ["Tamaño, de la cámara a la red", `${numero(r.ancho)} px de ancho → ${numero(r.ancho * this.#escalaTotal(r, d), 0)} px`],
      ["Un número, junto a la nariz: rojo", `${rojo} → (${rojo} − 127,5) / 128 = ${numero((rojo - 127.5) / 128, 2)}`],
      ["Imagen tomada", `hace ${numero(o.hace_s, 1)} s`],
    ]);
    this.#dibujarAlineacion(d);
    this.retos[5].actualizar({ giro: o.giro });
  }

  /** El recorte ya venía reducido: la escala real se obtiene con la distancia entre los ojos. */
  #escalaTotal(r, d) {
    const [a, b] = d.plantilla;
    return Math.hypot(a[0] - b[0], a[1] - b[1]) / medirCinco(r.puntos).ojos;
  }

  #dibujarAlineacion(d) {
    const o = d.observacion;
    const p = $("i5-proceso").getContext("2d");
    const LADO = 420;
    const [MARCO, E] = [70, 2.5]; // 112 × 2,5 = 280 píxeles, con 70 a cada lado
    const [[a, , tx], [b, , ty]] = o.matriz;
    const k = LADO / d.antes.width;
    const inicial = [k, 0, 0, 0];
    // Solo el giro, alrededor del centro de la cara y sin cambiar el tamaño.
    const g = (o.giro * Math.PI) / 180;
    const c = d.antes.width / 2;
    const [gc, gs] = [k * Math.cos(g), k * Math.sin(g)];
    const girada = [gc, gs, k * c - gc * c + gs * c, k * c - gs * c - gc * c];
    const alineada = [a * E, b * E, tx * E + MARCO, ty * E + MARCO];
    const meta = [inicial, girada, alineada, alineada][this.#paso];
    // El dibujo se acerca poco a poco a su meta: se entiende mejor que un salto.
    this.#mezcla ??= meta;
    this.#mezcla = this.#mezcla.map((v, i) => v + (meta[i] - v) * 0.25);
    const [ma, mb, mx, my] = this.#mezcla;
    p.setTransform(1, 0, 0, 1, 0, 0);
    p.fillStyle = "#0b0f0f";
    p.fillRect(0, 0, LADO, LADO);
    p.setTransform(ma, mb, -mb, ma, mx, my);
    p.drawImage(d.antes, 0, 0);
    p.setTransform(1, 0, 0, 1, 0, 0);
    if (this.#paso === 3) {
      p.fillStyle = "rgb(11 15 15 / .8)";
      p.fillRect(0, 0, LADO, MARCO);
      p.fillRect(0, LADO - MARCO, LADO, MARCO);
      p.fillRect(0, MARCO, MARCO, LADO - 2 * MARCO);
      p.fillRect(LADO - MARCO, MARCO, MARCO, LADO - 2 * MARCO);
    }
    if (this.#paso >= 2) {
      p.strokeStyle = "#fff";
      p.lineWidth = 3;
      p.strokeRect(MARCO, MARCO, LADO - 2 * MARCO, LADO - 2 * MARCO);
      for (const [x, y] of d.plantilla) {
        p.beginPath();
        p.arc(x * E + MARCO, y * E + MARCO, 11, 0, 2 * Math.PI);
        p.stroke();
      }
    }
    o.puntos.forEach(([x, y], i) => {
      p.beginPath();
      p.arc(ma * x - mb * y + mx, mb * x + ma * y + my, 6, 0, 2 * Math.PI);
      p.fillStyle = PUNTOS[i][1];
      p.fill();
      p.strokeStyle = TINTA;
      p.lineWidth = 2;
      p.stroke();
    });
  }

  /** La animación necesita más fotogramas que el texto. */
  animar() {
    if (this.#etapa === 5 && this.#detalle && $("i5-proceso").offsetParent) this.#dibujarAlineacion(this.#detalle);
  }

  #prepararPasos() {
    this.pasos = ["Localizar", "Girar", "Escalar", "Recortar"].map((texto, i) => {
      const boton = Object.assign(crear("button", texto), { type: "button" });
      boton.addEventListener("click", () => this.irAlPaso(i));
      $("i5-pasos").append(boton);
      return boton;
    });
    this.irAlPaso(0);
  }

  irAlPaso(paso) {
    this.#paso = paso;
    this.pasos.forEach((b, i) => b.setAttribute("aria-pressed", i === paso));
  }

  _etapa6(r, d) {
    const o = d?.observacion;
    if (o) $("i6-entrada").getContext("2d").drawImage(d.despues, 0, 0);
    if (o?.vector) this.vector.pintar(o.vector);
    $("i6-previo").textContent = o?.parecido_previo ? numero(o.parecido_previo, 2) : "Esperando otra observación";
    $("i6-nota").textContent = !o
      ? "Preparando la lección…"
      : o.vector
        ? `Imagen de hace ${numero(o.hace_s, 1)} s. Una cara ya reconocida se vuelve a examinar cada ${numero(this.#estado.ajustes.identidad.repaso_ms / 1000)} s.`
        : `Esta imagen no llegó a la red: ${(r.calidad?.motivos ?? []).join("; ").toLowerCase()}.`;
  }

  _etapa7(r, d) {
    const hay = this.#estado.galeria.personas.length > 0;
    $("i7-vacio").hidden = hay;
    $("i7-lleno").hidden = !hay || !d?.referencia;
    if (!hay || !d?.referencia) return;
    const { referencia: f, personas, observacion: o } = d;
    const { conocido, descartado, margen } = this.#estado.ajustes.identidad;
    this.tuya.pintar(o.vector);
    this.referencia.pintar(f.vector);
    $("i7-alias").textContent = f.alias;
    const s = f.similitudes[f.mejor];
    this.angulo.pintar(aGrados(s));
    $("i7-resultado").textContent = `Similitud ${numero(s, 2)}, un ángulo de ${numero(aGrados(s))}°`;
    const orden = f.similitudes.toSorted((x, y) => y - x);
    $("i7-referencias").textContent =
      `Con sus ${orden.length} referencias: ${orden.map((v) => numero(v, 2)).join("; ")}. ` +
      `Cuenta la media de las ${Math.min(f.promediadas, orden.length)} mejores: ${numero(f.similitud, 2)}.`;
    this.#mostrarPersonas(personas, f.persona);
    $("i7-verificar").textContent =
      `¿Es ${f.alias}? Similitud ${numero(f.similitud, 2)}: ` +
      (f.similitud >= conocido ? `llega al límite de ${numero(conocido, 2)}.` : f.similitud < descartado ? `está por debajo de ${numero(descartado, 3)}, no se parece lo suficiente.` : "está en la zona de duda.");
    $("i7-lista").replaceChildren(
      ...personas.map((p) => {
        const li = crear("li");
        li.style.setProperty("--valor", `${Math.max(p.similitud, 0) * 100}%`);
        li.style.setProperty("--bajo", `${descartado * 100}%`);
        li.style.setProperty("--alto", `${conocido * 100}%`);
        li.append(crear("span", p.alias), crear("b", numero(p.similitud, 2)));
        return li;
      }),
    );
    const [uno, dos] = personas;
    $("i7-identificar").textContent = !dos
      ? "Con una sola persona registrada no hay otra con la que confundirse. Registra a alguien más para verlo."
      : `Ventaja de ${uno.alias} sobre ${dos.alias}: ${numero(uno.similitud - dos.similitud, 2)}. Hace falta ${numero(margen, 2)} o más.`;
    this.retos[7].actualizar({ s: f.similitud, personas });
  }

  #mostrarPersonas(personas, elegida) {
    const caja = $("i7-personas");
    const orden = personas.toSorted((a, b) => a.id - b.id); // no saltan al cambiar la similitud
    const firma = orden.map((p) => p.id).join();
    if (caja.dataset.firma !== firma) {
      caja.dataset.firma = firma;
      caja.replaceChildren(
        ...orden.map((p) => {
          const boton = Object.assign(crear("button", p.alias), { type: "button" });
          boton.addEventListener("click", () => {
            this.#persona = p.id;
            this.#pedido = 0;
          });
          return boton;
        }),
      );
    }
    orden.forEach((p, i) => caja.children[i].setAttribute("aria-pressed", p.id === elegida));
  }

  _etapa8(r) {
    const { ajustes, galeria } = this.#estado;
    const preguntas = preguntasIdentidad(r, ajustes, galeria.personas.length > 0);
    const camino = $("i8-camino");
    if (!camino.children.length) {
      camino.append(
        ...preguntas.map(() => {
          const li = crear("li");
          li.append(crear("span"), crear("b"));
          return li;
        }),
      );
    }
    preguntas.forEach(({ pregunta, respuesta, detalle }, i) => {
      const li = camino.children[i];
      li.dataset.respuesta = respuesta === null ? "omitida" : respuesta ? "si" : "no";
      li.firstChild.textContent = pregunta;
      li.lastChild.textContent = respuesta === null ? "No hace falta" : `${respuesta ? "Sí" : "No"}${detalle ? `. ${detalle}` : ""}`;
    });
    $("i8-final").textContent = `${r.nombre}: ${tituloDe(r)}`;
    $("i8-motivo").textContent = razon(r, ajustes);
    const { calidad: c } = r;
    const { calidad: l } = ajustes;
    if (c) {
      const filas = [
        ["Ancho", `${numero(c.ancho_px)} px`, `${numero(l.ancho_minimo_px)} o más`, c.ancho_px >= l.ancho_minimo_px],
        ["Nitidez", numero(c.nitidez), `${numero(l.nitidez_minima)} o más`, c.nitidez >= l.nitidez_minima],
        ["Brillo", numero(c.brillo), `de ${numero(l.brillo_minimo)} a ${numero(l.brillo_maximo)}`, c.brillo >= l.brillo_minimo && c.brillo <= l.brillo_maximo],
        ["Contraste", numero(c.contraste), `${numero(l.contraste_minimo)} o más`, c.contraste >= l.contraste_minimo],
        ["Giro de la cabeza", numero(c.giro, 2), `hasta ${numero(l.giro_maximo, 2)}`, Math.abs(c.giro) <= l.giro_maximo],
        ["Inclinación", `${numero(c.inclinacion)}°`, `hasta ${numero(l.inclinacion_maxima)}°`, Math.abs(c.inclinacion) <= l.inclinacion_maxima],
      ];
      $("i8-calidad").replaceChildren(
        ...filas.map(([texto, valor, hace, bien]) => {
          const tr = fila(texto, `${valor} ${bien ? "✓" : "✗"}`, hace);
          tr.className = bien ? "" : "falla";
          return tr;
        }),
      );
    }
    this.retos[8].actualizar(r);
  }

  _etapa9(r) {
    $("i9-rostros").replaceChildren(
      ...this.rostros.map((c) => fila(c.nombre, `${numero(c.ancho)} px`, c.observaciones, tituloDe(c))),
    );
    const { ajustes } = this.#estado;
    for (const id of ["estrategia", "maximo"]) if (document.activeElement !== $(`i9-${id}`)) $(`i9-${id}`).value = ajustes[id];
    this.#mostrarResoluciones();
    this.#mostrarTamanos(r);
    this.retos[9].actualizar(r);
  }

  #mostrarTamanos(r) {
    const caja = $("i9-tamanos");
    const tamanos = [[Math.round(r.ancho), null, "Ahora"], ...LABORATORIO.filter(([w]) => w < r.ancho).map(([w, bien]) => [w, bien, ""])];
    if (caja.children.length !== tamanos.length) {
      caja.replaceChildren(
        ...tamanos.map(() => {
          const figura = document.createElement("figure");
          figura.append(Object.assign(document.createElement("canvas"), { className: "pixelada" }), crear("figcaption"));
          return figura;
        }),
      );
    }
    tamanos.forEach(([w, bien, texto], i) => {
      const [lienzo, pie] = caja.children[i].children;
      const h = Math.round((w * r.alto) / r.ancho);
      Object.assign(lienzo, { width: w, height: h });
      const p = lienzo.getContext("2d");
      p.imageSmoothingQuality = "high";
      p.drawImage(this.visor.lienzo, r.x, r.y, r.ancho, r.alto, 0, 0, w, h);
      pie.replaceChildren(crear("b", `${numero(w)} px`), ` ${texto}${bien === null ? "" : `${bien} %`}`);
    });
  }

  #mostrarResoluciones() {
    const camara = this.visor.estado?.camaras.find((c) => c.ruta === this.visor.preferida().camara);
    const lista = $("i9-resolucion");
    if (!camara || document.activeElement === lista) return;
    if (!lista.options.length) lista.append(...camara.modos.map((m) => new Option(`${m.ancho} × ${m.alto}`, `${m.ancho}x${m.alto}`)));
    lista.value = `${this.#resultado.ancho}x${this.#resultado.alto}`;
  }

  #prepararAjustes() {
    $("i9-resolucion").addEventListener("change", () => {
      const [ancho, alto] = $("i9-resolucion").value.split("x").map(Number);
      // Se envía sin pasar por «iniciar», que la guardaría como la habitual.
      this.visor.enviar({ orden: "iniciar", camara: this.visor.preferida().camara, ancho, alto });
      $("i9-resolucion").blur();
    });
    $("i9-estrategia").addEventListener("change", () => this.#cambiar({ estrategia: $("i9-estrategia").value }));
    $("i9-maximo").addEventListener("change", () => this.#cambiar({ maximo: Number($("i9-maximo").value) }));
  }

  #prepararRetos() {
    const base = this.#referencias;
    const alPrincipio = (clave, valor) => (base[clave] ??= valor);
    this.retos = Object.fromEntries(
      Object.entries({
        1: [
          ["Acércate hasta que tu cara mida más de 250 px.", (r) => r.ancho > 250],
          ["Aléjate hasta que mida menos de 100 px.", (r) => r.ancho < 100],
        ],
        3: [
          ["Acércate o aléjate: los píxeles cambian y la proporción de la boca casi no.", (m) => {
            const o = alPrincipio("ojos", m);
            return Math.abs(m.ojos / o.ojos - 1) > 0.4 && Math.abs(m.boca / m.ojos - o.boca / o.ojos) < 0.08;
          }],
          ["Inclina la cabeza más de 15°.", (m) => Math.abs(m.inclinacion) > 15],
          ["Sonríe: la boca se ensancha respecto de los ojos.", (m) => {
            base.boca = Math.min(base.boca ?? Infinity, m.boca / m.ojos);
            return m.boca / m.ojos > base.boca * 1.12;
          }],
        ],
        5: [["Inclina la cabeza más de 15° y comprueba que la imagen final sigue recta.", ({ giro }) => Math.abs(giro) > 15]],
        7: [
          ["Consigue una similitud de 0,70 o más con tu referencia.", ({ s }) => s >= 0.7],
          ["Compárate con otra persona registrada.", ({ personas }) => this.#persona !== 0 && this.#persona !== personas[0].id],
        ],
        8: [
          ["Haz que se niegue a opinar: tápate, gírate o aléjate.", (r) => r.estado === "calidad insuficiente"],
          ["Vuelve a ponerte bien y espera a que coincidan varias observaciones.", (r) => ["conocido", "sin coincidencia"].includes(r.estado)],
        ],
        9: [
          ["Encuentra una distancia en la que se vea tu cara y no se opine quién es.", (r) => r.estado === "calidad insuficiente" && r.ancho < 60],
          ["Pide a otra persona que se ponga a tu lado: cada cara tiene su respuesta.", () => this.rostros.length > 1],
        ],
      }).map(([n, lista]) => [n, new Retos($(`i${n}-retos`), lista)]),
    );
  }
}
