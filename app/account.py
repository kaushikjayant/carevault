"""Account management for the signed-in user: profile, link a phone to an email/Google account (and back), set a password."""
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app import db, phone, ratelimit
from app.auth import SECRET, check_pw, hash_pw, public, require_user

router = APIRouter(prefix="/api/account", tags=["account"])


class Profile(BaseModel):
    name: str | None = None
    specialty: str | None = None
    license: str | None = None


class LinkPhone(BaseModel):
    phone: str
    code: str


class SetPassword(BaseModel):
    new_password: str
    current_password: str = ""


@router.get("")
def get_account(user=Depends(require_user)):
    return {**public(user), "has_password": bool(user.get("pw")), "license": user.get("license")}


@router.patch("")
def update_profile(b: Profile, user=Depends(require_user)):
    for k, v in b.model_dump(exclude_none=True).items():
        if k == "license" and user["role"] != "doctor":
            continue
        db.q(f"UPDATE users SET {k}=? WHERE id=?", (v.strip(), user["id"]))
        if k == "license":
            db.q("UPDATE users SET verified=0 WHERE id=?", (user["id"],))          # a changed registration number must be re-verified
    return public(db.one("SELECT * FROM users WHERE id=?", (user["id"],)))


@router.post("/link-phone")
def link_phone(b: LinkPhone, user=Depends(require_user)):
    """Attach a verified phone number. Uses the same OTP the sign-in flow issues (call /api/auth/phone/start first)."""
    p = phone.normalise(b.phone)
    if not p:
        raise HTTPException(422, "Enter a valid mobile number.")
    if user.get("phone") == p:
        return public(user)
    if db.one("SELECT id FROM users WHERE phone=? AND id<>?", (p, user["id"])):
        raise HTTPException(409, "That number already belongs to another account.")
    row = db.one("SELECT * FROM otps WHERE phone=? AND used=0 ORDER BY id DESC LIMIT 1", (p,))
    if not row or row["expires"] < time.time() or row["attempts"] >= 5:
        raise HTTPException(401, "That code has expired. Ask for a new one.")
    if not phone.same(row["code"], phone.digest(SECRET, p, (b.code or "").strip())):
        db.q("UPDATE otps SET attempts=attempts+1 WHERE id=?", (row["id"],))
        raise HTTPException(401, "Incorrect code.")
    db.q("UPDATE otps SET used=1 WHERE id=?", (row["id"],))
    db.q("UPDATE users SET phone=? WHERE id=?", (p, user["id"]))
    db.audit(user["id"], None, "phone_linked")
    return public(db.one("SELECT * FROM users WHERE id=?", (user["id"],)))


@router.post("/password")
def set_password(b: SetPassword, user=Depends(require_user)):
    """Set or change a password (lets a phone- or Google-only account also sign in with email + password)."""
    if len(b.new_password) < 8:
        raise HTTPException(422, "Password must be at least 8 characters")
    if user.get("pw"):
        key = f"pw-change:{user['id']}"
        if ratelimit.count(key, 900) >= 5:
            raise HTTPException(429, "Too many attempts. Try again later.")
        if not check_pw(b.current_password, user["pw"]):
            ratelimit.hit(key)
            raise HTTPException(401, "Current password is incorrect")
    if not user.get("email"):
        raise HTTPException(422, "Add an email address to your account first.")
    db.q("UPDATE users SET pw=? WHERE id=?", (hash_pw(b.new_password), user["id"]))
    return {"ok": True}


class AddEmail(BaseModel):
    email: str


@router.post("/email")
def add_email(b: AddEmail, user=Depends(require_user)):
    import re
    e = b.email.strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", e):
        raise HTTPException(422, "Enter a valid email")
    if user.get("email"):
        raise HTTPException(409, "This account already has an email address.")
    if db.one("SELECT id FROM users WHERE email=?", (e,)):
        raise HTTPException(409, "That email already belongs to another account.")
    db.q("UPDATE users SET email=? WHERE id=?", (e, user["id"]))
    return public(db.one("SELECT * FROM users WHERE id=?", (user["id"],)))
