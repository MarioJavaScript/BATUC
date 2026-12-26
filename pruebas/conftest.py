"""Lo que comparten las pruebas: el servidor ya compilado contra una base dada, y un navegador real."""

import os
import socket
import sqlite3
import subprocess
import time
from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path

import httpx
import pytest

RAIZ = Path(__file__).parents[1]
BASE = RAIZ / "datos" / "batuc.db"
BINARIO = RAIZ / "target" / "release" / ("servidor.exe" if os.name == "nt" else "servidor")

# Lo que se sale de la pantalla o queda cortado, sin contar el mapa ni lo que solo oye un lector de pantalla
MAL_ACOMODADO = """() => {
  const nombre = e => `${e.tagName.toLowerCase()}#${e.id}.${e.className.baseVal ?? e.className}`;
  const oculto = '.sc-solo-lector, .rotulos, #mapa, .sc-saltar';
  const cajas = [...document.querySelectorAll('body *')]
    .filter(e => e.checkVisibility({visibilityProperty: true}) && !e.closest(oculto));
  const fuera = cajas.filter(e => {
    const c = e.getBoundingClientRect();
    return c.width && (c.right > innerWidth + 1 || c.left < -1);
  });
  const cortado = cajas.filter(e => {
    const estilo = getComputedStyle(e), corta = eje => /hidden|clip/.test(estilo[`overflow${eje}`]);
    const aLoAncho = corta('X') && e.scrollWidth > e.clientWidth + 1;
    const aLoAlto = corta('Y') && e.scrollHeight > e.clientHeight + 1;
    return (aLoAncho || aLoAlto) && e.clientWidth > 1 && e.textContent.trim();
  });
  const pagina = document.documentElement.scrollWidth > innerWidth ? ['la página'] : [];
  return [...pagina, ...fuera.map(nombre), ...cortado.map(nombre)];
}"""


@contextmanager
def _servidor(datos, **variables):
    with socket.socket() as libre:
        libre.bind(("127.0.0.1", 0))
        puerto = libre.getsockname()[1]
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("BATUC_")}
    entorno |= {"BATUC_DATOS": str(datos), "BATUC_PUERTO": str(puerto), **variables}
    proceso = subprocess.Popen([BINARIO], cwd=RAIZ, env=entorno, stdout=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{puerto}", timeout=30) as cliente:
            for _ in range(100):
                try:
                    cliente.get("/api/ciudades")
                    break
                except httpx.ConnectError:
                    time.sleep(0.1)

            def pedir(ruta):
                return cliente.get(ruta).raise_for_status().json()

            pedir.url = str(cliente.base_url)
            yield pedir
    finally:
        proceso.terminate()
        proceso.wait(timeout=10)


@pytest.fixture(scope="session")
def servidor():
    """`with servidor(carpeta) as pedir:` da una función que pide una ruta y devuelve su JSON. La dirección
    del servidor queda en `pedir.url`."""
    for falta, que in ((BINARIO, "compila con cargo build --release"), (BASE, "corre python -m ingesta")):
        if not falta.is_file():
            pytest.skip(f"Falta {falta.relative_to(RAIZ)}: {que}")
    return _servidor


@pytest.fixture(scope="session")
def ultima(servidor):
    """La fecha de la lectura más nueva: con ese «hoy», la prueba da lo mismo cualquier día."""
    with closing(sqlite3.connect(BASE)) as base:
        return date.fromisoformat(base.execute("SELECT MAX(fecha) FROM lecturas").fetchone()[0])


@pytest.fixture(scope="session")
def sitio(servidor, ultima):
    with servidor(BASE.parent, BATUC_HOY=ultima.isoformat()) as pedir:
        yield pedir


@pytest.fixture(scope="session")
def navegador():
    playwright = pytest.importorskip("playwright.sync_api", reason="Falta playwright")
    with playwright.sync_playwright() as p:
        try:
            edge = p.chromium.launch(channel="msedge")
        except playwright.Error as error:
            pytest.skip(f"Falta Edge: {error.message.splitlines()[0]}")
        yield edge
        edge.close()


@pytest.fixture
def abrir(navegador):
    """abrir(url, tamaño) da la página, y en `avisos` lo que se haya quejado la consola. `antes(pagina)` corre
    antes de cargarla."""
    abiertas = []

    def _abrir(url, tamano=(1440, 900), antes=None):
        pagina = navegador.new_page(viewport=dict(zip(("width", "height"), tamano, strict=True)))
        abiertas.append(pagina)
        pagina.avisos = []
        pagina.on("console", lambda m: m.type in ("error", "warning") and pagina.avisos.append(m.text))
        pagina.on("pageerror", lambda e: pagina.avisos.append(str(e)))
        if antes:
            antes(pagina)
        pagina.goto(url)
        return pagina

    yield _abrir
    for pagina in abiertas:
        pagina.close()
