/*
 * El mapa: Sonora de noche, sus ríos y una columna por presa. Aquí viven la cámara, las píldoras y lo que se toca.
 * Se baja solo cuando hace falta: al abrir en pantallas anchas, o al pedir el 3D en celular.
 */
import {crearEscena} from './compartido/escena.js';
import {$, ancha, quieto, token, tokenRGB} from './compartido/piezas.js';
import {camara, crearResplandor, crearRotulos, fuentesListas, llevar, montar} from './compartido/vista.js';
import {radiosDe} from './postal.js';

export const VISTA = {pitch: 46, bearing: -8};
export const MARGEN_CELULAR = {top: 66, bottom: 34, left: 12, right: 12};
const CERCA = {pitch: 54, bearing: -12}, PLANO = {pitch: 0, bearing: 0};
// Las puntas de Sonora: lo que tiene que caber en la vista general
export const SONORA = [[-115.05, 32.49], [-111.07, 31.33], [-108.43, 31.33], [-108.45, 28.3], [-108.7, 26.95], [-109.4, 26.3], [-111.2, 27.9], [-113.1, 31.2]];

const ALTO = 104;   // píxeles que mide una columna: el 100% de cada presa
const segun = (...pares) => ['interpolate', ['linear'], ['zoom'], ...pares];

/** El terreno, sin columnas. También lo usa herramientas/terreno.py, para que la fotografía sea la misma escena. */
export function estilo(foto, chica) {
  const encendido = ['to-boolean', ['get', 'cuenca']], redondo = {'line-join': 'round', 'line-cap': 'round'};
  const linea = (id, source, filtro, color, ancho, opacidad, extra = {}) => ({id, type: 'line', source, layout: redondo, ...(filtro && {filter: filtro}), paint: {'line-color': token(color), 'line-width': ancho, 'line-opacity': opacidad, ...extra}});
  return {
    version: 8,
    sources: {
      noche: {type: 'image', url: `/escena/${foto.versiones[chica ? 1 : 0].archivo}`, coordinates: foto.esquinas},
      rios: {type: 'geojson', data: `/escena/${foto.rios.archivo}`},
      sonora: {type: 'geojson', data: `/escena/${foto.contorno.archivo}`}
    },
    layers: [
      {id: 'fondo', type: 'background', paint: {'background-color': token('--pizarra-950')}},
      {id: 'noche', type: 'raster', source: 'noche', paint: {'raster-fade-duration': 0}},
      linea('contorno', 'sonora', null, '--luna', segun(5, .7, 9, 1.4), .38),
      linea('rios-tenues', 'rios', ['!', encendido], '--agua-300', segun(5, .5, 9, 1.2), .28),
      linea('rios-halo', 'rios', encendido, '--agua-500', segun(5, 5, 9, 14), .42, {'line-blur': segun(5, 5, 9, 13)}),
      linea('rios', 'rios', encendido, '--agua-300', segun(5, .9, 9, 2.2), .9)
    ]
  };
}

