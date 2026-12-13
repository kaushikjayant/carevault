import os
import sqlite3
import tempfile
import time

import pytest
from fastapi.testclient import TestClient

from app import db, phone_auth, ratelimit, sms
from app.main import app


@pytest.fixture(autouse=True)
def dev_sms(monkeypatch):
    monkeypatch.setenv("CAREVAULT_DEV_OTP", "1")
    for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM"):
        monkeypatch.delenv(k, raising=False)
    ratelimit.reset_all()


def start(c, ph="9876543210"):
    r = c.post("/api/auth/phone/start", json={"phone": ph})
    return r


def test_signup_and_login_by_phone():
    c = TestClient(app)
    r = start(c, "98765 43210"); assert r.status_code == 200, r.text
    j = r.json(); assert j["to"].startswith("+91") and "*" in j["to"] and len(j["dev_code"]) == 6
    v = c.post("/api/auth/phone/verify", json={"phone": "9876543210", "code": j["dev_code"], "name": "Asha"})
    assert v.status_code == 200 and v.json()["created"] and v.json()["user"]["role"] == "patient" and v.json()["user"]["phone"] == "+919876543210"
    assert c.get("/api/auth/me").json()["name"] == "Asha"
    assert c.post("/api/patients", json={"name": "Mother"}).status_code == 200              # a phone-only account can create a profile
    c.post("/api/auth/logout"); assert c.get("/api/auth/me").json() is None
    ratelimit.reset_all()
    j2 = start(c, "+91 9876543210").json()                                                   # same number in a different format = same account
    v2 = c.post("/api/auth/phone/verify", json={"phone": "09876543210", "code": j2["dev_code"]}).json()
    assert v2["created"] is False and v2["user"]["name"] == "Asha"
    assert [p["name"] for p in c.get("/api/patients").json()] == ["Mother"]


