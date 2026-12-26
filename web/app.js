/* La página de las presas: trae los datos, reparte órdenes y lleva la dirección (#presa=, #cuenca=, #ciudad= y #fecha=). */
import {crearAviso} from './compartido/componentes.js';
import {$, ancha, cifra, crear, enlace, fecha, icono} from './compartido/piezas.js';
import {diferir} from './compartido/vista.js';
import {pedir, pedirUnaVez} from './datos.js';
import {comparacion, comparacionCorrida, lista as juntar, movimiento, periodo, sentido, UNIDAD} from './frases.js';
import {crearLista} from './lista.js';
import {crearPostal} from './postal.js';
import {crearTiempo} from './tiempo.js';

const FRESCOS = 10 * 60 * 1000;   // al volver a la pestaña después de este rato, los datos se piden otra vez
const estado = {presas: [], cuencas: [], lugares: [], total: null, hoy: null, traidos: 0};
const porClave = clave => estado.presas.find(p => p.clave === clave), escenario = $('escenario');
let mapa = null, postal = null, tiempo = null, enFecha = null;

const lista = crearLista({alSenalar: senalar});
function senalar(id) { lista.encima(id); mapa?.senalar(id); }
const boton = (dibujo, texto, alHacer) => Object.assign(crear('button', 'sc-boton sc-boton--secundario', icono(dibujo), texto), {type: 'button', onclick: alHacer});

/* ── Lo de hoy, como lo entienden el mapa y la lista ───────────── */

const hoy = id => { const {lectura, normal} = porClave(id); return {nivel: lectura.porcentaje, usual: normal?.mediana}; };
const rotuloDeHoy = id => { const {nombre, lectura} = porClave(id); return {nombre, lectura: `${cifra(lectura.porcentaje)}%`, aviso: lectura.aviso === 'al_dia' ? null : lectura.aviso}; };

function pintarTitulo() {
  const {volumen, capacidad, porcentaje, normal, claves, fuera, fecha_mas_vieja, fecha_mas_nueva} = estado.total;
  $('titulo').replaceChildren(`Las presas de Sonora guardan ${cifra(volumen, 0)} ${UNIDAD}`);
  // La presa que más se movió en la semana, para arriba o para abajo: que se vea sin buscarla
  const [p] = movidas(), debajo = p?.normal?.clase.endsWith('debajo') ? `, y está ${p.normal.texto.toLowerCase()}` : '';
  const suma = fuera.length ? `No ${fuera.length > 1 ? 'suman' : 'suma'} ${juntar(fuera.map(c => porClave(c).nombre))}, por tener una lectura vieja` : `Suman las ${claves.length} presas de la lista`;
  $('resumen').replaceChildren(
    crear('p', 'resumen-texto', `Es el ${cifra(porcentaje)}% de los ${cifra(capacidad, 0)} millones que les caben.${normal ? ` Para la fecha, ${comparacionCorrida({porcentaje: normal.porcentaje, normal})}.` : ''}`),
    p ? enlace(`#presa=${p.clave}`, 'resumen-nota', icono(sentido(p.cambios.semana.volumen)), crear('span', '', crear('strong', '', p.nombre), ` ${movimiento(p.cambios.semana.volumen).toLowerCase()} en una semana${debajo}`)) : '',
    crear('p', 'resumen-chico', `Lecturas ${periodo(fecha_mas_vieja, fecha_mas_nueva)}. ${suma}.${normal ? ` La comparación usa las ${normal.claves.length} con historia larga, que hoy van al ${cifra(normal.porcentaje)}%.` : ''}`)
  );
}

const movidas = () => estado.presas.filter(p => p.cambios.semana && sentido(p.cambios.semana.volumen)).sort((a, b) => Math.abs(b.cambios.semana.volumen) - Math.abs(a.cambios.semana.volumen));
function pintarSemana() {
  const renglon = p => crear('li', '', enlace(`#presa=${p.clave}`, '', p.nombre), crear('p', '', movimiento(p.cambios.semana.volumen)),
    crear('p', 'movimiento-nota', `Está al ${cifra(p.lectura.porcentaje)}%. ${p.normal ? comparacion({porcentaje: p.lectura.porcentaje, normal: p.normal}) : 'Todavía no hay años suficientes para comparar'}.`));
  const grupo = (titulo, de) => {
    const suyas = movidas().filter(p => sentido(p.cambios.semana.volumen) === de).slice(0, 3);
    return crear('div', 'movimiento', crear('h3', '', icono(de), titulo), suyas.length ? crear('ul', '', ...suyas.map(renglon)) : crear('p', 'movimiento-nota', 'Ninguna en los últimos 7 días.'));
  };
  $('movimientos').replaceChildren(grupo('Las que más bajaron', 'baja'), grupo('Las que más subieron', 'sube'));
}

