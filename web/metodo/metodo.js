/* Lo vivo de la página de método: fuentes, ejemplos, pruebas y fallas. El texto está en index.html y se lee aunque esto falle. */
import {$, cifra, crear, enlace, fecha, icono} from '/compartido/piezas.js';
import {cargando, crearAviso} from '/compartido/componentes.js';
import {pedirUnaVez} from '/datos.js';
import {lista as juntar, UNIDAD} from '/frases.js';

const traerEstado = () => pedirUnaVez('estado'), traerPresas = () => pedirUnaVez('presas').then(r => r.presas), traerAmbos = () => Promise.all([traerEstado(), traerPresas()]);
const volumen = v => `${cifra(v)} ${UNIDAD}`;
const desplegar = (titulo, renglones) => crear('details', 'detalles', crear('summary', '', icono('abajo'), titulo), crear('ul', '', ...renglones.map(r => crear('li', '', r))));

/* ── Las zonas vivas ── */

const caidas = new Set();
/** Trae lo de una zona y lo pinta. Si no llega, lo dice ahí mismo, y lo que seguía esperando queda «Sin dato». */
async function cargar(zona) {
  const {id, traer, pintar} = zona, caja = $(id);
  caidas.delete(zona);
  let datos, falla;
  try { datos = await traer(); } catch (error) { falla = error; }
  caja.replaceChildren(...falla ? [avisoDeFalla(falla, caja)] : pintar(datos));
  caja.removeAttribute('aria-busy');
  if (!falla) return;
  caidas.add(zona);
  for (const hueco of caja.closest('section').querySelectorAll('.sc-esqueleto')) hueco.replaceWith('Sin dato');
}

/** «Todavía no hay datos» y «no contesta» no son lo mismo. Reintentar vuelve a pedir todo lo que se cayó, no solo esta parte. */
function avisoDeFalla({message, vacio}, caja) {
  const boton = Object.assign(crear('button', 'sc-boton sc-boton--secundario sc-boton--compacto', icono('reintentar'), 'Reintentar'), {type: 'button'});
  boton.addEventListener('click', async () => {
    cargando(boton, true);
    await Promise.all([...caidas].map(cargar));
    (caja.querySelector('button') ?? caja).focus();
  });
  return crearAviso(vacio
    ? {titulo: 'Falta la primera descarga', texto: `${message} Si tú instalaste BATUC, corre primero «python\u00a0-m\u00a0ingesta».`, acciones: [boton]}
    : {tono: 'rojo', dibujo: 'error', titulo: 'No pudimos traer los datos de esta parte', texto: `${message} Lo demás de la página se lee igual.`, acciones: [boton]});
}

/* ── Fuentes y ejemplos ── */

