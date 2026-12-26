/* La lista de presas por cuenca. Es la vía principal para quien no usa el mapa: dice y abre lo mismo. */
import {$, cifra, crear, enlace, icono} from './compartido/piezas.js';
import {movimiento, sentido} from './frases.js';

const oculto = texto => crear('span', 'sc-solo-lector', texto);
const tipico = v => v == null ? '' : ` Lo típico es ${cifra(v)}%.`;
const callado = texto => { const n = crear('span', '', texto); n.setAttribute('aria-hidden', 'true'); return n; };

/** La barra de una presa: su `nivel` y lo `usual`, en porcentaje. Con más de 100% sale del contorno, hasta donde alcanza el lugar reservado. */
export function barra({nivel, usual}, clase = '') {
  const nodo = crear('span', `nivel ${clase}`);
  nodo.setAttribute('aria-hidden', 'true');
  nivelar(nodo, {nivel, usual});
  return nodo;
}
function nivelar(nodo, v) {
  nodo.classList.toggle('nivel--sin-dato', !v);
  nodo.style.setProperty('--lleno', v ? v.nivel : 0);
  if (v?.usual != null) nodo.style.setProperty('--usual', v.usual); else nodo.style.removeProperty('--usual');
}

export function crearLista({alSenalar}) {
  const filas = new Map();

  function fila(p) {
    const {lectura: l, cambios: {semana}, normal} = p, de = semana && sentido(semana.volumen);
    const nivel = barra({nivel: l.porcentaje, usual: normal?.mediana}), pct = crear('strong', 'presa-pct', `${cifra(l.porcentaje)}%`);
    // Lo que se ve es corto; lo que se oye es la frase completa
    const cambio = crear('span', 'presa-cambio', de && icono(de), callado(semana ? de ? cifra(Math.abs(semana.volumen)) : 'casi igual' : 'sin dato'));
    const edad = l.aviso === 'al_dia' ? null : crear('small', 'presa-edad', icono('reloj'), `hace ${l.dias} días`);
    if (edad) edad.dataset.aviso = l.aviso;
    const deHoy = `.${tipico(normal?.mediana)} ${semana ? `En 7 días ${movimiento(semana.volumen).toLowerCase()}` : 'No hay lectura de hace 7 días'}`, voz = oculto(deHoy);
    const a = enlace(`#presa=${p.clave}`, 'presa', crear('span', 'presa-nombre', p.nombre, edad), nivel, pct, cambio, voz);
    a.addEventListener('pointerenter', () => alSenalar(p.clave)); a.addEventListener('pointerleave', () => alSenalar(null));
    a.addEventListener('focus', () => alSenalar(p.clave)); a.addEventListener('blur', () => alSenalar(null));
    filas.set(p.clave, {a, nivel, pct, voz, deHoy});
    return crear('li', '', a);
  }

  return {
    pintar({presas, cuencas}) {
      filas.clear();
      $('lista').replaceChildren(...cuencas.map(c => {
        const suyas = presas.filter(p => p.cuenca === c.nombre);
        const titulo = crear('h3', 'cuenca', enlace(`#cuenca=${encodeURIComponent(c.nombre)}`, '', `Cuenca del río ${c.nombre} `, crear('strong', '', `${cifra(c.porcentaje)}%`)));
        return crear('section', '', titulo, crear('ul', 'presas', ...suyas.map(fila)));
      }));
    },
    /** La lista como estaba en una fecha. valores(id) → {nivel, usual} o null. Lo que se oye cambia igual que lo que se ve: en otra
        fecha dice lo típico de entonces y calla el cambio de 7 días, que es de hoy. */
    poner(valores, esHoy = false) {
      for (const [id, f] of filas) {
        const v = valores(id);
        nivelar(f.nivel, v); f.pct.textContent = v ? `${cifra(v.nivel)}%` : 'sin dato';
        f.voz.textContent = esHoy ? f.deHoy : `.${tipico(v?.usual)}`;
      }
    },
    encima(id) { for (const [clave, f] of filas) f.a.classList.toggle('presa--encima', clave === id); }
  };
}
