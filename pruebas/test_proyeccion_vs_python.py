"""La proyección de Rust (D19 a D22) contra el mismo método escrito aparte con pandas y numpy."""

import numpy as np
import pandas as pd
import pytest
from conftest import BASE
from test_nucleo_vs_python import cargar

SIN_PROYECCION = {"IRASO"}  # D22b
MIERCOLES = 2


def mas_cercana(dias, objetivos, tolerancia):
    """Posición de la lectura más cercana a cada objetivo (en empate, la anterior) o -1."""
    despues = np.searchsorted(dias, objetivos).clip(1, len(dias) - 1)
    antes = despues - 1
    elegida = np.where(objetivos - dias[antes] <= dias[despues] - objetivos, antes, despues)
    return np.where(np.abs(dias[elegida] - objetivos) <= tolerancia, elegida, -1)


def a_dias(fechas):
    return fechas.values.astype("datetime64[D]").astype(int)


def rangos(serie, niveles, tope, fechas, plazo):
    """p10, p50 y p90 para cada fecha; NaN donde hay menos de 10 años."""
    dias, hoy = a_dias(serie.index), a_dias(fechas)
    cambios = np.full((len(fechas), fechas.year.max() - 1991), np.nan)
    for atras in range(1, cambios.shape[1] + 1):
        a = mas_cercana(dias, a_dias(fechas - pd.DateOffset(years=atras)), 7)
        b = mas_cercana(dias, dias[a] + plazo, 3)
        vale = (fechas.year - atras >= 1991) & (a >= 0) & (b >= 0) & (dias[b] <= hoy)
        cambios[:, atras - 1] = np.where(vale, niveles[b] - niveles[a], np.nan)
    valores = np.clip(niveles[mas_cercana(dias, hoy, 0), None] + cambios, 0, tope)
    llenos = np.isfinite(valores).sum(axis=1) >= 10
    cuantiles = np.full((3, len(fechas)), np.nan)
    cuantiles[:, llenos] = np.nanquantile(valores[llenos], [0.1, 0.5, 0.9], axis=1)
    return cuantiles


def dentro(real, abajo, arriba):
    """Bordes incluidos; el margen evita que decida un redondeo."""
    return real.between(abajo - 1e-9, arriba + 1e-9)


def evaluar(serie, capacidad, maxima, plazo):
    """El rango de la última lectura y la prueba con el pasado, o None si falta historia."""
    dias, niveles = a_dias(serie.index), 100 * serie.values / capacidad
    tope, ultima = 100 * maxima / capacidad, serie.index[-1]
    fechas = serie.index[serie.index.day_of_week == MIERCOLES]
    abajo, centro, arriba = rangos(serie, niveles, tope, fechas, plazo)
    vence = fechas + pd.Timedelta(days=plazo)
    despues = mas_cercana(dias, a_dias(vence), 3)
    t = pd.DataFrame(
        {
            "vence": vence,
            "conocido": np.maximum(a_dias(vence), dias[despues]),
            "nivel": niveles[mas_cercana(dias, a_dias(fechas), 0)],
            "real": np.where(despues >= 0, niveles[despues], np.nan),
            "abajo": abajo,
            "centro": centro,
            "arriba": arriba,
        },
        index=fechas,
    )
    t = t[t.vence <= ultima].dropna()
    lado_abajo = (t.centro - t.abajo).clip(lower=0.5)
    lado_arriba = (t.arriba - t.centro).clip(lower=0.5)
    veces = (t.real - t.centro).abs() / np.where(t.real >= t.centro, lado_arriba, lado_abajo)

    def factor(fecha):
        conocidos = veces[t.conocido <= a_dias(pd.DatetimeIndex([fecha]))[0]]
        return np.quantile(conocidos, 0.8) if len(conocidos) >= 52 else np.nan

    t["factor"] = [factor(f) for f in t.index]
    t["desde_abajo"] = (t.centro - t.factor * lado_abajo).clip(lower=0)
    t["desde_arriba"] = (t.centro + t.factor * lado_arriba).clip(upper=tope)
    e = t[(t.index.year >= 2010) & t.factor.notna()]

    p10, p50, p90 = rangos(serie, niveles, tope, serie.index[-1:], plazo)[:, 0]
    f = factor(ultima)
    if e.empty or np.isnan(f) or np.isnan(p50):
        return None
    rango = {
        "abajo": max(p50 - f * max(p50 - p10, 0.5), 0),
        "centro": p50,
        "arriba": min(p50 + f * max(p90 - p50, 0.5), tope),
    }
    prueba = {
        "desde": f"{e.index[0]:%Y-%m-%d}",
        "hasta": f"{e.index[-1]:%Y-%m-%d}",
        "casos": len(e),
        "error_medio": (e.real - e.centro).abs().mean(),
        "error_si_no_cambia": (e.real - e.nivel).abs().mean(),
        "acierto": 100 * dentro(e.real, e.desde_abajo, e.desde_arriba).mean(),
        "acierto_sin_estirar": 100 * dentro(e.real, e.abajo, e.arriba).mean(),
        "factor": f,
    }
    return rango, prueba


