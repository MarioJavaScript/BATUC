/*
 * BATUC · Motor de la escena: columnas de agua sobre el mapa (capa WebGL2 propia de MapLibre, sin dependencias).
 * Viene de SunCity 2.0.0 (compartido/escena.js), recortado a una sola clase de pieza: la columna.
 *
 *   alto       el mismo para todas: es el 100% de la capacidad de cada presa
 *   lleno      agua, hasta el nivel de la fecha. Si la presa pasa de 100%, sube por encima del contorno
 *   vidrio     lo que falta para llenarse
 *   anillo     lo típico de la fecha
 *   punteado   sin dato: solo el contorno, sin agua y sin anillo
 *
 * Las medidas van en píxeles, para que una columna se lea igual a cualquier distancia. De lejos, dos presas vecinas se
 * encimarían: se separan hacia los lados lo justo, con una guía hasta su lugar real, y al acercarse vuelven a él.
 *
 *   const escena = crearEscena({columnas: [{id, lon, lat, radio}], alto: 110, tonos, alPintar});
 *   mapa.addLayer(escena.capa);
 *   escena.poner(id => ({nivel: 35.9, usual: 66.1}), {dura: 900});     // porcentajes de la capacidad; null es sin dato
 */

import {apartar, aUnidades, MUNDO} from './lugar.js';

const LADOS = 40;   // caras de cada cilindro

/* ── Sombreadores ──────────────────────────────────────────────── */

