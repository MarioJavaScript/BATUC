"""Pide archivos sin prisa, guarda el original antes de leerlo y anota cada petición."""

import gzip
import hashlib
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

import httpx

AGENTE = "BATUC/0.1 (tablero independiente de presas)"
HERMOSILLO = timezone(timedelta(hours=-7))
PAUSA = 1.0
ESPERAS = (1, 2, 4, 8)
INTENTOS = len(ESPERAS) + 1
BUENAS = ("ok", "sin cambios")
COMPRIMIDOS = (".csv", ".json", ".html")  # se guardan como `nombre.csv.gz`


class Fallo(Exception):
    """Lo que impidió usar un archivo, tal como queda en la tabla de descargas."""


class Original(NamedTuple):
    id: int
    contenido: bytes


def leer(ruta, nombre):
    """El contenido tal como llegó, esté comprimida la copia o no."""
    cuerpo = ruta.read_bytes()
    comprimida = ruta.suffix == ".gz" and not nombre.endswith(".gz")
    return gzip.decompress(cuerpo) if comprimida else cuerpo


class Descargas:
    def __init__(self, db, datos, red=True, transporte=None, reloj=time.monotonic, dormir=time.sleep):
        self.db, self.datos, self.red = db, Path(datos), red
        self.reloj, self.dormir, self.ultima = reloj, dormir, None
        self.cliente = httpx.Client(
            headers={"User-Agent": AGENTE},
            follow_redirects=True,
            timeout=60,
            transport=transporte,
            event_hooks={"request": [self._pausar]},
        )

    def _pausar(self, _peticion):
        if self.ultima is not None and (falta := self.ultima + PAUSA - self.reloj()) > 0:
            self.dormir(falta)
        self.ultima = self.reloj()

    def obtener(self, fuente, url, nombre, una_vez=False, intentos=INTENTOS):
        """Con `una_vez` o sin red se usa la copia guardada; si no, se pide."""
        if una_vez or not self.red:
            guardado = self._guardado(fuente, url, nombre)
            if guardado:
                return self._reusar(fuente, url, guardado, nombre)
            if not self.red:
                raise Fallo("error: no hay copia guardada")
        for intento in range(intentos):
            if intento:
                self.dormir(ESPERAS[intento - 1])
            try:
                respuesta = self.cliente.get(url)
            except httpx.HTTPError as error:
                motivo = f"error: {type(error).__name__}"
                self._anotar(fuente, url, motivo)
                if isinstance(error, httpx.TransportError):
                    continue
                break
            codigo, cuerpo = respuesta.status_code, respuesta.content
            es_html = cuerpo.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"<")
            if codigo == 403:
                motivo = "bloqueada (403)"
            elif respuesta.is_error:
                motivo = f"error: HTTP {codigo}"
            elif es_html and not nombre.endswith(".html"):
                motivo = "bloqueada (HTML en lugar del archivo)"
            else:
                return self._guardar(fuente, url, nombre, codigo, cuerpo)
            self._anotar(fuente, url, motivo, codigo, cuerpo)
            if codigo < 500:
                break
        raise Fallo(motivo)

    def _anotar(self, fuente, url, resultado, http=None, cuerpo=None, archivo=None, hora=None):
        return self.db.execute(
            "INSERT INTO descargas (fuente, url, hora, http, bytes, huella, archivo, resultado)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                fuente,
                url,
                (hora or datetime.now(HERMOSILLO)).isoformat(timespec="seconds"),
                http,
                None if cuerpo is None else len(cuerpo),
                None if cuerpo is None else hashlib.sha256(cuerpo).hexdigest(),
                archivo,
                resultado,
            ),
        ).lastrowid

    def _guardar(self, fuente, url, nombre, http, cuerpo):
        huella = hashlib.sha256(cuerpo).hexdigest()
        previo = self.db.execute(
            "SELECT archivo FROM descargas WHERE url = ? AND huella = ? AND archivo IS NOT NULL",
            (url, huella),
        ).fetchone()
        if previo and (self.datos / previo[0]).is_file():
            archivo, resultado = previo[0], "sin cambios"
        else:
            hoy = f"{datetime.now(HERMOSILLO):%Y-%m-%d}"
            ruta = self.datos / "originales" / fuente / hoy / nombre
            comprimir = ruta.suffix in COMPRIMIDOS
            gz = ".gz" if comprimir else ""
            if (copia := ruta.with_name(nombre + gz)).is_file() and leer(copia, nombre) != cuerpo:
                copia = ruta.with_name(f"{ruta.stem}~{huella[:8]}{ruta.suffix}{gz}")
            ruta = copia
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(gzip.compress(cuerpo, mtime=0) if comprimir else cuerpo)
            archivo, resultado = ruta.relative_to(self.datos).as_posix(), "ok"
        return Original(self._anotar(fuente, url, resultado, http, cuerpo, archivo), cuerpo)

    def _guardado(self, fuente, url, nombre):
        """El último original bueno de esa dirección, según la base o, si no está, según el disco."""
        for (archivo,) in self.db.execute(
            "SELECT archivo FROM descargas WHERE url = ? AND resultado IN (?, ?) ORDER BY id DESC",
            (url, *BUENAS),
        ):
            if archivo and (self.datos / archivo).is_file():
                return self.datos / archivo
        base, extension = Path(nombre).stem, Path(nombre).suffix
        patron = re.compile(rf"{re.escape(base)}(~\w+)?{re.escape(extension)}(\.gz)?")
        copias = [r for r in (self.datos / "originales" / fuente).glob("*/*") if patron.fullmatch(r.name)]
        return max(copias, key=lambda r: (r.parent.name, r.stat().st_mtime), default=None)

    def _reusar(self, fuente, url, ruta, nombre):
        archivo, cuerpo = ruta.relative_to(self.datos).as_posix(), leer(ruta, nombre)
        fila = self.db.execute(
            "SELECT id FROM descargas WHERE archivo = ? ORDER BY id DESC", (archivo,)
        ).fetchone()
        if fila:
            return Original(fila[0], cuerpo)
        hora = datetime.fromtimestamp(ruta.stat().st_mtime, HERMOSILLO)
        return Original(self._anotar(fuente, url, "ok", None, cuerpo, archivo, hora), cuerpo)
