"""Qué se avisa (D24 a D27): cruces de nivel y cambios rápidos, una sola vez."""

import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta

from avisos import envio, fecha, numero, volumen

NIVELES = (10, 25, 50, 75, 90, 100)
DIAS_MAXIMOS = 7
ESQUEMA = """
CREATE TABLE IF NOT EXISTS estado (presa TEXT PRIMARY KEY, zona INTEGER, fecha TEXT);
CREATE TABLE IF NOT EXISTS enviadas (
    presa TEXT, tipo TEXT, detalle TEXT, fecha_lectura TEXT, canal TEXT, hora TEXT, mensaje TEXT,
    UNIQUE (presa, tipo, detalle, fecha_lectura, canal));
"""


def zona(porcentaje, antes=None):
    """Cuántos niveles tiene por debajo. Para moverse hay que pasar un nivel por 1 punto o más."""
    if antes is None:
        return sum(porcentaje >= nivel for nivel in NIVELES)
    al_menos = sum(porcentaje >= nivel + 1 for nivel in NIVELES)
    a_lo_mas = sum(porcentaje > nivel - 1 for nivel in NIVELES)
    return min(max(antes, al_menos), a_lo_mas)


def mensaje(presa, frase):
    lectura, semana = presa["lectura"], presa["cambios"]["semana"]
    partes = [
        f"{presa['nombre']} {frase}.",
        f"Tenía {numero(lectura['porcentaje'])}% el {fecha(lectura['fecha'])}: "
        f"{volumen(lectura['volumen'])} millones de m³.",
    ]
    if semana:
        puntos = semana["puntos"]
        verbo = "ganó" if puntos > 0 else "perdió"
        cambio = f"{verbo} {numero(abs(puntos))} puntos" if round(puntos, 1) else "casi no cambió"
        partes.append(f"En una semana {cambio}.")
    partes.append(f"Fuente: {lectura['fuente_nombre'] or lectura['fuente']}.")
    partes.append("Dato de una lectura; no sustituye los avisos de Conagua ni de Protección Civil.")
    return " ".join(partes)


def alertas_de(presa, antes):
    """La zona nueva de la presa y sus alertas como (tipo, detalle, frase)."""
    nueva = zona(presa["lectura"]["porcentaje"], antes)
    alertas = []
    if antes is not None and nueva < antes:
        alertas.append(("nivel", f"baja {NIVELES[nueva]}", f"bajó de {NIVELES[nueva]}%"))
    elif antes is not None and nueva > antes:
        alertas.append(("nivel", f"sube {NIVELES[nueva - 1]}", f"subió a más de {NIVELES[nueva - 1]}%"))
    semana = presa["cambios"]["semana"]
    if semana and semana["rapido"]:
        sentido, verbo = ("sube", "subió") if semana["puntos"] > 0 else ("baja", "bajó")
        alertas.append(("rapido", sentido, f"{verbo} más rápido de lo que acostumbra"))
    return nueva, alertas


def anotar(db, presas, canales):
    """Guarda como pendientes las alertas nuevas. Devuelve las presas anotadas por primera vez y las
    que no sirven para avisar."""
    primeras, sin_aviso = [], []
    for presa in presas:
        clave, lectura = presa["clave"], presa["lectura"]
        if not lectura or lectura["dudosa"] or lectura["dias"] > DIAS_MAXIMOS:
            sin_aviso.append(presa["nombre"])
            continue
        previo = db.execute("SELECT zona, fecha FROM estado WHERE presa = ?", (clave,)).fetchone()
        if previo and lectura["fecha"] < previo[1]:
            continue
        nueva, alertas = alertas_de(presa, previo and previo[0])
        if not previo:
            primeras.append(presa["nombre"])
        for tipo, detalle, frase in alertas:
            # Un desplome sale rápido varios días seguidos: un aviso cada 7 días por sentido (D25).
            if (
                tipo == "rapido"
                and db.execute(
                    "SELECT 1 FROM enviadas WHERE presa = ? AND tipo = ? AND detalle = ? "
                    "AND fecha_lectura > date(?, '-7 days')",
                    (clave, tipo, detalle, lectura["fecha"]),
                ).fetchone()
            ):
                continue
            for canal in canales:
                db.execute(
                    "INSERT OR IGNORE INTO enviadas VALUES (?, ?, ?, ?, ?, NULL, ?)",
                    (clave, tipo, detalle, lectura["fecha"], canal, mensaje(presa, frase)),
                )
        db.execute("REPLACE INTO estado VALUES (?, ?, ?)", (clave, nueva, lectura["fecha"]))
    return primeras, sin_aviso


def enviar(db, canales, hoy):
    """Manda lo pendiente que no sea viejo; lo que falla queda para la próxima corrida."""
    desde = str(date.fromisoformat(hoy) - timedelta(DIAS_MAXIMOS))
    pendientes = db.execute(
        "SELECT rowid, canal, mensaje FROM enviadas WHERE hora IS NULL AND fecha_lectura >= ?", (desde,)
    ).fetchall()
    enviadas = fallidas = 0
    for fila, canal, texto in pendientes:
        if canal not in canales:
            continue
        try:
            canales[canal](texto)
        except envio.FALLOS as error:
            # Solo el tipo: el texto del error puede traer la clave dentro de la dirección.
            print(f"[{canal}] No se pudo enviar ({type(error).__name__}); se reintenta después: {texto}")
            fallidas += 1
            continue
        with db:
            hora = datetime.now().astimezone().isoformat(timespec="seconds")
            db.execute("UPDATE enviadas SET hora = ? WHERE rowid = ?", (hora, fila))
        print(f"[{canal}] {texto}")
        enviadas += 1
    return enviadas, fallidas


def correr(pedir, carpeta):
    """Una revisión completa. Devuelve el código de salida."""
    respuesta = pedir("/api/presas")
    hoy, presas = respuesta["hoy"], respuesta["presas"]
    canales = envio.canales(carpeta, hoy)
    carpeta.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(carpeta / "avisos.db")) as db:
        db.executescript(ESQUEMA)
        with db:
            primeras, sin_aviso = anotar(db, presas, canales)
        enviadas, fallidas = enviar(db, canales, hoy)
    print(f"Revisé {len(presas)} presas el {fecha(hoy)}. Canales: {', '.join(canales)}.")
    if primeras:
        print(f"Primera vez que anoto el nivel de {len(primeras)}: sus cruces se avisan desde ahora.")
    if sin_aviso:
        print(f"Sin aviso, por lectura dudosa, vieja o faltante: {', '.join(sin_aviso)}.")
    print(f"Mensajes enviados: {enviadas}. Fallidos: {fallidas}.")
    return 1 if fallidas else 0
