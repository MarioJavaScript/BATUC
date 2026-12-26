"""Fotografía el terreno para la portada del celular: la misma escena del mapa, sin columnas ni cifras.

    python herramientas/terreno.py

Escribe en web/escena/ terreno.webp, terreno-ancho.webp y terreno.json, que dice en qué punto de cada
fotografía cae un lugar: una homografía de Mercator (de 0 a 1) a fracciones de la imagen. Necesita Edge, con
playwright.
"""

import io
import json
import math
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ESCENA = Path(__file__).resolve().parents[1] / "web" / "escena"
TOMAS = [("terreno.webp", 390, 430), ("terreno-ancho.webp", 768, 560)]
ESQUINAS = [(-114, 32), (-109, 31), (-109, 27), (-113, 29)]  # cuatro lugares bastan para la homografía

PAGINA = """<!doctype html><html class="tema-agua"><meta charset="utf-8">
<link rel="stylesheet" href="/compartido/tokens.css"><link rel="stylesheet" href="/compartido/escena.css">
<link rel="stylesheet" href="/vendor/maplibre/maplibre-gl.css">
<style>body{margin:0;overflow:hidden}.toma{position:relative;width:100vw;height:100vh}</style>
<div class="toma"><div id="mapa" class="toma"></div><canvas id="resplandor" class="resplandor"></canvas></div>
<script src="/vendor/maplibre/maplibre-gl.js"></script><script type="module">
import {estilo, MARGEN_CELULAR, SONORA, VISTA} from '/escenario.js';
import {camara, crearResplandor} from '/compartido/vista.js';
const foto = await (await fetch('/escena/escena.json')).json();
const mapa = new maplibregl.Map({
  container: 'mapa', style: estilo(foto), center: [-111, 29], zoom: 5, ...VISTA, attributionControl: false,
  fadeDuration: 0, canvasContextAttributes: {antialias: true, preserveDrawingBuffer: true}
});
mapa.on('render', crearResplandor(mapa, document.getElementById('resplandor')));
const punto = lugar => { const p = mapa.project(lugar); return [p.x, p.y]; };
mapa.once('load', () => {
  mapa.jumpTo(camara(mapa, SONORA, VISTA, MARGEN_CELULAR, {techo: 30, max: 9.2}));
  mapa.once('idle', () => { window.enSuLugar = lugares => lugares.map(punto); });
});
</script>"""


def mercator(lon, lat):
    return (lon + 180) / 360, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2


def homografia(puntos):
    """Los nueve números que llevan cada lugar de ESQUINAS a su punto de la fotografía."""
    filas = []
    for (x, y), (u, v) in zip((mercator(*e) for e in ESQUINAS), puntos, strict=True):
        filas += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    h = np.linalg.svd(np.array(filas))[2][-1]
    return [float(f"{v:.10g}") for v in h / h[-1]]


def main():
    sitio = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=ESCENA.parent))
    sitio.RequestHandlerClass.func.log_message = lambda *_: None
    threading.Thread(target=sitio.serve_forever, daemon=True).start()
    raiz, tomas = f"http://127.0.0.1:{sitio.server_port}", []
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="msedge")
        for archivo, ancho, alto in TOMAS:
            pagina = navegador.new_page(viewport={"width": ancho, "height": alto}, device_scale_factor=2)
            pagina.route("**/captura", lambda ruta: ruta.fulfill(body=PAGINA, content_type="text/html"))
            pagina.goto(f"{raiz}/captura")
            pagina.wait_for_function("!!window.enSuLugar", timeout=60_000)
            pagina.wait_for_timeout(500)
            puntos = pagina.evaluate("lugares => enSuLugar(lugares)", ESQUINAS)
            toma = Image.open(io.BytesIO(pagina.screenshot())).convert("RGB")
            toma.save(ESCENA / archivo, "WEBP", quality=74, method=6)
            print(f"  {archivo}: {(ESCENA / archivo).stat().st_size / 1000:.0f} kB")
            lugar = homografia([(x / ancho, y / alto) for x, y in puntos])
            tomas.append({"archivo": archivo, "ancho": ancho, "alto": alto, "homografia": lugar})
        navegador.close()
    sitio.shutdown()
    (ESCENA / "terreno.json").write_text(json.dumps(tomas, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
