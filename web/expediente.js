/*
 * El expediente: una presa, ordenada por las preguntas que hace la gente, o el total de una cuenca. Abre de inmediato con lo que la
 * página ya tiene; la historia y quién usa el agua llegan después.
 */
import {abrir, crearAviso} from './compartido/componentes.js';
import {$, ancha, cifra, crear, enlace, fecha, icono} from './compartido/piezas.js';
import {pedir, pedirUnaVez} from './datos.js';
import {anios, avisoDeEdad, comparacion, lista as juntar, movimiento, periodo, sentido, UNIDAD} from './frases.js';
import {graficaAnio, graficaHistoria, graficaRepetir, hayHuecos} from './graficas.js';
import {barra} from './lista.js';
import {aDia, deDia, prepararSerie} from './nucleo.js';

const USOS = {'Abastecer a la población': 'ciudad', 'Riego': 'riego', 'Generar electricidad': 'luz', 'Controlar crecidas': 'crecida'};
const TIPOS = {ciudad: 'ciudad', riego: 'riego', pueblos: 'pueblo'};
const CASI_VACIA = 15;   // con menos de este porcentaje, «normal» no debe sonar a «bien»
const chico = (...hijos) => crear('p', 'chico', ...hijos);
const redondo = (v, mayor = v) => cifra(v, mayor >= 100 ? 0 : 1);   // en volúmenes grandes el decimal estorba; en los chicos es el dato
const seccion = (titulo, ...hijos) => crear('section', '', crear('h2', '', titulo), ...hijos);
const boton = (clase, dibujo, texto, alHacer) => { const b = Object.assign(crear('button', `sc-boton ${clase}`, icono(dibujo), texto), {type: 'button'}); b.addEventListener('click', alHacer); return b; };
const espera = alto => { const n = crear('div', 'sc-esqueleto'); n.style.height = alto; n.setAttribute('aria-hidden', 'true'); return n; };

/** La barra grande con la zona normal señalada, y su leyenda con las cifras. */
export function barraNormal(porcentaje, normal) {
  const dibujo = barra({nivel: porcentaje, usual: normal.mediana}, 'nivel--grande'), centro = Math.min(100, (normal.p25 + Math.min(normal.p75, 113)) / 2);
  const zona = crear('span', 'nivel-zona'), nombre = crear('span', 'nivel-nombre', 'zona normal');
  zona.style.cssText = `--desde: ${normal.p25}; --hasta: ${normal.p75}`; nombre.style.setProperty('--centro', centro);
  dibujo.append(zona, nombre);
  const clave = (muestra, texto) => crear('li', '', crear('i', `sc-muestra sc-muestra--${muestra}`), texto);
  return crear('div', 'normal', dibujo, crear('ul', 'sc-leyenda', clave('agua', `Hoy, ${cifra(porcentaje)}%`), clave('tipico', `Lo típico, ${cifra(normal.mediana)}%`), clave('normal', `Zona normal, de ${cifra(normal.p25)} a ${cifra(normal.p75)}%`)));
}
/** Los cambios, dichos: «Bajó 79.0 millones de m³ en 7 días». */
const cambio = (c, plazo, conAnio) => c && crear('li', '', icono(sentido(c.volumen) ?? 'menos'), crear('span', '', crear('strong', '', movimiento(c.volumen)), ` ${plazo}`, crear('small', '', `contra el ${fecha(c.fecha, conAnio ? undefined : {day: 'numeric', month: 'long'})}`)));

/* ── Una presa ─────────────────────────────────────────────────── */

function cuantaAgua({lectura: l, cambios: c, capacidad}) {
  const cambios = [cambio(c.semana, 'en 7 días'), cambio(c.mes, 'en 30 días'), cambio(c.anio, 'en un año', true)].filter(Boolean);
  return seccion('¿Cuánta agua hay?',
    crear('p', 'cifra', crear('span', 'cifra-numero', cifra(l.volumen)), ' ', crear('span', 'cifra-unidad', UNIDAD)),
    crear('p', 'destacado', `Es el ${cifra(l.porcentaje)}% de su capacidad ordinaria, que es de ${cifra(capacidad)} ${UNIDAD}.`),
    cambios.length ? crear('ul', 'cambios', ...cambios) : null,
    c.semana?.rapido ? crearAviso({titulo: 'Cambió más rápido de lo que acostumbra', texto: 'Su cambio de esta semana es mayor que casi todos los que ha tenido desde 1991.'}) : null,
    l.dudosa ? crearAviso({titulo: 'Lectura dudosa', texto: 'Cambió tanto de un día a otro que puede ser un error de captura. Falta una lectura que la confirme.'}) : null,
    chico(`Lectura del ${fecha(l.fecha)}. Fuente: `, enlace(l.fuente_url, '', l.fuente_nombre), l.reconstruida ? '. Solo publicó el porcentaje; el volumen se calculó con él.' : '')
  );
}