export function crearEscenario({foto, presas, alElegir, alSenalar}) {
  const escenario = $('escenario'), porId = new Map(presas.map(p => [p.clave, p]));
  let mapa = null, enfoque = {}, plano = false, movida = false, conFecha = false;
  try {
    mapa = new maplibregl.Map({
      container: 'mapa', style: estilo(foto, !ancha()), center: [-111, 29], zoom: 5.6, ...VISTA, minZoom: 4.6, maxZoom: 10.5, maxPitch: 68,
      maxBounds: [[-122, 21], [-102, 37]], attributionControl: false, fadeDuration: 0, canvasContextAttributes: {antialias: true}, cooperativeGestures: true,
      locale: {'Map.Title': 'Mapa de las presas de Sonora. Con el foco aquí, las flechas lo mueven, + y − lo acercan. La lista de presas dice lo mismo',
        'CooperativeGesturesHandler.WindowsHelpText': 'Usa Ctrl y la rueda para acercar el mapa', 'CooperativeGesturesHandler.MacHelpText': 'Usa ⌘ y la rueda para acercar el mapa',
        'CooperativeGesturesHandler.MobileHelpText': 'Usa dos dedos para mover el mapa'}
    });
  } catch {
    throw Object.assign(new Error('Este navegador no tiene WebGL'), {sinWebGL: true});
  }

  const crece = ancha() ? 1 : .62, radios = radiosDe(presas);
  const escena = crearEscena({
    columnas: presas.map((p, k) => ({id: p.clave, lon: p.longitud, lat: p.latitud, radio: radios[k]})), alto: ALTO, quieto,
    tamano: zoom => crece * (1 + .5 * Math.min(1, Math.max(0, (zoom - 6.2) / 2.8))),
    tonos: {agua: tokenRGB('--agua-500'), clara: tokenRGB('--agua-300'), falta: tokenRGB('--falta-500'), faltaClara: tokenRGB('--falta-300'), luna: tokenRGB('--luna')},
    alPintar: () => { copiarLuz(); rotulos.colocar(); }
  });
  const copiarLuz = crearResplandor(mapa, $('resplandor'));
  const rotulos = crearRotulos($('rotulos'), presas.map(p => ({id: p.clave, prioridad: p.capacidad / 1e4, alElegir, alEncima: alSenalar})), {cajaDe: escena.caja, libre: () => area, rayas: ancha() ? [11, 34, 60] : [9, 26]});

  /* Lo que los paneles dejan libre. Se mide al cambiar de tamaño y no en cada cuadro */
  let area = {izq: 0, arriba: 0, der: 0, abajo: 0, ocupado: []};
  function medir() {
    const lienzo = $('mapa').getBoundingClientRect(), libres = escenario.hasAttribute('data-explorando');
    const caja = c => ({izq: c.left - lienzo.left - 6, der: c.right - lienzo.left + 6, arriba: c.top - lienzo.top, abajo: c.bottom - lienzo.top});
    // De los textos cuenta cada renglón, no su caja: junto a un renglón corto cabe una píldora
    const renglones = n => { const r = document.createRange(); r.selectNodeContents(n); return [...r.getClientRects()]; };
    const piezas = [...document.querySelectorAll(ancha() ? '.sc-barra__nav, .avisos > *, .panel, .sc-hoja, .timon, #consola, .resumen-nota, .fecha-grande' : '.sc-barra, .timon')].filter(n => n.getClientRects().length && getComputedStyle(n).visibility === 'visible').map(n => n.getBoundingClientRect());
    const textos = ancha() && !libres ? [...document.querySelectorAll('#titulo, .resumen-texto, .resumen-chico')].flatMap(renglones) : [];
    area = {izq: 8, arriba: 8, der: lienzo.width - 8, abajo: lienzo.height - 8, ocupado: [...piezas, ...textos].map(caja)};
  }
  function margen() {
    if (!ancha()) return MARGEN_CELULAR;
    const derecha = $('panel').offsetWidth + 108, abajo = $('consola').offsetHeight + 40, avisos = $('avisos'), arriba = avisos.childElementCount ? avisos.offsetTop + avisos.offsetHeight + 28 : 96;
    return enfoque.presa || enfoque.cuenca ? {top: arriba + 54, bottom: abajo + 20, left: 60, right: derecha} : {top: arriba, bottom: abajo, left: innerWidth < 1200 ? 24 : Math.round(Math.min(innerWidth * .16, 260)), right: derecha};
  }
  function encuadrar(dura) {
    movida = false;
    const {presa, cuenca} = enfoque, lugares = presa ? [porId.get(presa)] : cuenca ? presas.filter(p => p.cuenca === cuenca) : null;
    const vista = plano ? PLANO : lugares ? CERCA : VISTA, aire = presa ? .8 : .3;
    const puntos = lugares ? lugares.flatMap(({longitud: x, latitud: y}) => [[x - aire, y - aire], [x + aire, y - aire], [x + aire, y + aire], [x - aire, y + aire]]) : SONORA;
    llevar(mapa, camara(mapa, puntos, vista, margen(), {techo: lugares ? ALTO * 1.3 : 30, max: 9.2}), dura);
  }
  // Lo elegido, y si no hay, lo que está bajo el cursor
  const realzar = id => { const {presa, cuenca} = enfoque; escena.resaltar(presa ? [presa, id] : cuenca ? presas.filter(p => p.cuenca === cuenca).map(p => p.clave).concat(id) : id && [id], presa || cuenca ? .4 : .6); };
  const explorar = si => { escenario.toggleAttribute('data-explorando', si); medir(); };

  const listo = new Promise(fin => mapa.once('style.load', fin)).then(() => { montar(mapa, escena.capa); medir(); encuadrar(0); });
  new ResizeObserver(() => { mapa.resize(); medir(); if (mapa.style && !movida) encuadrar(0); }).observe($('mapa'));

  /* ── Lo que se toca ── */
  let ultimo = null, cuadro = 0;
  mapa.on('mousemove', e => {
    ultimo = e.point;
    cuadro ||= requestAnimationFrame(() => { cuadro = 0; if (ultimo) { const id = escena.tocar(ultimo.x, ultimo.y); mapa.getCanvas().style.cursor = id ? 'pointer' : ''; alSenalar(id); } });
  });
  mapa.on('mouseout', () => { ultimo = null; alSenalar(null); });
  mapa.on('click', e => { const id = escena.tocar(e.point.x, e.point.y); if (id) alElegir(id); });
  mapa.on('movestart', e => { if (e.originalEvent) { movida = true; explorar(true); } });

  return {
    listo, fondoListo: () => fuentesListas(mapa, ['noche', 'rios', 'sonora'], 4000),
    /** Lleva las columnas y las píldoras a unos valores. valores(id) → {nivel, usual} o null; textos(id) → {nombre, lectura, aviso}. */
    poner(valores, textos, dura) {
      // El título y el año en grande se turnan el lugar: al pasar de uno al otro se mide de nuevo
      if (conFecha !== document.documentElement.hasAttribute('data-tiempo')) { conFecha = !conFecha; medir(); }
      rotulos.escribir(textos); escena.poner(valores, {dura});
    },
    /** La cámara y el realce: {presa}, {cuenca} o nada para ver todo Sonora. */
    enfocar(a = {}, dura = 1400) {
      enfoque = a;
      explorar(!!(a.presa || a.cuenca));
      rotulos.elegir(a.presa ?? null); realzar(null);
      listo.then(() => {
        for (const capa of ['rios', 'rios-halo']) mapa.setPaintProperty(capa, 'line-opacity', a.cuenca ? ['case', ['==', ['get', 'cuenca'], a.cuenca], capa === 'rios' ? 1 : .7, .16] : capa === 'rios' ? .9 : .42);
        encuadrar(dura);
      });
    },
    senalar(id) { rotulos.encima(id); realzar(id); },
    explorar,
    acercar(d) { movida = true; explorar(true); mapa.easeTo({zoom: mapa.getZoom() + d, duration: quieto ? 0 : 320}); },
    plano(si) { plano = si; if (movida) mapa.easeTo({...(si ? PLANO : VISTA), duration: quieto ? 0 : 900}); else encuadrar(900); }
  };
}
