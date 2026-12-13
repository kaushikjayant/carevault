"""Rule-based alerts (transparent, auditable). The AI layer may explain these but never replaces them."""
from app.analytics import series

ORDER = {"high": 0, "medium": 1, "low": 2}


def flags(records):
    ser, out = series(records), []
    last = lambda n: ser[n]["pts"][-1]["v"] if n in ser else None
    add = lambda level, title, detail: out.append({"level": level, "title": title, "detail": detail})
    if (v := last("LVEF")) is not None and v <= 35:
        add("high", "Severely reduced pumping function", f"LVEF {v:g}% (normal >50%).")
    if (v := last("NT-proBNP")) is not None and v > 1000:
        add("high", "NT-proBNP markedly raised", f"{v:,.0f} pg/mL (normal <=125) - significant heart strain.")
    if (v := last("HbA1c")) is not None and v >= 8:
        add("high" if v >= 9 else "medium", "Poorly controlled diabetes", f"HbA1c {v:g}% (usual goal <7%).")
    if (v := last("Fasting glucose")) is not None and v >= 180:
        add("medium", "High fasting glucose", f"{v:g} mg/dL.")
    if (v := last("TSH")) is not None and v > 10:
        add("medium", "Under-active thyroid not controlled", f"TSH {v:g} (normal about 0.5-4.8).")
    if (v := last("Haemoglobin")) is not None and v < 12:
        add("medium", "Anaemia", f"Haemoglobin {v:g} g/dL (female normal 12-15).")
    if (v := last("eGFR")) is not None and v < 60:
        add("high", "Reduced kidney function", f"eGFR {v:g}.")
    if (v := last("Potassium")) is not None and (v > 5.5 or v < 3.0):
        add("high", "Abnormal potassium", f"{v:g} mmol/L.")
    if (v := last("Sodium")) is not None and v < 135:
        add("low", "Low sodium", f"{v:g} mmol/L.")
    if (v := last("Uric acid")) is not None and v > 7.5:
        add("low", "High uric acid", f"{v:g} mg/dL.")
    if (v := last("SpO2")) is not None and v < 94:
        add("high", "Low oxygen saturation", f"SpO2 {v:g}%.")
    return sorted(out, key=lambda f: ORDER[f["level"]])
