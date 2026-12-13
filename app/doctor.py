"""Doctor portal: patients share with a doctor; doctors search only their shared patients; every access is audited."""
from fastapi import APIRouter, Depends, HTTPException

from app import analytics, db
from app.access import patient_for, records_of
from app.auth import require_doctor, require_user
from app.flags import flags

router = APIRouter(prefix="/api", tags=["doctor"])


@router.get("/doctors")
def find_doctors(q: str = "", user=Depends(require_user)):
    like = f"%{q.strip().lower()}%"
    return db.all_("SELECT id,name,specialty,verified FROM users WHERE role='doctor' AND (lower(name) LIKE ? OR lower(specialty) LIKE ? OR lower(email)=?) ORDER BY verified DESC,name LIMIT 20", (like, like, q.strip().lower()))


@router.post("/patients/{pid}/share/{doctor_id}")
def share(pid: int, doctor_id: int, user=Depends(require_user)):
    patient_for(user, pid, write=True)
    d = db.one("SELECT id, verified FROM users WHERE id=? AND role='doctor'", (doctor_id,))
    if not d:
        raise HTTPException(404, "Doctor not found")
    if not d["verified"]:
        raise HTTPException(409, "This doctor has not been verified yet, so records cannot be shared with them.")
    db.q("INSERT OR IGNORE INTO shares(patient_id,doctor_id,created) VALUES(?,?,strftime('%s','now'))", (pid, doctor_id))
    db.audit(user["id"], pid, "share", str(doctor_id))
    return {"ok": True}


@router.delete("/patients/{pid}/share/{doctor_id}")
def unshare(pid: int, doctor_id: int, user=Depends(require_user)):
    patient_for(user, pid, write=True)
    db.q("DELETE FROM shares WHERE patient_id=? AND doctor_id=?", (pid, doctor_id))
    db.audit(user["id"], pid, "unshare", str(doctor_id))
    return {"ok": True}


@router.get("/patients/{pid}/shares")
def shares(pid: int, user=Depends(require_user)):
    patient_for(user, pid, write=True)
    return db.all_("SELECT u.id,u.name,u.specialty,u.verified FROM shares s JOIN users u ON u.id=s.doctor_id WHERE s.patient_id=?", (pid,))


@router.get("/doctor/patients")
def my_patients(q: str = "", user=Depends(require_doctor)):
    rows = db.all_("SELECT p.* FROM patients p JOIN shares s ON s.patient_id=p.id WHERE s.doctor_id=? AND lower(p.name) LIKE ? ORDER BY p.name", (user["id"], f"%{q.strip().lower()}%"))
    out = []
    for p in rows:
        recs = records_of(p["id"])
        fl = flags(recs)
        out.append({**p, "records": len(recs), "last_visit": max((r["date"] for r in recs), default=None), "alerts": len(fl), "top_alert": fl[0]["title"] if fl else None, "urgent": any(f["level"] == "high" for f in fl)})
    return sorted(out, key=lambda x: (not x["urgent"], x["name"]))


@router.get("/doctor/patients/{pid}/summary")
def doctor_summary(pid: int, user=Depends(require_doctor)):
    """Clinician view: alerts first, then abnormal results with trends, active medicines, the last few encounters."""
    p = patient_for(user, pid)
    recs = records_of(pid)
    latest = analytics.latest_table(analytics.series(recs))
    meds = {}
    for r in recs:
        for m in r.get("medicines") or []:
            meds[m["name"]] = {**m, "since": meds.get(m["name"], {}).get("since", r["date"]), "last": r["date"]}
    return {"patient": p, "demographics": analytics.demographics(recs), "alerts": flags(recs), "abnormal": [r for r in latest if r["status"] != "ok"], "normal": [r for r in latest if r["status"] == "ok"],
            "medicines": sorted(meds.values(), key=lambda m: m["last"], reverse=True)[:30],
            "encounters": [{k: r.get(k) for k in ("id", "date", "kind", "title", "doctor", "facility", "summary", "diagnosis")} for r in recs[-10:]][::-1]}
