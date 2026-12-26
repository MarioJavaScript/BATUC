/*
 * La portada del celular: una fotografía del terreno y, encima, las columnas dibujadas en SVG con los datos de ahora. Habla el
 * mismo idioma que el mapa en vivo (escenario.js) y recibe las mismas órdenes, sin bajar MapLibre.
 */
import {apartar, aUnidades, MUNDO} from './compartido/lugar.js';
import {$, svg} from './compartido/piezas.js';
import {crearRotulos} from './compartido/vista.js';

const ALTO = 62, ANCHO = .62, MAYOR = 22, MENOR = 6;                                                    // medidas de celular: el mapa las achica igual
const INCLINA = 46 * Math.PI / 180, ALARGA = Math.sin(INCLINA), APLASTA = Math.cos(INCLINA);

/** El radio de cada columna crece con la raíz de la capacidad, para que las grandes no borren a las chicas. Lo usa también el mapa. */
export function radiosDe(presas) {
  const mayor = Math.max(...presas.map(p => p.capacidad));
  return presas.map(p => Math.max(MENOR, MAYOR * Math.sqrt(p.capacidad / mayor)));
}

/** Un cilindro: agua, lo que falta y lo típico. Devuelve cómo ponerlo en un nivel. */
function columna(grupo, x, y, r) {
  const ry = r * APLASTA, poner = (etiqueta, clase) => { const n = svg(etiqueta, {class: clase}); grupo.append(n); return n; };
  const vidrio = poner('path', 'col-vidrio'), agua = poner('path', 'col-agua'), espejo = poner('ellipse', 'col-espejo');
  const borde = poner('ellipse', 'col-borde'), tipico = poner('ellipse', 'col-tipico');
  const aro = (n, z, mas = 0) => { for (const [k, v] of Object.entries({cx: x, cy: (y - z * ALTO * ALARGA).toFixed(2), rx: r + mas, ry: ry + mas * APLASTA})) n.setAttribute(k, v); };
  const muro = (de, a) => { const [b, t] = [de, a].map(z => (y - z * ALTO * ALARGA).toFixed(2)); return `M${x - r} ${b}V${t}A${r} ${ry} 0 0 1 ${x + r} ${t}V${b}A${r} ${ry} 0 0 1 ${x - r} ${b}Z`; };
  aro(borde, 1);
  return v => {
    const nivel = (v?.nivel ?? 0) / 100;
    grupo.classList.toggle('col--sin-dato', !v);
    agua.setAttribute('d', nivel > 0 ? muro(0, nivel) : '');
    vidrio.setAttribute('d', nivel < 1 ? muro(nivel, 1) : '');
    aro(espejo, nivel); espejo.toggleAttribute('hidden', !nivel);
    tipico.toggleAttribute('hidden', v?.usual == null);
    if (v?.usual != null) aro(tipico, v.usual / 100, 3.5);
  };
}

export function crearPostal({tomas, presas, alElegir}) {
  const lienzo = $('columnas'), caja = lienzo.parentElement, columnas = new Map();
  const tableta = matchMedia('(min-width: 600px)');   // preguntar innerWidth obligaría a acomodar toda la página
  let toma = null, valores = () => null, ancho = 0, turno = 0;
  // Las píldoras se miden y se colocan una vez por cuadro, cuando la página ya está acomodada
  const acomodar = () => { cancelAnimationFrame(turno); turno = requestAnimationFrame(() => { ancho = caja.clientWidth; rotulos.colocar(); }); };

  const rotulos = crearRotulos($('rotulos'), presas.map(p => ({id: p.clave, prioridad: p.capacidad / 1e4, alElegir, alEncima: () => {}})), {
    cajaDe: id => { const c = columnas.get(id), k = ancho / toma.ancho; return {x: c.x * k, arriba: (c.y - Math.max(1, (valores(id)?.nivel ?? 0) / 100) * ALTO * ALARGA) * k, abajo: c.y * k, radio: c.r * k}; },
    libre: () => ({izq: 6, arriba: 58, der: ancho - 6, abajo: ancho * toma.alto / toma.ancho - 70, ocupado: []}), rayas: [9]
  });

  /* Dibuja las columnas para la fotografía que toca: una en celular, otra más ancha en tableta */
  function armar() {
    const nueva = tomas[tableta.matches ? 1 : 0];
    if (toma === nueva) return;
    toma = nueva; lienzo.replaceChildren(); lienzo.setAttribute('viewBox', `0 0 ${toma.ancho} ${toma.alto}`);
    const h = toma.homografia, lugares = presas.map(p => {
      const [x, y] = aUnidades(p.longitud, p.latitud).map(v => v / MUNDO), w = h[6] * x + h[7] * y + h[8];
      return [(h[0] * x + h[1] * y + h[2]) / w * toma.ancho, (h[3] * x + h[4] * y + h[5]) / w * toma.alto];
    });
    const radios = radiosDe(presas).map(r => r * ANCHO), xs = apartar(lugares.map(l => l[0]), lugares.map(l => l[1]), radios, ALTO);
    // De atrás hacia adelante: la de adelante tapa
    for (const k of presas.map((_, k) => k).sort((a, b) => lugares[a][1] - lugares[b][1])) {
      const grupo = svg('g'), [x0, y] = lugares[k], x = Number(xs[k].toFixed(2)), r = Number(radios[k].toFixed(2));
      if (Math.abs(x - x0) > r) grupo.append(svg('path', {class: 'col-guia', d: `M${x0} ${y}H${x}`}));
      grupo.addEventListener('click', () => alElegir(presas[k].clave));
      lienzo.append(grupo);
      columnas.set(presas[k].clave, {x, y, r, poner: columna(grupo, x, Number(y.toFixed(2)), r)});
    }
  }
  function pintar() { armar(); for (const [id, c] of columnas) c.poner(valores(id)); acomodar(); }
  addEventListener('resize', pintar);
  armar();

  return {
    poner(nuevos, textos) { valores = nuevos; rotulos.escribir(textos); pintar(); },
    enfocar({presa = null} = {}) { rotulos.elegir(presa); acomodar(); },
    /** El mapa en vivo la releva. */
    retirar() { removeEventListener('resize', pintar); cancelAnimationFrame(turno); rotulos.quitar(); }
  };
}
