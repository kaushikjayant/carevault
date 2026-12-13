"""Authentication: email+password (PBKDF2), signed-cookie sessions, roles. OAuth lives in oauth.py."""
import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel

from app import db

router = APIRouter(prefix="/api/auth", tags=["auth"])
SECRET = os.environ.get("CAREVAULT_SECRET") or secrets.token_hex(32)   # set CAREVAULT_SECRET in production
SER = URLSafeTimedSerializer(SECRET, salt="session")
COOKIE, MAXAGE = "cv_session", 60 * 60 * 12
ITER = 310_000


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER).hex()


def check_pw(pw, stored):
    try:
        s, h = stored.split("$")
        return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(s), ITER).hex(), h)
    except Exception:
        return False


def public(u):
    return ({k: u.get(k) for k in ("id", "email", "phone", "name", "provider", "role", "specialty", "verified")} | {"admin": is_admin(u), "license_set": bool((u.get("license") or "").strip())}) if u else None


def set_session(resp: Response, uid: int):
    resp.set_cookie(COOKIE, SER.dumps(uid), max_age=MAXAGE, httponly=True, samesite="lax", secure=os.environ.get("CAREVAULT_HTTPS") == "1")


def current_user(request: Request):
    tok = request.cookies.get(COOKIE)
    if not tok:
        return None
    try:
        uid = SER.loads(tok, max_age=MAXAGE)
    except BadSignature:
        return None
    return db.one("SELECT * FROM users WHERE id=?", (uid,))


def require_user(user=Depends(current_user)):
    if not user:
        raise HTTPException(401, "Sign in required")
    return user


def is_admin(u):
    """Admins are listed (emails or +E.164 phones, comma-separated) in CAREVAULT_ADMINS. Nothing else grants admin."""
    allow = {x.strip().lower() for x in os.environ.get("CAREVAULT_ADMINS", "").split(",") if x.strip()}
    return bool(u) and ((u.get("email") or "").lower() in allow or (u.get("phone") or "") in allow)


def require_admin(user=Depends(require_user)):
    if not is_admin(user):
        raise HTTPException(403, "Administrator access required")
    return user


def require_doctor(user=Depends(require_user)):
    if user["role"] != "doctor":
        raise HTTPException(403, "Doctor account required")
    return user


class Register(BaseModel):
    email: str
    password: str
    name: str = ""
    role: str = "patient"
    license: str = ""
    specialty: str = ""


class Login(BaseModel):
    email: str
    password: str


@router.post("/register")
def register(b: Register, resp: Response):
    email = b.email.strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(422, "Enter a valid email")
    if len(b.password) < 8:
        raise HTTPException(422, "Password must be at least 8 characters")
    if b.role not in ("patient", "doctor"):
        raise HTTPException(422, "role must be patient or doctor")
    if b.role == "doctor" and not b.license.strip():
        raise HTTPException(422, "Doctors must give a medical registration number")
    if db.one("SELECT id FROM users WHERE email=?", (email,)):
        raise HTTPException(409, "An account with this email already exists")
    uid = db.insert("users", email=email, name=b.name.strip(), provider="local", pw=hash_pw(b.password), role=b.role,
                    license=b.license.strip(), specialty=b.specialty.strip(), verified=0, created=time.time())
    set_session(resp, uid)
    return public(db.one("SELECT * FROM users WHERE id=?", (uid,)))


@router.post("/login")
def login(b: Login, resp: Response):
    u = db.one("SELECT * FROM users WHERE email=?", (b.email.strip().lower(),))
    if not u or not u["pw"] or not check_pw(b.password, u["pw"]):
        raise HTTPException(401, "Incorrect email or password")
    set_session(resp, u["id"])
    return public(u)


@router.post("/logout")
def logout(resp: Response):
    resp.delete_cookie(COOKIE)
    return {"ok": True}


@router.get("/me")
def me(user=Depends(current_user)):
    return public(user)
