"""
UserApp/backend/routes/auth.py
================================
POST /api/auth/register   — create account
POST /api/auth/login      — get JWT token
GET  /api/auth/me         — current user info
"""

from datetime import timedelta
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel, EmailStr, field_validator
import re

from ..db.users import (
    create_user, get_user_by_email, get_user_by_id, update_profile
)
from ..core.security import hash_password, verify_password, create_access_token
from ..core.deps import get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ── Schemas ───────────────────────────────────────────────

class RegisterIn(BaseModel):
    name     : str
    email    : EmailStr
    password : str

    @field_validator("password")
    @classmethod
    def strong_password(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return v

    @field_validator("name")
    @classmethod
    def nonempty_name(cls, v):
        if not v.strip():
            raise ValueError("Name cannot be empty.")
        return v.strip()


class LoginIn(BaseModel):
    email    : EmailStr
    password : str


class UpdateProfileIn(BaseModel):
    name: str


# ── Endpoints ────────────────────────────────────────────

@router.post("/register", status_code=201)
def register(body: RegisterIn):
    if get_user_by_email(body.email):
        raise HTTPException(status_code=400, detail="Email already registered.")
    uid = create_user(
        name            = body.name,
        email           = body.email,
        hashed_password = hash_password(body.password),
    )
    token = create_access_token({"sub": str(uid)})
    return {"access_token": token, "token_type": "bearer", "user_id": uid, "name": body.name}


@router.post("/login")
def login(body: LoginIn):
    user = get_user_by_email(body.email)
    if not user or not verify_password(body.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token({"sub": str(user["id"])})
    return {
        "access_token"    : token,
        "token_type"      : "bearer",
        "user_id"         : user["id"],
        "name"            : user["name"],
        "whatsapp_number" : user["whatsapp_number"],
        "is_verified"     : bool(user["is_verified"]),
    }


@router.get("/me")
def me(current_user: dict = Depends(get_current_user)):
    return {
        "user_id"         : current_user["id"],
        "name"            : current_user["name"],
        "email"           : current_user["email"],
        "whatsapp_number" : current_user["whatsapp_number"],
        "is_verified"     : bool(current_user["is_verified"]),
        "created_at"      : current_user["created_at"],
    }


@router.patch("/me")
def update_me(body: UpdateProfileIn, current_user: dict = Depends(get_current_user)):
    update_profile(current_user["id"], body.name.strip())
    return {"detail": "Profile updated."}