const RAZONES = {403: 'el sitio no nos dejó entrar', 404: 'la dirección ya no existe', 410: 'la dirección ya no existe'};
/** El resultado de la última descarga (ingesta/descarga.py), dicho para quien no programa. El código queda entre paréntesis para quien sí. */
function enPalabras(resultado) {
  if (resultado === 'ok') return 'Llegó un archivo nuevo';
  if (resultado === 'sin cambios') return 'Sin cambios';
  if (/no coincide/.test(resultado)) return 'Un archivo llegó, pero no coincide con las demás fuentes y no se usó';
  if (/^bloqueada \(HTML/.test(resultado)) return 'Un archivo no se pudo bajar: el sitio mandó otra cosa en su lugar';
  const [, codigo] = resultado.match(/(?:HTTP |bloqueada \()(\d{3})/) ?? [];
  if (!codigo) return 'Un archivo no se pudo bajar o leer';
  return `Un archivo no se pudo bajar: ${RAZONES[codigo] ?? (codigo >= 500 ? 'el sitio estaba fallando' : 'el sitio rechazó la petición')} (${codigo})`;
}

function pintarFuentes([{fuentes, ultima_lectura}, presas]) {
  for (const {fuente, ultima_lectura, ultima_descarga: d} of fuentes) {
    const [lectura, descarga] = document.querySelectorAll(`[data-fuente="${fuente}"] [data-vivo]`);
    if (!lectura) continue;   // una fuente nueva, que la página todavía no explica
    lectura.textContent = ultima_lectura ? fecha(ultima_lectura) : 'Sin dato';
    descarga.replaceChildren(...d ? [`${fecha(d.hora.slice(0, 10))}, ${d.hora.slice(11, 16)}`, crear('small', '', enPalabras(d.resultado))] : ['Sin dato']);
  }
  const grande = presas.find(p => p.clave === 'AOBSO');
  $('vivo-capacidad').textContent = `En ${grande.nombre}, por ejemplo, la ordinaria es de ${volumen(grande.capacidad)} y la máxima, de ${cifra(grande.capacidad_maxima)}.`;
  const nueva = presas.map(p => p.lectura).find(l => l?.fecha === ultima_lectura);
  return !nueva || nueva.aviso === 'al_dia' ? [] : [crearAviso({tono: nueva.aviso, grande: true, dibujo: nueva.aviso === 'rojo' ? 'alerta' : 'reloj',
    titulo: `La lectura más nueva es de hace ${nueva.dias} días`, texto: `Es del ${fecha(nueva.fecha)}. No ha llegado otra después, así que el nivel de hoy puede ser distinto.`})];
}

/** La presa con menos agua entre las que hoy están «dentro de lo normal»: el mejor ejemplo de que normal no es bien. */
function pintarEjemplo(presas) {
  const sinHistoria = presas.filter(p => !p.normal).map(p => p.nombre);
  if (sinHistoria.length) $('vivo-sin-historia').textContent = `Hoy todavía no alcanzan para ${juntar(sinHistoria)}.`;
  const [p] = presas.filter(p => p.normal?.clase === 'dentro').sort((a, b) => a.lectura.porcentaje - b.lectura.porcentaje);
  if (!p) return [];
  const barra = crear('span', 'nivel');
  barra.style.cssText = `--lleno: ${p.lectura.porcentaje}; --usual: ${p.normal.mediana}`;
  barra.setAttribute('aria-hidden', 'true');
  return [crear('p', '', `El ${fecha(p.lectura.fecha)}, la presa ${p.nombre} estaba al ${cifra(p.lectura.porcentaje)}% de su capacidad. Lo típico para la fecha es ${cifra(p.normal.mediana)}%: cae dentro de lo normal.`), barra];
}

/* ── La prueba de la proyección ── */

const COLUMNAS = [
  ['Acertó', p => `${cifra(p.acierto)}%`], ['Se equivocó (puntos)', p => cifra(p.error_medio)],
  ['Si nada cambiara (puntos)', p => cifra(p.error_si_no_cambia)], ['Sin ajustar', p => `${cifra(p.acierto_sin_estirar)}%`]
];
// Los papeles van escritos porque en celular la tabla se acomoda como fichas, y así un lector de pantalla la sigue leyendo como tabla
const celda = (etiqueta, papel, clase, atributos, ...hijos) => { const c = crear(etiqueta, clase, ...hijos); for (const [k, v] of Object.entries({role: papel, ...atributos})) c.setAttribute(k, v); return c; };
const fila = (...celdas) => celda('tr', 'row', '', {}, ...celdas);

function filasDe({clave, nombre, plazos, motivo}) {
  const filas = plazos.map(({semanas, prueba}) => fila(
    celda('th', 'rowheader', 'plazo', {scope: 'row'}, `${semanas} semanas`),
    ...COLUMNAS.map(([titulo, valor]) => celda('td', 'cell', 'sc-num', {'data-nombre': titulo}, valor(prueba)))
  ));
  if (motivo) filas.push(fila(celda('td', 'cell', 'motivo', {colspan: COLUMNAS.length + 1}, motivo.replace(/\.?$/, '.'))));
  filas[0].prepend(celda('th', 'rowheader', 'presa', {scope: 'rowgroup', rowspan: filas.length}, enlace(`/#presa=${clave}`, '', nombre)));
  return celda('tbody', 'rowgroup', '', {}, ...filas);
}

function tabla(titulo, lista) {
  const titulos = [['Presa'], ['Plazo'], ...COLUMNAS.map(([t]) => [t, 'sc-num'])].map(([t, clase = '']) => celda('th', 'columnheader', clase, {scope: 'col'}, t));
  return celda('table', 'table', 'sc-tabla pruebas', {}, crear('caption', '', titulo), celda('thead', 'rowgroup', '', {}, fila(...titulos)), ...lista.map(filasDe));
}

/** En cuántas fechas se probó cada plazo y de cuándo a cuándo. Si no son las mismas en todas las presas, se dice de cuántas a cuántas. */
function fechasDePrueba(plazos) {
  const extremos = valores => { const orden = valores.sort((a, b) => a < b ? -1 : a > b ? 1 : 0); return [orden[0], orden.at(-1)]; };
  const cuantas = semanas => {
    const [menos, mas] = extremos(plazos.filter(p => p.semanas === semanas).map(p => p.prueba.casos));
    return `${menos === mas ? '' : `entre ${cifra(menos, 0)} y `}${cifra(mas, 0)} fechas a ${semanas} semanas`;
  };
  const semanas = [...new Set(plazos.map(p => p.semanas))], [desde] = extremos(plazos.map(p => p.prueba.desde)), [, hasta] = extremos(plazos.map(p => p.prueba.hasta));
  return `Cada presa se probó en ${juntar(semanas.map(cuantas))}, entre el ${fecha(desde)} y el ${fecha(hasta)}.`;
}

function pintarPruebas(proyecciones) {
  const plazos = proyecciones.flatMap(p => p.plazos), si = proyecciones.filter(p => p.publicada), no = proyecciones.filter(p => !p.publicada);
  return [plazos.length && crear('p', '', fechasDePrueba(plazos)), si.length && tabla('Muestran proyección', si), no.length && tabla('No la muestran, y por qué', no)].filter(Boolean);
}

/* ── Las fallas y su cuenta ── */

function pintarFallas([{fuentes, apartadas, dudosas, discrepancias: {total, por_presa}}, presas]) {
  const nombre = clave => presas.find(p => p.clave === clave).nombre;
  const cual = l => `${nombre(l.clave)}, ${fecha(l.fecha)}: ${volumen(l.volumen)}${l.motivo ? `, ${l.motivo}` : ''}. Fuente: ${fuentes.find(f => f.fuente === l.fuente).nombre}.`;
  const contar = (id, frase, renglones) => $(id).replaceChildren(crear('p', '', frase), renglones.length ? desplegar('Ver cuáles', renglones) : '');
  const viejas = presas.filter(p => p.lectura && p.lectura.aviso !== 'al_dia');
  contar('vivo-viejas', viejas.length ? `Hoy llevan aviso: ${juntar(viejas.map(p => `${p.nombre} (lectura de hace ${p.lectura.dias} días)`))}.` : 'Hoy ninguna presa lleva aviso.', []);
  contar('vivo-apartadas', `Lecturas apartadas hasta hoy: ${apartadas.length}.`, apartadas.map(cual));
  contar('vivo-dudosas', `Lecturas marcadas hasta hoy: ${dudosas.length}.`, dudosas.map(cual));
  contar('vivo-diferencias', `Diferencias anotadas hasta hoy: ${cifra(total, 0)}.`, Object.entries(por_presa).sort((a, b) => b[1] - a[1]).map(([clave, n]) => `${nombre(clave)}: ${n}`));
  return [];
}

/* Los enlaces a otros sitios se abren aparte y lo dicen, con el ícono pegado a la última palabra */
for (const a of document.querySelectorAll('.texto a[href^="http"]')) {
  const corte = a.textContent.lastIndexOf(' ') + 1, final = crear('span', 'junto', a.textContent.slice(corte)), nuevo = enlace(a.href, '', a.textContent.slice(0, corte), final);
  final.append(nuevo.querySelector('.sc-icono'));
  a.replaceWith(nuevo);
}

/* El índice marca la parte que se está leyendo */
const vista = new IntersectionObserver(partes => {
  for (const {isIntersecting, target} of partes) $('indice').querySelector(`[href="#${target.id}"]`).setAttribute('aria-current', isIntersecting);
}, {rootMargin: '-25% 0px -74%'});
document.querySelectorAll('.texto > section').forEach(s => vista.observe(s));

[
  {id: 'vivo-fuentes', traer: traerAmbos, pintar: pintarFuentes},
  {id: 'vivo-ejemplo', traer: traerPresas, pintar: pintarEjemplo},
  {id: 'vivo-pruebas', traer: async () => Promise.all((await traerPresas()).map(p => pedirUnaVez(`presas/${p.clave}/proyeccion`))), pintar: pintarPruebas},
  {id: 'vivo-fallas', traer: traerAmbos, pintar: pintarFallas}
].forEach(cargar);
