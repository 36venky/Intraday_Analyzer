"""
UserApp/backend/routes/verify.py
==================================
POST /api/verify/send     — send OTP to user's WhatsApp number
POST /api/verify/confirm  — verify the OTP and mark number as verified
PATCH /api/verify/number  — update WhatsApp number (resets verification)
"""

import random
import string
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import re

from ..db.users import (
    get_user_by_id, update_whatsapp, set_otp, verify_otp
)
from ..core.deps import get_current_user
from ..core.whatsapp import send_otp

router = APIRouter(prefix="/api/verify", tags=["verify"])


# ── Schemas ───────────────────────────────────────────────

class PhoneIn(BaseModel):
    whatsapp_number: str   # e.g. "+917619109684"


class OTPIn(BaseModel):
    otp: str


# ── Helpers ───────────────────────────────────────────────

def _clean_number(raw: str) -> str:
    """Ensure E.164 format (+91XXXXXXXXXX)."""
    # Strip all non-digits
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        digits = "91" + digits
    if not digits.startswith("+"):
        digits = "+" + digits
    return digits


def _generate_otp(length: int = 6) -> str:
    return "".join(random.choices(string.digits, k=length))


# ── Endpoints ────────────────────────────────────────────

@router.patch("/number")
def update_number(body: PhoneIn, current_user: dict = Depends(get_current_user)):
    """Save/update WhatsApp number. Resets verification status."""
    number = _clean_number(body.whatsapp_number)
    update_whatsapp(current_user["id"], number)
    return {"detail": "Number updated. Please verify.", "whatsapp_number": number}


@router.post("/send")
def send_verification(current_user: dict = Depends(get_current_user)):
    """Send a 6-digit OTP to the user's saved WhatsApp number."""
    user = get_user_by_id(current_user["id"])
    if not user or not user["whatsapp_number"]:
        raise HTTPException(status_code=400, detail="No WhatsApp number saved. Add one first.")

    otp        = _generate_otp()
    expires_at = (datetime.utcnow() + timedelta(minutes=10)).isoformat()

    set_otp(current_user["id"], otp, expires_at)
    sent = send_otp(user["whatsapp_number"], otp)

    if not sent:
        raise HTTPException(
            status_code=502,
            detail="Failed to send OTP via WhatsApp. Check Twilio credentials in .env."
        )
    return {"detail": f"OTP sent to {user['whatsapp_number']}. Valid for 10 minutes."}


@router.post("/confirm")
def confirm_otp(body: OTPIn, current_user: dict = Depends(get_current_user)):
    """Verify the OTP entered by the user."""
    user = get_user_by_id(current_user["id"])

    if not user["otp"]:
        raise HTTPException(status_code=400, detail="No OTP pending. Request one first.")

    # Check expiry
    if user["otp_expires_at"]:
        expires = datetime.fromisoformat(user["otp_expires_at"])
        if datetime.utcnow() > expires:
            raise HTTPException(status_code=400, detail="OTP expired. Request a new one.")

    if user["otp"] != body.otp.strip():
        raise HTTPException(status_code=400, detail="Incorrect OTP.")

    verify_otp(current_user["id"])
    return {"detail": "WhatsApp number verified successfully.", "is_verified": True}
