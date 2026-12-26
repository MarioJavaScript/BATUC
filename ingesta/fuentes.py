"""Un lector por formato: recibe los bytes del original y devuelve lecturas."""

import csv
import gzip
import io
import json
import re
from datetime import date, datetime, timedelta
from typing import NamedTuple
from urllib.parse import unquote, urljoin

import pandas as pd
import pdfplumber

from .limpieza import volumen_sinagua

MIERCOLES = 2
FIN_DEL_SINA = "2025-04-23"
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
BOLETIN = {
    "LÁZARO": "LCDSO",
    "PLUTARCO": "PECSO",
    "ÁLVARO": "AOBSO",
    "BICENTENARIO": "BICSO",
    "ADOLFO": "ARCSO",
    "ING.": "PMOSO",
    "ABELARDO": "ARLSO",
    "CUAUHTEMOC": "CHTSO",
    "IGNACIO": "IRASO",
}


class Lectura(NamedTuple):
    clave: str
    fecha: str
    volumen: float
    motivo: str | None = None  # si lo hay, la lectura se aparta


def leer_sonora(contenido, claves):
    tabla = pd.read_excel(io.BytesIO(contenido), engine="calamine", header=None)
    for clave, fecha, volumen in tabla.iloc[:, :3].itertuples(index=False):
        if clave not in claves or pd.isna(volumen) or str(volumen).strip() in ("", "-"):
            continue
        dia = fecha if isinstance(fecha, date) else datetime.strptime(fecha.strip(), "%Y/%m/%d")
        if dia.weekday() == MIERCOLES:
            yield Lectura(clave, f"{dia:%Y-%m-%d}", float(str(volumen).replace(",", "")))


def leer_sina(contenido, claves):
    texto = gzip.decompress(contenido).decode("utf-8")
    for fila in csv.DictReader(io.StringIO(texto)):
        if fila["clave"] in claves and fila["almac"]:
            yield Lectura(fila["clave"], fila["fecha"], float(fila["almac"]))


def leer_sinagua(contenido, capacidades):
    for presa in json.loads(contenido):
        clave, volumen, porcentaje = presa["c"], presa.get("act"), presa.get("pct")
        if clave not in capacidades or volumen is None or porcentaje is None:
            continue
        centro = volumen_sinagua(volumen, porcentaje, capacidades[clave])
        if centro is None:
            motivo = f"el volumen publicado no corresponde al porcentaje publicado ({porcentaje}%)"
            yield Lectura(clave, presa["fecha"], volumen, motivo)
        else:
            yield Lectura(clave, presa["fecha"], round(centro, 3))


def leer_sinagua_pct(contenido, clave, capacidad):
    for fecha, porcentaje in json.loads(contenido):
        if fecha > FIN_DEL_SINA and porcentaje is not None:
            yield Lectura(clave, fecha, round(porcentaje * capacidad / 100, 3))


def leer_sih(contenido, clave):
    """Trae una ficha de la presa antes del encabezado y un renglón por día, con huecos."""
    renglones = contenido.decode("latin-1").splitlines()
    inicio = next((i for i, r in enumerate(renglones) if r.startswith("Estacion,")), None)
    columnas = [] if inicio is None else [c.strip() for c in renglones[inicio].split(",")]
    if "VolumenAlm(Mm3)" not in columnas:
        raise ValueError("el archivo del SIH no trae el encabezado esperado (Estacion, ... VolumenAlm(Mm3))")
    posicion = columnas.index("VolumenAlm(Mm3)")
    for fila in csv.reader(renglones[inicio + 1 :]):
        if len(fila) <= posicion or fila[0].strip() != clave:
            continue
        try:
            volumen = float(fila[posicion])
        except ValueError:
            continue  # hueco
        yield Lectura(clave, date.fromisoformat(fila[1].strip()).isoformat(), volumen)


def enlace_boletin(pagina, url):
    for enlace in re.findall(r'href="([^"]+)"', pagina.decode("utf-8", "replace")):
        if "boletin_ocno" in enlace.lower() and enlace.lower().endswith(".pdf"):
            return urljoin(url, enlace)
    raise ValueError("la página no enlaza ningún boletín")


def fecha_del_nombre(url):
    partes = re.search(r"(\d{1,2})_+([A-Za-z]{3})[A-Za-z]*_+(\d{4})\.pdf$", unquote(url))
    if not partes or partes[2].lower() not in MESES:
        return None
    return date(int(partes[3]), MESES.index(partes[2].lower()) + 1, int(partes[1])).isoformat()


def _fecha_impresa(palabras):
    for palabra in palabras:
        partes = re.fullmatch(r"(\d{1,2})-([a-z]{3})\.?-(\d{4})", palabra["text"].lower())
        if partes and partes[2] in MESES:
            return date(int(partes[3]), MESES.index(partes[2]) + 1, int(partes[1]))
    raise ValueError("el boletín no trae fecha")


def leer_boletin(contenido, capacidades, fechas_esperadas):
    """Tres lecturas por presa: hoy, ayer y el mismo día del año anterior."""
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        palabras = pdf.pages[0].extract_words(x_tolerance=1.5, y_tolerance=1.5)
        ancho = pdf.pages[0].width
    for palabra in palabras:
        palabra["text"] = palabra["text"].replace("\u2010", "-")  # guion tipográfico de varias ediciones
        palabra["medio"] = (palabra["top"] + palabra["bottom"]) / 2
    hoy = _fecha_impresa(palabras)
    if hoy.isoformat() not in fechas_esperadas:
        raise ValueError(f"la fecha impresa ({hoy}) no es la esperada")
    total = next((p["top"] for p in palabras if p["text"] == "TOTAL"), float("inf"))
    filas = {}
    for p in palabras:
        if p["text"] in BOLETIN and p["top"] < total and p["x0"] < 0.35 * ancho:
            filas.setdefault(BOLETIN[p["text"]], p["medio"])
    if len(filas) < 2:
        raise ValueError("no se encontró la tabla de presas")
    alturas = sorted(filas.values())
    media_fila = min(b - a for a, b in zip(alturas, alturas[1:], strict=False)) / 2
    hace_un_ano = hoy.replace(year=hoy.year - 1, day=28 if (hoy.month, hoy.day) == (2, 29) else hoy.day)
    fechas = (hace_un_ano, hoy - timedelta(days=1), hoy)
    for clave, altura in filas.items():
        fila = sorted((p for p in palabras if abs(p["medio"] - altura) < media_fila), key=lambda p: p["x0"])
        textos = [p["text"].replace(",", "") for p in fila]
        numeros = [float(t) for t in textos if re.fullmatch(r"-?\d+(\.\d+)?", t)]
        llenado = [float(t[:-1]) for t in textos if re.fullmatch(r"-?\d+(\.\d+)?%", t)]
        if len(numeros) < 8 or len(llenado) < 2:
            raise ValueError(f"renglón incompleto de {clave}")
        volumenes = numeros[5:8]
        cuadra = all(
            abs(v / capacidades[clave] * 100 - pct) <= 0.11
            for v, pct in ((volumenes[2], llenado[0]), (volumenes[0], llenado[1]))
        )
        motivo = None if cuadra else "el volumen y el porcentaje impresos en el boletín no cuadran"
        for fecha, volumen in zip(fechas, volumenes, strict=True):
            yield Lectura(clave, fecha.isoformat(), volumen, motivo)
