"""Normalise one AI-extracted record. A missing / invalid date stays '' so the UI can ask for it."""
import re

from app import analytics

KINDS = {"consult", "lab", "imaging", "admit", "kit"}
DATE_RX = re.compile(r"\d{4}(-\d{2}){0,2}")


def clean(raw):
    A = lambda x: x if isinstance(x, list) else []
    date = raw.get("date") or ""
    if not DATE_RX.fullmatch(date):
        date = ""
    return {"date": date, "kind": raw.get("kind") if raw.get("kind") in KINDS else "consult", "title": str(raw.get("title") or "Uploaded record"),
            "doctor": raw.get("doctor") or "", "facility": raw.get("facility") or "", "summary": raw.get("summary") or "", "diagnosis": raw.get("diagnosis") or "",
            "findings": [str(x) for x in A(raw.get("findings"))], "vitals": raw.get("vitals") if isinstance(raw.get("vitals"), dict) else {},
            "lvef": analytics.num(raw.get("lvef")),
            "labs": [{"test": str(l.get("test", "")), "value": analytics.num(l.get("value")), "unit": str(l.get("unit") or ""), "lo": analytics.num(l.get("lo")), "hi": analytics.num(l.get("hi"))}
                     for l in A(raw.get("labs")) if l.get("test") and analytics.num(l.get("value")) is not None],
            "medicines": [{k: m.get(k) or "" for k in ("name", "composition", "dose", "frequency", "duration", "instructions")} for m in A(raw.get("medicines")) if m.get("name")],
            "tests": [str(x) for x in A(raw.get("tests_ordered"))], "followup": raw.get("followup") or "", "ocr": str(raw.get("ocr_text") or ""),
            "uncertain": [str(x) for x in A(raw.get("uncertain"))],
            "source_files": [int(i) for i in A(raw.get("source_files")) if isinstance(i, (int, float))],
            "patientAge": analytics.num(raw.get("patient_age")), "patientSex": raw.get("patient_sex") or "", "patientDob": raw.get("patient_dob") or ""}