const COMUN = `#version 300 es
precision highp float;
uniform mat4 uMatriz;
uniform sampler2D uDatos;    // por columna. Fila 0: x, y, radio en píxeles, realce; fila 1: nivel, usual, sin dato; fila 2: lugar real
uniform vec2 uVista;         // hacia dónde mira la cámara, sobre el suelo
uniform float uPx;           // píxeles por unidad
uniform float uAlto;         // unidades que mide una columna
vec4 dato(float k, int fila) { return texelFetch(uDatos, ivec2(int(k + .5), fila), 0); }
`;
const VERTICE_CARA = `${COMUN}
in vec4 aCara;               // punto del círculo, columna, 0 abajo o 1 arriba
in vec2 aClase;              // 0 agua o 1 vidrio; 0 muro o 1 tapa
out vec2 vPunto; out float vAltura; out float vRealce; out float vSinDato;
flat out vec2 vClase;
void main() {
  vec4 a = dato(aCara.z, 0), b = dato(aCara.z, 1);
  bool agua = aClase.x < .5;
  float z = agua ? b.x * aCara.w : mix(min(b.x, 1.), 1., aCara.w);
  vPunto = aCara.xy; vAltura = aCara.w; vRealce = a.w; vSinDato = b.z; vClase = aClase;
  gl_Position = uMatriz * vec4(a.xy + aCara.xy * a.z / uPx, z * uAlto, 1.);
  if ((agua && b.x <= 0.) || (!agua && b.x >= 1.)) gl_Position = vec4(2., 2., 2., 1.);
}`;
const FRAGMENTO_CARA = `#version 300 es
precision highp float;
in vec2 vPunto; in float vAltura; in float vRealce; in float vSinDato;
flat in vec2 vClase;
uniform vec2 uVista;
uniform vec3 uAgua, uClara, uFalta, uLuna;
out vec4 color;
void main() {
  vec3 c; float a, orilla = dot(vPunto, vPunto);
  if (vClase.x < .5) {
    // El agua es sólida: la luz le llega por la izquierda y se apaga hacia el fondo. La superficie brilla más en la orilla
    float luz = .74 + .30 * dot(vPunto, normalize(vec2(-uVista.y, uVista.x) * -.8 - uVista * .6));
    c = vClase.y > .5 ? mix(uAgua, uClara, .30 + .45 * orilla) : uAgua * luz * mix(.50, 1.06, vAltura);
    a = .97;
  } else {
    // El vidrio casi no se ve de frente y se marca a los costados
    a = vClase.y > .5 ? .07 : mix(.05, .34, pow(1. - abs(dot(vPunto, uVista)), 2.5));
    c = mix(uFalta, uLuna, vSinDato);
    a *= mix(1., .45, vSinDato);
  }
  color = vec4(c * a, a) * vRealce;
}`;
const VERTICE_TRAZO = `${COMUN}
in vec2 aLado;               // extremo (0, 1) y lado (-1, 1)
in vec4 aTramo;              // los dos puntos del círculo
in vec3 aQuien;              // columna, clase y número de tramo
uniform vec2 uPantalla;
uniform float uGrosor;
uniform float uHalo;
flat out float vClase; flat out float vTramo;
out float vLado; out float vRealce; out float vSinDato;
void main() {
  vec4 a = dato(aQuien.x, 0), b = dato(aQuien.x, 1), real = dato(aQuien.x, 2);
  int clase = int(aQuien.y + .5);
  float radio = a.z / uPx, z1 = 0., grosor = uGrosor;
  vec2 p = aLado.x < .5 ? aTramo.xy : aTramo.zw, q1, q2;                // de aquí hacia allá va el trazo
  bool recta = clase == 2 || clase == 5;
  float z2;
  if (recta) {
    if (clase == 2) { q1 = q2 = a.xy + vec2(-uVista.y, uVista.x) * aTramo.x * radio; z1 = min(b.x, 1.); z2 = 1.; }   // costados de lo que falta
    else { q1 = real.xy; q2 = a.xy; z2 = 0.; }                          // guía al lugar real
  } else {
    if (clase == 0) z1 = b.x;                                           // orilla del agua
    if (clase == 1) z1 = 1.;                                            // borde: el 100%
    if (clase == 3) z1 = b.y;                                           // lo usual. La clase 4 es el pie
    radio += (clase == 3 ? 4.5 : .6) / uPx;                             // apenas afuera del muro, para que no lo tape; lo usual sobresale
    // La dirección es la tangente del círculo en ese punto, la misma para los dos tramos que se juntan ahí: no hay empalmes
    q1 = a.xy + p * radio; q2 = q1 + vec2(-p.y, p.x) * radio * .05; z2 = z1;
    grosor *= mix(1., clamp(a.z / 16., .45, 1.), uHalo);                // en las columnas angostas, el halo se modera
  }
  vec4 e1 = uMatriz * vec4(q1, z1 * uAlto, 1.), e2 = uMatriz * vec4(q2, z2 * uAlto, 1.), e = recta && aLado.x > .5 ? e2 : e1;
  vec2 dir = normalize((e2.xy / e2.w - e1.xy / e1.w) * uPantalla + vec2(1e-6, 0.));
  e.xy += vec2(-dir.y, dir.x) * aLado.y * grosor / uPantalla * e.w;
  e.z -= .00004 * e.w;                                                  // unos 2 px hacia la cámara
  vClase = aQuien.y; vTramo = aQuien.z; vLado = aLado.y; vRealce = a.w; vSinDato = b.z;
  bool oculto = (clase == 0 && b.x <= 0.) || (clase == 3 && b.y < 0.) || (clase == 5 && distance(real.xy, a.xy) < radio);
  gl_Position = oculto ? vec4(2., 2., 2., 1.) : e;
}`;
const FRAGMENTO_TRAZO = `#version 300 es
precision highp float;
flat in float vClase; flat in float vTramo;
in float vLado; in float vRealce; in float vSinDato;
uniform float uHalo;
uniform vec3 uClara, uFaltaClara, uLuna;
out vec4 color;
void main() {
  int clase = int(vClase + .5);
  if (vSinDato > .5 && clase == 1 && mod(vTramo, 4.) > 1.5) discard;    // sin dato: el borde va punteado
  vec3 c = clase == 0 ? uClara : clase < 3 ? mix(uFaltaClara, uLuna, vSinDato) : uLuna;
  float fuerza = (clase == 2 ? .55 : clase == 4 ? .22 : clase == 5 ? .5 : 1.) * mix(1., .62, vSinDato);
  float borde = 1. - abs(vLado), a = uHalo > .5 ? borde * borde * .20 : smoothstep(0., .6, borde) * .95;
  a *= fuerza * vRealce;
  color = vec4(c * a, uHalo > .5 ? a * .2 : a);
}`;

