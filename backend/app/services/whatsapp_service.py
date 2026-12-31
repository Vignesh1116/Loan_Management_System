from typing import Optional
from urllib.parse import quote

import httpx

from app.core.config import get_settings


def normalize_whatsapp_phone(mobile_number: str) -> str:
    settings = get_settings()
    digits = "".join(ch for ch in mobile_number if ch.isdigit())
    if len(digits) == 10 and settings.WHATSAPP_DEFAULT_COUNTRY_CODE:
        return f"{settings.WHATSAPP_DEFAULT_COUNTRY_CODE}{digits}"
    return digits


def build_manual_whatsapp_url(
    *,
    mobile_number: str,
    customer_name: str,
    loan_reference: str,
    statement_reference: str,
    total_outstanding: str,
) -> str:
    phone = normalize_whatsapp_phone(mobile_number)
    message = (
        f"Hello {customer_name},\n\n"
        f"Your Transaction Statement is ready.\n"
        f"Account Reference: {loan_reference}\n"
        f"Statement Reference: {statement_reference}\n"
        f"Current Total Outstanding: ₹{total_outstanding}\n\n"
        f"Please review the attached PDF statement for complete details."
    )
    return f"https://wa.me/{phone}?text={quote(message)}"


def send_via_whatsapp_cloud_api(
    *,
    mobile_number: str,
    message_text: str,
) -> tuple[bool, Optional[str], Optional[str]]:
    """Send a message via Meta WhatsApp Business Cloud API when configured.

    Returns (success, message_id, error_message).
    """
    settings = get_settings()
    if not settings.whatsapp_cloud_configured:
        return False, None, "WhatsApp Business Cloud API is not configured."

    phone = normalize_whatsapp_phone(mobile_number)
    url = f"{settings.WHATSAPP_CLOUD_API_URL.rstrip('/')}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_CLOUD_API_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"preview_url": False, "body": message_text},
    }

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, headers=headers, json=payload)
        if resp.status_code in (200, 201):
            data = resp.json()
            messages = data.get("messages") or []
            msg_id = messages[0].get("id") if messages else None
            return True, msg_id, None
        return False, None, f"WhatsApp API error ({resp.status_code}): {resp.text[:250]}"
    except Exception as exc:
        return False, None, str(exc)
