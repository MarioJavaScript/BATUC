/*
 * BATUC · Lo que rodea al motor de la escena (escena.js). Viene de SunCity 2.0.0 (compartido/vista.js).
 *   camara()          centro y zoom para que unos puntos quepan en la parte libre de la pantalla, con la cámara inclinada
 *   diferir()         crea la escena cuando hace falta: al abrir en pantallas anchas, al pedirla en celular
 *   montar()          agrega la capa de columnas y la repone si el navegador suelta la tarjeta gráfica y la recupera
 *   sinMapa()         lo que se ve y se dice cuando el navegador no tiene WebGL
 *   crearResplandor() copia chica del lienzo, que la hoja de estilos desenfoca y suma encima (.resplandor)
 *   crearRotulos()    píldoras con un tallo hasta su columna; si dos chocan, la de atrás sube o se guarda
 */
import {cargando, crearAviso} from './componentes.js';
import {ancha, crear, icono, quieto} from './piezas.js';

const VENDOR = new URL('../vendor/maplibre/', import.meta.url).href;

/* La proyección se calcula de verdad (perspectiva incluida) y el zoom se busca por bisección: con la cámara inclinada
   no hay una fórmula directa. `techo` son los píxeles que sobresale lo más alto de la escena. */
export function camara(mapa, puntos, {pitch, bearing}, margen, {techo = 0, min = 4, max = 11} = {}) {
  const {width: W, height: H} = mapa.getContainer().getBoundingClientRect();
  const b = bearing * Math.PI / 180, p = pitch * Math.PI / 180, cb = Math.cos(b), sb = Math.sin(b);
  const D = H / 2 / Math.tan(mapa.getVerticalFieldOfView() * Math.PI / 360);
  const base = puntos.map(q => { const m = maplibregl.MercatorCoordinate.fromLngLat(q), x = m.x * 512, y = m.y * 512; return [x * cb + y * sb, -x * sb + y * cb]; });
  const w = Math.max(120, W - margen.left - margen.right), h = Math.max(120, H - margen.top - margen.bottom);
  const inicio = [0, 1].map(e => (Math.min(...base.map(q => q[e])) + Math.max(...base.map(q => q[e]))) / 2);
  const probar = zoom => {
    const e = 2 ** zoom; let [u, v] = inicio, c;
    for (let k = 0; k < 8; k++) {
      c = [Infinity, Infinity, -Infinity, -Infinity];
      for (const q of base) {
        const du = (q[0] - u) * e, dv = (q[1] - v) * e, f = D / Math.max(D * .2, D - dv * Math.sin(p)), X = du * f, Y = dv * Math.cos(p) * f;
        c = [Math.min(c[0], X), Math.min(c[1], Y), Math.max(c[2], X), Math.max(c[3], Y)];
      }
      c[1] -= techo * Math.sin(p);
      u += (c[0] + c[2]) / 2 / e; v += (c[1] + c[3]) / 2 / e / Math.cos(p);
    }
    return {cabe: c[2] - c[0] <= w && c[3] - c[1] <= h, u, v};
  };
  let bajo = min, alto = max;
  for (let k = 0; k < 14; k++) { const m = (bajo + alto) / 2; if (probar(m).cabe) bajo = m; else alto = m; }
  const {u, v} = probar(bajo), x = u * cb - v * sb, y = u * sb + v * cb;
  return {center: new maplibregl.MercatorCoordinate(x / 512, y / 512).toLngLat(), zoom: bajo, pitch, bearing, padding: margen};
}

/** Mueve la cámara: de golpe si se pidió menos movimiento, con una frenada suave si no. */
export function llevar(mapa, destino, dura) {
  if (quieto || !dura) mapa.jumpTo(destino);
  else mapa.easeTo({...destino, duration: dura, essential: false, easing: t => 1 - (1 - t) ** 3});
}

