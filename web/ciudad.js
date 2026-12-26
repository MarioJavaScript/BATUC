/* De dónde viene tu agua: las fuentes de una ciudad, un distrito de riego o un pueblo, con quién lo dijo y cómo están hoy. */
import {crearAviso} from './compartido/componentes.js';
import {$, cifra, crear, enlace, fecha, icono} from './compartido/piezas.js';
import {pedir, pedirUnaVez} from './datos.js';
import {barraNormal, dicho, noCoinciden} from './expediente.js';
import {avisoDeEdad, comparacion, movimiento} from './frases.js';

const TIPOS = {ciudad: 'Ciudades', riego: 'Distritos de riego', pueblos: 'Pueblos'};

function comoEsta(p) {
  if (!p) return crear('div', 'fuente-hoy', crear('p', 'chico', 'BATUC no tiene datos de cómo están los pozos.'));
  const {lectura: l, normal, cambios: {semana}} = p, edad = avisoDeEdad(l);
  return crear('div', 'fuente-hoy', edad && crearAviso({...edad, grande: false}),
    crear('p', '', crear('strong', '', `${p.nombre}: ${cifra(l.volumen)} millones de m³`), `, el ${cifra(l.porcentaje)}% de lo que le cabe, según la lectura del ${fecha(l.fecha)}. ${normal ? `${comparacion({porcentaje: l.porcentaje, normal})}.` : ''}`),
    normal && barraNormal(l.porcentaje, normal), semana && crear('p', '', `${movimiento(semana.volumen)} en 7 días.`), enlace(`#presa=${p.clave}`, 'sc-boton sc-boton--secundario sc-boton--compacto', `Ver ${p.nombre}`));
}

export async function crearCiudad({alElegir}) {
  const campo = $('ciudad-lista'), lugares = await pedirUnaVez('ciudades');
  campo.replaceChildren(...Object.entries(TIPOS).map(([tipo, nombre]) => { const g = crear('optgroup', '', ...lugares.filter(l => l.tipo === tipo).map(l => Object.assign(crear('option', '', l.nombre), {value: l.id}))); g.label = nombre; return g; }));
  campo.addEventListener('change', () => alElegir(campo.value));
  campo.disabled = false;
  let turno = 0;
  return {
    lugares,
    /** Muestra un lugar; sin id, el primero de la lista. */
    async mostrar(id = lugares[0].id) {
      const mio = ++turno, donde = $('ciudad-fuentes');
      campo.value = id;
      donde.setAttribute('aria-busy', 'true');
      try {
        const {fuentes} = await pedir(`ciudades/${encodeURIComponent(id)}`);
        if (mio !== turno) return;
        donde.replaceChildren(...fuentes.map(({origen, presa, dichos}) => crear('article', 'fuente',
          crear('div', '', crear('h3', '', icono('agua'), presa && !origen.includes(presa.nombre) ? `${presa.nombre}, ${origen.toLowerCase().replace('yaqui', 'Yaqui')}` : origen), crear('ul', 'dichos', ...dichos.map(dicho)), noCoinciden(dichos)),
          comoEsta(presa))));
      } catch (error) {
        if (mio !== turno) return;
        const otra = Object.assign(crear('button', 'sc-boton sc-boton--secundario sc-boton--compacto', icono('reintentar'), 'Reintentar'), {type: 'button', onclick: () => this.mostrar(id)});
        donde.replaceChildren(crearAviso({tono: 'rojo', dibujo: 'error', titulo: 'No pudimos traer las fuentes de este lugar', texto: error.message, acciones: [otra]}));
      } finally { if (mio === turno) donde.removeAttribute('aria-busy'); }
    }
  };
}
