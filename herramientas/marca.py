"""Genera los íconos de BATUC a partir del trazo de web/marca/logo.svg.

    python herramientas/marca.py

Escribe en web/marca/ icono.svg (pestaña del navegador) e icono-180, 192 y 512.png. Necesita Edge, por
medio de playwright. En los grandes el dibujo va dentro de la zona segura, porque cada teléfono recorta el
ícono a su manera; en el de pestaña llena el cuadro, para que se lea a 16 px.
"""

import re
from pathlib import Path

from playwright.sync_api import sync_playwright

MARCA = Path(__file__).resolve().parents[1] / "web" / "marca"
TRAZO = re.search(r' d="([^"]+)"', (MARCA / "logo.svg").read_text(encoding="utf-8"))[1]


def icono(escala, baja, radio=0):
    """Fondo --pizarra-900. La misma línea pasa de --luna, la torre, a --agua-500, el agua."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
  <defs><linearGradient id="linea" gradientUnits="userSpaceOnUse" x1="0" y1="15.4" x2="0" y2="18.4">
    <stop stop-color="#f2f6f8"/><stop offset="1" stop-color="#3ba0dc"/>
  </linearGradient></defs>
  <rect width="24" height="24" rx="{radio}" fill="#0b1218"/>
  <path transform="translate(12 12) scale({escala}) translate(-12 {baja - 12})" d="{TRAZO}" fill="none"
    stroke="url(#linea)" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def main():
    (MARCA / "icono.svg").write_text(icono(1, 1.5, radio=4), encoding="utf-8", newline="\n")
    hoja = "<style>body{margin:0}svg{display:block;width:100vw}</style>" + icono(0.7, 0.8)
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="msedge")
        for lado in (180, 192, 512):
            pagina = navegador.new_page(viewport={"width": lado, "height": lado})
            pagina.set_content(hoja)
            pagina.screenshot(path=MARCA / f"icono-{lado}.png")
        navegador.close()


if __name__ == "__main__":
    main()