function pintarBuscador() {
  const {lugares} = estado, buscar = $('buscar'), elegido = buscar.value, grupo = (nombre, opciones) => Object.assign(crear('optgroup', '', ...opciones.map(([value, texto]) => Object.assign(crear('option', '', texto), {value}))), {label: nombre});
  buscar.replaceChildren(buscar.options[0], grupo('Presas', estado.presas.map(p => [`presa=${p.clave}`, p.nombre])), grupo('Cuencas', estado.cuencas.map(c => [`cuenca=${c.nombre}`, `Cuenca del río ${c.nombre}`])),
    ...(lugares.length ? [grupo('De dónde viene tu agua', lugares.map(l => [`ciudad=${l.id}`, l.nombre]))] : []));
  buscar.value = elegido; buscar.disabled = false;
}

/* Si hasta la lectura más nueva es vieja, se dice arriba de todo y en grande */
function avisarEdad() {
  const {lectura: l} = estado.presas.reduce((m, p) => p.lectura.fecha > m.lectura.fecha ? p : m);
  $('avisos').querySelector('.aviso-edad')?.remove();
  if (l.aviso === 'al_dia') return;
  const aviso = crearAviso({tono: l.aviso, grande: true, dibujo: l.aviso === 'rojo' ? 'alerta' : 'reloj', titulo: `Las lecturas más nuevas son de hace ${l.dias} días`,
    texto: `Son del ${fecha(l.fecha)}. No hay nada más reciente, así que el agua de hoy puede ser otra.`});
  aviso.classList.add('aviso-edad'); $('avisos').prepend(aviso);
}

/* ── La línea del tiempo ───────────────────────────────────────── */

const notaDelPanel = $('panel-nota').textContent;
function mostrarFecha(valores, iso) {
  const primera = !enFecha, rotulo = id => { const v = valores(id); return {nombre: porClave(id).nombre, lectura: v ? `${cifra(v.nivel)}%` : 'sin dato'}; };
  enFecha = iso;
  document.documentElement.toggleAttribute('data-tiempo', true);
  $('fecha-anio').textContent = iso.slice(0, 4); $('fecha-dia').textContent = fecha(iso, {day: 'numeric', month: 'long'});
  if (primera) {
    // El expediente habla de hoy: al mover el tiempo se cierra, para que nunca haya dos fechas a la vez. «Atrás» lo vuelve a abrir
    const abierta = expediente?.abierta();
    anotar({presa: null, cuenca: null, fecha: iso}, abierta);
    if (abierta) { enfocar({}); expediente.cerrar(); }
  }
  mapa?.poner(valores, rotulo, primera ? 500 : 0); postal?.poner(valores, rotulo); lista.poner(valores);
  $('panel-nota').textContent = `Así estaban el ${fecha(iso)}.${estado.presas.some(p => valores(p.clave)?.usual != null) ? '' : ' Aún no había años suficientes para saber qué era lo típico.'}`;
  if (primera && !ancha()) scrollTo({top: 0});
}
function volverAHoy() {
  if (!enFecha) return;
  enFecha = null;
  document.documentElement.removeAttribute('data-tiempo');
  mapa?.poner(hoy, rotuloDeHoy, 700); postal?.poner(hoy, rotuloDeHoy); lista.poner(hoy, true);
  $('panel-nota').textContent = notaDelPanel;
}

/* ── La dirección manda ────────────────────────────────────────── */

