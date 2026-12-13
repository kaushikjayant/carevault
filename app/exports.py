"""Exports: whole record or a single profile (diabetes, heart, ...) as JSON, CSV or a print-ready HTML page."""
import csv
import html
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse

from app import analytics
from app.access import patient_for, records_of
from app.auth import require_user
from app.catalog import PROFILE_TITLES, PROFILES
from app.flags import flags

router = APIRouter(prefix="/api/patients/{pid}/export", tags=["export"])
e = html.escape


def _rows(recs, cat):
    ser = analytics.series(recs)
    from app.catalog import CATEGORIES
    wanted = CATEGORIES.get(cat) if cat else None
    return [(n, p["d"], p["v"], s["unit"], s["ref"][0], s["ref"][1]) for n, s in ser.items() if not wanted or n in wanted for p in s["pts"]]


@router.get("")
def export(pid: int, fmt: str = "json", profile: str = "", user=Depends(require_user)):
    p = patient_for(user, pid)
    if profile and profile not in PROFILES:
        raise HTTPException(404, "Unknown profile")
    recs = records_of(pid)
    if profile:
        names = {t["test"] for t in analytics.profile(recs, profile)["tests"]}
        recs = [r for r in recs if analytics.record_matches(r, profile) or any(analytics.canon(l["test"]) in names for l in r.get("labs", []))]
    title = PROFILE_TITLES.get(profile, "Complete medical record")
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["test", "date", "value", "unit", "ref_low", "ref_high"])
        w.writerows(_rows(records_of(pid), profile))
        return PlainTextResponse(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{profile or "all"}-results.csv"'})
    if fmt == "json":
        return JSONResponse({"patient": {k: p[k] for k in ("name", "age", "sex", "dob", "city")}, "view": title, "records": recs, "alerts": flags(recs)})
    if fmt != "html":
        raise HTTPException(422, "fmt must be json, csv or html")
    ser = analytics.series(records_of(pid))
    wanted = analytics.profile(records_of(pid), profile)["tests"] if profile else None
    rows = "".join(f"<tr><td>{e(t['test'])}</td><td>{t['pts'][-1]['v']:g} {e(t['unit'])}</td><td>{t['status']}</td><td>{e(t['trend']['verdict'])}</td></tr>" for t in (wanted or []))
    tl = "".join(f"<li><b>{e(r['date'])}</b> {e(r['title'])} <i>{e(r.get('doctor') or '')}</i><br>{e(r.get('summary') or '')}</li>" for r in recs)
    body = f"<h1>{e(p['name'])} - {e(title)}</h1><p>{e(str(p.get('age') or ''))} {e(p.get('sex') or '')} {e(p.get('city') or '')}</p><h2>Alerts</h2><ul>{''.join(f'<li><b>{e(f['title'])}</b> {e(f['detail'])}</li>' for f in flags(recs))}</ul><h2>Results</h2><table border=1 cellpadding=4><tr><th>Test</th><th>Latest</th><th>Status</th><th>Trend</th></tr>{rows}</table><h2>Timeline</h2><ul>{tl}</ul>"
    return HTMLResponse(f"<!doctype html><meta charset=utf-8><title>{e(title)}</title><style>body{{font:14px system-ui;margin:24px}}@media print{{@page{{margin:12mm}}}}</style>{body}<script>window.print&&setTimeout(()=>print(),300)</script>")
