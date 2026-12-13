"""Phone numbers (E.164) and one-time-password helpers. No network here."""
import hmac
import hashlib
import re
import secrets


def normalise(raw):
    """'98765 43210' / '09876543210' / '+91 98765-43210' -> '+919876543210'. None when it cannot be a phone number."""
    s = re.sub(r"[\s\-().]", "", str(raw or ""))
    if not s:
        return None
    if s.startswith("+"):
        digits = s[1:]
    elif s.startswith("00"):
        digits = s[2:]
    elif re.fullmatch(r"[6-9]\d{9}", s):                 # Indian mobile without country code
        digits = "91" + s
    elif re.fullmatch(r"0[6-9]\d{9}", s):
        digits = "91" + s[1:]
    elif re.fullmatch(r"91[6-9]\d{9}", s):
        digits = s
    else:
        return None
    if not digits.isdigit() or not 8 <= len(digits) <= 15 or digits.startswith("0"):
        return None
    if digits.startswith("91") and len(digits) == 12 and digits[2] not in "6789":
        return None
    return "+" + digits


def new_code():
    return f"{secrets.randbelow(10 ** 6):06d}"


def digest(secret, phone, code):
    return hmac.new(secret.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def same(a, b):
    return hmac.compare_digest(a, b)


def mask(phone):
    return phone[:3] + "*" * max(0, len(phone) - 6) + phone[-3:]
