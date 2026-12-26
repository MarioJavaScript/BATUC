import pytest

from ingesta import base


@pytest.fixture
def db(tmp_path):
    conexion = base.abrir(tmp_path / "batuc.db")
    base.cargar_catalogo(conexion)
    yield conexion
    conexion.close()