function programa(gl, v, f) {
  const p = gl.createProgram();
  for (const [tipo, codigo] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) {
    const s = gl.createShader(tipo);
    gl.shaderSource(s, codigo); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`Escena: ${gl.getShaderInfoLog(s)}`);
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`Escena: ${gl.getProgramInfoLog(p)}`);
  const u = {};
  for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
  return {p, u, a: n => gl.getAttribLocation(p, n)};
}

// Matrices 4×4 por columnas, en doble precisión
function multiplicar(a, b) {
  const r = new Float64Array(16);
  for (let c = 0; c < 4; c++) for (let f = 0; f < 4; f++) r[c * 4 + f] = a[f] * b[c * 4] + a[4 + f] * b[c * 4 + 1] + a[8 + f] * b[c * 4 + 2] + a[12 + f] * b[c * 4 + 3];
  return r;
}

/* ── Geometría: un cilindro de radio 1 por columna ─────────────── */

const punto = k => [Math.cos(k / LADOS * 2 * Math.PI), Math.sin(k / LADOS * 2 * Math.PI)];
function construir(cuantas) {
  const caras = [], trazos = [];
  for (const clase of [0, 1]) for (let c = 0; c < cuantas; c++) for (let k = 0; k < LADOS; k++) {
    const a = punto(k), b = punto(k + 1);
    for (const [p, z] of [[a, 0], [b, 0], [b, 1], [a, 0], [b, 1], [a, 1]]) caras.push(...p, c, z, clase, 0);
    for (const p of [[0, 0], a, b]) caras.push(...p, c, 1, clase, 1);
  }
  for (let c = 0; c < cuantas; c++) {
    for (const clase of [0, 1, 3, 4]) for (let k = 0; k < LADOS; k++) trazos.push(...punto(k), ...punto(k + 1), c, clase, k);
    trazos.push(-1, 0, -1, 0, c, 2, 0, 1, 0, 1, 0, c, 2, 0, 0, 0, 0, 0, c, 5, 0);
  }
  return {caras: new Float32Array(caras), trazos: new Float32Array(trazos)};
}

/* ── La capa ───────────────────────────────────────────────────── */

