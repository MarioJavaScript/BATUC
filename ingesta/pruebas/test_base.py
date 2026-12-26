import pytest

from ingesta import base
from ingesta.descarga import Fallo
from ingesta.fuentes import Lectura


def descarga(db, fuente="sinagua"):
    return db.execute(
        "INSERT INTO descargas (fuente, url, hora, resultado) VALUES (?, 'u', 'h', 'ok')", (fuente,)
    ).lastrowid


def guardar(db, fuente, *lecturas, **opciones):
    return base.guardar(db, fuente, descarga(db, fuente), lecturas, **opciones)


def todo(db, tabla):
    return db.execute(f"SELECT * FROM {tabla}").fetchall()


def test_catalogo(db):
    assert len(todo(db, "presas")) == 10
    assert db.execute("SELECT inicio FROM presas WHERE clave = 'BICSO'").fetchone() == (None,)
    base.cargar_catalogo(db)
    assert len(todo(db, "presas")) == 10


def test_repetir_no_duplica_ni_cambia(db):
    lectura = Lectura("CHTSO", "2026-12-23", 10.868)
    guardar(db, "sinagua", lectura, vigente=True)
    antes = todo(db, "lecturas")
    guardar(db, "sinagua", lectura, vigente=True)
    assert todo(db, "lecturas") == antes


def test_una_correccion_si_reemplaza(db):
    guardar(db, "sinagua", Lectura("CHTSO", "2026-12-23", 10.8))
    guardar(db, "sinagua", Lectura("CHTSO", "2026-12-23", 10.9))
    assert db.execute("SELECT volumen FROM lecturas").fetchall() == [(10.9,)]


def test_un_archivo_mas_viejo_no_reemplaza(db):
    guardar(db, "sinagua", Lectura("CHTSO", "2026-12-23", 10.8), vigente=True)
    with pytest.raises(Fallo, match="más vieja que lo guardado"):
        guardar(db, "sinagua", Lectura("CHTSO", "2026-12-16", 99), vigente=True)
    assert len(todo(db, "lecturas")) == 1


def test_imposible_se_aparta(db):
    guardar(db, "sinagua", Lectura("CHTSO", "2026-12-23", 500), Lectura("CHTSO", "2026-12-16", -1))
    assert not todo(db, "lecturas")
    assert len(todo(db, "apartadas")) == 2


def test_prioridad_y_cotejo(db):
    for fuente, volumen in [("sinagua_pct", 30), ("sonora", 20), ("ocno", 20.1), ("sina", 25)]:
        guardar(db, fuente, Lectura("CHTSO", "2024-09-18", volumen))
    base.recalcular(db)
    assert db.execute("SELECT volumen, fuente FROM serie").fetchall() == [(20.1, "ocno")]
    assert db.execute("SELECT otra FROM cotejo ORDER BY otra").fetchall() == [("sina",), ("sinagua_pct",)]


def test_dudosa_se_quita_cuando_se_confirma(db):
    guardar(db, "sina", Lectura("CHTSO", "2024-09-04", 5), Lectura("CHTSO", "2024-09-11", 30))
    base.recalcular(db)
    assert db.execute("SELECT fecha FROM serie WHERE dudosa").fetchall() == [("2024-09-11",)]
    guardar(db, "sina", Lectura("CHTSO", "2024-09-18", 31))
    base.recalcular(db)
    assert not db.execute("SELECT * FROM serie WHERE dudosa").fetchall()
