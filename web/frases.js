/* Los datos dichos en palabras. Aquí no se calcula nada: se comparan y se escriben números que ya vienen de la API. */
import {cifra, fecha} from './compartido/piezas.js';

export const UNIDAD = 'millones de m³';
const corta = {day: 'numeric', month: 'long'};

/** «Bajó 79.0 millones de m³». Lo que no llega a una décima no se vuelve «0.0». */
export function movimiento(volumen, unidad = ` ${UNIDAD}`) {
  if (cifra(Math.abs(volumen)) === cifra(0)) return 'Casi no cambió';
  return `${volumen > 0 ? 'Subió' : 'Bajó'} ${cifra(Math.abs(volumen))}${unidad}`;
}
export const sentido = volumen => cifra(Math.abs(volumen)) === cifra(0) ? null : volumen > 0 ? 'sube' : 'baja';

/** La clase y lo típico, siempre juntos: «dentro de lo normal» solo no basta. */
export function comparacion({porcentaje, normal}) {
  const tipico = `${cifra(normal.mediana)}%`, igual = cifra(porcentaje) === cifra(normal.mediana), menos = porcentaje < normal.mediana;
  if (igual) return `${normal.texto}, justo en lo típico (${tipico})`;
  if (normal.clase === 'dentro') return `${normal.texto}, ${menos ? 'aunque menos' : 'y más'} que lo típico (${tipico})`;
  return `${normal.texto}: lo típico es ${tipico}`;
}
/** La misma comparación dentro de una frase: «está dentro de lo normal, aunque…». */
export const comparacionCorrida = dato => { const c = comparacion(dato); return `está ${c[0].toLowerCase()}${c.slice(1)}`; };
export const anios = ({con_menos, anios}) => `En ${con_menos} de los ${anios} años anteriores había menos agua que hoy en esta fecha.`;

/** «del 17 al 24 de diciembre de 2026», o una sola fecha si es la misma. */
export function periodo(vieja, nueva) {
  if (vieja === nueva) return `del ${fecha(nueva)}`;
  const mismoMes = vieja.slice(0, 7) === nueva.slice(0, 7), mismoAnio = vieja.slice(0, 4) === nueva.slice(0, 4);
  return `del ${fecha(vieja, mismoMes ? {day: 'numeric'} : mismoAnio ? corta : undefined)} al ${fecha(nueva)}`;
}

/** El aviso de una lectura vieja, listo para crearAviso(). null si está al día. */
export function avisoDeEdad({fecha: dia, dias, aviso}) {
  if (aviso === 'al_dia') return null;
  return {tono: aviso, grande: true, dibujo: aviso === 'rojo' ? 'alerta' : 'reloj', titulo: `Esta lectura es de hace ${dias} días`,
    texto: `Es del ${fecha(dia)}. No hay una más nueva, así que el nivel de hoy puede ser otro.`};
}
/** Junta con comas y «y»: «Oviáchic, El Novillo y Mocúzari». */
export const lista = nombres => nombres.length > 1 ? `${nombres.slice(0, -1).join(', ')} y ${nombres.at(-1)}` : nombres[0] ?? '';
