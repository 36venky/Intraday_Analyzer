"""
UserApp/backend/core/whatsapp.py
==================================
Thin Twilio wrapper that accepts a dynamic TO number.
Used by the runner to send per-user WhatsApp alerts
and by the OTP flow to send verification codes.
"""

import os
import logging
from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

_SID   = os.getenv("SID")
_TOKEN = os.getenv("TOKEN")
_FROM  = "whatsapp:+14155238886"   # Twilio sandbox number


def _client() -> Client:
    if not _SID or not _TOKEN:
        raise EnvironmentError("Twilio SID / TOKEN not set in .env")
    return Client(_SID, _TOKEN)


def send_whatsapp(to_number: str, message: str) -> bool:
    """
    Send a WhatsApp message to an arbitrary number.

    Parameters
    ----------
    to_number : E.164 format, e.g. "+917619109684"
    message   : message body

    Returns True on success, False on failure.
    """
    if not to_number:
        logging.warning("[WA] No recipient number — message skipped.")
        return False

    # Ensure whatsapp: prefix
    if not to_number.startswith("whatsapp:"):
        to_number = f"whatsapp:{to_number}"

    try:
        _client().messages.create(from_=_FROM, to=to_number, body=message)
        logging.info(f"[WA] ✅ Sent to {to_number}")
        return True
    except Exception as e:
        logging.error(f"[WA] ❌ Failed to send to {to_number}: {e}")
        return False


def send_otp(to_number: str, otp: str) -> bool:
    msg = (
        f"🔐 *Intraday Analyzer — OTP Verification*\n\n"
        f"Your verification code is: *{otp}*\n\n"
        f"This code expires in 10 minutes.\n"
        f"Do not share this with anyone."
    )
    return send_whatsapp(to_number, msg)
