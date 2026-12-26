"""`python -m ingesta.respaldo` copia las bases; `... restaurar AAAA-MM-DD` regresa una copia."""

import os
import re
import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from .descarga import HERMOSILLO

BASES = ("batuc.db", "avisos.db")
GUARDAR = 14
USO = "Uso: python -m ingesta.respaldo [restaurar AAAA-MM-DD]"


class Problema(Exception):
    """Lo que impidió respaldar o restaurar, dicho para quien lo corre."""


def _lectura(ruta):
    return closing(sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True))


def sana(ruta):
    try:
        with _lectura(ruta) as db:
            return db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    except sqlite3.DatabaseError:
        return False


def copiar(origen, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    with _lectura(origen) as de, closing(sqlite3.connect(destino)) as a:
        de.backup(a)


def respaldar(datos, hoy):
    if not (datos / BASES[0]).is_file():
        raise Problema(f"No hay nada que respaldar: falta {datos / BASES[0]}.")
    carpeta = datos / "respaldos" / hoy.isoformat()
    for nombre in BASES:
        if not (datos / nombre).is_file():
            continue
        # Se copia aparte para que una copia mala no pise una buena del mismo día.
        nueva = carpeta / f"{nombre}.nueva"
        try:
            copiar(datos / nombre, nueva)
            buena = sana(nueva)
        except sqlite3.DatabaseError:
            buena = False
        if not buena:
            nueva.unlink(missing_ok=True)
            if not any(carpeta.iterdir()):
                carpeta.rmdir()
            raise Problema(f"La copia de {nombre} salió dañada y se descartó. Revisa la base original.")
        nueva.replace(carpeta / nombre)
    anteriores = sorted(c for c in carpeta.parent.iterdir() if re.fullmatch(r"\d{4}-\d\d-\d\d", c.name))
    for vieja in anteriores[:-GUARDAR]:
        shutil.rmtree(vieja)
    return carpeta


def restaurar(datos, fecha):
    carpeta = datos / "respaldos" / fecha.isoformat()
    copias = [carpeta / nombre for nombre in BASES if (carpeta / nombre).is_file()]
    if carpeta / BASES[0] not in copias:
        raise Problema(f"No hay un respaldo del {fecha} en {carpeta.parent}.")
    if danadas := [c.name for c in copias if not sana(c)]:
        raise Problema(f"El respaldo del {fecha} está dañado ({', '.join(danadas)}). No se cambió nada.")
    antes = carpeta.parent / f"antes-de-restaurar-{datetime.now(HERMOSILLO):%Y-%m-%d-%H%M%S}"
    antes.mkdir(exist_ok=True)
    for nombre in BASES:
        if (actual := datos / nombre).is_file():
            try:
                copiar(actual, antes / nombre)
            except sqlite3.DatabaseError:  # dañada: se guarda tal cual está
                shutil.copy2(actual, antes / nombre)
    for copia in copias:
        destino = datos / copia.name
        if not sana(destino):  # SQLite no puede escribir encima de un archivo dañado
            destino.unlink(missing_ok=True)
        copiar(copia, destino)
    return antes


def main(argumentos=None):
    sys.stdout.reconfigure(encoding="utf-8")
    datos = Path(os.environ.get("BATUC_DATOS") or Path(__file__).parents[1] / "datos")
    try:
        match sys.argv[1:] if argumentos is None else argumentos:
            case []:
                carpeta = respaldar(datos, datetime.now(HERMOSILLO).date())
                print(f"Respaldo hecho y comprobado en {carpeta}")
            case ["restaurar", texto]:
                antes = restaurar(datos, date.fromisoformat(texto))
                print(f"Se restauró el respaldo del {texto}. Lo que había quedó en {antes}")
            case _:
                raise Problema(USO)
    except ValueError:
        print(f"La fecha se escribe como AAAA-MM-DD. {USO}")
        return 1
    except (Problema, OSError, sqlite3.Error) as error:
        print(error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
