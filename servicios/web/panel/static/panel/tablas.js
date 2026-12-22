// Piezas de las tablas de resultados.

export const crear = (etiqueta, texto = "") => Object.assign(document.createElement(etiqueta), { textContent: texto });

export function fila(titulo, ...valores) {
  const tr = document.createElement("tr");
  tr.append(Object.assign(crear("th", titulo), { scope: "row" }), ...valores.map((v) => crear("td", v)));
  return tr;
}
