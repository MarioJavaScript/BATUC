/* El último reporte: su fecha, su descarga y sus páginas. */
import {$, crear, enlace, fecha, icono} from '/compartido/piezas.js';
import {abrir, cargando, crearAviso} from '/compartido/componentes.js';

// El reporte siempre trae lo mismo en el mismo orden (avisos/reporte.py): lo que se ve al pie y lo que se oye en lugar de la imagen
const PAGINAS = [
  ['Cuánta agua hay en cada presa y si es normal', 'Primera página: el agua que guardan juntas las presas de Sonora y una tabla con el volumen, el llenado, el cambio en 7 días y la comparación con lo normal de cada una.'],
  ['Qué cambió en la semana y qué puede pasar', 'Segunda página: las presas que más subieron y bajaron, el total de cada cuenca, el rango probable a 4 y 12 semanas, de dónde viene el agua de Hermosillo, lo que el reporte no dice y sus fuentes.']
];
const DIAS_DE_VIDA = 10;   // con más, se avisa que ya es viejo

/** El último reporte, o null si todavía no se hace ninguno. */
async function traer() {
  const respuesta = await fetch('/api/reporte').catch(() => { throw new Error('No pudimos conectar con BATUC. Revisa tu conexión y vuelve a intentarlo.'); });
  if (respuesta.status === 404) return null;
  if (!respuesta.ok) throw new Error('BATUC no pudo contestar. Intenta de nuevo en unos minutos.');
  return respuesta.json();
}

function pagina(direccion, i) {
  const [titulo, resumen] = PAGINAS[i] ?? ['', `Página ${i + 1} del reporte`], imagen = crear('img');
  Object.assign(imagen, {src: direccion, alt: resumen, width: 1200, height: 1553});
  const a = enlace(direccion, '', imagen, crear('span', 'hoja-ver', icono('mas'), 'Ver completa'));
  a.addEventListener('click', evento => {
    if (evento.ctrlKey || evento.metaKey || evento.shiftKey) return;
    evento.preventDefault();
    $('t-completa').textContent = `Página ${i + 1}`;
    $('completa-hoja').replaceChildren(imagen.cloneNode());
    abrir($('completa'), {quien: a});
  });
  return crear('figure', 'hoja', a, crear('figcaption', '', crear('strong', '', `Página ${i + 1}. `), titulo));
}

/** `dias` viene en null cuando la fecha del reporte falta o no se entiende: se dice que no se sabe, en vez de adivinar. */
function pintar({fecha: dia, hora, dias, pdf, paginas}) {
  const boton = enlace(pdf, 'sc-boton sc-boton--primario', icono('descargar'), 'Descargar el PDF');
  boton.download = '';
  const lecturas = dias == null ? 'No sabemos de cuándo son sus lecturas.' : `Con lecturas hasta el ${fecha(dia)}.`;
  $('bajar').replaceChildren(
    dias > DIAS_DE_VIDA ? crearAviso({tono: 'amarillo', dibujo: 'reloj', titulo: `Este reporte trae datos de hace ${dias} días`, texto: `Sus lecturas llegan al ${fecha(dia)}. El nivel de hoy puede ser otro.`,
      acciones: [enlace('/', 'sc-boton sc-boton--secundario sc-boton--compacto', 'Ver los datos de hoy')]}) : '',
    boton, crear('p', '', `${lecturas} Se hizo el ${fecha(hora.slice(0, 10))} a las ${hora.slice(11, 16)}.`)
  );
  $('hojas').replaceChildren(...paginas.map(pagina));
}

function pintarVacio() {
  $('bajar').replaceChildren(crear('div', 'sc-vacio',
    crear('p', 'sc-vacio__titulo', 'Todavía no se ha hecho ningún reporte'),
    crear('p', '', 'Cuando esté listo vas a poder verlo aquí y descargarlo. La primera página dice cuánta agua hay en cada presa y si es normal; la segunda, qué cambió en la semana y qué puede pasar.'),
    crear('p', 'nota', 'Si tú instalaste BATUC, se hace con ', crear('code', '', 'python -m avisos reporte'), '.')
  ));
  $('hojas').replaceChildren();
}

function pintarFalla({message}) {
  const boton = Object.assign(crear('button', 'sc-boton sc-boton--secundario sc-boton--compacto', icono('reintentar'), 'Reintentar'), {type: 'button'});
  boton.addEventListener('click', async () => { cargando(boton, true); await empezar(); $('bajar').querySelector('a, button')?.focus(); });
  $('bajar').replaceChildren(crearAviso({tono: 'rojo', dibujo: 'error', titulo: 'No pudimos traer el reporte', texto: message, acciones: [boton]}));
  $('hojas').replaceChildren();
}

async function empezar() {
  let reporte, falla;
  try { reporte = await traer(); } catch (error) { falla = error; }
  if (falla) pintarFalla(falla); else if (reporte) pintar(reporte); else pintarVacio();
  $('bajar').removeAttribute('aria-busy');
}
empezar();
