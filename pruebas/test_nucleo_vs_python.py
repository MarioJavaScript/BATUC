"""Los números de Rust contra un cálculo aparte hecho en pandas desde la base."""

import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd
import pytest
from conftest import BASE

TEXTOS = {
    "muy_por_debajo": "Muy por debajo de lo normal",
    "por_debajo": "Por debajo de lo normal",
    "dentro": "Dentro de lo normal",
    "por_encima": "Por encima de lo normal",
    "muy_por_encima": "Muy por encima de lo normal",
}
CUANTILES = {"p10": 0.10, "p25": 0.25, "mediana": 0.50, "p75": 0.75, "p90": 0.90}
DIA = pd.Timedelta(days=1)


def cargar():
    with closing(sqlite3.connect(f"file:{BASE.as_posix()}?mode=ro", uri=True)) as db:
        presas = pd.read_sql("SELECT * FROM presas", db, index_col="clave")
        lecturas = pd.read_sql(
            "SELECT clave, fecha, volumen, prioridad FROM lecturas JOIN fuentes USING (fuente)",
            db,
            parse_dates=["fecha"],
        )
    una = lecturas.sort_values(["clave", "fecha", "prioridad"]).drop_duplicates(["clave", "fecha"])
    return presas, {clave: g.set_index("fecha")["volumen"] for clave, g in una.groupby("clave")}


def cerca(serie, fecha, tolerancia):
    """(fecha, volumen) más cercano; `idxmin` se queda con el primero, o sea el anterior."""
    ventana = serie[fecha - tolerancia * DIA : fecha + tolerancia * DIA]
    if ventana.empty:
        return None
    elegida = pd.Series(np.abs((ventana.index - fecha).days), index=ventana.index).idxmin()
    return elegida, ventana[elegida]


def historia(series, capacidades, dia, hoy):
    """Porcentaje conjunto por año anterior a `hoy`, el día y mes de `dia`."""
    anios = {}
    for anio in range(1991, hoy.year):
        objetivo = dia - pd.DateOffset(years=dia.year - anio)
        hallados = [cerca(s[s.index < hoy], objetivo, 7) for s in series]
        if all(hallados):
            anios[anio] = 100 * sum(v for _, v in hallados) / sum(capacidades)
    return pd.Series(anios, dtype=float)


def normal(series, capacidades, fecha, nivel):
    anios = historia(series, capacidades, fecha, fecha)
    if len(anios) < 5:
        return None
    esperado = {nombre: anios.quantile(q) for nombre, q in CUANTILES.items()}
    if nivel < esperado["p10"]:
        clase = "muy_por_debajo"
    elif nivel < esperado["p25"]:
        clase = "por_debajo"
    elif nivel <= esperado["p75"]:
        clase = "dentro"
    else:
        clase = "por_encima" if nivel <= esperado["p90"] else "muy_por_encima"
    return esperado | {
        "anios": len(anios),
        "desde": anios.index[0],
        "con_menos": int((anios < nivel).sum()),
        "clase": clase,
        "texto": TEXTOS[clase],
    }


def cambios(serie, capacidad):
    fecha = serie.index[-1]
    plazos = {
        "semana": (fecha - 7 * DIA, 3),
        "mes": (fecha - 30 * DIA, 7),
        "anio": (fecha - pd.DateOffset(years=1), 7),
    }
    esperado = {}
    for nombre, (objetivo, tolerancia) in plazos.items():
        antes = cerca(serie, objetivo, tolerancia)
        esperado[nombre] = antes and {
            "fecha": f"{antes[0]:%Y-%m-%d}",
            "volumen": serie.iloc[-1] - antes[1],
            "puntos": 100 * (serie.iloc[-1] - antes[1]) / capacidad,
        }
    return esperado


