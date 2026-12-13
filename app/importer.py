"""Multi-file AI import in two steps: /extract (read everything, save nothing) then /import (user-reviewed records are stored)."""
import json
import os
import re
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app import ai, analytics, db, scanclean
from app.access import patient_for
from app.auth import require_user
from app.clean import DATE_RX, KINDS, clean

router = APIRouter(prefix="/api", tags=["import"])
MAX_MB = 20
OK_MIME = {"application/pdf", "image/jpeg", "image/png", "image/webp", "image/heic", "image/bmp"}


def uploads():
    return Path(os.environ.get("CAREVAULT_UPLOADS", "uploads"))


@router.post("/extract")
async def extract(files: list[UploadFile] = File(...), gemini_key: str = Form(""), model: str = Form(""), user=Depends(require_user)):
    """Read ALL files together. Nothing is stored in the database yet - the user reviews first."""
    blobs, cleaned = [], []
    for f in files:
        data = await f.read()
        mime = f.content_type if f.content_type in OK_MIME else ("application/pdf" if (f.filename or "").lower().endswith(".pdf") else None)
        if not mime:
            raise HTTPException(415, f"Unsupported file type: {f.filename}")
        if len(data) > MAX_MB * 1024 * 1024:
            raise HTTPException(413, f"{f.filename} is larger than {MAX_MB} MB")
        name, orig = f.filename or "file", data
        if mime != "application/pdf":                       # IMAGES ARE CLEANED FIRST; the AI only ever sees the cleaned copy
            try:
                data, rep = scanclean.clean(data)
                mime = "image/jpeg"
                cleaned.append({"name": name, "ok": True, "steps": rep["steps"]})
            except Exception as e:                           # undecodable image (e.g. HEIC): keep going with the original, say so
                cleaned.append({"name": name, "ok": False, "steps": [f"not cleaned: {e}"]})
        else:
            cleaned.append({"name": name, "ok": True, "steps": ["PDF - used as is"]})
        blobs.append((name, mime, data, orig))
    try:
        out, used = ai.extract([(n, m, d) for n, m, d, _ in blobs], gemini_key or None, model or None)
    except PermissionError as e:
        raise HTTPException(401, str(e))
    except (RuntimeError, ValueError) as e:
        raise HTTPException(503, str(e))
    up = uploads()
    up.mkdir(parents=True, exist_ok=True)
    batch, staged = uuid.uuid4().hex, []
    for i, (name, mime, data, orig) in enumerate(blobs):
        (up / f"{batch}_{i}{'.pdf' if mime == 'application/pdf' else '.jpg'}").write_bytes(data)     # the CLEANED file is what gets stored and shown
        if orig is not data and mime != "application/pdf":
            (up / f"{batch}_{i}_orig{Path(name).suffix.lower() or '.bin'}").write_bytes(orig)
        staged.append({"index": i, "name": name, "mime": mime})
    recs = [clean(r) for r in (out.get("records") or [])]
    return {"model": used, "batch": batch, "files": staged, "cleanup": cleaned, "patient": out.get("patient") or {}, "records": recs,
            "missing": [{"record": i, "field": "date"} for i, r in enumerate(recs) if not r["date"]]}


class ImportRecord(BaseModel):
    date: str
    kind: str = "consult"
    title: str
    data: dict
    source_files: list[int] = []


class ImportIn(BaseModel):
    batch: str
    patient_id: int | None = None
    new_patient: dict | None = None
    records: list[ImportRecord]
    files: list[dict]


def _patient(b, user):
    if b.patient_id:
        return patient_for(user, b.patient_id, write=True)
    if user["role"] != "patient":
        raise HTTPException(403, "Only patient accounts create profiles")
    n = b.new_patient or {}
    if not str(n.get("name", "")).strip():
        raise HTTPException(422, "Patient name is required to create a profile")
    pid = db.insert("patients", owner_id=user["id"], name=n["name"].strip(), dob=n.get("dob"), sex=n.get("sex"), age=n.get("age"), city=n.get("city"), created=time.time())
    return db.one("SELECT * FROM patients WHERE id=?", (pid,))


@router.post("/import")
def do_import(b: ImportIn, user=Depends(require_user)):
    """Step 2: store reviewed records (and their files) against an existing or a brand-new patient profile."""
    if not re.fullmatch(r"[0-9a-f]{32}", b.batch):
        raise HTTPException(422, "Bad batch id")
    for r in b.records:
        if not DATE_RX.fullmatch(r.date):
            raise HTTPException(422, f"A valid date (YYYY-MM-DD or YYYY-MM) is required for: {r.title}")
    p = _patient(b, user)
    stored = {}
    for f in b.files:
        i = int(f["index"])
        src = next(iter(uploads().glob(f"{b.batch}_{i}.*")), None)      # {batch}_{i}.jpg|pdf = cleaned file; *_orig.* never matches
        if src and src.is_file():
            stored[i] = (src, f.get("name"), f.get("mime"))
    ids = []
    for r in b.records:
        rid = db.insert("records", patient_id=p["id"], date=r.date, kind=r.kind if r.kind in KINDS else "consult", title=r.title, data=json.dumps(r.data), source="upload", created=time.time())
        for i in r.source_files:
            if i in stored:
                src, name, mime = stored[i]
                db.insert("files", record_id=rid, patient_id=p["id"], name=name, mime=mime, path=str(src), created=time.time())
        ids.append(rid)
    demo = analytics.demographics([dict(x.data, date=x.date) for x in b.records])    # fill blanks only; never overwrite what the user set
    for col, val in (("age", demo["age"]), ("sex", demo["sex"]), ("dob", demo["dob"])):
        if val and not p.get(col):
            db.q(f"UPDATE patients SET {col}=? WHERE id=?", (int(val) if col == "age" else val, p["id"]))
    db.q("DELETE FROM insights WHERE patient_id=?", (p["id"],))
    db.audit(user["id"], p["id"], "import", f"{len(ids)} records")
    return {"patient": db.one("SELECT * FROM patients WHERE id=?", (p["id"],)), "record_ids": ids}
