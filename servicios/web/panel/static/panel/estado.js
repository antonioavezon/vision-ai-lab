// Consulta cada pocos segundos si los servicios responden y actualiza la lista.
const INTERVALO_MS = 5000;
const lista = document.getElementById("servicios");

function mostrar(nombre, activo, texto) {
  const fila = lista.querySelector(`[data-servicio="${nombre}"]`);
  fila.dataset.estado = activo ? "activo" : "caido";
  fila.querySelector("output").textContent = texto;
}

async function actualizar() {
  try {
    const respuesta = await fetch(lista.dataset.url, { signal: AbortSignal.timeout(4000) });
    if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
    const { servicios } = await respuesta.json();
    mostrar("web", true, "En marcha");
    for (const s of servicios) {
      mostrar(s.nombre, s.activo, s.activo ? `En marcha · ${s.respuesta_ms.toLocaleString("es")} ms` : "Sin respuesta");
    }
  } catch {
    // Si la propia interfaz no contesta, no se sabe nada de los demás.
    mostrar("web", false, "Sin respuesta");
    mostrar("vision", false, "No disponible");
    mostrar("voz", false, "No disponible");
  }
  setTimeout(actualizar, INTERVALO_MS);
}

actualizar();