function esNormal({lectura: {porcentaje}, normal, primera}, anio) {
  if (!normal) return seccion('¿Es normal?', crear('div', 'sc-vacio', crear('p', 'sc-vacio__titulo', 'Todavía no hay años suficientes para saberlo'), crear('p', '', 'Para comparar hacen falta al menos cinco años de lecturas.')), anio);
  return seccion('¿Es normal?', crear('p', 'destacado', `${comparacion({porcentaje, normal})}.`), barraNormal(porcentaje, normal), crear('p', '', anios(normal)),
    porcentaje < CASI_VACIA && normal.clase === 'dentro' ? crearAviso({titulo: 'Normal no quiere decir bien', texto: 'Está casi vacía. Es normal solo porque así ha estado en la mayoría de los años.'}) : null, anio);
}

/* ── Lo que puede pasar ────────────────────────────────────────── */

/* Cómo le fue a la proyección al probarla con el pasado. Va siempre a la vista, se publique o no */
function pruebas(plazos) {
  const celda = (etiqueta, texto, scope) => Object.assign(crear(etiqueta, '', texto), scope && {scope});
  return crear('div', 'sc-tabla-marco', crear('table', 'sc-tabla pruebas', crear('caption', '', `Cómo le fue al probarla con el pasado, desde ${fecha(plazos[0].prueba.desde, {month: 'long', year: 'numeric'})}`),
    crear('thead', '', crear('tr', '', ...['Plazo', 'Acertó', 'Se equivocó', 'Fechas'].map(t => celda('th', t, 'col')))),
    crear('tbody', '', ...plazos.map(({semanas, prueba: q}) => crear('tr', '', celda('th', `${semanas} semanas`, 'row'), celda('td', `${cifra(q.acierto / 10)} de 10`), celda('td', `${cifra(q.error_medio)} puntos`), celda('td', cifra(q.casos, 0)))))));
}
function quePuedePasar({publicada, motivo, plazos}) {
  const rango = ({semanas, fecha: dia, rango: {abajo, centro, arriba}}) => crear('li', '', crear('p', 'plazo-cuando', `Para el ${fecha(dia)}, en ${semanas} semanas`),
    crear('p', 'plazo-rango', `Entre ${redondo(abajo.volumen, arriba.volumen)} y ${redondo(arriba.volumen, arriba.volumen)} `, crear('span', '', UNIDAD)),
    crear('p', '', `De ${cifra(abajo.porcentaje)} a ${cifra(arriba.porcentaje)}% de su capacidad.`), chico(`Con un año intermedio quedaría en ${redondo(centro.volumen, arriba.volumen)} (${cifra(centro.porcentaje)}%).`));
  const nota = chico('Acertar es que el agua quedara dentro del rango. Un punto es el 1% de su capacidad. ', enlace('/metodo/#proyeccion', '', 'Cómo se calcula'));
  return publicada
    ? seccion('¿Qué puede pasar?', crear('ul', 'plazos', ...plazos.map(rango)), crear('p', '', 'Es lo que pasó en estas fechas en otros años, aplicado al nivel de hoy. No es una promesa ni toma en cuenta decisiones de operación.'), pruebas(plazos), nota)
    : seccion('¿Qué puede pasar?', crear('p', 'destacado', 'Para esta presa no damos un rango.'), crear('p', '', /[.]$/.test(motivo) ? motivo : `${motivo}.`), ...(plazos?.length ? [pruebas(plazos), nota] : []));
}

/* El simulador: lo que la presa subió y bajó desde esta fecha en otro año, puesto a partir del nivel de hoy. Lo calcula el núcleo, que
   detiene la cuenta si se sale de cero o de la capacidad máxima (D32) */
