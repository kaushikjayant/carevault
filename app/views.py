"""Read-only analysis views: dashboard, category profiles, AI insights, nearby care, exports."""
import json
import time

from fastapi import APIRouter, Depends, HTTPException, Query

from app import ai, analytics, db, geo
from app.access import patient_for, records_of
from app.auth import require_user
from app.catalog import PROFILE_TITLES, PROFILES
from app.flags import flags

router = APIRouter(prefix="/api/patients/{pid}", tags=["views"])


@router.get("/dashboard")
def dashboard(pid: int, user=Depends(require_user)):
    p = patient_for(user, pid)
    recs = records_of(pid)
    ser = analytics.series(recs)
    latest = analytics.latest_table(ser)
    return {"patient": p, "demographics": analytics.demographics(recs), "counts": {"records": len(recs), "abnormal": sum(1 for r in latest if r["status"] != "ok")},
            "flags": flags(recs), "latest": latest, "series": ser, "timeline": [{k: r[k] for k in ("id", "date", "kind", "title", "doctor", "facility", "summary")} for r in recs],
            "profiles": [{"key": k, "title": PROFILE_TITLES[k], "abnormal": analytics.profile(recs, k)["abnormal"], "tests": len(analytics.profile(recs, k)["tests"])} for k in PROFILES]}


@router.get("/profile/{cat}")
def profile(pid: int, cat: str, user=Depends(require_user)):
    patient_for(user, pid)
    if cat not in PROFILES:
        raise HTTPException(404, "Unknown profile")
    out = analytics.profile(records_of(pid), cat)
    out["title"] = PROFILE_TITLES[cat]
    return out


def _context(p, recs):
    ser = analytics.series(recs)
    return {"patient": {k: p.get(k) for k in ("name", "age", "sex", "dob", "city")}, "alerts": flags(recs),
            "latest_results": [{k: r[k] for k in ("test", "value", "unit", "date", "status")} | {"trend": r["trend"]["verdict"]} for r in analytics.latest_table(ser)],
            "history": [{"date": r["date"], "type": r["kind"], "title": r["title"], "diagnosis": r.get("diagnosis"), "findings": (r.get("findings") or [])[:4]} for r in recs][-25:],
            "current_medicines": [m for r in recs[-4:] for m in (r.get("medicines") or [])][:40]}


@router.post("/insights")
def make_insights(pid: int, refresh: bool = False, gemini_key: str = Query(""), user=Depends(require_user)):
    p = patient_for(user, pid)
    cached = db.one("SELECT * FROM insights WHERE patient_id=?", (pid,))
    if cached and not refresh:
        return json.loads(cached["data"]) | {"cached": True}
    recs = records_of(pid)
    if not recs:
        raise HTTPException(422, "Upload records first")
    try:
        out = ai.insights(_context(p, recs), gemini_key or None)
    except PermissionError as e:
        raise HTTPException(401, str(e))
    except (RuntimeError, ValueError) as e:
        raise HTTPException(503, str(e))
    db.q("INSERT OR REPLACE INTO insights(patient_id,data,created) VALUES(?,?,?)", (pid, json.dumps(out), time.time()))
    db.audit(user["id"], pid, "insights")
    return out | {"cached": False}


@router.get("/nearby")
def nearby(pid: int, kind: str = "lab", radius: int = 5000, place: str = "", user=Depends(require_user)):
    p = patient_for(user, pid)
    lat, lon, label = p.get("lat"), p.get("lon"), p.get("city")
    if place or (lat is None and p.get("city")):
        g = geo.geocode(place or p["city"])
        if not g:
            raise HTTPException(404, "Could not find that place")
        lat, lon, label = g["lat"], g["lon"], g["name"]
        if not place:
            db.q("UPDATE patients SET lat=?,lon=? WHERE id=?", (lat, lon, pid))
    if lat is None:
        raise HTTPException(422, "Set the patient's city first (or pass ?place=)")
    try:
        return {"origin": {"lat": lat, "lon": lon, "label": label}, "kind": kind, "results": geo.nearby(lat, lon, kind, min(max(radius, 500), 25000))}
    except Exception as e:
        raise HTTPException(503, f"Map data is temporarily unavailable ({e})")
