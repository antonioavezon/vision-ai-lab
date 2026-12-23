// Conexión con el servicio de visión. El protocolo se describe en
// servicios/vision/vision_app/canal.py

const REINTENTO_MS = 2000;

/** Separa un mensaje binario en sus datos y su imagen JPEG. */
export function desempaquetar(mensaje) {
  const largo = new DataView(mensaje).getUint32(0, true);
  const datos = JSON.parse(new TextDecoder().decode(new Uint8Array(mensaje, 4, largo)));
  return { datos, jpeg: new Uint8Array(mensaje, 4 + largo) };
}

export class Canal {
  #ws = null;
  #visible = true;
  #abierta = false; // si ya lo estuvo alguna vez

  /** «al» contiene las funciones conectar, anatomia, estado, fotograma, aviso y desconectar. */
  constructor(url, al) {
    this.url = url;
    this.al = al;
    this.#conectar();
    // Al salir, el navegador puede conservar la página congelada con la conexión
    // abierta. Sin esto, la cámara seguiría encendida sin nadie mirando.
    addEventListener("pagehide", () => {
      this.#visible = false;
      this.#ws.close();
    });
    addEventListener("pageshow", ({ persisted }) => {
      if (!persisted) return;
      this.#visible = true;
      this.#conectar();
    });
  }

  #conectar() {
    const ws = (this.#ws = new WebSocket(this.url));
    ws.binaryType = "arraybuffer";
    ws.onopen = () => {
      if (this.#abierta) dispatchEvent(new Event("reconectado"));
      this.#abierta = true;
      this.al.conectar();
    };
    ws.onmessage = ({ data }) => {
      if (typeof data !== "string") return this.al.fotograma(desempaquetar(data));
      const mensaje = JSON.parse(data);
      if (mensaje.tipo === "aviso") this.al.aviso(mensaje.texto);
      else if (mensaje.tipo === "anatomia") this.al.anatomia(mensaje);
      else this.al.estado(mensaje);
    };
    // También se llama si la conexión nunca llegó a abrirse.
    ws.onclose = () => {
      this.al.desconectar();
      if (this.#visible) setTimeout(() => this.#conectar(), REINTENTO_MS);
    };
  }

  enviar(mensaje) {
    if (this.#ws.readyState === WebSocket.OPEN) this.#ws.send(JSON.stringify(mensaje));
  }
}
