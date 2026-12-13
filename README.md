# CareVault

Open-source family health-records portal. Upload PDFs / photos of prescriptions, reports and scans; AI reads them, builds a dated patient profile, trends, health-area views (diabetes, heart, thyroid, ...), AI analysis, and a doctor portal.

```
python3 -m venv .venv && .venv/bin/pip install fastapi "uvicorn[standard]" authlib httpx python-multipart itsdangerous pytest
GEMINI_API_KEY=... CAREVAULT_SECRET=$(openssl rand -hex 32) .venv/bin/uvicorn app.main:app
.venv/bin/pytest -q tests
```
Env: `GEMINI_API_KEY` (free key, aistudio.google.com/api-keys), `GOOGLE_CLIENT_ID/_SECRET`, `FACEBOOK_CLIENT_ID/_SECRET` (enable social sign-in), `CAREVAULT_HTTPS=1` behind TLS, `CAREVAULT_DB`, `CAREVAULT_UPLOADS`.

Not medical advice. Production needs: TLS, encrypted-at-rest storage, a managed database, consent/DPDP-GDPR review, and a medical-device regulatory assessment before clinical use.

## Sign-in methods
| Method | Patients | Doctors | Needs |
|---|---|---|---|
| Google | yes | yes (must then add a registration number) | `GOOGLE_CLIENT_ID/SECRET` |
| Mobile number + SMS code | yes | yes | Twilio (`TWILIO_*`); for local dev `CAREVAULT_DEV_OTP=1` |
| Email + password | yes | yes | nothing |

One person can link several methods to one account (Account page). Doctors start **unverified**; an administrator
(`CAREVAULT_ADMINS`) checks the registration number against the state medical council register and approves them in the
Account page. Patients cannot share records with an unverified doctor; rejecting a doctor removes all their access.

OTP rules: 6 digits, 5-minute life, 5 wrong tries then burned, 3 codes per number and 10 per IP per hour, 45 s between sends;
codes are stored only as HMAC digests. Run with Docker: `cp .env.example .env && docker compose up --build`.