def total(claves, presas, series):
    nueva = max(series[c].index[-1] for c in claves)
    dentro = [c for c in claves if (nueva - series[c].index[-1]).days <= 7]
    capacidad = presas.capacidad[dentro].sum()
    volumen = sum(series[c].iloc[-1] for c in dentro)
    semana = {c: cambios(series[c], presas.capacidad[c])["semana"] for c in dentro}
    semana = {c: v for c, v in semana.items() if v}
    diferencia = sum(v["volumen"] for v in semana.values())
    largas = [c for c in dentro if len(historia([series[c]], [presas.capacidad[c]], nueva, nueva)) >= 20]
    comparacion = None
    if largas:
        nivel = 100 * sum(series[c].iloc[-1] for c in largas) / presas.capacidad[largas].sum()
        comparacion = normal([series[c] for c in largas], presas.capacidad[largas], nueva, nivel)
        comparacion = comparacion and comparacion | {"porcentaje": nivel, "claves": largas}
    return {
        "volumen": volumen,
        "capacidad": capacidad,
        "porcentaje": 100 * volumen / capacidad,
        "claves": dentro,
        "fuera": [c for c in claves if c not in dentro],
        "fecha_mas_vieja": f"{min(series[c].index[-1] for c in dentro):%Y-%m-%d}",
        "fecha_mas_nueva": f"{nueva:%Y-%m-%d}",
        "semana": semana
        and {
            "volumen": diferencia,
            "puntos": 100 * diferencia / presas.capacidad[list(semana)].sum(),
            "claves": list(semana),
        },
        "normal": comparacion,
    }


def igual(rust, python, donde):
    """Misma forma y mismos valores, con 1e-9 de margen en los números."""
    if isinstance(python, dict):
        assert set(rust) == set(python), donde
        for llave, valor in python.items():
            igual(rust[llave], valor, f"{donde}.{llave}")
    elif isinstance(python, list):
        assert len(rust) == len(python), donde
        for i, (a, b) in enumerate(zip(rust, python, strict=True)):
            igual(a, b, f"{donde}[{i}]")
    elif isinstance(python, float):
        assert rust == pytest.approx(python, abs=1e-9, rel=0), donde
    else:
        assert rust == python, donde


@pytest.fixture(scope="module")
def cotejo(servidor):
    presas, series = cargar()
    with servidor(BASE.parent) as pedir:
        yield presas.sort_values("capacidad", ascending=False), series, pedir


def test_presas(cotejo):
    presas, series, pedir = cotejo
    resumenes = pedir("/api/presas")["presas"]
    assert [r["clave"] for r in resumenes] == list(presas.index)
    for resumen in resumenes:
        clave = resumen["clave"]
        serie, capacidad = series[clave], presas.capacidad[clave]
        nivel = 100 * serie.iloc[-1] / capacidad
        lectura = resumen["lectura"]
        assert lectura["fecha"] == f"{serie.index[-1]:%Y-%m-%d}", clave
        igual(lectura["volumen"], float(serie.iloc[-1]), clave)
        igual(lectura["porcentaje"], float(nivel), clave)
        if resumen["cambios"]["semana"]:
            del resumen["cambios"]["semana"]["rapido"]  # lo coteja test_proyeccion_vs_python
        igual(resumen["cambios"], cambios(serie, capacidad), f"{clave}.cambios")
        igual(resumen["normal"], normal([serie], [capacidad], serie.index[-1], nivel), f"{clave}.normal")


def test_banda(cotejo):
    presas, series, pedir = cotejo
    for clave, capacidad in presas.capacidad.items():
        serie = series[clave]
        ultima = serie.index[-1]
        esperada = []
        for semana in range(-52, 13):
            fecha = ultima + 7 * semana * DIA
            anios = historia([serie], [capacidad], fecha, ultima)
            if len(anios) >= 5:
                punto = {nombre: anios.quantile(q) for nombre, q in CUANTILES.items()}
                esperada.append({"fecha": f"{fecha:%Y-%m-%d}"} | punto)
        igual(pedir(f"/api/presas/{clave}")["banda"], esperada, f"{clave}.banda")


def test_totales(cotejo):
    presas, series, pedir = cotejo
    respuesta = pedir("/api/cuencas")
    igual(respuesta["estado"], total(list(presas.index), presas, series), "estado")
    cuencas = list(presas.cuenca.unique())
    assert [c["nombre"] for c in respuesta["cuencas"]] == cuencas
    for cuenca, rust in zip(cuencas, respuesta["cuencas"], strict=True):
        claves = list(presas.index[presas.cuenca == cuenca])
        igual(rust, {"nombre": cuenca} | total(claves, presas, series), cuenca)
