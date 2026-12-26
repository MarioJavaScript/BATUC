import gzip

import httpx

from ingesta.__main__ import Corrida, informar
from ingesta.descarga import Descargas


def test_avisa_al_final_si_falta_una_fuente_completa(db, tmp_path, capsys):
    # Las demás fuentes no se corren aquí, pero ya están en la base: solo puede faltar el SINA.
    db.execute(
        "INSERT INTO lecturas (clave, fecha, fuente, volumen, descarga)"
        " SELECT 'AOBSO', '2020-01-01', fuente, 1, 0 FROM fuentes WHERE fuente <> 'sina'"
    )
    archivo = gzip.compress(b"clave,fecha,almac\nAOBSO,1991-01-02,2767.5\n")

    def correr(respuesta):
        transporte = httpx.MockTransport(lambda _: respuesta)
        corrida = Corrida(db, Descargas(db, tmp_path, transporte=transporte, dormir=lambda _: None))
        corrida.sina()
        informar(corrida, corrida.leidas["sina"])
        return capsys.readouterr().out.splitlines()[-1]

    assert correr(httpx.Response(503)).startswith("Falta una fuente completa: Conagua, SINA histórico.")
    assert "fuente" not in correr(httpx.Response(200, content=archivo))
    assert db.execute("SELECT volumen FROM lecturas WHERE fuente = 'sina'").fetchall() == [(2767.5,)]
