"""SMS delivery. Providers: Twilio (TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / TWILIO_FROM) or a dev console (CAREVAULT_DEV_OTP=1).
With neither configured, sending fails with a clear error instead of silently pretending - a login code must never go nowhere."""
import logging
import os

import httpx

log = logging.getLogger("carevault.sms")


class SmsNotConfigured(RuntimeError):
    pass


def dev_mode():
    return os.environ.get("CAREVAULT_DEV_OTP") == "1"


def provider():
    if os.environ.get("TWILIO_ACCOUNT_SID") and os.environ.get("TWILIO_AUTH_TOKEN") and os.environ.get("TWILIO_FROM"):
        return "twilio"
    return "dev" if dev_mode() else None


def send(phone, text):
    """Returns the provider name used. Raises SmsNotConfigured / RuntimeError."""
    prov = provider()
    if prov == "twilio":
        sid = os.environ["TWILIO_ACCOUNT_SID"]
        r = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", auth=(sid, os.environ["TWILIO_AUTH_TOKEN"]),
                       data={"To": phone, "From": os.environ["TWILIO_FROM"], "Body": text}, timeout=15)
        if r.status_code >= 300:
            raise RuntimeError(f"SMS provider rejected the message (HTTP {r.status_code})")
        return "twilio"
    if prov == "dev":
        log.warning("DEV OTP to %s: %s", phone, text)
        return "dev"
    raise SmsNotConfigured("SMS sign-in is not configured on this server (set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM).")
