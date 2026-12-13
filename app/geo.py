"""Location services on free OpenStreetMap data: geocode a city/area (Nominatim) and find nearby labs / hospitals / doctors (Overpass).
Public instances are rate-limited, so results are cached in-process and we try several Overpass mirrors."""
import math
import time

import httpx

UA = "CareVault/0.1 (open-source health records project)"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
_CACHE = {}
TTL = 6 * 3600

KINDS = {
    "lab": '["healthcare"="laboratory"]',
    "hospital": '["amenity"="hospital"]',
    "clinic": '["amenity"~"clinic|doctors"]',
    "diagnostic": '["healthcare"~"laboratory|centre"]["healthcare:speciality"~"radiology|diagnostic"]',
}


def _cached(key, fn):
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    val = fn()
    _CACHE[key] = (time.time(), val)
    return val


def geocode(place):
    def go():
        r = httpx.get("https://nominatim.openstreetmap.org/search", params={"q": place, "format": "json", "limit": 1}, headers={"User-Agent": UA}, timeout=15)
        r.raise_for_status()
        d = r.json()
        return {"lat": float(d[0]["lat"]), "lon": float(d[0]["lon"]), "name": d[0].get("display_name", place)} if d else None
    return _cached("g:" + place.lower().strip(), go)


def km(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


def nearby(lat, lon, kind="lab", radius=5000, limit=12):
    sel = KINDS.get(kind, KINDS["lab"])
    q = f"[out:json][timeout:20];nwr{sel}(around:{radius},{lat},{lon});out center 40;"

    def go():
        last = None
        for m in MIRRORS:
            try:
                r = httpx.post(m, data={"data": q}, headers={"User-Agent": UA}, timeout=30)
                if r.status_code == 200 and r.text.lstrip().startswith("{"):
                    return r.json().get("elements", [])
                last = RuntimeError(f"{m}: HTTP {r.status_code}")
            except httpx.HTTPError as e:
                last = e
        raise last or RuntimeError("Overpass unavailable")
    els = _cached(f"n:{kind}:{round(lat, 3)}:{round(lon, 3)}:{radius}", go)
    out = []
    for e in els:
        t = e.get("tags", {})
        la, lo = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
        if la is None or not t.get("name"):
            continue
        addr = ", ".join(x for x in (t.get("addr:housenumber"), t.get("addr:street"), t.get("addr:suburb") or t.get("addr:city")) if x)
        out.append({"name": t["name"], "kind": kind, "km": round(km(lat, lon, la, lo), 2), "lat": la, "lon": lo, "address": addr, "phone": t.get("phone") or t.get("contact:phone"),
                    "website": t.get("website") or t.get("contact:website"), "hours": t.get("opening_hours"), "speciality": t.get("healthcare:speciality") or t.get("speciality"),
                    "map": f"https://www.openstreetmap.org/?mlat={la}&mlon={lo}#map=17/{la}/{lo}"})
    return sorted(out, key=lambda x: x["km"])[:limit]