function siSeRepite({nombre, lectura, capacidad_maxima: maxima}, serie, renglones) {
  const hoy = aDia(lectura.fecha), cuando = k => deDia(hoy + 7 * k), hay = s => !Number.isNaN(s.volumen), igual = (a, b) => Math.abs(a - b) < 1e-6;
  const anios = renglones.filter(r => r.fecha).map(({anio, porcentaje: inicio}) => {
    const semanas = serie.repetir(hoy, lectura.porcentaje, maxima, anio), fin = semanas.reduce((m, s, k) => hay(s) ? k : m, 0);
    // Terminar justo en un límite es haber topado, a menos que la presa ya esté hoy en él
    const topa = limite => igual(semanas[fin].volumen, limite) && (fin < 52 || !igual(lectura.volumen, limite));
    return {anio, inicio, semanas, fin, tope: topa(0) ? 'No alcanzaría el agua de hoy' : topa(maxima) ? 'Llegaría a su máximo' : ''};
  }).filter(a => a.fin).reverse();
  const completos = anios.filter(a => a.fin === 52 && !a.tope), ultimo = completos.at(-1), extremo = signo => completos.reduce((m, a) => signo * (a.semanas[52].volumen - m.semanas[52].volumen) > 0 ? a : m);
  if (!ultimo) return seccion('¿Y si se repite un año?', crear('div', 'sc-vacio', crear('p', 'sc-vacio__titulo', 'Todavía no hay un año que se pueda repetir completo'), crear('p', '', 'A los que hay les faltan lecturas, o la cuenta se sale de lo que cabe en la presa.')));

  const llena = extremo(1), vacia = extremo(-1), dibujo = graficaRepetir({nombre, desde: hoy, anios, inicial: ultimo}), titulo = crear('strong'), texto = crear('p', 'repetir-texto');
  const control = Object.assign(crear('input'), {type: 'range', min: 0, max: anios.length - 1, step: 1, id: 'repetir-anio'});
  function frase({anio, inicio, semanas, fin, tope}) {
    const alto = semanas[fin].volumen > 0, dia = fecha(cuando(fin));
    if (tope) return alto
      ? `Con la subida de ${anio} llegaría a su capacidad máxima, de ${redondo(maxima)} ${UNIDAD}. Ese año la presa empezó en ${cifra(inicio)}% y subió más puntos de los que hoy le faltan. La cuenta se detiene ahí, el ${dia}.`
      : `Con la baja de ${anio} no alcanzaría el agua de hoy. Ese año la presa empezó en ${cifra(inicio)}% y bajó más puntos de los que tiene ahora (${cifra(lectura.porcentaje)}%). La cuenta se detiene el ${dia}. No quiere decir que la presa se vaciaría.`;
    const bajo = semanas.reduce((m, s, k) => s.volumen < semanas[m].volumen ? k : m, 0), nivel = k => `${redondo(semanas[k].volumen)}${k === fin ? ` ${UNIDAD}` : ''} (${cifra(semanas[k].porcentaje)}%)`;
    return `Si el próximo año fuera como el que siguió a esta fecha en ${anio}, la presa tendría ${nivel(fin)} ${fin === 52 ? `en ${fecha(cuando(fin), {month: 'long', year: 'numeric'})}` : `el ${dia}; después, a ese año le faltan lecturas`}. ${
      bajo === 0 ? 'No bajaría del nivel de hoy.' : bajo === fin ? 'Ese sería su punto más bajo.' : `Su punto más bajo sería de ${nivel(bajo)}, el ${fecha(cuando(bajo))}.`}`;
  }
  function elegir(a) {
    control.value = anios.indexOf(a); control.setAttribute('aria-valuetext', a.anio);
    titulo.textContent = a.anio; texto.textContent = frase(a); dibujo.elegir(a);
  }
  const atajo = (cual, dicho, a) => boton('sc-boton--secundario sc-boton--compacto', cual, `${dicho}: ${a.anio}`, () => elegir(a));
  texto.setAttribute('aria-live', 'polite');
  control.addEventListener('input', () => elegir(anios[control.value]));
  elegir(ultimo);
  return seccion('¿Y si se repite un año?', crear('p', '', 'Elige un año. Tomamos lo que la presa subió y bajó a partir de esta misma fecha y lo aplicamos al nivel de hoy.'),
    llena !== vacia ? crear('div', 'fila', atajo('sube', 'El que la dejaría más llena', llena), atajo('baja', 'El que la dejaría más vacía', vacia)) : null,
    crear('div', 'repetir', Object.assign(crear('label', '', 'Año que se repite ', titulo), {htmlFor: 'repetir-anio'}), crear('div', 'pista', control)), dibujo, texto,
    chico('La línea punteada es el año elegido; las tenues, los demás. Se cortan donde faltan lecturas o donde la cuenta se detiene. Es un supuesto, no un pronóstico.'));
}

