import io
from fastapi.testclient import TestClient

from app import ai, db
from app.main import app

FAKE = {"patient": {"name": "Test Patient", "age": 69, "sex": "F", "dob": None},
        "records": [
            {"date": "2026-12-03", "kind": "imaging", "title": "Echo", "doctor": "Dr S", "facility": "X", "summary": "s", "diagnosis": "Severe LV dysfunction", "findings": ["LVEF 15-20%"], "lvef": "15-20", "labs": [], "medicines": [], "source_files": [0, 1], "patient_age": 69, "patient_sex": "F"},
            {"date": None, "kind": "lab", "title": "Labs", "labs": [{"test": "Glycosylated Hemoglobin", "value": "9.5", "unit": "%", "lo": 4.2, "hi": 5.7}, {"test": "NT-ProBNP", "value": 4947, "unit": "pg/mL", "lo": None, "hi": 125}], "medicines": [{"name": "Gluxit-M", "composition": "Dapagliflozin+Metformin"}], "source_files": [2]}]}


def client():
    return TestClient(app)


def reg(c, email, role="patient", **kw):
    r = c.post("/api/auth/register", json={"email": email, "password": "password123", "name": email.split("@")[0], "role": role, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_auth_rules():
    c = client()
    assert c.get("/api/patients").status_code == 401
    assert c.post("/api/auth/register", json={"email": "bad", "password": "password123"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "a@b.co", "password": "short"}).status_code == 422
    assert c.post("/api/auth/register", json={"email": "d@b.co", "password": "password123", "role": "doctor"}).status_code == 422   # licence required
    reg(c, "p1@b.co")
    assert c.post("/api/auth/register", json={"email": "p1@b.co", "password": "password123"}).status_code == 409
    c.post("/api/auth/logout")
    assert c.post("/api/auth/login", json={"email": "p1@b.co", "password": "nope"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": "P1@b.co", "password": "password123"}).status_code == 200
    assert c.get("/api/auth/login/google", follow_redirects=False).status_code == 501      # not configured -> clear error, no crash


def test_import_flow_and_views(monkeypatch):
    monkeypatch.setattr(ai, "extract", lambda files, key=None, preferred=None: (FAKE, "gemini-test"))
    c = client(); reg(c, "p2@b.co")
    files = [("files", ("a.jpg", io.BytesIO(b"\xff\xd8x"), "image/jpeg")), ("files", ("b.jpg", io.BytesIO(b"\xff\xd8y"), "image/jpeg")), ("files", ("c.pdf", io.BytesIO(b"%PDF-1"), "application/pdf"))]
    r = c.post("/api/extract", files=files); assert r.status_code == 200, r.text
    x = r.json(); assert len(x["records"]) == 2 and x["missing"] == [{"record": 1, "field": "date"}]
    assert x["patient"]["name"] == "Test Patient" and x["records"][0]["lvef"] == 17.5
    # bad type + date enforcement
    assert c.post("/api/extract", files=[("files", ("x.exe", io.BytesIO(b"MZ"), "application/octet-stream"))]).status_code == 415
    body = {"batch": x["batch"], "new_patient": {"name": "Test Patient", "city": "Springfield"}, "files": x["files"],
            "records": [{"date": rec["date"], "kind": rec["kind"], "title": rec["title"], "data": rec, "source_files": rec["source_files"]} for rec in x["records"]]}
    assert c.post("/api/import", json=body).status_code == 422                      # second record has no date -> refused
    body["records"][1]["date"] = "2026-11-13"
    r = c.post("/api/import", json=body); assert r.status_code == 200, r.text
    pid = r.json()["patient"]["id"]; assert r.json()["patient"]["age"] == 69 and r.json()["patient"]["sex"] == "F"      # profile filled from documents
    recs = c.get(f"/api/patients/{pid}/records").json()
    assert [r["date"] for r in recs] == ["2026-11-13", "2026-12-03"]                # chronological
    assert recs[0]["files"] and recs[1]["files"]
    assert c.get(f"/api/files/{recs[1]['files'][0]}").status_code == 200
    d = c.get(f"/api/patients/{pid}/dashboard").json()
    assert {"HbA1c", "NT-proBNP", "LVEF"} <= set(d["series"]) and d["counts"]["abnormal"] >= 3 and d["flags"][0]["level"] == "high"
    assert any(p["key"] == "diabetes" and p["abnormal"] == 1 for p in d["profiles"])
    prof = c.get(f"/api/patients/{pid}/profile/diabetes").json(); assert prof["medicines"][0]["name"] == "Gluxit-M"
    assert c.get(f"/api/patients/{pid}/profile/nope").status_code == 404
    csv = c.get(f"/api/patients/{pid}/export?fmt=csv&profile=heart"); assert csv.status_code == 200 and "NT-proBNP" in csv.text and "HbA1c" not in csv.text
    assert "<h1>" in c.get(f"/api/patients/{pid}/export?fmt=html&profile=diabetes").text
    assert c.get(f"/api/patients/{pid}/export?fmt=pdf").status_code == 422


def test_doctor_access_and_privacy(monkeypatch):
    monkeypatch.setattr(ai, "extract", lambda files, key=None, preferred=None: (FAKE, "m"))
    pa, pb, dc = client(), client(), client()
    reg(pa, "owner@b.co"); reg(pb, "stranger@b.co"); doc = reg(dc, "doc@b.co", role="doctor", license="DMC/1", specialty="Cardiology")
    r = pa.post("/api/extract", files=[("files", ("a.jpg", io.BytesIO(b"1"), "image/jpeg"))]).json()
    recs = [dict(x, date=x["date"] or "2026-11-13") for x in r["records"]]
    pid = pa.post("/api/import", json={"batch": r["batch"], "new_patient": {"name": "Zed Patient"}, "files": r["files"], "records": [{"date": x["date"], "kind": x["kind"], "title": x["title"], "data": x, "source_files": []} for x in recs]}).json()["patient"]["id"]
    assert pb.get(f"/api/patients/{pid}/records").status_code == 403                 # other patient: no
    assert dc.get(f"/api/patients/{pid}/records").status_code == 403                 # doctor without share: no
    assert dc.get("/api/doctor/patients").json() == []
    assert pa.get("/api/doctor/patients").status_code == 403                         # patients cannot use doctor portal
    assert pa.post(f"/api/patients/{pid}/share/{doc['id']}").status_code == 409          # unverified doctors cannot receive records
    db.q("UPDATE users SET verified=1 WHERE id=?", (doc["id"],))                           # (admin approval is covered in test_admin.py)
    assert pa.post(f"/api/patients/{pid}/share/{doc['id']}").status_code == 200
    assert dc.get(f"/api/patients/{pid}/records").status_code == 200
    s = dc.get("/api/doctor/patients?q=zed").json(); assert len(s) == 1 and s[0]["name"] == "Zed Patient" and s[0]["alerts"] >= 1
    assert dc.get("/api/doctor/patients?q=nobody").json() == []
    assert dc.delete(f"/api/records/{recs and 1}").status_code == 403                # doctors are read-only
    assert dc.get(f"/api/doctor/patients/{pid}/summary").json()["alerts"]
    assert pa.delete(f"/api/patients/{pid}/share/{doc['id']}").status_code == 200
    assert dc.get(f"/api/patients/{pid}/records").status_code == 403                 # revoked


def test_nearby_without_network(monkeypatch):
    from app import geo
    monkeypatch.setattr(geo, "geocode", lambda p: {"lat": 28.42, "lon": 77.31, "name": p})
    monkeypatch.setattr(geo, "nearby", lambda la, lo, kind, radius: [{"name": "Lab A", "kind": kind, "km": 0.4}])
    c = client(); reg(c, "geo@b.co"); pid = c.post("/api/patients", json={"name": "G", "city": "Springfield"}).json()["id"]
    j = c.get(f"/api/patients/{pid}/nearby?kind=lab").json(); assert j["results"][0]["name"] == "Lab A"
    assert c.post("/api/patients", json={"name": " "}).status_code == 422


def test_images_are_cleaned_before_ai_and_cleaned_copy_is_stored(monkeypatch):
    """The AI must receive the cleaned image (not the raw photo) and the portal must store/serve the cleaned one."""
    import cv2
    import numpy as np
    # synthetic phone photo: dark table, tilted bright page with text lines and a shadow band
    img = np.full((1200, 900, 3), 40, np.uint8)
    page = np.full((900, 640, 3), 225, np.uint8)
    for y in range(80, 860, 40):
        cv2.putText(page, "Lab result 12.3 mg/dL", (30, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (20, 20, 20), 2)
    page[:, 250:420] = (page[:, 250:420] * 0.55).astype(np.uint8)                  # shadow stripe
    M = cv2.getRotationMatrix2D((320, 450), 4, 1)
    page = cv2.warpAffine(page, M, (640, 900), borderValue=(40, 40, 40))
    img[150:1050, 130:770] = page
    raw = cv2.imencode(".jpg", img)[1].tobytes()
    seen = {}

    def fake(files, key=None, preferred=None):
        seen["files"] = files
        return ({"patient": {"name": "T"}, "records": [{"date": "2026-01-02", "kind": "lab", "title": "L", "labs": [{"test": "X", "value": 1, "unit": "u"}], "source_files": [0]}]}, "m")
    monkeypatch.setattr(ai, "extract", fake)
    c = client(); reg(c, "clean@b.co")
    r = c.post("/api/extract", files=[("files", ("photo.jpg", io.BytesIO(raw), "image/jpeg"))])
    assert r.status_code == 200, r.text
    x = r.json()
    got = seen["files"][0][2]
    assert got != raw and x["cleanup"][0]["ok"] and "shadows removed" in " ".join(x["cleanup"][0]["steps"])
    g = cv2.cvtColor(cv2.imdecode(np.frombuffer(got, np.uint8), 1), cv2.COLOR_BGR2GRAY)
    assert g.shape[0] < 1100 and np.mean(g > 200) > 0.6                              # cropped to the page and white
    bl = [np.percentile(g[i:i + g.shape[0] // 8, j:j + g.shape[1] // 8], 70) for i in range(0, g.shape[0] - 8, g.shape[0] // 8) for j in range(0, g.shape[1] - 8, g.shape[1] // 8)]
    assert np.std(bl) / np.mean(bl) < 0.06                                           # shadow stripe gone
    body = {"batch": x["batch"], "new_patient": {"name": "T"}, "files": x["files"], "records": [{"date": "2026-01-02", "kind": "lab", "title": "L", "data": x["records"][0], "source_files": [0]}]}
    pid = c.post("/api/import", json=body).json()["patient"]["id"]
    fid = c.get(f"/api/patients/{pid}/records").json()[0]["files"][0]
    served = c.get(f"/api/files/{fid}").content
    assert served == got                                                             # views use the cleaned image
    # an undecodable image must not break the import; it is reported as not cleaned
    r2 = c.post("/api/extract", files=[("files", ("bad.jpg", io.BytesIO(b"\xff\xd8junk"), "image/jpeg"))])
    assert r2.status_code == 200 and r2.json()["cleanup"][0]["ok"] is False
