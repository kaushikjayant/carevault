"""Static knowledge tables: test aliases, default reference limits, category definitions."""
ALIASES = [
    (r"hb\s?a1c|a1c|glycated|glycosylated", "HbA1c"), (r"nt[\s-]?pro[\s-]?bnp", "NT-proBNP"),
    (r"\bfasting\b|\bfbs\b", "Fasting glucose"), (r"post.?(prandial|meal)|\bppbs\b", "Post-meal glucose"),
    (r"^(ultra.?sensitive )?tsh|thyroid stimulating", "TSH"), (r"^h(a)?emoglobin|^hb$|^hgb$", "Haemoglobin"),
    (r"platelet", "Platelets"), (r"\bldl\b", "LDL cholesterol"), (r"\bhdl\b", "HDL cholesterol"), (r"triglycerid", "Triglycerides"),
    (r"total cholesterol|^cholesterol", "Total cholesterol"), (r"vitamin d|25.?oh", "Vitamin D"), (r"uric", "Uric acid"),
    (r"^(serum |s\.? )?creatinine$", "Creatinine"), (r"egfr", "eGFR"), (r"^(serum |s\.? )?sodium$", "Sodium"), (r"^(serum |s\.? )?potassium$", "Potassium"),
    (r"\balt\b|sgpt|alanine", "ALT (SGPT)"), (r"\bast\b|sgot|aspartate", "AST (SGOT)"), (r"\bggt\b|gamma", "GGT"),
    (r"^c.?reactive|^crp", "CRP"), (r"ca[\s-]?125", "CA-125"), (r"lvef|ejection fraction", "LVEF"), (r"\bpasp\b", "PASP"),
    (r"vitamin b12|cyanocobalamin", "Vitamin B12"), (r"urea", "Blood urea"), (r"\bt3\b", "T3"), (r"\bt4\b", "T4"),
    (r"wbc|leucocyte count|\btlc\b", "WBC"), (r"\bspo2\b", "SpO2"), (r"bilirubin", "Bilirubin"), (r"albumin", "Albumin"),
]
# used only when the document itself prints no reference range
DEFAULT_REF = {"HbA1c": (None, 5.7), "Fasting glucose": (70, 100), "Post-meal glucose": (None, 140), "TSH": (0.55, 4.78), "Haemoglobin": (12, 15),
               "LDL cholesterol": (None, 100), "Triglycerides": (None, 150), "Total cholesterol": (None, 200), "HDL cholesterol": (40, None),
               "Vitamin D": (30, 100), "Uric acid": (2.6, 6.0), "Creatinine": (0.6, 1.3), "eGFR": (60, None), "Sodium": (136, 146), "Potassium": (3.5, 5.1),
               "ALT (SGPT)": (None, 35), "AST (SGOT)": (None, 35), "CRP": (None, 5), "NT-proBNP": (None, 125), "CA-125": (None, 30.2), "LVEF": (50, None),
               "PASP": (None, 35), "SpO2": (95, None)}
CATEGORIES = {
    "diabetes": ["HbA1c", "Fasting glucose", "Post-meal glucose"],
    "heart": ["NT-proBNP", "LVEF", "PASP", "LDL cholesterol", "HDL cholesterol", "Triglycerides", "Total cholesterol", "SpO2"],
    "thyroid": ["TSH", "T3", "T4"],
    "kidney": ["Creatinine", "eGFR", "Blood urea", "Sodium", "Potassium", "Uric acid"],
    "liver": ["ALT (SGPT)", "AST (SGOT)", "GGT", "Bilirubin", "Albumin"],
    "blood": ["Haemoglobin", "Platelets", "WBC", "Vitamin B12"],
    "nutrition": ["Vitamin D", "Vitamin B12", "Haemoglobin"],
    "inflammation": ["CRP", "CA-125", "WBC"],
    "lung": ["SpO2"],
}
KEYWORDS = {
    "diabetes": r"diabet|\bdm\b|insulin|metformin|gluxit|linagliptin|glucose|hba1c",
    "heart": r"heart|cardi|lvef|hfref|\bcad\b|echo|mitral|tricuspid|bnp|statin|carvedilol|sacubitril",
    "thyroid": r"thyroid|levothyrox|thyronorm|tsh",
    "kidney": r"kidney|renal|creatinine|\buti\b|urinary",
    "liver": r"liver|hepat|gall|cholecyst|ascites",
    "lung": r"asthma|copd|bronch|pulmon|lung|pleural|spo2|nebul|inhaler|cough|lrti|dyspn",
    "blood": r"anaem|anemia|haemoglobin|iron",
    "nutrition": r"vitamin|b12|deficien",
    "inflammation": r"crp|inflamm|infection|ca.?125",
}
PROFILES = ["diabetes", "heart", "thyroid", "kidney", "liver", "lung", "blood", "nutrition", "inflammation"]
PROFILE_TITLES = {"diabetes": "Diabetes profile", "heart": "Heart profile", "thyroid": "Thyroid profile", "kidney": "Kidney & urinary profile",
                  "liver": "Liver & gall-bladder profile", "lung": "Lung & breathing profile", "blood": "Blood profile (anaemia)",
                  "nutrition": "Vitamins & nutrition profile", "inflammation": "Inflammation & infection profile"}
