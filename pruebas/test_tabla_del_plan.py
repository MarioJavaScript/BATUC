"""La tabla de presas de docs/PLAN.md contra la API con las lecturas hasta el 22 y hasta el 23."""

import sqlite3
from contextlib import closing

from conftest import BASE, RAIZ

CORTES = ("2026-12-22", "2026-12-23")
COLUMNAS = ("volumen", "porcentaje", "mediana", "hace un año")
HOY = "2026-12-25"

# Celdas que no salen con ninguna de las dos copias, y por qué.
MIERCOLES = (
    "El plan comparó con la lectura semanal del miércoles 24 dic 2025; ahora hay lectura diaria del SIH "
    "y se usa la del mismo día del año anterior (D8 y D13)."
)
CONOCIDAS = {
    **{
        (presa, "hace un año"): MIERCOLES
        for presa in ("El Novillo", "Mocúzari", "La Angostura", "Punta de Agua", "Dique 10")
    },
    ("Dique 10", "mediana"): "Ahora hay historia desde 2014; el plan solo la tenía desde 2019.",
    ("La Angostura", "mediana"): (
        "El plan salió de los porcentajes de Sinagua, ya redondeados a un decimal: su mediana es 89.5 y se "
        "escribe 90%. Con los volúmenes es 89.46, que se escribe 89%."
    ),
}


def tabla_del_plan():
    """{presa: [celdas]} con el texto tal como está en el plan."""
    texto = (RAIZ / "docs" / "PLAN.md").read_text(encoding="utf-8")
    renglones = texto.split("| Presa | Río |")[1].split("\n\n")[0].splitlines()[2:]
    filas = [[c.strip() for c in r.strip("|").split("|")] for r in renglones]
    return {f[0]: f[2:] for f in filas}


def copia_hasta(corte, carpeta):
    carpeta.mkdir()
    with closing(sqlite3.connect(BASE)) as origen, closing(sqlite3.connect(carpeta / "batuc.db")) as copia:
        origen.backup(copia)
        with copia:
            copia.execute("DELETE FROM lecturas WHERE fecha > ?", (corte,))
    return carpeta


def valores(resumen):
    lectura, normal, anio = resumen["lectura"], resumen["normal"], resumen["cambios"]["anio"]
    return [
        lectura["volumen"],
        lectura["porcentaje"],
        normal and normal["mediana"],
        anio and lectura["porcentaje"] - anio["puntos"],
    ]


def coincide(celda, valor):
    numero = celda.rstrip("%").replace(",", "")
    decimales = len(numero.partition(".")[2])
    return valor is not None and abs(valor - float(numero)) <= 0.5 * 10**-decimales + 1e-9


def test_tabla_del_plan(servidor, tmp_path):
    plan = tabla_del_plan()
    assert len(plan) == 9
    copias = []
    for corte in CORTES:
        with servidor(copia_hasta(corte, tmp_path / corte), BATUC_HOY=HOY) as pedir:
            presas = pedir("/api/presas")["presas"]
        copias.append({p["nombre"]: valores(p) for p in presas})

    print(f"\n{'presa':22}{'columna':13}{'plan':>9}{'al 22':>11}{'al 23':>11}")
    distintas = set()
    for presa, celdas in plan.items():
        for i, (columna, celda) in enumerate(zip(COLUMNAS, celdas, strict=True)):
            hallados = [c[presa][i] for c in copias]
            textos = "".join(f"{v:11.2f}" if v is not None else f"{'falta':>11}" for v in hallados)
            igual = any(coincide(celda, v) for v in hallados)
            print(f"{presa:22}{columna:13}{celda:>9}{textos}{'' if igual else '  DISTINTA'}")
            if not igual:
                distintas.add((presa, columna))
    assert distintas == set(CONOCIDAS), "cambiaron las diferencias con el plan"
