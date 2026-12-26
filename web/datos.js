/* La API de BATUC. Si algo falla, el error ya trae qué decirle a la gente. */

/** Pide una ruta. `vacio` en el error distingue «todavía no hay datos» de «no contesta». */
export async function pedir(ruta) {
  let respuesta;
  try { respuesta = await fetch(`/api/${ruta}`); } catch { throw new Error('No pudimos conectar con BATUC. Revisa tu conexión y vuelve a intentarlo.'); }
  const cuerpo = await respuesta.json().catch(() => null);
  if (respuesta.ok && cuerpo) return cuerpo;
  throw Object.assign(new Error(cuerpo?.error ?? 'BATUC no pudo contestar. Intenta de nuevo en unos minutos.'), {vacio: respuesta.status === 503});
}

const guardadas = new Map();
/** Lo mismo, una sola vez por visita: para las series, que pesan. Si falla, la siguiente vez se vuelve a pedir. */
export function pedirUnaVez(ruta) {
  if (!guardadas.has(ruta)) guardadas.set(ruta, pedir(ruta).catch(error => { guardadas.delete(ruta); throw error; }));
  return guardadas.get(ruta);
}