let biblioteca = null;
/** MapLibre pesa 270 kB comprimido: se baja cuando la página va a encender su escena, y una sola vez. */
const traerMapLibre = () => biblioteca ||= new Promise((bien, mal) => {
  const hoja = Object.assign(crear('link'), {rel: 'stylesheet', href: `${VENDOR}maplibre-gl.css`});
  const guion = Object.assign(crear('script'), {src: `${VENDOR}maplibre-gl.js`, onload: bien,
    onerror: () => { hoja.remove(); guion.remove(); biblioteca = null; mal(new Error('MapLibre no se pudo descargar')); }});
  document.head.append(hoja, guion);
});

/** La escena 3D cuesta varios segundos de un celular, así que se crea cuando hace falta. En pantallas anchas, al abrir. En
    las angostas la página abre con una fotografía del terreno y la escena se enciende con su botón, al tocar la fotografía o
    al pedir algo que ella no muestra.

    `datos` baja lo que solo la escena usa y `crear(datos)` la devuelve. Las `ordenes` se pueden dar antes de que exista: se
    guarda la última de cada clase y se cumplen en cuanto está. Si no se puede bajar, encender() falla con el motivo, la
    página ya lo avisó y el botón deja intentarlo otra vez. */
export function diferir({datos = () => null, crear: crearla, ordenes, boton}) {
  const escenario = document.querySelector('.escenario'), guardadas = new Map();
  let viva = null, encendido = null, aviso = null;
  async function prender() {
    aviso?.remove(); aviso = null;
    escenario.setAttribute('data-encendiendo', ''); cargando(boton, true);
    try {
      const [d] = await Promise.all([datos(), traerMapLibre()]);
      viva = crearla(d);
      for (const [orden, valores] of guardadas) viva[orden](...valores);
      guardadas.clear();
      await viva.listo;
      if (!ancha()) await viva.fondoListo();   // la fotografía se queda hasta que hay con qué relevarla
      return viva;
    } catch (error) {
      if (error.sinWebGL) { escenario.removeAttribute('data-encendible'); sinMapa(); }
      else if (!viva) {
        encendido = null;
        escenario.setAttribute('data-fallo', '');
        aviso = avisarEnEscena('No se pudo cargar el mapa en 3D', 'Revisa tu conexión y vuelve a intentarlo. La lista de presas no depende de él.');
      }
      throw error;
    } finally {
      const conFoco = document.activeElement === boton;
      escenario.removeAttribute('data-encendiendo'); cargando(boton, false);
      if (viva) {   // el botón se va: quien lo activó con el teclado sigue en la escena
        escenario.setAttribute('data-viva', '');
        if (conFoco) document.querySelector('#mapa canvas')?.focus({preventScroll: true});
      }
    }
  }
  const encender = () => encendido ||= prender();
  const tocar = () => { encender().catch(e => console.warn(e.message)); };
  boton.addEventListener('click', tocar);
  document.getElementById('mapa').addEventListener('click', () => { if (!viva && !ancha()) tocar(); });
  matchMedia('(min-width: 900px)').addEventListener('change', e => { if (e.matches) tocar(); });   // al girar una tableta
  escenario.setAttribute('data-encendible', '');   // el botón sale cuando ya responde
  if (ancha()) queueMicrotask(tocar);
  return {
    encender, viva: () => viva,
    ...Object.fromEntries(ordenes.map(orden => [orden, (...valores) => {
      if (viva) return viva[orden](...valores);
      guardadas.delete(orden); guardadas.set(orden, valores);
    }]))
  };
}

/** Se cumple cuando esas fuentes del mapa ya cargaron, o a los `tope` milisegundos. */
export const fuentesListas = (mapa, ids, tope = 1500) => new Promise(fin => {
  const ver = () => { if (mapa.style && ids.every(f => mapa.getSource(f) && mapa.isSourceLoaded(f))) { mapa.off('sourcedata', ver); fin(); } };
  mapa.on('sourcedata', ver); ver(); setTimeout(fin, tope);
});

/** Agrega una capa propia. Cuando el navegador suelta la tarjeta gráfica (al dormir el equipo, con muchas pestañas) y la
    recupera, MapLibre rehace su estilo, pero deja fuera las capas que no son suyas. */
export function montar(mapa, capa) {
  const poner = () => { if (!mapa.getLayer(capa.id)) mapa.addLayer(capa); };
  poner();
  mapa.on('webglcontextrestored', () => mapa.once('style.load', poner));
}

