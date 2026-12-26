/* Dónde va cada columna. Lo comparten el mapa en vivo (escena.js) y la fotografía del celular, que así no baja el motor 3D. */

/* Unidades en una vuelta completa de Mercator: alrededor de 1 km cada una en Sonora. Con números chicos la GPU no pierde precisión */
export const MUNDO = 32768;
const AIRE = 7;   // píxeles entre dos columnas separadas

export const aUnidades = (lon, lat) => [(lon + 180) / 360 * MUNDO, (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * MUNDO];

/** Aparta hacia los lados las columnas que se encimarían; la más chica se mueve más. X y Y, en píxeles: a lo ancho de la pantalla
    y hacia el fondo. `alcance`: hasta dónde tapa una a la que tiene detrás. Devuelve las X nuevas. */
export function apartar(X, Y, radios, alcance) {
  const x = X.slice();
  for (let vuelta = 0; vuelta < 12; vuelta++) for (let i = 0; i < x.length; i++) for (let j = i + 1; j < x.length; j++) {
    const junto = radios[i] + radios[j] + AIRE, d = x[j] - x[i];
    if (Math.abs(d) >= junto || Math.abs(Y[j] - Y[i]) > alcance * .6 + junto) continue;
    const mueve = (junto - Math.abs(d)) * (d < 0 ? -1 : 1), peso = radios[i] ** 2 / (radios[i] ** 2 + radios[j] ** 2);
    x[j] += mueve * peso; x[i] -= mueve * (1 - peso);
  }
  return x;
}
