"""Busca lecturas de la base en sus archivos originales, sin usar los lectores de la ingesta."""

import csv
import gzip
import json
import os
import random
import sqlite3
from datetime import date
from pathlib import Path

import pdfplumber
import pytest
from python_calamine import CalamineWorkbook

DATOS = Path(os.environ.get("BATUC_DATOS") or Path(__file__).parents[2] / "datos")
SEMILLA = 2026


def esta(ruta, fuente, clave, fecha, volumen, capacidad):
    if fuente not in ("sonora", "ocno"):  # texto: comprimido o, en copias anteriores, como llegó
        cuerpo = ruta.read_bytes()
        cuerpo = gzip.decompress(cuerpo) if ruta.suffix == ".gz" else cuerpo
    if fuente == "sonora":
        for fila in CalamineWorkbook.from_path(ruta).get_sheet_by_index(0).to_python():
            dia = fila[1].strftime("%Y/%m/%d") if isinstance(fila[1], date) else fila[1]
            if fila[0] == clave and dia == fecha.replace("-", "/"):
                return float(fila[2]) == volumen
    elif fuente == "sina":
        filas = csv.reader(cuerpo.decode("utf-8").splitlines())
        return any(f[:2] == [clave, fecha] and float(f[2]) == volumen for f in filas if f[0] == clave)
    elif fuente == "sinagua":
        return any(
            p["c"] == clave and p["fecha"] == fecha and abs(p["act"] - volumen) <= 0.05
            for p in json.loads(cuerpo)
        )
    elif fuente == "sinagua_pct":
        return any(
            f == fecha and abs(pct * capacidad / 100 - volumen) < 0.001
            for f, pct in json.loads(cuerpo)
            if pct is not None
        )
    elif fuente == "sih":
        renglones = cuerpo.decode("latin-1").splitlines()
        encabezado = next(r for r in renglones if r.startswith("Estacion,")).split(",")
        volumen_en = encabezado.index("VolumenAlm(Mm3)")  # no todas las presas traen el mismo orden
        return any(f[:2] == [clave, fecha] and float(f[volumen_en]) == volumen for f in csv.reader(renglones))
    elif fuente == "ocno":
        with pdfplumber.open(ruta) as pdf:
            textos = pdf.pages[0].extract_text(x_tolerance=1.5).replace(",", "").split()
        return any(t.replace(".", "", 1).isdigit() and float(t) == volumen for t in textos)
    return False


def test_diez_lecturas_al_azar_estan_en_su_original():
    if not (DATOS / "batuc.db").is_file():
        pytest.skip(f"no existe {DATOS / 'batuc.db'}: corre primero `python -m ingesta`")
    db = sqlite3.connect(f"file:{(DATOS / 'batuc.db').as_posix()}?mode=ro", uri=True)
    lecturas = db.execute(
        "SELECT d.archivo, l.fuente, l.clave, l.fecha, l.volumen, p.capacidad FROM lecturas l"
        " JOIN descargas d ON d.id = l.descarga JOIN presas p USING (clave)"
        " ORDER BY l.clave, l.fecha, l.fuente"
    ).fetchall()
    db.close()
    print(f"semilla {SEMILLA}")
    for archivo, *lectura in random.Random(SEMILLA).sample(lecturas, 10):
        print(archivo, *lectura[:4])
        assert esta(DATOS / archivo, *lectura), (archivo, lectura)
