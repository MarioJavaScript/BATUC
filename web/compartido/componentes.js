/*
 * BATUC · Comportamiento de los componentes. Sin dependencias.
 * Viene de SunCity 2.0.0 (compartido/componentes.js), recortado a lo que se usa y como módulo.
 */
import {crear, icono} from './piezas.js';

const quienAbrio = new WeakMap();
/** Abre una hoja (<dialog>). `modal`: tapa lo demás y atrapa el foco, como en celular; si no, queda como panel al lado.
    Escape la cierra en los dos casos, y al cerrarse el foco vuelve a quien la abrió, si no estaba ya en otra parte de la página. */
export function abrir(hoja, {quien = document.activeElement, modal = true} = {}) {
  quienAbrio.set(hoja, quien);
  if (hoja.open) return;
  if (!('lista' in hoja.dataset)) {
    hoja.dataset.lista = '';
    hoja.addEventListener('close', () => { const q = quienAbrio.get(hoja), suelto = document.activeElement === document.body || hoja.contains(document.activeElement); if (!hoja.open && suelto && q?.isConnected) q.focus(); });
    // Con la hoja modal, un clic que cae en el propio <dialog> es un clic en el velo
    hoja.addEventListener('click', e => { if (e.target.closest('[data-cierra]') || (e.target === hoja && hoja.matches(':modal'))) hoja.close(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !e.defaultPrevented && hoja.open && !hoja.matches(':modal')) hoja.close(); });
  }
  if (modal) hoja.showModal(); else hoja.show();
}

/** Un botón que espera: conserva su lugar y su nombre, y no responde hasta que termine. */
export function cargando(boton, si) {
  for (const a of ['aria-busy', 'aria-disabled']) if (si) boton.setAttribute(a, 'true'); else boton.removeAttribute(a);
}
document.addEventListener('click', e => {
  if (e.target.closest('.sc-boton[aria-disabled="true"]')) { e.preventDefault(); e.stopImmediatePropagation(); }
}, true);

/** Un aviso listo para poner. `tono`: amarillo, rojo o nada; `acciones`: botones ya hechos. */
export function crearAviso({titulo, texto, tono, dibujo = tono ? 'alerta' : 'info', grande = false, acciones = []}) {
  const aviso = crear('div', `sc-aviso${tono ? ` sc-aviso--${tono}` : ''}${grande ? ' sc-aviso--grande' : ''}`);
  aviso.setAttribute('role', tono === 'rojo' ? 'alert' : 'status');
  aviso.append(icono(dibujo));
  if (titulo) aviso.append(crear('p', 'sc-aviso__titulo', titulo));
  if (texto) aviso.append(crear('p', 'sc-aviso__texto', texto));
  if (acciones.length) { const fila = crear('div', 'sc-aviso__acciones'); fila.append(...acciones); aviso.append(fila); }
  return aviso;
}
