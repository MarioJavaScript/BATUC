/* Puente con nucleo.wasm: el mismo cálculo del servidor dentro del navegador (decisión D16). Nadie más toca su memoria. */

let modulo = null;
const traer = () => modulo ||= WebAssembly.instantiateStreaming(fetch(new URL('nucleo.wasm', import.meta.url)))
  .then(m => m.instance.exports).catch(error => { modulo = null; throw error; });

const MS = 86400000;
export const aDia = iso => Date.parse(iso) / MS;                                  // días desde el 1 de enero de 1970
export const deDia = dia => new Date(dia * MS).toISOString().slice(0, 10);

const SEMANAS = 53;   // de la 0 a la 52
const preparadas = new WeakMap();

/** Deja una serie de /serie en la memoria del núcleo, lista para preguntarle. La misma serie se prepara una sola vez. */
export function prepararSerie(serie) {
  if (!preparadas.has(serie)) preparadas.set(serie, preparar(serie));
  return preparadas.get(serie);
}
async function preparar({capacidad, lecturas}) {
  const n = await traer(), cuantas = lecturas.length, datos = n.reservar(cuantas * 2), salida = n.reservar(SEMANAS * 2);
  // La memoria se vuelve a pedir en cada uso: si crece, la vista anterior deja de servir
  const memoria = (donde, largo) => new Float64Array(n.memory.buffer, donde, largo);
  memoria(datos, cuantas * 2).set(lecturas.flatMap(l => [aDia(l.fecha), l.volumen]));
  return {
    /** Lo normal para un día y un nivel, en porcentaje. null si no hay años suficientes. */
    normal(dia, nivel) {
      if (!n.normal(datos, cuantas, capacidad, dia, nivel, salida)) return null;
      const [anios, desde, p10, p25, mediana, p75, p90, con_menos] = memoria(salida, 8);
      return {anios, desde, p10, p25, mediana, p75, p90, con_menos};
    },
    /** Cómo quedaría desde un nivel si se repite lo que siguió a ese día en otro año: {volumen, porcentaje} por semana, NaN donde falta. */
    repetir(dia, nivel, maxima, anio) {
      n.repetir(datos, cuantas, capacidad, maxima, nivel, dia, anio, salida);
      const todo = memoria(salida, SEMANAS * 2);
      return Array.from({length: SEMANAS}, (_, k) => ({volumen: todo[k], porcentaje: todo[SEMANAS + k]}));
    }
  };
}