const pide = () => new URLSearchParams(location.hash.slice(1));
const ir = destino => { location.hash = destino; };
/** Cambia la dirección sin moverse: al cerrar un expediente o al detener la línea del tiempo. */
function anotar(cambios, comoPaso = false) {
  const q = pide();
  for (const [k, v] of Object.entries(cambios)) if (v) q.set(k, v); else q.delete(k);
  history[comoPaso ? 'pushState' : 'replaceState'](null, '', `${location.pathname}${String(q) && `#${q}`}`);
}
/* El expediente, sus gráficas y la ciudad se bajan cuando alguien los pide */
let expediente = null, ciudad = null;
const traerExpediente = async () => expediente ??= (await import('./expediente.js')).crearExpediente({datos: estado, alCerrar() {
  const q = pide();
  if (q.has('presa') || q.has('cuenca')) { anotar({presa: null, cuenca: null}, true); enfocar({}); }
}});
/* El buscador también lleva a las ciudades: su lista es corta y llega sola. Si falla, se pide otra vez junto con la sección */
const traerLugares = () => pedirUnaVez('ciudades').then(lugares => { estado.lugares = lugares; pintarBuscador(); }).catch(() => {});
const traerCiudad = () => ciudad ??= import('./ciudad.js').then(m => m.crearCiudad({alElegir: id => ir(`ciudad=${id}`)}))
  .catch(error => { ciudad = null; $('ciudad-fuentes').replaceChildren(crearAviso({tono: 'rojo', dibujo: 'error', titulo: 'No pudimos traer de dónde viene el agua', texto: error.message, acciones: [boton('reintentar', 'Reintentar', async () => { traerLugares(); (await traerCiudad())?.mostrar(); })]})); });

function enfocar(a) {
  mapa?.enfocar(a); postal?.enfocar(a);
  $('buscar').value = a.presa ? `presa=${a.presa}` : a.cuenca ? `cuenca=${a.cuenca}` : '';
}
async function atender() {
  if (location.hash && !location.hash.includes('=')) return;   // «#contenido» es un salto dentro de la página
  const q = pide(), escrita = q.get('fecha'), dia = /^\d{4}-\d\d-\d\d$/.test(escrita) && !Number.isNaN(Date.parse(escrita)) ? escrita : null, enCiudad = q.has('ciudad');
  if (dia && (q.has('presa') || q.has('cuenca'))) anotar({presa: null, cuenca: null});   // si vienen las dos cosas, gana la fecha
  const presa = !dia && porClave(q.get('presa')), cuenca = !dia && estado.cuencas.find(c => c.nombre === q.get('cuenca'));
  document.querySelectorAll('.sc-barra__nav a').forEach((a, k) => { if (k === (enCiudad ? 1 : 0)) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
  enfocar(presa ? {presa: presa.clave} : cuenca ? {cuenca: cuenca.nombre} : {});
  tiempo.ir(dia);
  if (presa || cuenca) { const e = await traerExpediente(); if (presa) e.presa(presa.clave); else e.cuenca(cuenca.nombre); } else expediente?.cerrar();
  if (enCiudad) { $('ciudad').scrollIntoView(); $('t-ciudad').focus({preventScroll: true}); const c = await traerCiudad(); await c?.mostrar(c.lugares.find(l => l.id === q.get('ciudad'))?.id); }
}

/* ── Arranque y estados ────────────────────────────────────────── */

async function traer() {
  const [{presas, hoy: dia}, {estado: total, cuencas}] = await Promise.all([pedir('presas'), pedir('cuencas')]);
  Object.assign(estado, {presas: presas.filter(p => p.lectura), cuencas, total, hoy: dia, traidos: Date.now()});
}
/* Suelta el turno: entre pieza y pieza el navegador dibuja y atiende a quien ya está tocando la pantalla */
const ceder = () => globalThis.scheduler?.yield?.() ?? new Promise(r => setTimeout(r));
async function pintarResto() { for (const pieza of [() => lista.pintar(estado), pintarSemana, pintarBuscador]) { await ceder(); pieza(); } }

function fallar(error) {
  escenario.dataset.sinDatos = ''; escenario.removeAttribute('aria-busy');
  $('titulo').textContent = error.vacio ? 'Todavía no hay datos' : 'No pudimos traer los datos';
  $('resumen').replaceChildren(crearAviso({tono: error.vacio ? null : 'rojo', dibujo: error.vacio ? 'info' : 'error', texto: error.message, acciones: [boton('reintentar', 'Reintentar', empezar)]}),
    error.vacio ? crear('p', 'resumen-chico', 'Si tú administras este sitio, corre ', crear('code', '', 'python -m ingesta'), ' para traer las lecturas.') : '');
}

const tomas = ancha() ? null : fetch('/escena/terreno.json').then(r => r.json());
async function empezar() {
  delete escenario.dataset.sinDatos; escenario.setAttribute('aria-busy', 'true');
  try { await traer(); } catch (error) { fallar(error); return; }
  // Primero lo que se ve al abrir: el título y las columnas
  const {presas} = estado, alElegir = id => ir(`presa=${id}`);
  pintarTitulo(); avisarEdad();
  if (!ancha()) { postal = crearPostal({tomas: await tomas, presas, alElegir}); postal.poner(hoy, rotuloDeHoy); }
  await pintarResto();
  mapa = diferir({
    datos: () => Promise.all([import('./escenario.js'), fetch('/escena/escena.json').then(r => r.json())]),
    crear([{crearEscenario}, foto]) { const vivo = crearEscenario({foto, presas, alElegir, alSenalar: senalar}); postal?.retirar(); postal = null; return vivo; },
    ordenes: ['poner', 'enfocar', 'senalar', 'acercar', 'plano'], boton: $('encender')
  });
  mapa.poner(hoy, rotuloDeHoy, 1200);
  await ceder();
  tiempo = crearTiempo({presas, hoy: estado.hoy, alMostrar: mostrarFecha, alVolver: volverAHoy,
    alFijar: iso => { if (enFecha || !iso) anotar({fecha: iso}); },   // la primera fecha la anota mostrarFecha
    alFallar: error => $('avisos').replaceChildren(crearAviso({tono: 'rojo', dibujo: 'error', titulo: 'No pudimos traer la historia de las presas', texto: error.message}))});
  escenario.removeAttribute('aria-busy');
  addEventListener('hashchange', atender);
  atender();
  ceder().then(traerLugares);
  new IntersectionObserver(async ([e], o) => { if (e.isIntersecting) { o.disconnect(); if (!pide().has('ciudad')) (await traerCiudad())?.mostrar(); } }, {rootMargin: '600px'}).observe($('ciudad'));
}

$('buscar').addEventListener('change', e => { if (e.target.value) ir(e.target.value); else expediente?.cerrar(); });
$('acercar').addEventListener('click', () => mapa.acercar(.8));
$('alejar').addEventListener('click', () => mapa.acercar(-.8));
$('inicio').addEventListener('click', () => { if (expediente?.abierta()) expediente.cerrar(); else mapa.enfocar({}); });
$('plano').addEventListener('click', e => { const si = e.currentTarget.getAttribute('aria-pressed') !== 'true'; e.currentTarget.setAttribute('aria-pressed', si); mapa.plano(si); });

/* Al volver a la pestaña se buscan lecturas nuevas. Si no se puede, se queda lo que ya se veía y se dice */
document.addEventListener('visibilitychange', async () => {
  if (document.hidden || enFecha || !estado.traidos || Date.now() - estado.traidos < FRESCOS) return;
  $('avisos').querySelector('.aviso-falla')?.remove();
  try { await traer(); pintarTitulo(); avisarEdad(); await pintarResto(); mapa.poner(hoy, rotuloDeHoy); postal?.poner(hoy, rotuloDeHoy); } catch (error) {
    const aviso = crearAviso({tono: 'rojo', dibujo: 'error', titulo: 'No pudimos buscar lecturas nuevas', texto: `${error.message} Lo que ves es lo último que se cargó.`, acciones: [boton('reintentar', 'Reintentar', () => location.reload())]});
    aviso.classList.add('aviso-falla'); $('avisos').append(aviso);
  }
});

/* En celular la línea del tiempo va después de «Qué cambió»: se mueve de verdad, para que el teclado siga el mismo orden */
const angosta = matchMedia('(max-width: 899.98px)');
const acomodar = () => (angosta.matches ? $('semana') : $('timon')).after($('consola'));
angosta.addEventListener('change', acomodar);
acomodar();
empezar();
