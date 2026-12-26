/*
 * La línea del tiempo: lleva el mapa y la lista a cualquier semana desde 1991. El porcentaje de cada fecha viene de /serie y lo
 * típico lo calcula el núcleo, igual que en el servidor. Las series se bajan la primera vez que alguien la usa.
 */
import {$, crear, fecha, quieto} from './compartido/piezas.js';
import {pedirUnaVez} from './datos.js';
import {aDia, deDia, prepararSerie} from './nucleo.js';

const INICIO = aDia('1991-01-02'), SEMANA = 7, DURA = 48000;   // recorre toda la historia en 48 segundos
const corta = {day: 'numeric', month: 'short', year: 'numeric'};
const VIEJA = 7;   // la tolerancia de todo el método (D29): con más días que estos entre la lectura y la fecha, no hay dato

/** `alMostrar(valores, dia)` recibe id → {nivel, usual} en porcentaje, o null; `alVolver()`, cuando se regresa a hoy; `alFijar(iso)`, la fecha en que se quedó. */
export function crearTiempo({presas, hoy, alMostrar, alVolver, alFijar, alFallar}) {
  const control = $('tiempo'), reproducir = $('reproducir'), nota = $('tiempo-nota'), original = nota.textContent;
  const fin = aDia(hoy), ultima = Math.ceil((fin - INICIO) / SEMANA);
  let series = null, corre = 0;
  Object.assign(control, {max: ultima, value: ultima, disabled: false}); reproducir.disabled = false;
  control.setAttribute('aria-valuetext', 'Hoy');
  $('tiempo-anios').replaceChildren(...[1991, 2000, 2010, 2020].map(a => { const n = crear('span', '', String(a)); n.style.left = `${Math.max(0, aDia(`${a}-01-01`) - INICIO) / (fin - INICIO) * 100}%`; return n; }));

  const cargar = () => series ??= Promise.all(presas.map(async ({clave}) => {
    const serie = await pedirUnaVez(`presas/${clave}/serie`);
    return [clave, {dias: serie.lecturas.map(l => aDia(l.fecha)), niveles: serie.lecturas.map(l => l.porcentaje), nucleo: await prepararSerie(serie)}];
  })).then(pares => new Map(pares)).catch(error => { series = null; throw error; });

  /* La última lectura hasta ese día, si no es más vieja que lo permitido */
  function en({dias, niveles, nucleo}, dia) {
    let a = 0, b = dias.length;
    while (a < b) { const m = (a + b) >> 1; if (dias[m] <= dia) a = m + 1; else b = m; }
    if (!a || dia - dias[a - 1] > VIEJA) return null;
    const nivel = niveles[a - 1];
    return {nivel, usual: nucleo.normal(dia, nivel)?.mediana};
  }
  function pintar(listas, k) {
    control.value = k;
    if (k >= ultima) { control.setAttribute('aria-valuetext', 'Hoy'); $('tiempo-fecha').textContent = 'Hoy'; $('volver').hidden = true; alVolver(); return; }
    const dia = INICIO + k * SEMANA, texto = fecha(deDia(dia)), valores = new Map([...listas].map(([id, s]) => [id, en(s, dia)]));
    control.setAttribute('aria-valuetext', texto); $('tiempo-fecha').textContent = fecha(deDia(dia), corta); $('volver').hidden = false;
    alMostrar(id => valores.get(id), deDia(dia));
  }
  async function preparar() {
    nota.textContent = 'Trayendo las lecturas de cada presa…';
    try { const listas = await cargar(); nota.textContent = original; return listas; }
    catch (error) { nota.textContent = 'No pudimos traerlas. Intenta de nuevo'; alFallar(error); return null; }
  }
  function parar() { if (corre) { cancelAnimationFrame(corre); corre = 0; marcar(false); } }
  function detener() {
    if (!corre) return;
    parar(); alFijar(Number(control.value) >= ultima ? null : deDia(INICIO + control.value * SEMANA));
  }
  function marcar(si) {
    reproducir.setAttribute('aria-pressed', si); reproducir.setAttribute('aria-label', si ? 'Pausar' : 'Reproducir desde 1991');
    reproducir.querySelector('use').setAttribute('href', `/compartido/iconos.svg#${si ? 'pausa' : 'reproducir'}`);
  }
  async function correr() {
    marcar(true); corre = -1;
    const listas = await preparar();
    if (!listas || corre !== -1) { if (!listas) { corre = 0; marcar(false); } return; }
    const desde = Number(control.value) >= ultima ? 0 : Number(control.value), t0 = performance.now(), paso = quieto ? 13 : 1;   // con menos movimiento, de tres en tres meses
    let antes = -1;
    const cuadro = ahora => {
      const k = Math.min(ultima, desde + Math.floor((ahora - t0) / DURA * ultima / paso) * paso);
      if (k !== antes) { antes = k; pintar(listas, k); }
      if (k >= ultima) detener(); else corre = requestAnimationFrame(cuadro);
    };
    corre = requestAnimationFrame(cuadro);
  }

  reproducir.addEventListener('click', () => { if (corre) detener(); else correr(); });
  control.addEventListener('input', async () => { const k = Number(control.value); parar(); const listas = await preparar(); if (listas && k === Number(control.value)) pintar(listas, k); });
  control.addEventListener('change', () => alFijar(Number(control.value) >= ultima ? null : deDia(INICIO + control.value * SEMANA)));
  $('volver').addEventListener('click', () => { reproducir.focus(); if (corre) detener(); pintar(new Map(), ultima); alFijar(null); });

  return {
    /** Va a una fecha; sin fecha, regresa a hoy. */
    async ir(iso) {
      const k = iso ? Math.min(ultima, Math.max(0, Math.round((aDia(iso) - INICIO) / SEMANA))) : ultima;
      parar();
      if (k === Number(control.value)) return;
      const listas = k < ultima ? await preparar() : new Map();
      if (listas) pintar(listas, k);
    }
  };
}
