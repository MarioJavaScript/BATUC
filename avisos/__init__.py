"""Alertas y reporte semanal. Aquí no se calcula: todo número llega de la API."""

import os
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()  # noqa: SIM905


class SinServidor(Exception):
    pass


def leer_env(ruta=RAIZ / ".env"):
    """Lee NOMBRE=valor; lo que ya define el sistema manda."""
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
            nombre, hay, valor = linea.partition("=")
            if hay and not nombre.strip().startswith("#"):
                os.environ.setdefault(nombre.strip(), valor.strip().strip("\"'"))


def carpeta_datos():
    return Path(os.environ.get("BATUC_DATOS") or "datos")


def conectar(transporte=None):
    """Devuelve una función que pide una ruta de la API y entrega su JSON."""
    base = os.environ.get("BATUC_API") or "http://127.0.0.1:8080"
    cliente = httpx.Client(base_url=base, timeout=30, transport=transporte)

    def pedir(ruta):
        try:
            respuesta = cliente.get(ruta)
            respuesta.raise_for_status()
            return respuesta.json()
        except (httpx.HTTPError, ValueError) as error:
            raise SinServidor(
                f"El servidor en {base} no dio los datos ({ruta}). "
                "Arráncalo con: cargo run --release -p servidor"
            ) from error

    return pedir


def fecha(iso):
    dia = date.fromisoformat(iso)
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def numero(valor, decimales=1):
    return f"{valor:,.{decimales}f}"


def volumen(valor):
    """Millones de m³; con un decimal si son pocos."""
    return numero(valor, 1 if abs(valor) < 100 else 0)
