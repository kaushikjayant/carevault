"""Authorisation rules in one place. Patients: only profiles they own. Doctors: only patients who shared with them."""
from fastapi import HTTPException

from app import db


def patient_for(user, pid: int, write=False):
    p = db.one("SELECT * FROM patients WHERE id=?", (pid,))
    if not p:
        raise HTTPException(404, "Patient not found")
    if p["owner_id"] == user["id"]:
        return p
    if user["role"] == "doctor" and not write and db.one("SELECT 1 x FROM shares WHERE patient_id=? AND doctor_id=?", (pid, user["id"])):
        db.audit(user["id"], pid, "doctor_view")
        return p
    raise HTTPException(403, "You do not have access to this patient")


def records_of(pid: int):
    rows = db.all_("SELECT * FROM records WHERE patient_id=? ORDER BY date ASC, id ASC", (pid,))
    return [db.record_row(r) for r in rows]
