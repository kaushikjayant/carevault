# CareVault

Open-source family health-records portal. Upload PDFs / photos of prescriptions, reports and scans; AI reads them, builds a dated patient profile, trends, health-area views (diabetes, heart, thyroid, ...), AI analysis, and a doctor portal.

```
python3 -m venv .venv && .venv/bin/pip install fastapi "uvicorn[standard]" authlib httpx python-multipart itsdangerous pytest
GEMINI_API_KEY=... CAREVAULT_SECRET=$(openssl rand -hex 32) .venv/bin/uvicorn app.main:app
.venv/bin/pytest -q tests
```
Env: `GEMINI_API_KEY` (free key, aistudio.google.com/api-keys), `GOOGLE_CLIENT_ID/_SECRET`, `FACEBOOK_CLIENT_ID/_SECRET` (enable social sign-in), `CAREVAULT_HTTPS=1` behind TLS, `CAREVAULT_DB`, `CAREVAULT_UPLOADS`.

Not medical advice. Production needs: TLS, encrypted-at-rest storage, a managed database, consent/DPDP-GDPR review, and a medical-device regulatory assessment before clinical use.