/* La presa en esta misma fecha, cada año. Qué lectura toca a cada uno lo decide el núcleo */
function tablaAnual({nombre, lectura}, renglones) {
  const celda = (etiqueta, clase, texto, scope) => Object.assign(crear(etiqueta, clase, texto), scope && {scope});
  const cabeza = crear('tr', '', celda('th', '', 'Año', 'col'), celda('th', 'sc-num', 'Millones de m³', 'col'), celda('th', 'sc-num', 'Llenado', 'col'));
  const cuerpo = renglones.map(({anio, fecha: dia, volumen, porcentaje}) => crear('tr', '', celda('th', '', String(anio), 'row'), celda('td', 'sc-num', cifra(volumen ?? NaN)), celda('td', 'sc-num', dia ? `${cifra(porcentaje)}%` : '')));
  return crear('details', 'mas', crear('summary', '', 'Ver en tabla cómo estaba en esta fecha cada año'),
    crear('div', 'sc-tabla-marco', crear('table', 'sc-tabla', crear('caption', '', `${nombre}, lectura más cercana al ${fecha(lectura.fecha, {day: 'numeric', month: 'long'})}`), crear('thead', '', cabeza), crear('tbody', '', ...cuerpo))));
}

function historia(p, {lecturas, primera, anios: renglones}) {
  const lugar = crear('div'), hay1941 = primera < lecturas[0].fecha;
  const pintar = suyas => {
    const alta = suyas.reduce((m, l) => l.porcentaje > m.porcentaje ? l : m), baja = suyas.reduce((m, l) => l.porcentaje < m.porcentaje ? l : m);
    const notas = [hayHuecos(suyas) && 'Donde la línea se corta no hay lecturas; no se rellenan.', suyas.some(l => l.dudosa) && 'Los círculos vacíos son lecturas dudosas: cambian tanto que pueden ser un error.'].filter(Boolean);
    lugar.replaceChildren(graficaHistoria({nombre: p.nombre, lecturas: suyas}), chico(`Lo más alto fue ${cifra(alta.porcentaje)}%, el ${fecha(alta.fecha)}. Lo más bajo, ${cifra(baja.porcentaje)}%, el ${fecha(baja.fecha)}. ${notas.join(' ')}`));
  };
  pintar(lecturas);
  const alterna = hay1941 && boton('sc-boton--secundario sc-boton--compacto', 'reloj', `Ver desde ${primera.slice(0, 4)}`, async e => {
    const b = e.currentTarget, completa = b.dataset.completa !== 'si';
    try {
      pintar(completa ? (await pedirUnaVez(`presas/${p.clave}/serie?desde=${primera}`)).lecturas : lecturas);
      b.dataset.completa = completa ? 'si' : 'no'; b.lastChild.textContent = completa ? 'Ver desde 1991' : `Ver desde ${primera.slice(0, 4)}`;
    } catch (error) { lugar.append(crearAviso({tono: 'rojo', dibujo: 'error', titulo: 'No pudimos traer la historia completa', texto: error.message})); }
  });
  const baja = Object.assign(crear('a', 'sc-boton sc-boton--secundario sc-boton--compacto', icono('descargar'), 'Descargar la historia en CSV'), {href: `/api/presas/${p.clave}/serie.csv`, download: ''});
  return seccion('¿Cómo ha estado antes?', lugar, crear('div', 'fila', alterna || null, baja), renglones && tablaAnual(p, renglones));
}

/** Quién dijo qué, con su fecha y su enlace. Lo usa también la sección de la ciudad. */
export function dicho({parte, nota, quien, fecha: cuando, url}) {
  const cuanto = parte === 'sin dato' ? null : `${parte[0].toUpperCase()}${parte.slice(1)}${parte.includes('%') ? ' de su agua' : ''}`;
  return crear('li', 'dicho', cuanto && crear('strong', '', cuanto), nota || !cuanto ? crear('span', '', `${nota ?? 'No dice qué parte de su agua sale de aquí'}.`) : null, crear('small', '', enlace(url, '', quien), `, ${/^\d{4}$/.test(cuando) ? cuando : fecha(cuando)}`));
}
export const noCoinciden = dichos => new Set(dichos.filter(d => d.parte.includes('%')).map(d => d.parte)).size > 1
  ? crearAviso({titulo: 'Estas cifras no coinciden', texto: 'Las dijeron instituciones distintas. Mostramos las dos porque no sabemos cuál es la correcta.'}) : null;

