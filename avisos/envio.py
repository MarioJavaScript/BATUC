"""Por dónde sale un mensaje: Telegram, correo o, sin claves, un archivo."""

import os
import smtplib
import ssl
from email.message import EmailMessage

import httpx

TRANSPORTE = None  # Las pruebas ponen aquí un httpx.MockTransport.
FALLOS = (httpx.HTTPError, OSError, ValueError)


def telegram(mensaje):
    with httpx.Client(transport=TRANSPORTE, timeout=30) as cliente:
        cliente.post(
            f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage",
            json={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": mensaje},
        ).raise_for_status()


def correo(mensaje):
    carta = EmailMessage()
    carta["Subject"] = "BATUC: " + mensaje.split(". ")[0]
    carta["From"] = os.environ["CORREO_DE"]
    carta["To"] = os.environ["CORREO_PARA"]
    carta.set_content(mensaje)
    puerto = int(os.environ.get("SMTP_PUERTO") or 587)
    contexto = ssl.create_default_context()
    # El puerto 465 cifra desde el inicio; los demás, con STARTTLS.
    if puerto == 465:
        servidor = smtplib.SMTP_SSL(os.environ["SMTP_HOST"], puerto, timeout=30, context=contexto)
    else:
        servidor = smtplib.SMTP(os.environ["SMTP_HOST"], puerto, timeout=30)
    with servidor:
        if puerto != 465:
            servidor.starttls(context=contexto)
        if os.environ.get("SMTP_USUARIO"):
            servidor.login(os.environ["SMTP_USUARIO"], os.environ.get("SMTP_CLAVE", ""))
        servidor.send_message(carta)


def canales(carpeta, hoy):
    """Los canales con sus claves puestas; si no hay ninguno, el simulado."""
    reales = {
        nombre: enviar
        for nombre, enviar, claves in (
            ("telegram", telegram, ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")),
            ("correo", correo, ("SMTP_HOST", "CORREO_DE", "CORREO_PARA")),
        )
        if all(os.environ.get(clave) for clave in claves)
    }

    def simulado(mensaje):
        ruta = carpeta / "avisos" / f"{hoy}.txt"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with ruta.open("a", encoding="utf-8") as archivo:
            archivo.write(mensaje + "\n\n")

    return reales or {"simulado": simulado}
