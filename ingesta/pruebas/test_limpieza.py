import pytest

from ingesta.limpieza import coincide, dudosas, imposible, volumen_sinagua


@pytest.mark.parametrize(("volumen", "se_aparta"), [(-0.1, True), (0, False), (105, False), (105.1, True)])
def test_imposibles(volumen, se_aparta):
    assert bool(imposible(volumen, 100)) == se_aparta


@pytest.mark.parametrize(
    ("serie", "marcadas"),
    [
        ([10, 40, 12, 13], [1]),  # salto que se regresa
        ([10, 40, 41], []),  # salto que se confirma
        ([10, 11, 40], [2]),  # salto en la última lectura
        ([10, 30, 50], []),  # 20 puntos exactos no son salto
        ([10, 40, 75, 76], []),  # sigue subiendo
        ([10, 40, 12], [1, 2]),  # el regreso tampoco está confirmado
    ],
)
def test_saltos(serie, marcadas):
    assert dudosas(serie, 100) == marcadas


@pytest.mark.parametrize(("act", "pct", "capacidad"), [(10.9, 26.2, 41.47), (10.0, 8.2, 121.202)])
def test_volumen_desde_sinagua_regresa_los_valores_publicados(act, pct, capacidad):
    volumen = volumen_sinagua(act, pct, capacidad)
    assert (round(volumen, 1), round(volumen / capacidad * 100, 1)) == (act, pct)


def test_volumen_desde_sinagua_sin_cruce():
    assert volumen_sinagua(10.0, 50.0, 100) is None


def test_coincide():
    conocidas = {"a": 10.0, "b": 20.0}
    assert coincide({"a": 10.1, "b": 20.1, "c": 90}, conocidas, 100)
    assert not coincide({"a": 11.0, "b": 21.0}, conocidas, 100)
    assert not coincide({"c": 10.0}, conocidas, 100)
