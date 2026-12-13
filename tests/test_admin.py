import io

from fastapi.testclient import TestClient

from app import ai, db, ratelimit
from app.main import app


def reg(c, email, **kw):
    r = c.post("/api/auth/register", json={"email": email, "password": "password123", "name": email.split("@")[0], **kw}); assert r.status_code == 200, r.text
    return r.json()


def test_unverified_doctor_cannot_receive_records_until_admin_approves(monkeypatch):
    monkeypatch.setenv("CAREVAULT_ADMINS", "boss@x.co")
    monkeypatch.setattr(ai, "extract", lambda f, k=None, p=None: ({"patient": {"name": "Q"}, "records": [{"date": "2026-01-02", "kind": "lab", "title": "L", "labs": [{"test": "HbA1c", "value": 9, "unit": "%"}], "source_files": [0]}]}, "m"))
    pat, doc, adm = TestClient(app), TestClient(app), TestClient(app)
    reg(pat, "pat@x.co"); d = reg(doc, "doc@x.co", role="doctor", license="DMC/9", specialty="Endocrinology"); a = reg(adm, "boss@x.co")
    assert a["admin"] is True and d["admin"] is False and pat.get("/api/auth/me").json()["admin"] is False
    x = pat.post("/api/extract", files=[("files", ("a.jpg", io.BytesIO(b"1"), "image/jpeg"))]).json()
    pid = pat.post("/api/import", json={"batch": x["batch"], "new_patient": {"name": "Q"}, "files": x["files"], "records": [{"date": "2026-01-02", "kind": "lab", "title": "L", "data": x["records"][0], "source_files": []}]}).json()["patient"]["id"]
    assert pat.post(f"/api/patients/{pid}/share/{d['id']}").status_code == 409                     # not verified yet
    assert pat.get("/api/admin/doctors").status_code == 403 and doc.get("/api/admin/doctors").status_code == 403    # only admins
    q = adm.get("/api/admin/doctors").json(); assert [r["license"] for r in q] == ["DMC/9"]
    assert adm.post(f"/api/admin/doctors/{d['id']}/verify", json={"approve": True}).json()["verified"] == 1
    assert pat.post(f"/api/patients/{pid}/share/{d['id']}").status_code == 200
    assert doc.get("/api/doctor/patients").json()[0]["name"] == "Q"
    assert adm.get("/api/admin/doctors?status=pending").json() == []
    assert adm.post(f"/api/admin/doctors/{d['id']}/verify", json={"approve": False, "note": "licence not found"}).status_code == 200   # revoke
    assert doc.get("/api/doctor/patients").json() == []                                            # access removed with the badge
    assert adm.post("/api/admin/doctors/99999/verify", json={"approve": True}).status_code == 404
    assert adm.get("/api/admin/doctors?status=bogus").status_code == 422


def test_no_admins_configured_means_nobody_is_admin(monkeypatch):
    monkeypatch.delenv("CAREVAULT_ADMINS", raising=False)
    c = TestClient(app); reg(c, "any@x.co")
    assert c.get("/api/admin/doctors").status_code == 403
