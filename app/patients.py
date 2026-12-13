"""Patients and records CRUD, file download."""
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import db
from app.access import patient_for, records_of
from app.auth import require_user

router = APIRouter(prefix="/api", tags=["patients"])


class PatientIn(BaseModel):
    name: str
    dob: str | None = None
    sex: str | None = None
    age: int | None = None
    city: str | None = None


class PatientPatch(BaseModel):
    name: str | None = None
    dob: str | None = None
    sex: str | None = None
    age: int | None = None
    city: str | None = None
    lat: float | None = None
    lon: float | None = None


@router.get("/patients")
def list_patients(user=Depends(require_user)):
    if user["role"] == "doctor":
        return db.all_("SELECT p.* FROM patients p JOIN shares s ON s.patient_id=p.id WHERE s.doctor_id=? ORDER BY p.name", (user["id"],))
    return db.all_("SELECT * FROM patients WHERE owner_id=? ORDER BY name", (user["id"],))


@router.post("/patients")
def create_patient(b: PatientIn, user=Depends(require_user)):
    if user["role"] != "patient":
        raise HTTPException(403, "Only patient accounts create profiles")
    if not b.name.strip():
        raise HTTPException(422, "Name is required")
    pid = db.insert("patients", owner_id=user["id"], name=b.name.strip(), dob=b.dob, sex=b.sex, age=b.age, city=b.city, created=time.time())
    return db.one("SELECT * FROM patients WHERE id=?", (pid,))


@router.patch("/patients/{pid}")
def patch_patient(pid: int, b: PatientPatch, user=Depends(require_user)):
    patient_for(user, pid, write=True)
    for k, v in b.model_dump(exclude_none=True).items():
        db.q(f"UPDATE patients SET {k}=? WHERE id=?", (v, pid))
    return db.one("SELECT * FROM patients WHERE id=?", (pid,))


@router.delete("/patients/{pid}")
def delete_patient(pid: int, user=Depends(require_user)):
    patient_for(user, pid, write=True)
    for f in db.all_("SELECT path FROM files WHERE patient_id=?", (pid,)):
        Path(f["path"]).unlink(missing_ok=True)
    db.q("DELETE FROM patients WHERE id=?", (pid,))
    db.audit(user["id"], pid, "patient_deleted")
    return {"ok": True}


@router.get("/patients/{pid}/records")
def get_records(pid: int, user=Depends(require_user)):
    patient_for(user, pid)
    recs = records_of(pid)
    for r in recs:
        r["files"] = [f["id"] for f in db.all_("SELECT id FROM files WHERE record_id=? ORDER BY id", (r["id"],))]
    return recs


@router.delete("/records/{rid}")
def delete_record(rid: int, user=Depends(require_user)):
    r = db.one("SELECT * FROM records WHERE id=?", (rid,))
    if not r:
        raise HTTPException(404, "Record not found")
    patient_for(user, r["patient_id"], write=True)
    for f in db.all_("SELECT path FROM files WHERE record_id=?", (rid,)):
        Path(f["path"]).unlink(missing_ok=True)
    db.q("DELETE FROM records WHERE id=?", (rid,))
    db.audit(user["id"], r["patient_id"], "record_deleted", str(rid))
    return {"ok": True}


@router.get("/files/{fid}")
def get_file(fid: int, user=Depends(require_user)):
    f = db.one("SELECT * FROM files WHERE id=?", (fid,))
    if not f:
        raise HTTPException(404, "File not found")
    patient_for(user, f["patient_id"])
    return FileResponse(f["path"], media_type=f["mime"])
