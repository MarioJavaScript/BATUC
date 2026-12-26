/*
 * Gráficas de una presa en el tiempo, en SVG. Un solo eje vertical: porcentaje de la capacidad, siempre desde 0. Encima de cada
 * una va su lectura, que sigue al puntero, al dedo o a las flechas del teclado. Donde faltan lecturas, la línea se corta. Lo
 * medido va con línea llena; lo que todavía no pasa, con otra textura.
 */
import {cifra, crear, fecha, svg} from './compartido/piezas.js';
import {aDia, deDia} from './nucleo.js';

const ALTO = 196, M = {arriba: 10, derecha: 8, abajo: 24, izquierda: 40};
const CORTE = 21, HUECO = 60;   // días sin lectura: con los primeros la línea se corta; con los segundos, además, se raya el hueco
const corta = {day: 'numeric', month: 'short', year: 'numeric'};

/** `puntos`: [{dia, nivel, …}] que se pueden leer, y `reposo`, el que se lee sin tocar nada; `capas(x, y, ancho)`: lo que se dibuja;
    `leer(p)`: {valor, texto} de un punto. Al nodo se le puede pedir `cambiar({…})`: se redibuja al instante, en su lugar. */
function grafica(datos) {
  const lectura = crear('p', 'grafica-lectura'), marco = crear('div', 'grafica-marco'), piso = ALTO - M.abajo;
  // Un control nativo, invisible, le da a la gráfica foco, flechas y voz
  const control = Object.assign(crear('input', 'grafica-control'), {type: 'range', min: 0, step: 1});
  marco.append(control);
  let {puntos, desde, hasta, techo, marcas, capas, leer, nombre, reposo} = datos, x, y, cruz, dibujo;

  function senalar(k) {
    const p = puntos[k], {valor, texto} = leer(p);
    control.value = k; control.setAttribute('aria-valuetext', `${fecha(deDia(p.dia))}: ${valor}. ${texto}`);
    lectura.replaceChildren(crear('strong', '', valor), crear('span', '', `${fecha(deDia(p.dia), corta)}. ${texto}`));
    cruz.setAttribute('transform', `translate(${x(p.dia).toFixed(1)} 0)`);
    cruz.lastChild.toggleAttribute('hidden', p.nivel == null);
    if (p.nivel != null) cruz.lastChild.setAttribute('cy', y(p.nivel).toFixed(1));
  }
  function dibujar() {
    const w = marco.clientWidth;
    if (!w) return;
    x = dia => M.izquierda + (dia - desde) / (hasta - desde) * (w - M.izquierda - M.derecha);
    y = v => M.arriba + (1 - v / techo) * (piso - M.arriba);
    const nuevo = svg('svg', {width: w, height: ALTO, 'aria-hidden': 'true'}), paso = techo > 100 ? 50 : 25;
    for (let v = 0; v <= techo; v += paso) nuevo.append(svg('path', {class: 'g-rejilla', d: `M${M.izquierda} ${y(v)}H${w - M.derecha}`}), svg('text', {x: M.izquierda - 8, y: y(v) + 4, 'text-anchor': 'end'}, `${v}%`));
    let libre = -Infinity;
    for (const {dia, texto} of marcas) { const cx = x(dia); if (cx - 18 > libre && cx < w - 14) { nuevo.append(svg('text', {x: cx, y: ALTO - 6, 'text-anchor': 'middle'}, texto)); libre = cx + 20; } }
    cruz = svg('g', {class: 'g-cruz'}); cruz.append(svg('path', {d: `M0 ${M.arriba}V${piso}`}), svg('circle', {r: 4.5}));
    nuevo.append(...capas(x, y, w), cruz);
    if (dibujo) dibujo.replaceWith(nuevo); else marco.prepend(nuevo);
    dibujo = nuevo; senalar(Number(control.value));
  }
  function cambiar(nuevos) {
    ({puntos, desde, hasta, techo, marcas, capas, leer, nombre, reposo} = {puntos, desde, hasta, techo, marcas, capas, leer, nombre, reposo, ...nuevos});
    control.max = puntos.length - 1; reposo ??= puntos.length - 1; control.value = reposo; control.setAttribute('aria-label', nombre);
    dibujar();
  }
  const cercano = px => { const dia = desde + (px - M.izquierda) / (marco.clientWidth - M.izquierda - M.derecha) * (hasta - desde); let a = 0, b = puntos.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (puntos[m].dia < dia) a = m; else b = m; } return dia - puntos[a].dia < puntos[b].dia - dia ? a : b; };
  const seguir = e => senalar(cercano(e.clientX - marco.getBoundingClientRect().left));
  marco.addEventListener('pointerdown', e => { control.focus({preventScroll: true}); seguir(e); });
  marco.addEventListener('pointermove', seguir);
  marco.addEventListener('pointerleave', () => senalar(reposo));
  control.addEventListener('input', () => senalar(Number(control.value)));
  cambiar({});
  let ancho = 0;
  new ResizeObserver(([e]) => { if (e.contentRect.width !== ancho) { ancho = e.contentRect.width; dibujar(); } }).observe(marco);
  return Object.assign(crear('div', 'grafica', lectura, marco), {cambiar});
}

