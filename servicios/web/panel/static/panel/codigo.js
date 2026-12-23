// Trae el código que ejecuta el servicio la primera vez que se abre cada desplegable.
import { pedir } from "./comun.js";

for (const nivel of document.querySelectorAll("details[data-codigo]")) {
  nivel.addEventListener("toggle", async () => {
    if (!nivel.open || nivel.dataset.cargado) return;
    nivel.dataset.cargado = "si";
    for (const figura of nivel.querySelectorAll("[data-fragmento]")) {
      const [pre, procedencia] = [figura.querySelector("code"), figura.querySelector("figcaption small")];
      try {
        const { archivo, linea, texto } = await pedir("GET", `${figura.dataset.ruta ?? "/api/codigo/"}${figura.dataset.fragmento}`);
        pre.textContent = texto;
        procedencia.textContent = `servicios/vision/${archivo}, línea ${linea}`;
      } catch (error) {
        pre.textContent = error.message;
        delete nivel.dataset.cargado; // se volverá a intentar al abrirlo
      }
    }
  });
}
