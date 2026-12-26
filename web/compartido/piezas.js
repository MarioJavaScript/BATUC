/*
 * BATUC · Piezas comunes: elementos, tokens, preferencias de quien mira y formato de cifras y fechas. Sin dependencias.
 * Viene de SunCity 2.0.0 (compartido/piezas.js); el formato es propio.
 */
export const $ = id => document.getElementById(id);
/** Un elemento con su clase y sus hijos: nodos o texto. El texto entra como texto, nunca como HTML. */
export function crear(etiqueta, clase, ...hijos) {
  const nodo = document.createElement(etiqueta);
  if (clase) nodo.className = clase;
  nodo.append(...hijos.filter(h => h != null));
  return nodo;
}
/** Un enlace. Si va a otro sitio, se abre aparte y lo dice. */
export function enlace(href, clase, ...hijos) {
  const nodo = Object.assign(crear('a', clase, ...hijos), {href});
  if (/^https?:/.test(href)) { Object.assign(nodo, {target: '_blank', rel: 'noopener'}); nodo.append(icono('fuera'), crear('span', 'sc-solo-lector', ' (se abre en otra pestaña)')); }
  return nodo;
}
const NS = 'http://www.w3.org/2000/svg';
export function svg(etiqueta, atributos = {}, texto) {
  const nodo = document.createElementNS(NS, etiqueta);
  for (const [k, v] of Object.entries(atributos)) nodo.setAttribute(k, v);
  if (texto != null) nodo.textContent = texto;
  return nodo;
}
const ICONOS = new URL('iconos.svg', import.meta.url).href;
export function icono(nombre) {
  const nodo = svg('svg', {class: 'sc-icono', 'aria-hidden': 'true'});
  nodo.append(svg('use', {href: `${ICONOS}#${nombre}`}));
  return nodo;
}

// Los colores salen de tokens.css: MapLibre y WebGL necesitan el valor, no var()
export const token = nombre => getComputedStyle(document.documentElement).getPropertyValue(nombre).trim();
/** El mismo token como [r, g, b] de 0 a 1, para WebGL. */
export const tokenRGB = nombre => [1, 3, 5].map(i => parseInt(token(nombre).slice(i, i + 2), 16) / 255);

export const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
// Con 900 px o más las piezas flotan sobre la escena; con menos, van debajo de ella
export const ancha = () => matchMedia('(min-width: 900px)').matches;

/* ── Formato ───────────────────────────────────────────────────── */
/* Solo le da forma a lo que ya calcularon la API o el núcleo. Lo que falta se dice: nunca un cero. Va a mano, como lo escribe
   México, porque preparar los formateadores del navegador le cuesta a un celular más de 100 ms */

/** 3224.94 → «3,224.9». Lo que se redondea a cero no lleva signo. */
export function cifra(v, decimales = 1) {
  if (!Number.isFinite(v)) return 'sin dato';
  const [entero, resto] = Math.abs(v).toFixed(decimales).split('.'), menos = v < 0 && /[1-9]/.test(entero + (resto ?? ''));
  return `${menos ? '−' : ''}${entero.replace(/\B(?=(\d{3})+$)/g, ',')}${resto ? `.${resto}` : ''}`;
}

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
/** «2026-12-23» → «23 de diciembre de 2026». Sin año o con el mes corto («23 dic 2026»), según lo que se pida. */
export function fecha(iso, {day, month, year} = {day: 'numeric', month: 'long', year: 'numeric'}) {
  const [a, m, d] = iso.split('-').map(Number), corto = month === 'short', mes = month && (corto ? MESES[m - 1].slice(0, 3) : MESES[m - 1]);
  return [day && d, mes, year && a].filter(Boolean).join(corto ? ' ' : ' de ');
}
