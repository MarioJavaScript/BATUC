"""Alertas y reporte con respuestas de ejemplo de la API. Nada se envía de verdad."""

import copy
import json
import sqlite3

import httpx
import pdfplumber
import pytest

from avisos import __main__, alertas, conectar, envio, leer_env, reporte

CLAVES = [
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "SMTP_HOST",
    "SMTP_PUERTO",
    "SMTP_USUARIO",
    "SMTP_CLAVE",
    "CORREO_DE",
    "CORREO_PARA",
    "BATUC_API",
    "BATUC_DATOS",
]
NOMBRES = [
    ("AOBSO", "Oviáchic", "Yaqui"),
    ("PECSO", "El Novillo", "Yaqui"),
    ("LCDSO", "La Angostura", "Yaqui"),
    ("AGCSO", "Dique 10", "Yaqui"),
    ("ARCSO", "Mocúzari", "Mayo"),
    ("BICSO", "Bicentenario", "Mayo"),
    ("ARLSO", "Abelardo L. Rodríguez", "Sonora"),
    ("PMOSO", "El Molinito", "Sonora"),
    ("CHTSO", "Santa Teresa", "Altar"),
    ("IRASO", "Punta de Agua", "Mátape"),
]


@pytest.fixture(autouse=True)
def sin_claves(monkeypatch):
    for clave in CLAVES:
        monkeypatch.delenv(clave, raising=False)


def presa(porcentaje=45.5, dia="2026-11-25", puntos=-2.8, rapido=False, dias=1, dudosa=False, **otros):
    return {
        "clave": "PECSO",
        "nombre": "El Novillo",
        "cuenca": "Yaqui",
        "lectura": {
            "fecha": dia,
            "volumen": 1289.0,
            "porcentaje": porcentaje,
            "fuente": "sih",
            "fuente_nombre": "Conagua",
            "dias": dias,
            "dudosa": dudosa,
        },
        "cambios": {"semana": {"puntos": puntos, "volumen": puntos * 28, "rapido": rapido}},
        "normal": {"mediana": 67.0, "clase": "por_debajo", "texto": "Por debajo de lo normal"},
        **otros,
    }


def revisar(carpeta, *presas, hoy="2026-11-26"):
    return alertas.correr(lambda ruta: {"hoy": hoy, "presas": list(presas)}, carpeta)


def simulados(carpeta):
    return "".join(a.read_text(encoding="utf-8") for a in sorted((carpeta / "avisos").glob("*.txt")))


def test_primera_corrida_solo_toma_nota(tmp_path, capsys):
    assert revisar(tmp_path, presa()) == 0
    assert not simulados(tmp_path)
    assert "Primera vez" in capsys.readouterr().out


@pytest.mark.parametrize(
    "antes, despues, frase",
    [
        (55, 45.5, "El Novillo bajó de 50%."),
        (45, 51.0, "El Novillo subió a más de 50%."),
        (80, 20, "El Novillo bajó de 25%."),
        (5, 80, "El Novillo subió a más de 75%."),
        (102, 99.0, "El Novillo bajó de 100%."),
    ],
)
def test_cruces(tmp_path, antes, despues, frase):
    revisar(tmp_path, presa(antes, "2026-11-18"))
    revisar(tmp_path, presa(despues))
    texto = simulados(tmp_path)
    assert texto.startswith(frase) and texto.count("El Novillo") == 1


def test_mensaje_completo_y_una_sola_vez(tmp_path):
    revisar(tmp_path, presa(55, "2026-11-18"))
    for _ in range(2):
        revisar(tmp_path, presa())
    assert simulados(tmp_path) == (
        "El Novillo bajó de 50%. Tenía 45.5% el 25 de noviembre de 2026: 1,289 millones de m³. "
        "En una semana perdió 2.8 puntos. Fuente: Conagua. "
        "Dato de una lectura; no sustituye los avisos de Conagua ni de Protección Civil.\n\n"
    )
    assert (tmp_path / "avisos" / "2026-11-26.txt").exists()


