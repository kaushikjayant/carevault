"""Phone sign-up / sign-in with a one-time code (OTP). Works for patients and doctors.
Flow: POST /api/auth/phone/start {phone}  ->  POST /api/auth/phone/verify {phone, code, name?, role?, license?, specialty?}
Safety: 6-digit code, 5-minute life, 5 wrong tries then burned, max 3 codes per number and 10 per IP per hour, 45 s between sends.
Codes are stored only as HMAC digests. Responses never reveal whether a number is already registered."""
import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from app import db, phone, ratelimit, sms
from app.auth import SECRET, public, set_session

router = APIRouter(prefix="/api/auth/phone", tags=["phone-auth"])
LIFE, TRIES, PER_NUMBER, PER_IP, GAP = 300, 5, 3, 10, 45


class Start(BaseModel):
    phone: str


class Verify(BaseModel):
    phone: str
    code: str
    name: str = ""
    role: str = "patient"
    license: str = ""
    specialty: str = ""


def _ip(request: Request):
    return (request.client.host if request.client else "?")


@router.get("/config")
def config():
    return {"enabled": sms.provider() is not None, "provider": sms.provider(), "dev": sms.dev_mode()}


@router.post("/start")
def start(b: Start, request: Request):
    p = phone.normalise(b.phone)
    if not p:
        raise HTTPException(422, "Enter a valid mobile number (for India: 10 digits, or with +91).")
    ip = _ip(request)
    if ratelimit.count("otp-ip:" + ip, 3600) >= PER_IP:
        raise HTTPException(429, "Too many attempts from this device. Try again in an hour.")
    if ratelimit.count("otp-num:" + p, 3600) >= PER_NUMBER:
        raise HTTPException(429, "Too many codes requested for this number. Try again in an hour.")
    if ratelimit.count("otp-gap:" + p, GAP) >= 1:
        raise HTTPException(429, f"Please wait {GAP} seconds before asking for another code.")
    code = phone.new_code()
    try:
        used = sms.send(p, f"Your CareVault code is {code}. It expires in 5 minutes. Do not share it.")
    except sms.SmsNotConfigured as e:
        raise HTTPException(501, str(e))
    except Exception as e:
        raise HTTPException(503, f"Could not send the SMS right now ({e}). Try again shortly.")
    for k in ("otp-ip:" + ip, "otp-num:" + p, "otp-gap:" + p):
        ratelimit.hit(k)
    now = time.time()
    db.q("UPDATE otps SET used=1 WHERE phone=? AND used=0", (p,))                      # only the newest code is valid
    db.insert("otps", phone=p, code=phone.digest(SECRET, p, code), expires=now + LIFE, attempts=0, used=0, created=now)
    out = {"sent": True, "to": phone.mask(p), "expires_in": LIFE}
    if used == "dev":                                                                  # dev mode only: lets tests and local demos proceed without an SMS gateway
        out["dev_code"] = code
    return out


@router.post("/verify")
def verify(b: Verify, request: Request, resp: Response):
    p = phone.normalise(b.phone)
    code = (b.code or "").strip()
    if not p or not code.isdigit() or len(code) != 6:
        raise HTTPException(422, "Enter the 6-digit code.")
    row = db.one("SELECT * FROM otps WHERE phone=? AND used=0 ORDER BY id DESC LIMIT 1", (p,))
    if not row or row["expires"] < time.time():
        raise HTTPException(401, "That code has expired. Ask for a new one.")
    if row["attempts"] >= TRIES:
        db.q("UPDATE otps SET used=1 WHERE id=?", (row["id"],))
        raise HTTPException(429, "Too many wrong attempts. Ask for a new code.")
    if not phone.same(row["code"], phone.digest(SECRET, p, code)):
        db.q("UPDATE otps SET attempts=attempts+1 WHERE id=?", (row["id"],))
        raise HTTPException(401, "Incorrect code.")
    db.q("UPDATE otps SET used=1 WHERE id=?", (row["id"],))
    u = db.one("SELECT * FROM users WHERE phone=?", (p,))
    if not u:                                                                           # first time -> sign up
        role = b.role if b.role in ("patient", "doctor") else "patient"
        if role == "doctor" and not b.license.strip():
            raise HTTPException(422, "Doctors must give a medical registration number.")
        uid = db.insert("users", email=None, phone=p, name=b.name.strip(), provider="phone", role=role, license=b.license.strip(),
                        specialty=b.specialty.strip(), verified=0, created=time.time())
        u = db.one("SELECT * FROM users WHERE id=?", (uid,))
        created = True
    else:
        created = False
    set_session(resp, u["id"])
    ratelimit.clear("otp-num:" + p)
    return {"user": public(u), "created": created}