/** Un aviso sobre la escena, junto a los demás. Devuelve el nodo, para poder quitarlo. */
function avisarEnEscena(titulo, texto) {
  const aviso = crearAviso({titulo, texto});
  document.querySelector('.avisos').append(aviso);
  return aviso;
}
/** Sin WebGL queda la fotografía, y se dice cómo seguir. */
function sinMapa() {
  document.querySelector('.escenario').classList.add('sin-mapa');
  avisarEnEscena('Este navegador no puede mostrar el mapa en 3D', 'Todo lo demás funciona: abre cualquier presa desde la lista.');
}

export function crearResplandor(mapa, lienzo) {
  const pincel = lienzo.getContext('2d');
  return () => {
    const l = mapa.getCanvas(), w = Math.max(1, Math.round(l.clientWidth / 6)), h = Math.max(1, Math.round(l.clientHeight / 6));
    if (lienzo.width !== w || lienzo.height !== h) { lienzo.width = w; lienzo.height = h; }
    pincel.globalCompositeOperation = 'copy';
    pincel.filter = 'contrast(1.9) brightness(.74)';
    pincel.drawImage(l, 0, 0, w, h);
  };
}

/* ── Rótulos ───────────────────────────────────────────────────── */
/* Cada píldora va pegada a su columna, en el lugar donde menos tapa: primero arriba, luego a los lados, al final abajo. Son un
   atajo para el ratón y el dedo: su contenedor lleva aria-hidden, porque la lista de presas dice y hace lo mismo. */

const caja = (izq, arriba, ancho, alto) => ({izq, arriba, der: izq + ancho, abajo: arriba + alto});
const tapa = (a, b) => Math.max(0, Math.min(a.der, b.der) - Math.max(a.izq, b.izq)) * Math.max(0, Math.min(a.abajo, b.abajo) - Math.max(a.arriba, b.arriba));

/* Lugares posibles de una píldora de w × h junto a su columna: [lado, x, y, raya que las une, costo]. Cerca primero; si no cabe, lejos */
const SUCIO = 700;   // desde este costo un lugar no sirve: tapar a otra píldora, aunque sea una orilla, siempre lo pasa
const lugares = ({x, arriba, abajo, radio}, w, h, rayas) => rayas.flatMap((raya, k) => {
  const tope = arriba - radio * .7 - raya - h, izq = x - radio - raya - w, der = x + radio + raya, medio = (arriba + abajo) / 2 - h / 2, lejos = k * 90;
  return [
    ['arriba', x - w / 2, tope, raya, lejos], ['arriba', x - w + 16, tope, raya, 60 + lejos], ['arriba', x - 16, tope, raya, 60 + lejos],
    ['izquierda', izq, arriba - h / 2, raya, 80 + lejos], ['derecha', der, arriba - h / 2, raya, 80 + lejos],
    ['izquierda', izq, medio, raya, 140 + lejos], ['derecha', der, medio, raya, 140 + lejos],
    ['izquierda', izq, abajo - h, raya, 200 + lejos], ['derecha', der, abajo - h, raya, 200 + lejos],
    ['abajo', x - w / 2, abajo + radio * .7 + raya, raya, 260 + lejos]
  ];
});

/** `lista`: [{id, prioridad, alElegir, alEncima}]. `cajaDe(id)`: la columna en píxeles, {x, arriba, abajo, radio}, o null.
    `libre()`: {izq, arriba, der, abajo, ocupado: [cajas]}, el área donde pueden ir y lo que no deben tapar.
    `rayas`: qué tan lejos pueden quedar de su columna, en píxeles. */