const camino = (puntos, x, y, de = 'nivel') => puntos.map((p, k) => `${k && p.dia - puntos[k - 1].dia <= CORTE ? 'L' : 'M'}${x(p.dia).toFixed(1)} ${y(p[de]).toFixed(1)}`).join('');
/* La mancha bajo la línea, un tramo por cada pedazo sin huecos */
function mancha(puntos, x, y) {
  const tramos = [];
  puntos.forEach((p, k) => { if (!k || p.dia - puntos[k - 1].dia > CORTE) tramos.push([]); tramos.at(-1).push(p); });
  return tramos.filter(t => t.length > 1).map(t => `${camino(t, x, y)}L${x(t.at(-1).dia).toFixed(1)} ${y(0)}L${x(t[0].dia).toFixed(1)} ${y(0)}Z`).join('');
}
/* Una lectura sin vecinas cercanas no alcanza a hacer línea: se ve como punto */
const sueltas = (puntos, x, y) => puntos.filter((p, k) => !(p.dia - puntos[k - 1]?.dia <= CORTE) && !(puntos[k + 1]?.dia - p.dia <= CORTE)).map(p => svg('circle', {class: 'g-suelta', cx: x(p.dia), cy: y(p.nivel), r: 2.5}));
/* Los meses de un tramo, de dos en dos */
function meses(desde, hasta) {
  const marcas = [];
  for (let [a, m] = deDia(desde).split('-').map(Number), dia; (dia = aDia(`${a}-${String(m).padStart(2, '0')}-01`)) <= hasta; m === 12 ? (a++, m = 1) : m++) if (dia >= desde && m % 2) marcas.push({dia, texto: fecha(deDia(dia), {month: 'short'})});
  return marcas;
}
const aPuntos = lecturas => lecturas.map(l => ({dia: aDia(l.fecha), nivel: l.porcentaje, volumen: l.volumen, dudosa: l.dudosa}));
const volumen = p => `${cifra(p.volumen)} millones de m³`;

/** Los últimos 12 meses contra la zona normal y lo típico (`banda`, de /api/presas/{clave}). Si la presa publica proyección, sigue 12
    semanas más: en cada plazo, una barra rayada va de lo más bajo a lo más alto del rango. El abanico que las une es solo una guía. */