def test_doctor_signup_needs_licence_and_gets_doctor_role():
    c = TestClient(app)
    j = start(c, "9811122233").json()
    assert c.post("/api/auth/phone/verify", json={"phone": "9811122233", "code": j["dev_code"], "role": "doctor"}).status_code == 422
    ratelimit.reset_all(); j = start(c, "9811122233").json()
    r = c.post("/api/auth/phone/verify", json={"phone": "9811122233", "code": j["dev_code"], "role": "doctor", "name": "Dr R", "license": "DMC/77", "specialty": "Cardiology"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "doctor" and r.json()["user"]["verified"] == 0
    assert c.get("/api/doctor/patients").status_code == 200


def test_wrong_codes_burn_the_otp_and_expiry_is_enforced():
    c = TestClient(app)
    j = start(c, "9822233344").json(); good = j["dev_code"]; bad = "000000" if good != "000000" else "111111"
    for _ in range(5):
        assert c.post("/api/auth/phone/verify", json={"phone": "9822233344", "code": bad}).status_code == 401
    r = c.post("/api/auth/phone/verify", json={"phone": "9822233344", "code": good}); assert r.status_code == 429      # correct code no longer works
    ratelimit.reset_all(); j = start(c, "9822233344").json()
    db.q("UPDATE otps SET expires=? WHERE phone='+919822233344'", (time.time() - 1,))
    assert c.post("/api/auth/phone/verify", json={"phone": "9822233344", "code": j["dev_code"]}).status_code == 401    # expired
    assert c.post("/api/auth/phone/verify", json={"phone": "9822233344", "code": "12ab56"}).status_code == 422


def test_only_newest_code_is_valid_and_code_is_single_use():
    c = TestClient(app)
    first = start(c, "9833344455").json()["dev_code"]
    ratelimit.clear("otp-gap:+919833344455")
    second = start(c, "9833344455").json()["dev_code"]
    if first != second:
        assert c.post("/api/auth/phone/verify", json={"phone": "9833344455", "code": first}).status_code == 401
    assert c.post("/api/auth/phone/verify", json={"phone": "9833344455", "code": second}).status_code == 200
    c.post("/api/auth/logout")
    assert c.post("/api/auth/phone/verify", json={"phone": "9833344455", "code": second}).status_code == 401           # reuse refused


def test_rate_limits_and_validation():
    c = TestClient(app)
    assert start(c, "12345").status_code == 422
    assert start(c, "9844455566").status_code == 200
    assert start(c, "9844455566").status_code == 429                                   # 45 s gap
    for _ in range(2):
        ratelimit.clear("otp-gap:+919844455566"); assert start(c, "9844455566").status_code == 200
    ratelimit.clear("otp-gap:+919844455566"); assert start(c, "9844455566").status_code == 429                          # 3 per hour per number


def test_no_sms_provider_means_clear_error_not_silent_success(monkeypatch):
    monkeypatch.delenv("CAREVAULT_DEV_OTP", raising=False)
    c = TestClient(app)
    r = start(c, "9855566677"); assert r.status_code == 501 and "not configured" in r.json()["detail"]
    assert c.get("/api/auth/phone/config").json()["enabled"] is False
    assert db.one("SELECT 1 x FROM otps WHERE phone='+919855566677'") is None         # nothing stored for a code nobody received


def test_otp_is_never_stored_in_plain_text():
    c = TestClient(app)
    code = start(c, "9866677788").json()["dev_code"]
    row = db.one("SELECT code FROM otps WHERE phone='+919866677788'")
    assert code not in row["code"] and len(row["code"]) == 64


def test_old_database_without_phone_column_is_migrated():
    d = tempfile.mkdtemp(); path = os.path.join(d, "old.db")
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT, provider TEXT NOT NULL DEFAULT 'local', pw TEXT, role TEXT NOT NULL DEFAULT 'patient', license TEXT, specialty TEXT, verified INTEGER NOT NULL DEFAULT 0, created REAL)")
    con.execute("INSERT INTO users(email,name,role) VALUES('old@x.co','Old','patient')"); con.commit(); con.close()
    prev = os.environ["CAREVAULT_DB"]; os.environ["CAREVAULT_DB"] = path
    try:
        c = db.conn()
        cols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
        assert "phone" in cols and db.one("SELECT name FROM users WHERE email='old@x.co'")["name"] == "Old"
        db.insert("users", email=None, phone="+919000000001", name="P", provider="phone", role="patient", verified=0, created=1.0)   # email may now be NULL
    finally:
        db.reset_for_tests(); os.environ["CAREVAULT_DB"] = prev


def test_link_phone_to_email_account_and_set_password_for_phone_account():
    c = TestClient(app)
    assert c.post("/api/auth/register", json={"email": "link@x.co", "password": "password123", "name": "L"}).status_code == 200
    j = start(c, "9877788899").json()
    assert c.post("/api/account/link-phone", json={"phone": "9877788899", "code": "000000" if j["dev_code"] != "000000" else "111111"}).status_code == 401
    r = c.post("/api/account/link-phone", json={"phone": "9877788899", "code": j["dev_code"]}); assert r.status_code == 200 and r.json()["phone"] == "+919877788899"
    c.post("/api/auth/logout"); ratelimit.reset_all()
    j = start(c, "9877788899").json()                                                  # now signs in to the SAME account by phone
    v = c.post("/api/auth/phone/verify", json={"phone": "9877788899", "code": j["dev_code"]}).json()
    assert v["created"] is False and v["user"]["email"] == "link@x.co"
    # a phone-only account cannot set a password until it has an email
    c2 = TestClient(app); j2 = start(c2, "9888899900").json()
    c2.post("/api/auth/phone/verify", json={"phone": "9888899900", "code": j2["dev_code"], "name": "P"})
    assert c2.post("/api/account/password", json={"new_password": "password123"}).status_code == 422
    assert c2.post("/api/account/email", json={"email": "link@x.co"}).status_code == 409           # taken
    assert c2.post("/api/account/email", json={"email": "p@x.co"}).status_code == 200
    assert c2.post("/api/account/password", json={"new_password": "password123"}).status_code == 200
    c3 = TestClient(app); assert c3.post("/api/auth/login", json={"email": "p@x.co", "password": "password123"}).status_code == 200
    # a number owned by someone else cannot be linked
    ratelimit.reset_all(); j3 = start(c, "9888899900").json()
    assert c.post("/api/account/link-phone", json={"phone": "9888899900", "code": j3["dev_code"]}).status_code == 409


def test_changing_doctor_licence_resets_verification():
    c = TestClient(app); j = start(c, "9899900011").json()
    c.post("/api/auth/phone/verify", json={"phone": "9899900011", "code": j["dev_code"], "role": "doctor", "license": "A/1", "name": "D"})
    uid = c.get("/api/auth/me").json()["id"]; db.q("UPDATE users SET verified=1 WHERE id=?", (uid,))
    assert c.patch("/api/account", json={"license": "B/2"}).json()["verified"] == 0


def test_doctor_without_licence_is_flagged_and_oauth_role_is_remembered():
    from app import db as _db
    c = TestClient(app); r = c.post("/api/auth/register", json={"email": "gd@x.co", "password": "password123", "role": "doctor", "license": "X/1"}).json()
    assert r["license_set"] is True
    uid = _db.insert("users", email="g2@x.co", name="G", provider="google", role="doctor", verified=0, created=1.0)      # what the Google callback creates for a new doctor
    assert _db.one("SELECT license FROM users WHERE id=?", (uid,))["license"] is None
    c2 = TestClient(app); from app.auth import SER
    c2.cookies.set("cv_session", SER.dumps(uid)); me = c2.get("/api/auth/me").json()
    assert me["role"] == "doctor" and me["license_set"] is False                                                        # UI forces the account page
    assert c2.patch("/api/account", json={"license": "Y/2"}).status_code == 200 and c2.get("/api/auth/me").json()["license_set"] is True
