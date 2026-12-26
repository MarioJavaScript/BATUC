import gzip
import hashlib

import httpx
import pytest

from ingesta.descarga import Descargas, Fallo


class Reloj:
    def __init__(self):
        self.ahora, self.esperas = 0.0, []

    def __call__(self):
        return self.ahora

    def dormir(self, segundos):
        self.esperas.append(segundos)
        self.ahora += segundos


def montar(db, tmp_path, responder):
    reloj, horas = Reloj(), []

    def atender(peticion):
        horas.append(reloj.ahora)
        return responder(peticion)

    descargas = Descargas(
        db, tmp_path, transporte=httpx.MockTransport(atender), reloj=reloj, dormir=reloj.dormir
    )
    return descargas, horas


def resultados(db):
    return [r for (r,) in db.execute("SELECT resultado FROM descargas ORDER BY id")]


def test_un_segundo_entre_peticiones_incluidas_redirecciones(db, tmp_path):
    def responder(peticion):
        if peticion.url.path == "/a":
            return httpx.Response(302, headers={"Location": "/b"})
        return httpx.Response(200, content=b"x")

    descargas, horas = montar(db, tmp_path, responder)
    descargas.obtener("sih", "https://x.test/a", "a.csv")
    descargas.obtener("sih", "https://x.test/c", "c.csv")
    assert horas == [0, 1, 2]


@pytest.mark.parametrize(
    ("respuesta", "motivo"),
    [
        (httpx.Response(403), "bloqueada (403)"),
        (httpx.Response(200, content=b"<html>no</html>"), "bloqueada (HTML en lugar del archivo)"),
        (httpx.Response(404), "error: HTTP 404"),
    ],
)
def test_bloqueo_y_4xx_no_se_insisten(db, tmp_path, respuesta, motivo):
    descargas, horas = montar(db, tmp_path, lambda _: respuesta)
    with pytest.raises(Fallo, match="bloqueada|404"):
        descargas.obtener("sih", "https://x.test/a", "a.csv")
    assert len(horas) == 1 and resultados(db) == [motivo]
    assert not (tmp_path / "originales").exists()


def sin_conexion(peticion):
    raise httpx.ConnectError("sin conexión", request=peticion)


@pytest.mark.parametrize(
    ("responder", "motivo"),
    [(lambda _: httpx.Response(503), "error: HTTP 503"), (sin_conexion, "error: ConnectError")],
)
def test_5xx_y_red_cinco_intentos_con_espera_creciente(db, tmp_path, responder, motivo):
    descargas, horas = montar(db, tmp_path, responder)
    with pytest.raises(Fallo):
        descargas.obtener("sina", "https://x.test/a", "a.csv")
    assert horas == [0, 1, 3, 7, 15] and resultados(db) == [motivo] * 5


def test_original_una_sola_copia_y_sin_red(db, tmp_path):
    cuerpos = [b"uno", b"uno", b"dos"]
    descargas, _ = montar(db, tmp_path, lambda _: httpx.Response(200, content=cuerpos.pop(0)))
    primera, segunda, tercera = [descargas.obtener("sina", "https://x.test/a", "a.csv") for _ in range(3)]
    assert resultados(db) == ["ok", "sin cambios", "ok"]
    assert len(list((tmp_path / "originales").rglob("*.csv.gz"))) == 2
    assert descargas.obtener("sina", "https://x.test/a", "a.csv", una_vez=True) == tercera
    descargas.red = False
    assert descargas.obtener("sina", "https://x.test/a", "a.csv") == tercera
    db.execute("DELETE FROM descargas")
    assert descargas.obtener("sina", "https://x.test/a", "a.csv").contenido == b"dos"
    with pytest.raises(Fallo, match="copia"):
        descargas.obtener("sina", "https://x.test/b", "b.csv")


@pytest.mark.parametrize(
    ("nombre", "guardado"),
    [("a.csv", "a.csv.gz"), ("a.html", "a.html.gz"), ("a.pdf", "a.pdf"), ("a.csv.gz", "a.csv.gz")],
)
def test_el_texto_se_guarda_comprimido_con_la_huella_del_contenido(db, tmp_path, nombre, guardado):
    cuerpo = b"contenido"
    descargas, _ = montar(db, tmp_path, lambda _: httpx.Response(200, content=cuerpo))
    descargas.obtener("sina", "https://x.test/a", nombre)
    archivo, huella = db.execute("SELECT archivo, huella FROM descargas").fetchone()
    assert archivo.endswith(f"/{guardado}") and huella == hashlib.sha256(cuerpo).hexdigest()
    en_disco = (tmp_path / archivo).read_bytes()
    assert (gzip.decompress(en_disco) if guardado != nombre else en_disco) == cuerpo
    db.execute("DELETE FROM descargas")
    descargas.red = False
    assert descargas.obtener("sina", "https://x.test/a", nombre).contenido == cuerpo


def test_las_copias_sin_comprimir_se_siguen_leyendo(db, tmp_path):
    viejo = tmp_path / "originales" / "sina" / "2026-12-24" / "a.csv"
    viejo.parent.mkdir(parents=True)
    viejo.write_bytes(b"viejo")
    descargas, _ = montar(db, tmp_path, lambda _: httpx.Response(200, content=b"viejo"))
    descargas.red = False
    original = descargas.obtener("sina", "https://x.test/a", "a.csv")
    assert original.contenido == b"viejo"
    descargas.red = True
    descargas.obtener("sina", "https://x.test/a", "a.csv")
    assert resultados(db) == ["ok", "sin cambios"]
    assert [r.name for r in viejo.parent.parent.rglob("a.*")] == ["a.csv"]
