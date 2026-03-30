"""
WhatsApp notifier via Twilio.
Todas las funciones retornan dict y nunca lanzan excepción.
"""
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

TZ = ZoneInfo("America/Argentina/Buenos_Aires")
MAX_WA_LENGTH = 1600


def _get_client() -> Client | None:
    sid = os.environ.get("TWILIO_ACCOUNT_SID")
    token = os.environ.get("TWILIO_AUTH_TOKEN")
    if not sid or not token:
        return None
    return Client(sid, token)


def _split_message(text: str, max_len: int = MAX_WA_LENGTH) -> list[str]:
    if len(text) <= max_len:
        return [text]
    parts, current = [], ""
    for paragraph in text.split("\n\n"):
        if len(current) + len(paragraph) + 2 > max_len:
            if current:
                parts.append(current.strip())
            current = paragraph
        else:
            current = current + "\n\n" + paragraph if current else paragraph
    if current:
        parts.append(current.strip())
    return parts


def enviar_alerta(mensaje: str) -> dict:
    """
    Envía una alerta por WhatsApp via Twilio.
    Nunca lanza excepción — siempre retorna dict con success=True/False.

    Args:
        mensaje: Texto del mensaje (ya formateado, listo para enviar).

    Returns:
        {
            "success": bool,
            "message_sid": str | None,
            "error": str | None,
            "timestamp": str,
        }
    """
    wa_from = os.environ.get("TWILIO_WHATSAPP_FROM")
    wa_to = os.environ.get("TWILIO_WHATSAPP_TO")
    timestamp = datetime.now(tz=TZ).isoformat()

    if not wa_from or not wa_to:
        err = "TWILIO_WHATSAPP_FROM o TWILIO_WHATSAPP_TO no configurados en .env"
        logger.error("[whatsapp] %s", err)
        return {"success": False, "message_sid": None, "error": err, "timestamp": timestamp}

    client = _get_client()
    if client is None:
        err = "TWILIO_ACCOUNT_SID o TWILIO_AUTH_TOKEN no configurados en .env"
        logger.error("[whatsapp] %s", err)
        return {"success": False, "message_sid": None, "error": err, "timestamp": timestamp}

    try:
        # Truncar si excede límite de WhatsApp
        body = mensaje[:MAX_WA_LENGTH] if len(mensaje) > MAX_WA_LENGTH else mensaje
        msg = client.messages.create(from_=wa_from, to=wa_to, body=body)
        logger.info("[whatsapp] Mensaje enviado. SID=%s", msg.sid)
        return {
            "success": True,
            "message_sid": msg.sid,
            "error": None,
            "timestamp": timestamp,
        }
    except Exception as exc:
        logger.error("[whatsapp] Error enviando mensaje: %s", exc)
        return {
            "success": False,
            "message_sid": None,
            "error": str(exc),
            "timestamp": timestamp,
        }


# ---------------------------------------------------------------------------
# Funciones legacy para análisis completo (mantienen compatibilidad)
# ---------------------------------------------------------------------------

def send_analysis(analysis_text: str, tiene_alertas: bool = False) -> dict:
    """Envía el análisis completo de portafolio por WhatsApp."""
    wa_from = os.environ.get("TWILIO_WHATSAPP_FROM")
    wa_to = os.environ.get("TWILIO_WHATSAPP_TO")
    timestamp = datetime.now(tz=TZ).isoformat()

    if not wa_from or not wa_to:
        return {"enviado": False, "error": "Variables Twilio no configuradas", "timestamp": timestamp}

    client = _get_client()
    if client is None:
        return {"enviado": False, "error": "Credenciales Twilio no configuradas", "timestamp": timestamp}

    ts_fmt = datetime.now(tz=TZ).strftime("%d/%m/%Y %H:%M")
    prefix = "🚨 *ALERTA URGENTE*\n" if tiene_alertas else "📊 *Reporte de Portafolio*\n"
    full_message = f"{prefix}_{ts_fmt}_\n\n{analysis_text}"

    parts = _split_message(full_message)
    message_sids = []

    for i, part in enumerate(parts):
        try:
            msg = client.messages.create(from_=wa_from, to=wa_to, body=part)
            message_sids.append(msg.sid)
            logger.info("[whatsapp] Parte %d/%d enviada. SID=%s", i + 1, len(parts), msg.sid)
        except Exception as exc:
            logger.error("[whatsapp] Error en parte %d: %s", i + 1, exc)
            return {"enviado": False, "error": str(exc), "partes_enviadas": i, "timestamp": timestamp}

    return {"enviado": True, "message_sids": message_sids, "partes": len(parts), "timestamp": timestamp}


def send_alert(mensaje: str) -> dict:
    """Alias legacy — usa enviar_alerta() internamente."""
    ts_fmt = datetime.now(tz=TZ).strftime("%d/%m/%Y %H:%M")
    full = f"🚨 *ALERTA PORTAFOLIO* — _{ts_fmt}_\n\n{mensaje}"
    result = enviar_alerta(full)
    # Mapear al formato legacy esperado por código existente
    return {
        "enviado": result["success"],
        "sid": result.get("message_sid"),
        "error": result.get("error"),
        "timestamp": result["timestamp"],
    }