function aQuien({usuarios, usos}) {
  const grupos = new Map(usuarios.map(u => [u.usuario, usuarios.filter(x => x.usuario === u.usuario)]));
  if (!usuarios.length) return seccion('¿A quién le afecta?', crear('div', 'sc-vacio', crear('p', 'sc-vacio__titulo', 'No encontramos un documento que lo diga'), crear('p', '', `Su uso oficial es ${juntar(usos.map(u => u.toLowerCase()))}, pero ninguna fuente que revisamos dice quién depende de ella.`)));
  return seccion('¿A quién le afecta?', crear('ul', 'usuarios', ...[...grupos].map(([id, suyos]) => crear('li', '', crear('h3', '', icono(TIPOS[suyos[0].tipo]), enlace(`#ciudad=${id}`, '', suyos[0].nombre)), crear('p', 'chico', suyos[0].origen), noCoinciden(suyos), crear('ul', 'dichos', ...suyos.map(dicho))))));
}

const ficha = p => seccion('Ficha', crear('dl', 'ficha', ...[
  ['Nombre oficial', p.nombre_oficial], ['Municipio', p.municipio], ['Río', p.rio], ['Usos', crear('ul', 'usos', ...p.usos.map(u => crear('li', '', icono(USOS[u] ?? 'agua'), u)))],
  ['Año de inicio', p.inicio ?? 'La fuente no lo dice'], ['Capacidad ordinaria', `${cifra(p.capacidad)} ${UNIDAD}: hasta donde se llena normalmente`],
  ['Capacidad máxima', `${cifra(p.capacidad_maxima)} ${UNIDAD}: con el espacio extra para crecidas`], ['Fuente', p.fuente_ficha]
].flatMap(([n, v]) => [crear('dt', '', n), crear('dd', '', typeof v === 'object' ? v : String(v))])));

/* ── La hoja ───────────────────────────────────────────────────── */