export function crearRotulos(contenedor, lista, {cajaDe, libre, rayas = [11, 34, 60]}) {
  const rotulos = lista.map(r => {
    const nombre = crear('span'), lectura = crear('strong'), pieza = crear('div', 'pildora', nombre, lectura), nodo = crear('div', 'rotulo rotulo--fuera', pieza);
    contenedor.append(nodo);
    pieza.addEventListener('click', () => r.alElegir(r.id));
    pieza.addEventListener('pointerenter', () => r.alEncima(r.id));
    pieza.addEventListener('pointerleave', () => r.alEncima(null));
    return {...r, nodo, pieza, nombre, lectura, ancho: 0, alto: 0, lugar: -1};
  });
  const marcas = {encima: null, elegido: null};
  const marcar = (clase, id) => { marcas[clase] = id; for (const r of rotulos) r.nodo.classList.toggle(`rotulo--${clase}`, r.id === id); };
  return {
    /** textos(id) → {nombre, lectura, aviso}. `aviso` (amarillo o rojo) pone un reloj: la lectura es vieja. */
    escribir(textos) {
      for (const r of rotulos) {
        const t = textos(r.id);
        r.nombre.textContent = t.nombre; r.lectura.textContent = t.lectura;
        r.pieza.querySelector('.sc-icono')?.remove();
        if (t.aviso) { r.pieza.dataset.aviso = t.aviso; r.pieza.append(icono('reloj')); } else delete r.pieza.dataset.aviso;
        r.ancho = 0;
      }
    },
    quitar() { for (const r of rotulos) r.nodo.remove(); },
    encima: id => marcar('encima', id),
    elegir: id => marcar('elegido', id),
    /** Coloca todas; se llama en cada cuadro que dibuja el mapa. */
    colocar() {
      const area = libre(), puestas = [...area.ocupado], columnas = new Map(rotulos.map(r => [r.id, cajaDe(r.id)]));
      const cuerpos = [...columnas].filter(([, c]) => c).map(([id, c]) => [id, caja(c.x - c.radio - 5, c.arriba - c.radio * .7, c.radio * 2 + 10, c.abajo - c.arriba + c.radio * 1.4)]);
      const importa = r => (r.id === marcas.encima || r.id === marcas.elegido ? 100 : 0) + r.prioridad;
      for (const r of [...rotulos].sort((a, b) => importa(b) - importa(a))) {
        const c = columnas.get(r.id);
        if (!r.ancho) { r.ancho = r.pieza.offsetWidth; r.alto = r.pieza.offsetHeight; }
        let mejor = null;
        if (c && c.x > area.izq && c.x < area.der && c.abajo > area.arriba) lugares(c, r.ancho, r.alto, rayas).forEach(([lado, x, y, raya, costo], k) => {
          const b = caja(x, y, r.ancho, r.alto);
          if (b.izq < area.izq || b.der > area.der || b.arriba < area.arriba || b.abajo > area.abajo) return;
          const guia = lado === 'arriba' ? caja(c.x - 2, b.abajo, 4, raya) : lado === 'abajo' ? caja(c.x - 2, b.arriba - raya, 4, raya) : caja(lado === 'derecha' ? b.izq - raya : b.der, y + r.alto / 2 - 2, raya, 4);
          const total = costo + (k === r.lugar ? -40 : 0) + puestas.reduce((s, q) => s + (tapa(b, q) && 2 * SUCIO) + tapa(guia, q) * 8, 0) + cuerpos.reduce((s, [id, q]) => s + (id === r.id ? 0 : tapa(b, q)), 0);
          if (!mejor || total < mejor.total) mejor = {lado, b, k, raya, guia, total};
        });
        // Si ni el mejor lugar queda limpio, se guarda: sigue en la lista, y sale al acercarse o al señalarla
        const fuera = !mejor || (mejor.total > SUCIO && importa(r) < 100);
        r.nodo.classList.toggle('rotulo--fuera', fuera);
        if (fuera) { r.lugar = -1; continue; }
        r.lugar = mejor.k; puestas.push(mejor.b, mejor.guia);
        if (r.nodo.dataset.lado !== mejor.lado) r.nodo.dataset.lado = mejor.lado;
        r.nodo.style.transform = `translate(${mejor.b.izq.toFixed(1)}px, ${mejor.b.arriba.toFixed(1)}px)`;
        r.nodo.style.setProperty('--punta', `${(c.x - mejor.b.izq).toFixed(1)}px`);
        r.nodo.style.setProperty('--raya', `${(mejor.raya + (/arriba|abajo/.test(mejor.lado) ? c.radio * .7 : 0)).toFixed(1)}px`);
      }
    }
  };
}