def publicable(semanas, prueba):
    return (
        75 <= prueba["acierto"] <= 85
        and prueba["error_medio"] < prueba["error_si_no_cambia"]
        and (semanas != 12 or prueba["error_medio"] <= 15)
    )


def casi(valor):
    return valor if isinstance(valor, str | int) else pytest.approx(valor, abs=1e-6, rel=0)


@pytest.fixture(scope="module")
def datos(servidor):
    presas, series = cargar()
    with servidor(BASE.parent) as pedir:
        yield presas, series, pedir


def test_proyeccion(datos):
    presas, series, pedir = datos
    publicadas = {r["clave"]: r["proyeccion"] for r in pedir("/api/presas")["presas"]}
    for clave, presa in presas.iterrows():
        serie = series[clave]
        api = pedir(f"/api/presas/{clave}/proyeccion")
        esperados = [evaluar(serie, presa.capacidad, presa.capacidad_maxima, d) for d in (28, 84)]
        if None in esperados:
            esperados = []
        assert len(api["plazos"]) == len(esperados), clave
        publicada = (
            bool(esperados)
            and clave not in SIN_PROYECCION
            and all(publicable(s, p) for s, (_, p) in zip((4, 12), esperados, strict=True))
        )
        assert api["publicada"] == publicadas[clave] == publicada, clave
        assert (api["motivo"] is None) == publicada, clave
        for semanas, plazo, (rango, prueba) in zip((4, 12), api["plazos"], esperados, strict=False):
            donde = f"{clave} a {semanas} semanas"
            assert plazo["semanas"] == semanas, donde
            assert plazo["fecha"] == f"{serie.index[-1] + pd.Timedelta(weeks=semanas):%Y-%m-%d}", donde
            assert plazo["prueba"] == {k: casi(v) for k, v in prueba.items()}, donde
            esperado = None
            if publicada:
                esperado = {
                    lado: {"porcentaje": casi(p), "volumen": casi(p * presa.capacidad / 100)}
                    for lado, p in rango.items()
                }
            assert plazo["rango"] == esperado, donde


def test_cambio_rapido(datos):
    presas, series, pedir = datos
    for resumen in pedir("/api/presas")["presas"]:
        clave, semana = resumen["clave"], resumen["cambios"]["semana"]
        if semana is None:
            continue
        serie = series[clave]["1991-01-01":]
        miercoles = serie[serie.index.day_of_week == MIERCOLES]
        antes = serie.reindex(miercoles.index - pd.Timedelta(weeks=1))
        cambios = np.abs(100 * (miercoles.values - antes.values) / presas.capacidad[clave])
        umbral = np.quantile(cambios[~np.isnan(cambios)], 0.95)
        magnitud = abs(semana["puntos"])
        assert semana["rapido"] == (magnitud > umbral and magnitud >= 2), clave
