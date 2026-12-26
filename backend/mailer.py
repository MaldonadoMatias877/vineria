import html
import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger(__name__)


def _env_bool(nombre: str, predeterminado: bool) -> bool:
    valor = os.getenv(nombre)
    if valor is None:
        return predeterminado
    return valor.strip().lower() in {"1", "true", "yes", "on"}


def _configuracion_smtp() -> dict[str, str | int | bool] | None:
    if not _env_bool("EMAIL_NOTIFICACIONES", True):
        return None

    host = os.getenv("SMTP_HOST", "").strip()
    usuario = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    remitente = os.getenv("SMTP_FROM", "").strip() or usuario

    if not host or not usuario or not password or not remitente:
        return None

    puerto_raw = os.getenv("SMTP_PORT", "587").strip()
    try:
        puerto = int(puerto_raw)
    except ValueError:
        logger.warning("SMTP_PORT inválido: %s", puerto_raw)
        return None

    return {
        "host": host,
        "port": puerto,
        "user": usuario,
        "password": password,
        "from": remitente,
        "use_tls": _env_bool("SMTP_USE_TLS", True),
    }


def enviar_email_bienvenida(destino: str, nombre: str, es_admin: bool) -> None:
    config = _configuracion_smtp()
    if config is None:
        return

    nombre_seguro = html.escape(nombre)
    tipo_cuenta = "administrador" if es_admin else "cliente"
    asunto = "Tu cuenta en Vinería fue creada"
    texto = (
        f"Hola {nombre},\n\n"
        f"Tu cuenta {tipo_cuenta} en Vinería fue creada correctamente.\n"
        "Ya podés ingresar con tu email y contraseña.\n\n"
        "Si no realizaste este registro, podés ignorar este mensaje.\n"
    )
    cuerpo_html = f"""\
<html>
  <body style="font-family: Arial, sans-serif; color: #2b2b2b; line-height: 1.5;">
    <h2 style="margin-bottom: 8px;">Hola {nombre_seguro},</h2>
    <p>Tu cuenta <strong>{tipo_cuenta}</strong> en Vinería fue creada correctamente.</p>
    <p>Ya podés ingresar con tu email y contraseña.</p>
    <p style="color: #666; font-size: 14px;">Si no realizaste este registro, podés ignorar este mensaje.</p>
  </body>
</html>
"""

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = str(config["from"])
    mensaje["To"] = destino
    mensaje.set_content(texto)
    mensaje.add_alternative(cuerpo_html, subtype="html")

    try:
        with smtplib.SMTP(str(config["host"]), int(config["port"]), timeout=15) as smtp:
            smtp.ehlo()
            if bool(config["use_tls"]):
                smtp.starttls()
                smtp.ehlo()
            smtp.login(str(config["user"]), str(config["password"]))
            smtp.send_message(mensaje)
    except Exception:
        logger.exception("No se pudo enviar el email de bienvenida a %s", destino)