/** `radio` y `alto`, en píxeles. `tamano(zoom)` los agranda o achica juntos. `tonos`: {agua, clara, falta, faltaClara, luna}. */
export function crearEscena({columnas, alto, tonos, tamano = () => 1, quieto = false, alPintar = () => {}}) {
  const n = columnas.length, indice = new Map(columnas.map((c, k) => [c.id, k])), lugares = columnas.map(c => aUnidades(c.lon, c.lat));
  const origen = [0, 1].map(e => Math.floor(lugares.reduce((s, p) => s + p[e], 0) / n));   // cerca de ellas: la GPU no pierde precisión
  const reales = lugares.map(p => [p[0] - origen[0], p[1] - origen[1]]);
  const metas = columnas.map(() => ({nivel: 0, usual: -1})), estado = metas.map(m => ({...m, sinDato: true, realce: 1, metaRealce: 1}));
  const datos = new Float32Array(n * 4 * 3);
  let mapa = null, gl = null, caras, trazo, vCaras, vTrazo, textura, nCaras = 0, nTrazos = 0;
  let matriz = null, animacion = null, px = 1, escala = 1, vista = [0, 1], sitios = reales;

  const capa = {
    id: 'columnas', type: 'custom', renderingMode: '3d',
    onAdd(m, contexto) {
      mapa = m; gl = contexto;
      caras = programa(gl, VERTICE_CARA, FRAGMENTO_CARA);
      trazo = programa(gl, VERTICE_TRAZO, FRAGMENTO_TRAZO);
      const bufer = contenido => { gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, contenido, gl.STATIC_DRAW); };
      const attr = (prog, nombre, tam, paso, desde, div = 0) => {
        const l = prog.a(nombre);
        gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, tam, gl.FLOAT, false, paso * 4, desde * 4); gl.vertexAttribDivisor(l, div);
      };
      const forma = construir(n);
      nCaras = forma.caras.length / 6; nTrazos = forma.trazos.length / 7;
      vCaras = gl.createVertexArray(); gl.bindVertexArray(vCaras);
      bufer(forma.caras); attr(caras, 'aCara', 4, 6, 0); attr(caras, 'aClase', 2, 6, 4);
      vTrazo = gl.createVertexArray(); gl.bindVertexArray(vTrazo);
      bufer(new Float32Array([0, -1, 1, -1, 1, 1, 0, -1, 1, 1, 0, 1])); attr(trazo, 'aLado', 2, 2, 0);
      bufer(forma.trazos); attr(trazo, 'aTramo', 4, 7, 0, 1); attr(trazo, 'aQuien', 3, 7, 4, 1);
      gl.bindVertexArray(null);
      textura = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, textura);
      for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, k, gl.NEAREST);
      gl.bindTexture(gl.TEXTURE_2D, null);
    },
    onRemove() { mapa = null; },
    render(contexto, args) {
      // De unidades relativas al origen a mercator (0 a 1): traslación y escala en doble precisión
      const S = 1 / MUNDO, T = new Float64Array([S, 0, 0, 0, 0, S, 0, 0, 0, 0, S, 0, origen[0] * S, origen[1] * S, 0, 1]);
      matriz = multiplicar(args.defaultProjectionData.mainMatrix, T);
      const giro = mapa.getBearing() * Math.PI / 180;
      px = 512 * 2 ** mapa.getZoom() / MUNDO; escala = tamano(mapa.getZoom()); vista = [Math.sin(giro), -Math.cos(giro)];
      avanzar(); separar(); pintar(); alPintar();
    }
  };

  function avanzar() {
    let falta = false;
    if (animacion) {
      const t = Math.min(1, (performance.now() - animacion.inicio) / animacion.dura), s = 1 - (1 - t) ** 3;
      estado.forEach((e, k) => { for (const c of ['nivel', 'usual']) e[c] = animacion.desde[k][c] + (metas[k][c] - animacion.desde[k][c]) * s; });
      if (t < 1) falta = true; else animacion = null;
    }
    for (const e of estado) {
      const d = e.metaRealce - e.realce;
      if (Math.abs(d) > .004 && !quieto) { e.realce += d * .16; falta = true; } else e.realce = e.metaRealce;
    }
    if (falta) mapa.triggerRepaint();
  }

  function separar() {
    const [sx, sy] = [-vista[1], vista[0]], radios = columnas.map(c => c.radio * escala);
    const X = reales.map(p => (p[0] * sx + p[1] * sy) * px), Y = reales.map(p => (p[0] * vista[0] + p[1] * vista[1]) * px);
    const lejos = apartar(X, Y, radios, alto * escala * Math.tan(mapa.getPitch() * Math.PI / 180));
    sitios = reales.map((p, k) => [p[0] + (lejos[k] - X[k]) / px * sx, p[1] + (lejos[k] - X[k]) / px * sy]);
    estado.forEach((e, k) => {
      datos.set([...sitios[k], radios[k], e.realce], k * 4);
      datos.set([e.nivel, e.usual, e.sinDato ? 1 : 0, 0], (n + k) * 4);
      datos.set(reales[k], (2 * n + k) * 4);
    });
  }

  function pintar() {
    const lienzo = gl.canvas;
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, textura);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, n, 3, 0, gl.RGBA, gl.FLOAT, datos);
    const usar = ({p, u}) => {
      gl.useProgram(p); gl.uniformMatrix4fv(u.uMatriz, false, new Float32Array(matriz)); gl.uniform1i(u.uDatos, 0);
      gl.uniform2fv(u.uVista, vista); gl.uniform1f(u.uPx, px); gl.uniform1f(u.uAlto, alto * escala / px);
      for (const [nombre, tono] of [['uAgua', 'agua'], ['uClara', 'clara'], ['uFalta', 'falta'], ['uFaltaClara', 'faltaClara'], ['uLuna', 'luna']]) if (u[nombre]) gl.uniform3fv(u[nombre], tonos[tono]);
    };
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.disable(gl.STENCIL_TEST); gl.disable(gl.CULL_FACE);

    // Primero solo la profundidad del agua: así cada píxel pinta una sola cara y el orden no importa al girar. El vidrio va después
    usar(caras); gl.bindVertexArray(vCaras);
    gl.colorMask(false, false, false, false); gl.depthMask(true); gl.drawArrays(gl.TRIANGLES, 0, nCaras / 2);
    gl.colorMask(true, true, true, true); gl.depthMask(false); gl.drawArrays(gl.TRIANGLES, 0, nCaras);

    usar(trazo); gl.bindVertexArray(vTrazo);
    gl.uniform2f(trazo.u.uPantalla, lienzo.width / 2, lienzo.height / 2);
    const dpr = Math.min(2, lienzo.width / (lienzo.clientWidth || lienzo.width));
    for (const [halo, grosor] of [[1, 5], [0, 1]]) {
      gl.uniform1f(trazo.u.uHalo, halo); gl.uniform1f(trazo.u.uGrosor, grosor * dpr);
      gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, nTrazos);
    }
    gl.bindVertexArray(null); gl.depthMask(true); gl.bindTexture(gl.TEXTURE_2D, null);
  }

  // De unidades y altura (1 es el 100%) a píxeles de la pantalla. null si queda detrás de la cámara
  function proyectar(x, y, z) {
    if (!matriz) return null;
    const [a, b, w] = [0, 1, 3].map(f => matriz[f] * x + matriz[4 + f] * y + matriz[8 + f] * z * alto * escala / px + matriz[12 + f]);
    return w > 0 ? [(a / w + 1) / 2 * gl.canvas.clientWidth, (1 - b / w) / 2 * gl.canvas.clientHeight] : null;
  }
  /* La caja de una columna en la pantalla: centro, radio y de dónde a dónde llega. null si no se ve */
  function caja(k) {
    const [x, y] = sitios[k], r = columnas[k].radio * escala / px, pie = proyectar(x, y, 0), cima = proyectar(x, y, Math.max(1, estado[k].nivel));
    if (!pie || !cima) return null;
    const lado = proyectar(x - vista[1] * r, y + vista[0] * r, .5);
    return {x: (pie[0] + cima[0]) / 2, arriba: cima[1], abajo: pie[1], radio: Math.abs(lado[0] - (pie[0] + cima[0]) / 2)};
  }

  return {
    capa,
    /** Lleva cada columna a su valor. fn(id) → {nivel, usual} en porcentaje de la capacidad, o null si no hay dato. */
    poner(fn, {dura = 900} = {}) {
      animacion = {inicio: performance.now(), dura: (!quieto && dura) || 1, desde: estado.map(e => ({nivel: e.nivel, usual: e.usual}))};
      columnas.forEach((c, k) => {
        const v = fn(c.id), usual = v?.usual != null ? v.usual / 100 : -1;
        metas[k] = {nivel: v ? v.nivel / 100 : 0, usual};
        // El anillo aparece y se va en su sitio: solo se desliza cuando ya estaba
        if (usual < 0 || estado[k].usual < 0) animacion.desde[k].usual = usual;
        estado[k].sinDato = !v;
      });
      mapa?.triggerRepaint();
    },
    /** Deja encendidas estas columnas y apaga un poco las demás. Sin lista, todas se ven igual. */
    resaltar(ids, apagadas = .4) {
      estado.forEach((e, k) => { e.metaRealce = !ids || ids.includes(columnas[k].id) ? 1 : apagadas; });
      mapa?.triggerRepaint();
    },
    caja: id => caja(indice.get(id)),
    /** Qué columna está bajo un punto de la pantalla, o null. La de adelante gana. */
    tocar(x, y) {
      let mejor = null, abajo = -Infinity;
      columnas.forEach((c, k) => {
        const b = caja(k);
        if (b && Math.abs(x - b.x) <= b.radio + 6 && y >= b.arriba - b.radio && y <= b.abajo + b.radio && b.abajo > abajo) { mejor = c.id; abajo = b.abajo; }
      });
      return mejor;
    }
  };
}
