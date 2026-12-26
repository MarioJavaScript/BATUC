"""La base SQLite: el contrato con el servidor."""

import csv
import sqlite3
from itertools import groupby
from pathlib import Path

from .descarga import Fallo
from .limpieza import dudosas, imposible

CATALOGO = Path(__file__).parent / "catalogo"
ESQUEMA = """
CREATE TABLE IF NOT EXISTS presas (clave TEXT PRIMARY KEY, nombre TEXT NOT NULL,
  nombre_oficial TEXT NOT NULL, municipio TEXT NOT NULL, rio TEXT NOT NULL, cuenca TEXT NOT NULL,
  usos TEXT NOT NULL, capacidad REAL NOT NULL, capacidad_maxima REAL NOT NULL, latitud REAL NOT NULL,
  longitud REAL NOT NULL, inicio INTEGER, fuente_ficha TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fuentes (fuente TEXT PRIMARY KEY, prioridad INTEGER NOT NULL,
  nombre TEXT NOT NULL, url TEXT NOT NULL, reconstruida INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS usuarios (usuario TEXT NOT NULL, nombre TEXT NOT NULL, tipo TEXT NOT NULL,
  origen TEXT NOT NULL, presa TEXT REFERENCES presas, parte TEXT NOT NULL, nota TEXT, quien TEXT NOT NULL,
  fecha TEXT NOT NULL, url TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS descargas (id INTEGER PRIMARY KEY, fuente TEXT NOT NULL REFERENCES fuentes,
  url TEXT NOT NULL, hora TEXT NOT NULL, http INTEGER, bytes INTEGER, huella TEXT, archivo TEXT,
  resultado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lecturas (clave TEXT NOT NULL REFERENCES presas, fecha TEXT NOT NULL,
  fuente TEXT NOT NULL REFERENCES fuentes, volumen REAL NOT NULL,
  descarga INTEGER NOT NULL REFERENCES descargas, dudosa INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (clave, fecha, fuente)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS apartadas (clave TEXT NOT NULL, fecha TEXT NOT NULL, fuente TEXT NOT NULL,
  volumen REAL NOT NULL, motivo TEXT NOT NULL, PRIMARY KEY (clave, fecha, fuente)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS cotejo (clave TEXT NOT NULL, fecha TEXT NOT NULL, usada TEXT NOT NULL,
  volumen_usado REAL NOT NULL, otra TEXT NOT NULL, volumen_otra REAL NOT NULL,
  PRIMARY KEY (clave, fecha, usada, otra)) WITHOUT ROWID;
CREATE VIEW IF NOT EXISTS serie AS
  SELECT l.clave, l.fecha, l.volumen, l.fuente, l.dudosa, MIN(f.prioridad) AS prioridad
  FROM lecturas l JOIN fuentes f USING (fuente) GROUP BY l.clave, l.fecha;
"""


def abrir(ruta):
    db = sqlite3.connect(ruta, isolation_level=None)
    db.executescript(ESQUEMA)
    return db


def cargar_catalogo(db, carpeta=CATALOGO):
    for tabla in ("presas", "fuentes", "usuarios"):
        with open(carpeta / f"{tabla}.csv", encoding="utf-8-sig", newline="") as archivo:
            filas = csv.DictReader(archivo)
            columnas = filas.fieldnames
            db.execute(f"DELETE FROM {tabla}")
            db.executemany(
                f"INSERT INTO {tabla} ({', '.join(columnas)}) VALUES ({', '.join('?' * len(columnas))})",
                [[fila[c] or None for c in columnas] for fila in filas],
            )


def guardar(db, fuente, descarga, lecturas, vigente=False):
    """Guarda las lecturas de un original; las que no se pueden creer van a `apartadas`.

    Con `vigente`, un archivo que llega más atrasado que lo ya guardado no se usa.
    """
    lecturas = list(lecturas)
    if not lecturas:
        raise Fallo("error: el archivo no trae lecturas")
    if vigente:
        claves = sorted({x.clave for x in lecturas})
        guardada = db.execute(
            f"SELECT MAX(fecha) FROM lecturas WHERE fuente = ? AND clave IN ({', '.join('?' * len(claves))})",
            (fuente, *claves),
        ).fetchone()[0]
        if guardada and max(x.fecha for x in lecturas) < guardada:
            raise Fallo("más vieja que lo guardado")
    maximas = dict(db.execute("SELECT clave, capacidad_maxima FROM presas"))
    for x in lecturas:
        llave = (x.clave, x.fecha, fuente)
        motivo = x.motivo or imposible(x.volumen, maximas[x.clave])
        if motivo:
            db.execute("INSERT OR REPLACE INTO apartadas VALUES (?, ?, ?, ?, ?)", (*llave, x.volumen, motivo))
            continue
        db.execute("DELETE FROM apartadas WHERE clave = ? AND fecha = ? AND fuente = ?", llave)
        db.execute(
            "INSERT INTO lecturas (clave, fecha, fuente, volumen, descarga) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT (clave, fecha, fuente) DO UPDATE SET volumen = excluded.volumen,"
            " descarga = excluded.descarga WHERE volumen <> excluded.volumen",
            (*llave, x.volumen, descarga),
        )
    return len(lecturas)


def recalcular(db):
    """Vuelve a marcar las lecturas dudosas (D6) y a cotejar las fuentes entre sí (D7)."""
    db.execute("UPDATE lecturas SET dudosa = 0")
    capacidades = dict(db.execute("SELECT clave, capacidad FROM presas"))
    serie = db.execute("SELECT clave, fecha, fuente, volumen FROM serie ORDER BY clave, fecha").fetchall()
    for clave, grupo in groupby(serie, key=lambda fila: fila[0]):
        filas = list(grupo)
        for i in dudosas([f[3] for f in filas], capacidades[clave]):
            db.execute(
                "UPDATE lecturas SET dudosa = 1 WHERE clave = ? AND fecha = ? AND fuente = ?", filas[i][:3]
            )
    db.execute("DELETE FROM cotejo")
    db.execute(
        "INSERT INTO cotejo SELECT s.clave, s.fecha, s.fuente, s.volumen, l.fuente, l.volumen"
        " FROM serie s JOIN lecturas l USING (clave, fecha) JOIN presas p USING (clave)"
        " WHERE l.fuente <> s.fuente AND ABS(l.volumen - s.volumen) > 0.01 * p.capacidad"
    )
