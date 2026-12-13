"""Administrator tools: doctor verification queue. Admins are set with CAREVAULT_ADMINS (never via the API)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import db
from app.auth import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])


class Decision(BaseModel):
    approve: bool
    note: str = ""


@router.get("/doctors")
def doctors(status: str = "pending", admin=Depends(require_admin)):
    where = {"pending": "verified=0", "verified": "verified=1", "all": "1=1"}.get(status)
    if where is None:
        raise HTTPException(422, "status must be pending, verified or all")
    rows = db.all_(f"SELECT id,name,email,phone,license,specialty,verified,created FROM users WHERE role='doctor' AND {where} ORDER BY created DESC LIMIT 200")
    for r in rows:
        r["patients"] = db.one("SELECT COUNT(*) n FROM shares WHERE doctor_id=?", (r["id"],))["n"]
    return rows


@router.post("/doctors/{uid}/verify")
def verify(uid: int, b: Decision, admin=Depends(require_admin)):
    d = db.one("SELECT * FROM users WHERE id=? AND role='doctor'", (uid,))
    if not d:
        raise HTTPException(404, "Doctor not found")
    db.q("UPDATE users SET verified=? WHERE id=?", (1 if b.approve else 0, uid))
    db.audit(admin["id"], None, "doctor_verified" if b.approve else "doctor_rejected", f"{uid} {b.note}"[:200])
    if not b.approve:                                                  # rejected doctors lose all access to shared patients
        db.q("DELETE FROM shares WHERE doctor_id=?", (uid,))
    return {"id": uid, "verified": int(b.approve)}