export function crearExpediente({datos, alCerrar}) {
  const hoja = $('expediente');
  let turno = 0;
  hoja.addEventListener('close', () => { if (!hoja.open) { turno++; alCerrar(); } });
  // Al girar la tableta, la hoja abierta pasa de ventana a panel, o al revés, sin perder el lugar ni el foco
  matchMedia('(min-width: 900px)').addEventListener('change', () => {
    if (!hoja.open) return;
    const foco = document.activeElement, cuerpo = hoja.querySelector('.sc-hoja__cuerpo'), {scrollTop} = cuerpo;
    hoja.close();
    if (ancha()) hoja.show(); else hoja.showModal();
    foco.focus({preventScroll: true}); cuerpo.scrollTop = scrollTop;
  });

  function mostrar(titulo, lugar, ...cuerpo) {
    const nombre = Object.assign(crear('h1', 'sc-hoja__titulo', titulo), {id: 'expediente-titulo', tabIndex: -1});
    const cierra = boton('sc-boton--icono', 'cerrar', null, () => hoja.close());
    cierra.setAttribute('aria-label', 'Cerrar'); cierra.title = 'Cerrar';
    const quien = document.activeElement;
    hoja.replaceChildren(crear('header', 'sc-hoja__cabeza', crear('div', '', nombre, crear('p', 'chico', lugar)), cierra), crear('div', 'sc-hoja__cuerpo', ...cuerpo));
    // Al pasar de una presa a otra dentro del expediente, el foco regresará a quien lo abrió la primera vez
    if (!hoja.open) abrir(hoja, {quien, modal: !ancha()});
    nombre.focus({preventScroll: true});
  }

  return {
    abierta: () => hoja.open,
    cerrar() { if (hoja.open) hoja.close(); },
    presa(clave) {
      const p = datos.presas.find(x => x.clave === clave), mio = ++turno, edad = avisoDeEdad(p.lectura);
      const anio = crear('div', 'espera', espera('240px')), resto = crear('div', 'espera', espera('300px'), espera('160px'));
      mostrar(p.nombre, `Río ${p.rio.replace(/^Canal/, 'canal')}, municipio de ${p.municipio}`, edad && crearAviso(edad), cuantaAgua(p), esNormal(p, anio), resto);
      const traer = async () => {
        try {
          const [detalle, serie, proyeccion] = await Promise.all([pedir(`presas/${clave}`), pedirUnaVez(`presas/${clave}/serie`), pedir(`presas/${clave}/proyeccion`)]), nucleo = await prepararSerie(serie);
          if (mio !== turno) return;
          const {banda, usuarios, anios: renglones} = detalle, plazos = proyeccion.publicada ? proyeccion.plazos : [], muestra = (cual, texto) => crear('li', '', crear('i', `sc-muestra g-clave g-clave--${cual}`), texto);
          anio.replaceWith(crear('div', 'anio', crear('h3', '', plazos.length ? 'Los últimos 12 meses y lo que puede seguir' : 'Los últimos 12 meses'), graficaAnio({nombre: p.nombre, lecturas: serie.lecturas, banda, plazos}),
            banda.length ? crear('ul', 'sc-leyenda', muestra('agua', 'La presa'), muestra('tipico', 'Lo típico'), muestra('zona', 'Zona normal'), plazos.length ? muestra('rango', 'Rango probable') : null) : null));
          resto.replaceWith(quePuedePasar(proyeccion), siSeRepite(p, nucleo, renglones), historia(p, {...detalle, lecturas: serie.lecturas}), aQuien({usuarios, usos: p.usos}), ficha(p));
        } catch (error) {
          if (mio !== turno) return;
          anio.replaceChildren();
          resto.replaceChildren(crearAviso({tono: 'rojo', dibujo: 'error', titulo: 'No pudimos traer su historia', texto: error.message,
            acciones: [boton('sc-boton--secundario sc-boton--compacto', 'reintentar', 'Reintentar', () => { resto.replaceChildren(espera('300px')); traer(); })]}));
        }
      };
      traer();
    },
    cuenca(nombre) {
      const c = datos.cuencas.find(x => x.nombre === nombre), suyas = datos.presas.filter(p => p.cuenca === nombre), nombres = claves => juntar(claves.map(k => datos.presas.find(p => p.clave === k).nombre));
      turno++;
      mostrar(`Cuenca del río ${nombre}`, suyas.length > 1 ? `Suma ${nombres(c.claves)}` : `Tiene una sola presa aquí: ${suyas[0].nombre}`,
        seccion('¿Cuánta agua hay?', crear('p', 'cifra', crear('span', 'cifra-numero', cifra(c.volumen)), ' ', crear('span', 'cifra-unidad', UNIDAD)),
          crear('p', 'destacado', `Es el ${cifra(c.porcentaje)}% de lo que les cabe a sus presas, que son ${cifra(c.capacidad)} ${UNIDAD}.`),
          c.semana ? crear('ul', 'cambios', cambio({...c.semana, fecha: suyas.find(p => p.cambios.semana).cambios.semana.fecha}, 'en 7 días')) : null,
          chico(`Lecturas ${periodo(c.fecha_mas_vieja, c.fecha_mas_nueva)}.`, c.fuera.length ? ` No suma ${nombres(c.fuera)}, porque su lectura es vieja.` : '', c.semana && c.semana.claves.length < c.claves.length ? ` El cambio de 7 días solo cuenta ${nombres(c.semana.claves)}: las demás no tienen lectura de hace una semana.` : '')),
        c.normal ? seccion('¿Es normal?', crear('p', 'destacado', `${comparacion({porcentaje: c.normal.porcentaje, normal: c.normal})}.`), barraNormal(c.normal.porcentaje, c.normal), crear('p', '', anios(c.normal)),
          c.normal.claves.length < c.claves.length ? chico(`Compara solo ${nombres(c.normal.claves)}, que ${c.normal.claves.length > 1 ? 'tienen' : 'tiene'} historia larga.`) : null) : null,
        seccion(suyas.length > 1 ? 'Sus presas' : 'Su presa', crear('ul', 'cambios', ...suyas.map(p => crear('li', '', icono('agua'), crear('span', '', enlace(`#presa=${p.clave}`, '', p.nombre), ` ${cifra(p.lectura.volumen)} ${UNIDAD}, ${cifra(p.lectura.porcentaje)}%`))))));
    }
  };
}