def test_rondar_un_nivel_no_repite(tmp_path):
    for dia, porcentaje in enumerate((51, 49.5, 50.4, 49.0, 50.9, 49.2, 50.0), 10):
        revisar(tmp_path, presa(porcentaje, f"2026-11-{dia}"), hoy=f"2026-11-{dia}")
    assert simulados(tmp_path).count("El Novillo") == 1


def test_cambio_rapido_una_vez_por_lectura(tmp_path):
    for _ in range(2):
        revisar(tmp_path, presa(rapido=True, puntos=-4.9))
    texto = simulados(tmp_path)
    assert texto.count("bajó más rápido de lo que acostumbra") == 1 and "perdió 4.9 puntos" in texto
    revisar(tmp_path, presa(rapido=True, puntos=6, dia="2026-11-26"))
    assert "subió más rápido" in simulados(tmp_path)


def test_un_desplome_avisa_cada_siete_dias_por_sentido(tmp_path):
    for dia in range(10, 18):
        revisar(tmp_path, presa(rapido=True, dia=f"2026-11-{dia}"), hoy=f"2026-11-{dia}")
    texto = simulados(tmp_path)
    assert texto.count("bajó más rápido") == 2
    assert "10 de noviembre" in texto and "17 de noviembre" in texto
    revisar(tmp_path, presa(rapido=True, puntos=3.0, dia="2026-11-18"), hoy="2026-11-18")
    assert "subió más rápido" in simulados(tmp_path)


@pytest.mark.parametrize("mala", [{"dudosa": True}, {"dias": 8}])
def test_lectura_dudosa_o_vieja_no_avisa_ni_cambia_el_estado(tmp_path, mala):
    revisar(tmp_path, presa(55, "2026-11-18"))
    revisar(tmp_path, presa(rapido=True, **mala), presa(lectura=None))
    assert not simulados(tmp_path)
    revisar(tmp_path, presa())
    assert "bajó de 50%" in simulados(tmp_path)


class Correo:
    """Servidor SMTP de mentira: guarda lo que habría mandado."""

    cartas, pasos = [], []

    def __init__(self, host, puerto, **_):
        self.pasos.append((host, puerto))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, context):
        self.pasos.append("tls")

    def login(self, usuario, clave):
        self.pasos.append(usuario)

    def send_message(self, carta):
        self.cartas.append(carta)


def poner_claves(monkeypatch, estados):
    """Telegram contesta con los códigos de `estados`, en orden; el correo siempre recibe."""
    peticiones = []

    def contestar(peticion):
        peticiones.append(json.loads(peticion.content))
        return httpx.Response(estados.pop(0), json={"ok": True})

    monkeypatch.setattr(envio, "TRANSPORTE", httpx.MockTransport(contestar))
    monkeypatch.setattr(envio.smtplib, "SMTP", Correo)
    Correo.cartas, Correo.pasos = [], []
    for clave in CLAVES[:8]:
        monkeypatch.setenv(clave, "587" if clave == "SMTP_PUERTO" else f"falso-{clave}")
    return peticiones


def test_telegram_y_correo_con_reintento(tmp_path, monkeypatch, capsys):
    peticiones = poner_claves(monkeypatch, [500, 200])
    revisar(tmp_path, presa(55, "2026-11-18"))
    assert revisar(tmp_path, presa()) == 1
    salida = capsys.readouterr().out
    assert "[telegram] No se pudo enviar (HTTPStatusError)" in salida
    assert "falso-TELEGRAM_BOT_TOKEN" not in salida
    assert revisar(tmp_path, presa()) == 0
    assert revisar(tmp_path, presa()) == 0
    assert len(peticiones) == 2 and peticiones[1]["chat_id"] == "falso-TELEGRAM_CHAT_ID"
    assert [c["Subject"] for c in Correo.cartas] == ["BATUC: El Novillo bajó de 50%"]
    assert Correo.pasos == [("falso-SMTP_HOST", 587), "tls", "falso-SMTP_USUARIO"]
    assert not (tmp_path / "avisos").exists()
    with sqlite3.connect(tmp_path / "avisos.db") as db:
        filas = db.execute("SELECT canal, hora IS NOT NULL FROM enviadas ORDER BY canal").fetchall()
    assert filas == [("correo", 1), ("telegram", 1)]


