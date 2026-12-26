import sqlite3
from contextlib import closing
from datetime import date, timedelta

import pytest

from ingesta import respaldo

HOY = date(2026, 12, 25)


def escribir(ruta, valor):
    with closing(sqlite3.connect(ruta)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS t (v TEXT)")
        db.execute("DELETE FROM t")
        db.execute("INSERT INTO t VALUES (?)", (valor,))


def valor(ruta):
    with closing(sqlite3.connect(ruta)) as db:
        return db.execute("SELECT v FROM t").fetchone()[0]


@pytest.mark.parametrize("danar_la_actual", [False, True])
def test_respaldar_y_restaurar_ida_y_vuelta(tmp_path, danar_la_actual):
    for nombre in respaldo.BASES:
        escribir(tmp_path / nombre, "antes")
    carpeta = respaldo.respaldar(tmp_path, HOY)
    assert sorted(c.name for c in carpeta.iterdir()) == sorted(respaldo.BASES)
    for nombre in respaldo.BASES:
        escribir(tmp_path / nombre, "después")
    if danar_la_actual:
        (tmp_path / "batuc.db").write_bytes(b"basura" * 1000)
    antes = respaldo.restaurar(tmp_path, HOY)
    assert [valor(tmp_path / n) for n in respaldo.BASES] == ["antes", "antes"]
    assert valor(antes / "avisos.db") == "después"
    if danar_la_actual:
        assert (antes / "batuc.db").read_bytes() == b"basura" * 1000
    else:
        assert valor(antes / "batuc.db") == "después"


def test_una_copia_danada_se_detecta_y_no_cambia_nada(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("BATUC_DATOS", str(tmp_path))
    escribir(tmp_path / "batuc.db", "buena")
    copia = respaldo.respaldar(tmp_path, HOY) / "batuc.db"
    copia.write_bytes(copia.read_bytes()[:100] + b"\xff" * 4000)
    assert not respaldo.sana(copia)
    assert respaldo.main(["restaurar", HOY.isoformat()]) == 1
    assert "dañado" in capsys.readouterr().out and valor(tmp_path / "batuc.db") == "buena"


def test_una_base_danada_no_pisa_el_respaldo_bueno(tmp_path):
    escribir(tmp_path / "batuc.db", "buena")
    copia = respaldo.respaldar(tmp_path, HOY) / "batuc.db"
    (tmp_path / "batuc.db").write_bytes(b"basura" * 1000)
    with pytest.raises(respaldo.Problema, match="dañada"):
        respaldo.respaldar(tmp_path, HOY)
    with pytest.raises(respaldo.Problema):
        respaldo.respaldar(tmp_path, HOY + timedelta(1))
    assert valor(copia) == "buena" and [c.name for c in copia.parents[1].iterdir()] == [HOY.isoformat()]


def test_solo_quedan_los_14_mas_recientes(tmp_path):
    escribir(tmp_path / "batuc.db", "x")
    (tmp_path / "respaldos" / "antes-de-restaurar").mkdir(parents=True)
    for dia in range(16):
        respaldo.respaldar(tmp_path, HOY + timedelta(dia))
    nombres = sorted(c.name for c in (tmp_path / "respaldos").iterdir())
    esperados = [(HOY + timedelta(dia)).isoformat() for dia in range(2, 16)]
    assert nombres == [*esperados, "antes-de-restaurar"]


@pytest.mark.parametrize("argumentos", [[], ["restaurar", "2020-01-01"], ["restaurar", "ayer"], ["borrar"]])
def test_los_errores_se_explican(tmp_path, capsys, monkeypatch, argumentos):
    monkeypatch.setenv("BATUC_DATOS", str(tmp_path))
    assert respaldo.main(argumentos) == 1
    assert capsys.readouterr().out.strip()
