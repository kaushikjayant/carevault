"""Deterministic analytics over a patient's records: series, trends, category profiles. No AI here -
numbers shown to users must come from the documents, never from a model."""
import re
from datetime import date

from app.catalog import ALIASES, CATEGORIES, DEFAULT_REF, KEYWORDS


def canon(name):
    n = (name or "").strip()
    for rx, c in ALIASES:
        if re.search(rx, n, re.I):
            return c
    return n


def num(v):
    try:
        if v is None or v == "":
            return None
        if isinstance(v, str) and re.fullmatch(r"\s*\d+(\.\d+)?\s*[-\u2013]\s*\d+(\.\d+)?\s*%?\s*", v):
            a, b = re.findall(r"\d+(?:\.\d+)?", v)
            return (float(a) + float(b)) / 2
        return float(str(v).replace(",", "").replace("%", ""))
    except ValueError:
        return None


def pdate(s):
    p = [int(x) for x in str(s).split("-")]
    return date(p[0], p[1] if len(p) > 1 else 1, p[2] if len(p) > 2 else 1)


def series(records):
    """-> {name: {unit, ref:[lo,hi], pts:[{d,v,rec}]}} sorted by date, de-duplicated."""
    out = {}
    def add(n, unit, ref, d, v, rid):
        s = out.setdefault(n, {"unit": unit or "", "ref": [None, None], "pts": []})
        if ref != [None, None] and s["ref"] == [None, None]:
            s["ref"] = ref
        if not any(p["d"] == d and abs(p["v"] - v) < 1e-9 for p in s["pts"]):
            s["pts"].append({"d": d, "v": v, "rec": rid})
    for r in records:
        for l in r.get("labs", []) or []:
            v = num(l.get("value"))
            if v is not None and l.get("test"):
                add(canon(l["test"]), l.get("unit", ""), [num(l.get("lo")), num(l.get("hi"))], r["date"], v, r.get("id"))
        if num(r.get("lvef")) is not None:
            add("LVEF", "%", [50, None], r["date"], num(r["lvef"]), r.get("id"))
        vit = r.get("vitals") or {}
        if num(vit.get("spo2")) is not None:
            add("SpO2", "%", [95, None], r["date"], num(vit["spo2"]), r.get("id"))
    for n, s in out.items():
        if s["ref"] == [None, None] and n in DEFAULT_REF:
            s["ref"] = list(DEFAULT_REF[n])
        s["pts"].sort(key=lambda p: pdate(p["d"]))
    return out


def status(v, ref):
    lo, hi = ref
    return "low" if lo is not None and v < lo else ("high" if hi is not None and v > hi else "ok")


def dist(v, ref):
    lo, hi = ref
    return (lo - v) if lo is not None and v < lo else ((v - hi) if hi is not None and v > hi else 0)


def trend(s):
    p = s["pts"]
    if len(p) < 2:
        return {"dir": "single", "pct": None, "verdict": "single result"}
    a, z = p[0]["v"], p[-1]["v"]
    pct = (z - a) / abs(a) * 100 if a else None
    da, dz = dist(a, s["ref"]), dist(z, s["ref"])
    if abs(pct or 0) < 3:
        verdict = "stable"
    else:
        verdict = "improving" if dz < da else ("worsening" if dz > da else "stable")
    return {"dir": "up" if z > a else "down" if z < a else "flat", "pct": None if pct is None else round(pct, 1), "verdict": verdict}


def latest_table(ser):
    rows = []
    for n, s in ser.items():
        z = s["pts"][-1]
        rows.append({"test": n, "value": z["v"], "unit": s["unit"], "date": z["d"], "ref": s["ref"], "status": status(z["v"], s["ref"]), "trend": trend(s), "n": len(s["pts"])})
    return sorted(rows, key=lambda r: (r["status"] == "ok", r["test"]))


def record_matches(rec, cat):
    blob = " ".join([rec.get("title", ""), rec.get("diagnosis") or "", rec.get("summary") or "", " ".join(rec.get("findings") or []),
                     " ".join(m.get("name", "") + " " + (m.get("composition") or "") for m in rec.get("medicines") or [])])
    return bool(re.search(KEYWORDS.get(cat, "$^"), blob, re.I))


def profile(records, cat):
    """A category view: tests, abnormal count, matching records, matching medicines."""
    ser = series(records)
    tests = [dict(test=n, unit=ser[n]["unit"], ref=ser[n]["ref"], pts=ser[n]["pts"], trend=trend(ser[n]), status=status(ser[n]["pts"][-1]["v"], ser[n]["ref"]))
             for n in CATEGORIES.get(cat, []) if n in ser]
    recs = [r for r in records if record_matches(r, cat)]
    meds = {}
    for r in sorted(recs, key=lambda r: pdate(r["date"])):
        for m in r.get("medicines") or []:
            if re.search(KEYWORDS.get(cat, "$^"), m.get("name", "") + " " + (m.get("composition") or ""), re.I):
                meds[m["name"]] = {"name": m["name"], "dose": m.get("dose"), "frequency": m.get("frequency"), "date": r["date"]}
    return {"category": cat, "tests": tests, "abnormal": sum(1 for t in tests if t["status"] != "ok"),
            "records": [{"id": r.get("id"), "date": r["date"], "title": r["title"], "kind": r["kind"]} for r in sorted(recs, key=lambda r: pdate(r["date"]), reverse=True)][:12],
            "medicines": list(meds.values())}


def demographics(records):
    """Best guess of patient age/sex/dob from the documents (newest first)."""
    d = {"age": None, "sex": None, "dob": None}
    for r in sorted(records, key=lambda r: pdate(r["date"]), reverse=True):
        d["age"] = d["age"] or num(r.get("patientAge"))
        d["sex"] = d["sex"] or (r.get("patientSex") or None)
        d["dob"] = d["dob"] or (r.get("patientDob") or None)
    return d