def test_lo_pendiente_viejo_ya_no_se_manda(tmp_path, monkeypatch):
    peticiones = poner_claves(monkeypatch, [500])
    revisar(tmp_path, presa(55, "2026-11-18"))
    revisar(tmp_path, presa())
    assert revisar(tmp_path, presa(dias=20), hoy="2026-12-15") == 0
    assert len(peticiones) == 1


def test_env_no_pisa_al_sistema_y_el_ejemplo_va_vacio(tmp_path, monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "del-sistema")
    (tmp_path / ".env").write_text("# nota\nSMTP_HOST=otro\nCORREO_DE = 'a@b.mx'\n", encoding="utf-8")
    leer_env(tmp_path / ".env")
    assert (envio.os.environ["SMTP_HOST"], envio.os.environ["CORREO_DE"]) == ("del-sistema", "a@b.mx")
    monkeypatch.delenv("CORREO_DE")
    lineas = (reporte.RAIZ / ".env.example").read_text(encoding="utf-8").splitlines()
    valores = dict(linea.split("=", 1) for linea in lineas if linea and not linea.startswith("#"))
    assert valores == dict.fromkeys(CLAVES, "")


def test_sin_servidor_lo_dice_y_sale_con_1(monkeypatch, capsys):
    transporte = httpx.MockTransport(lambda _: httpx.Response(503))
    monkeypatch.setattr(__main__, "conectar", lambda: conectar(transporte))
    monkeypatch.setattr(__main__, "leer_env", lambda: None)
    assert __main__.main([]) == 1
    assert "cargo run --release -p servidor" in capsys.readouterr().err
    assert __main__.main(["otra"]) == 2


# Reporte


def proyeccion(clave, publicada):
    def plazo(semanas, dia):
        lados = (("abajo", 29.5, 835.5), ("centro", 32, 901), ("arriba", 44.4, 1259.4))
        rango = {lado: {"porcentaje": p, "volumen": v} for lado, p, v in lados}
        return {
            "semanas": semanas,
            "fecha": dia,
            "rango": rango if publicada else None,
            "prueba": {"error_medio": 4.06, "acierto": 80.4},
        }

    return {
        "clave": clave,
        "publicada": publicada,
        "motivo": None
        if publicada
        else "No se muestra porque, al probarla con el pasado, el rango a 4 semanas acertó 72.1% de las "
        "veces y debe acertar entre 75 y 85%.",
        "desde": {"porcentaje": 34.6},
        "plazos": [plazo(4, "2027-01-21"), plazo(12, "2027-03-18")],
    }


def respuestas(publicadas=("PECSO",)):
    presas = []
    for i, (clave, nombre, cuenca) in enumerate(NOMBRES):
        otra = presa(34.6, "2026-12-24", puntos=i - 4.5)
        presas.append(otra | {"clave": clave, "nombre": nombre, "cuenca": cuenca})
    total = {
        "claves": [p["clave"] for p in presas],
        "volumen": 3225.0,
        "capacidad": 8588.0,
        "porcentaje": 37.6,
        "fuera": [],
        "semana": {"claves": [p["clave"] for p in presas], "puntos": -0.7, "volumen": -56.3},
        "normal": None,
    }
    normal = {"claves": ["AOBSO"], "porcentaje": 38.8, "mediana": 59.7, "desde": 1993}
    normal |= {"clase": "dentro", "texto": "Dentro de lo normal"}
    cuencas = [total | {"nombre": n, "normal": normal} for n in dict.fromkeys(c for _, _, c in NOMBRES)]
    dichos = [
        {"parte": parte, "quien": quien, "fecha": "2026-07-06"}
        for parte, quien in (("35%", "Agua de Hermosillo"), ("25%", "Comisión Estatal del Agua"))
    ]
    fuentes = [{"nombre": "Conagua, SIH", "ultima_lectura": "2026-12-24"}]
    return {
        "/api/presas": {"hoy": "2026-12-25", "presas": presas},
        "/api/estado": {"ultima_lectura": "2026-12-24", "fuentes": fuentes},
        "/api/cuencas": {"estado": total | {"normal": normal}, "cuencas": cuencas},
        "/api/ciudades/hermosillo": {"fuentes": [{"origen": "Acueducto", "dichos": dichos}]},
    } | {f"/api/presas/{c}/proyeccion": proyeccion(c, c in publicadas) for c, _, _ in NOMBRES}


