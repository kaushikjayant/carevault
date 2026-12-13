"""Gemini client: document extraction and clinical insights. Key comes from GEMINI_API_KEY (server) or per-request (BYO key).
Every generative output is labelled AI-generated and must not be treated as medical advice."""
import base64
import json
import os
import re

import httpx

MODELS = ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-flash-latest"]
URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"

EXTRACT_PROMPT = """You are a careful medical-records data extractor for Indian clinic and hospital documents (printed or handwritten, English or Hindi).
You receive N files in order. They may be pages of one document or different documents. Return ONLY JSON: {"patient":{"name":str|null,"age":number|null,"sex":"F"|"M"|null,"dob":"YYYY-MM-DD"|null},"records":[...]}.
One record per distinct visit/report/date; merge pages of the same report. Record keys: date ("YYYY-MM-DD", "YYYY-MM", or null - Indian dates are DD/MM/YYYY), kind (consult|lab|imaging|admit|kit),
title, doctor, facility, summary, diagnosis, findings[], vitals{sys,dia,pulse,spo2,rr}, lvef(number|null), labs[{test,value(number),unit,lo,hi}], medicines[{name,composition,dose,frequency,duration,instructions}],
tests_ordered[], followup, ocr_text (faithful transcription), source_files[indices], uncertain[]. Copy numbers exactly; use null instead of guessing; never invent a date."""

INSIGHT_PROMPT = """You are a clinical decision-support assistant writing for a patient's family and their doctor. Using ONLY the structured data supplied (do not invent values),
return JSON: {"summary":str (5-8 sentences, plain language),"key_issues":[{"issue":str,"why_it_matters":str,"evidence":str}],
"prognosis":{"outlook":str,"factors_improving":[str],"factors_worsening":[str],"confidence":"low"|"moderate"},
"predictions":[{"risk":str,"timeframe":str,"likelihood":"low"|"moderate"|"high","reasoning":str}],
"suggested_tests":[{"test":str,"reason":str,"urgency":"routine"|"soon"|"urgent"}],
"suggested_specialists":[{"specialty":str,"reason":str,"urgency":"routine"|"soon"|"urgent"}],
"lifestyle":[str],"questions_for_doctor":[str],"red_flags":[str] (symptoms that need emergency care)}.
Be specific to this patient. State uncertainty honestly. Never recommend starting/stopping/changing a prescription - suggest discussing it with the doctor instead."""

DISCLAIMER = "AI-generated from the uploaded records. It is decision support, not a diagnosis or treatment advice. Always confirm with a qualified doctor."


def _key(user_key=None):
    k = user_key or os.environ.get("GEMINI_API_KEY")
    if not k:
        raise RuntimeError("No Gemini API key configured (set GEMINI_API_KEY on the server or supply your own key).")
    return k


def _parse(t):
    t = re.sub(r"^```(?:json)?|```$", "", (t or "").strip(), flags=re.I | re.M).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        a, b = t.find("{"), t.rfind("}")
        if a >= 0 and b > a:
            return json.loads(t[a:b + 1])
        raise ValueError("Model did not return JSON")


def generate(parts, key=None, preferred=None, timeout=120.0):
    """Try the preferred model, then fall back on quota / availability errors. Returns (json, model)."""
    k, last = _key(key), None
    order = ([preferred] if preferred else []) + [m for m in MODELS if m != preferred]
    for m in order:
        try:
            r = httpx.post(URL.format(m=m), headers={"x-goog-api-key": k, "Content-Type": "application/json"}, timeout=timeout,
                           json={"contents": [{"role": "user", "parts": parts}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0}})
            if r.status_code in (401, 403) or (r.status_code == 400 and "api key" in r.text.lower()):
                raise PermissionError("Gemini API key rejected")
            if r.status_code != 200:
                last = RuntimeError(f"{m}: HTTP {r.status_code}")
                continue
            c = (r.json().get("candidates") or [{}])[0]
            txt = "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []))
            if not txt:
                last = RuntimeError(f"{m}: empty response")
                continue
            return _parse(txt), m
        except (httpx.HTTPError, ValueError) as e:
            last = e
    raise last or RuntimeError("No model responded")


def extract(files, key=None, preferred=None):
    """files: [(name, mime, bytes)] -> ({patient, records}, model)."""
    parts = []
    for i, (name, mime, data) in enumerate(files):
        parts += [{"text": f"file {i}: {name}"}, {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}}]
    out, model = generate(parts + [{"text": EXTRACT_PROMPT}], key, preferred)
    if isinstance(out, list):
        out = {"patient": {}, "records": out}
    return out, model


def insights(context: dict, key=None):
    out, model = generate([{"text": INSIGHT_PROMPT + "\n\nPATIENT DATA (JSON):\n" + json.dumps(context, ensure_ascii=False)[:60000]}], key)
    out["model"], out["disclaimer"] = model, DISCLAIMER
    return out