export function graficaAnio({nombre, lecturas, banda, plazos = []}) {
  const ultima = aDia(lecturas.at(-1).fecha), desde = ultima - 364, medidos = aPuntos(lecturas).filter(p => p.dia >= desde);
  const rangos = plazos.map(p => ({dia: aDia(p.fecha), rango: p.rango, semanas: p.semanas})), hasta = rangos.at(-1)?.dia ?? ultima;
  const zona = banda.map(b => ({...b, dia: aDia(b.fecha)})).filter(b => b.dia >= desde && b.dia <= hasta + 3);
  const techo = Math.ceil(Math.max(100, ...medidos.map(p => p.nivel), ...zona.map(b => b.p75), ...rangos.map(r => r.rango.arriba.porcentaje)) / 25) * 25;
  const tipico = dia => zona.reduce((m, b) => !m || Math.abs(b.dia - dia) < Math.abs(m.dia - dia) ? b : m, null);
  const trama = `rayas-${++tramas}`;
  return grafica({
    puntos: [...medidos, ...rangos], reposo: medidos.length - 1, desde, hasta, techo, marcas: meses(desde, hasta), nombre: `${nombre}, últimos 12 meses${rangos.length ? ' y rango probable a 4 y 12 semanas' : ''}. Usa las flechas para leer cada fecha`,
    leer: p => p.rango ? {valor: `${cifra(p.rango.abajo.porcentaje)} a ${cifra(p.rango.arriba.porcentaje)}%`, texto: `Rango probable, en ${p.semanas} semanas`} : {valor: `${cifra(p.nivel)}%`, texto: zona.length ? `Lo típico era ${cifra(tipico(p.dia).mediana)}%` : volumen(p)},
    capas: (x, y) => [
      ...(zona.length ? [svg('path', {class: 'g-zona', d: `${camino(zona, x, y, 'p75')}${[...zona].reverse().map(b => `L${x(b.dia).toFixed(1)} ${y(b.p25).toFixed(1)}`).join('')}Z`}), svg('path', {class: 'g-tipico', d: camino(zona, x, y, 'mediana')})] : []),
      svg('path', {class: 'g-mancha', d: mancha(medidos, x, y)}), svg('path', {class: 'g-agua', d: camino(medidos, x, y)}), ...sueltas(medidos, x, y),
      ...(rangos.length ? futuro(rangos, medidos.at(-1), x, y, trama) : [])
    ]
  });
}
let tramas = 0;
function futuro(rangos, hoy, x, y, trama) {
  const rayas = svg('pattern', {id: trama, width: 5, height: 5, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)'}), orilla = lado => rangos.map(r => [x(r.dia), y(r.rango[lado].porcentaje)]);
  rayas.append(svg('path', {class: 'g-raya', d: 'M0 0V5'}));
  const arriba = orilla('arriba'), abajo = orilla('abajo'), ancho = 9;
  return [rayas, svg('path', {class: 'g-corte', d: `M${x(hoy.dia).toFixed(1)} ${M.arriba}V${y(0)}`}),
    svg('path', {class: 'g-abanico', d: `M${[[x(hoy.dia), y(hoy.nivel)], ...arriba, ...abajo.reverse()].map(p => p.map(v => v.toFixed(1)).join(' ')).join('L')}Z`}),
    ...rangos.flatMap(({dia, rango}) => { const cx = Math.min(x(dia), x(rangos.at(-1).dia) - ancho / 2), alto = y(rango.arriba.porcentaje); return [
      svg('rect', {class: 'g-rango', x: (cx - ancho / 2).toFixed(1), y: alto.toFixed(1), width: ancho, height: Math.max(3, y(rango.abajo.porcentaje) - alto).toFixed(1), rx: 2, fill: `url(#${trama})`}),
      svg('path', {class: 'g-centro', d: `M${(cx - ancho).toFixed(1)} ${y(rango.centro.porcentaje).toFixed(1)}h${ancho * 2}`})]; })];
}

/** Las próximas 52 semanas si se repite un año. `anios`: [{anio, semanas: [{volumen, porcentaje}], fin, tope}]; todos van detrás,
    tenues, y el elegido encima. `fin` es su última semana con dato; `tope`, lo que se lee ahí si la cuenta se detuvo en un límite.
    Al nodo se le pide `elegir(uno de ellos)`. */
export function graficaRepetir({nombre, desde, anios, inicial}) {
  const hasta = desde + 364, dia = k => desde + 7 * k, hay = s => s && !Number.isNaN(s.porcentaje);
  const techo = Math.ceil(Math.max(100, ...anios.flatMap(a => a.semanas.map(s => s.porcentaje || 0))) / 50) * 50;
  const linea = (semanas, x, y) => semanas.map((s, k) => hay(s) ? `${hay(semanas[k - 1]) ? 'L' : 'M'}${x(dia(k)).toFixed(1)} ${y(s.porcentaje).toFixed(1)}` : '').join('');
  const con = ({anio, semanas, fin, tope}) => ({
    puntos: semanas.map((s, k) => ({dia: dia(k), nivel: s.porcentaje, volumen: s.volumen})).filter(p => !Number.isNaN(p.nivel)), reposo: null, nombre: `${nombre}, si se repite ${anio}. Usa las flechas para leer cada semana`,
    leer: p => tope && p.dia === dia(fin) ? {valor: tope, texto: 'Aquí se detiene la cuenta'} : {valor: volumen(p), texto: `${cifra(p.nivel)}% de su capacidad`},
    capas: (x, y, w) => [...anios.map(a => svg('path', {class: 'g-otro', d: linea(a.semanas, x, y)})), svg('path', {class: 'g-lleno', d: `M${M.izquierda} ${y(100)}H${w - M.derecha}`}), svg('path', {class: 'g-supuesto', d: linea(semanas, x, y)}),
      ...semanas.flatMap((s, k) => hay(s) && !hay(semanas[k - 1]) && !hay(semanas[k + 1]) ? [svg('circle', {class: 'g-suelta', cx: x(dia(k)), cy: y(s.porcentaje), r: 2.5})] : [])]
  });
  const nodo = grafica({desde, hasta, techo, marcas: meses(desde, hasta), ...con(inicial)});
  return Object.assign(nodo, {elegir: uno => nodo.cambiar(con(uno))});
}

/** Toda la historia que se le dé, con los huecos rayados y las lecturas dudosas marcadas. */
export function graficaHistoria({nombre, lecturas}) {
  const puntos = aPuntos(lecturas), desde = puntos[0].dia, hasta = puntos.at(-1).dia, techo = Math.ceil(Math.max(100, ...puntos.map(p => p.nivel)) / 50) * 50;
  const [primero, ultimo] = [desde, hasta].map(d => Number(deDia(d).slice(0, 4))), cada = ultimo - primero > 40 ? 20 : ultimo - primero > 12 ? 10 : 2;
  const marcas = []; for (let a = Math.ceil(primero / cada) * cada; a <= ultimo; a += cada) marcas.push({dia: aDia(`${a}-01-01`), texto: String(a)});
  const huecos = puntos.slice(1).map((p, k) => [puntos[k].dia, p.dia]).filter(([a, b]) => b - a > HUECO);
  return grafica({
    puntos, desde, hasta, techo, marcas, nombre: `${nombre}, historia desde ${primero}. Usa las flechas para leer cada fecha`,
    leer: p => ({valor: `${cifra(p.nivel)}%`, texto: `${volumen(p)}${p.dudosa ? '. Lectura dudosa' : ''}`}),
    capas: (x, y, w) => [
      ...huecos.map(([a, b]) => svg('rect', {class: 'g-hueco', x: x(a), y: y(techo), width: x(b) - x(a), height: y(0) - y(techo)})),
      svg('path', {class: 'g-lleno', d: `M${M.izquierda} ${y(100)}H${w - M.derecha}`}),
      svg('path', {class: 'g-mancha', d: mancha(puntos, x, y)}), svg('path', {class: 'g-agua g-agua--fina', d: camino(puntos, x, y)}), ...sueltas(puntos, x, y),
      ...puntos.filter(p => p.dudosa).map(p => svg('circle', {class: 'g-dudosa', cx: x(p.dia), cy: y(p.nivel), r: 4}))
    ]
  });
}
export const hayHuecos = lecturas => lecturas.some((l, k) => k && aDia(l.fecha) - aDia(lecturas[k - 1].fecha) > CORTE);