def generar(carpeta, datos):
    pdf = reporte.generar(lambda ruta: copy.deepcopy(datos[ruta]), carpeta)
    with pdfplumber.open(pdf) as documento:
        assert len(documento.pages) == 2
        assert documento.metadata["Author"] == "BATUC" and documento.metadata["Title"]
        assert documento.doc.catalog["Lang"] == b"es-MX"
        return [pagina.extract_text() for pagina in documento.pages]


def test_reporte_de_dos_paginas_y_sus_archivos(tmp_path):
    uno, dos = generar(tmp_path, respuestas())
    for texto in ("Cómo están las presas de Sonora", "3,225 millones de m³", "37.6%", "Página 1 de 2"):
        assert texto in uno
    assert all(nombre in uno for _, nombre, _ in NOMBRES)
    assert "Dentro de lo normal, aunque menos que lo típico" in uno and "Lectura del " not in uno
    assert "Santa Teresa: +" in dos and "Oviáchic: −" in dos and "millones de m³ (−4.5 puntos)" in dos
    for texto in (
        "Qué cambió y qué puede pasar",
        "de 836 a 1,259 millones de m³ (30 a 44%)",
        "Acueducto: dos instituciones dan cifras distintas (35% y 25%)",
        "error medio 4.1 puntos; acierta 80 de cada 100",
        "Sin rango, y por qué",
        "35% (Agua de Hermosillo",
        "25% (Comisión Estatal del Agua",
        "Proyecto independiente, no es un documento oficial",
    ):
        assert texto in dos
    reportes = tmp_path / "reportes"
    aviso = json.loads((reportes / "ultimo.json").read_text(encoding="utf-8"))
    assert aviso["fecha"] == "2026-12-24" and aviso["hora"].endswith("-07:00")
    assert aviso["pdf"] == "/reportes/batuc-2026-12-24.pdf"
    assert aviso["paginas"] == ["/reportes/ultimo-1.webp", "/reportes/ultimo-2.webp"]
    assert (reportes / "ultimo.pdf").read_bytes() == (reportes / "batuc-2026-12-24.pdf").read_bytes()
    assert (reportes / "ultimo-2.webp").read_bytes()[8:12] == b"WEBP"
    assert not list(reportes.glob("*.tmp"))


@pytest.mark.parametrize("publicadas", [(), tuple(c for c, _, _ in NOMBRES)])
def test_reporte_sin_y_con_todas_las_proyecciones(tmp_path, publicadas):
    _, dos = generar(tmp_path, respuestas(publicadas))
    assert ("ninguna presa tiene un rango" in dos) == (not publicadas)
    assert ("Sin rango, y por qué" in dos) == (not publicadas)


def test_reporte_con_lectura_vieja_dudosa_y_faltante(tmp_path):
    datos = respuestas()
    presas = datos["/api/presas"]["presas"]
    presas[5] |= {"normal": None, "cambios": {"semana": None}}
    presas[5]["lectura"] |= {"fecha": "2026-12-17", "dias": 8, "dudosa": True}
    presas[9] |= {"lectura": None, "normal": None, "cambios": {"semana": None}}
    uno, _ = generar(tmp_path, datos)
    assert "Lectura atrasada, de hace 8 días: 17 de diciembre de 2026. Dato dudoso" in uno
    assert "Sin lectura" in uno and "Sin historia para comparar" in uno


def test_si_no_cabe_falla_y_no_deja_archivo(tmp_path):
    datos = respuestas()
    datos["/api/presas/IRASO/proyeccion"]["motivo"] = "Motivo muy largo. " * 400
    with pytest.raises(reporte.NoCabe):
        generar(tmp_path, datos)
    assert not list((tmp_path / "reportes").iterdir())
