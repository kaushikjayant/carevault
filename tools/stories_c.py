from stories import B, D, R, s

EPIC_C = {
    "6. Doctor portal": [
        s("Patient sharing with consent", D, 3, "patient", "to share my profile with a chosen doctor and remove them anytime", "I stay in control", ["Search doctors by name or specialty", "Revoke access instantly", "Access logged"], ["doctor", "privacy"]),
        s("Doctor search of their patients by name", D, 3, "doctor", "to search my patients", "I find a record in seconds", ["Only shared patients appear", "Urgent patients first"], ["doctor"]),
        s("Clinician summary view", D, 5, "doctor", "alerts, abnormal results, medicines and recent encounters on one screen", "I prepare for a consult in a minute",
          ["Alerts first", "Abnormal results with trends", "Medicine list with last-prescribed date"], ["doctor"]),
        s("Doctor notes and prescriptions written into the record", B, 8, "doctor", "to add my notes and e-prescription", "the patient's record stays complete", ["Signed entries", "Patient notified"], ["doctor"]),
        s("Care-team messaging and referrals", B, 8, "doctor", "to refer a patient to a colleague with the record attached", "continuity of care", ["Referral with consent", "Secure messages"], ["doctor"]),
        s("Population dashboard for a clinic", B, 8, "doctor", "an overview of all my patients' risks", "I act on the sickest first", ["Sort by alerts", "Overdue follow-ups"], ["doctor"]),
    ],
    "7. Privacy, security & compliance": [
        s("Audit log of every access", D, 2, "patient", "a record of who viewed or changed my data", "I can trust the system", ["Doctor views, shares, imports and deletes logged", "Visible to the patient"], ["security"]),
        s("Encrypted static site with login gate", D, 5, "family", "the GitHub Pages site to be unreadable without the password", "public hosting is safe",
          ["AES-256-GCM, key from PBKDF2-SHA256 (1,000,000 rounds)", "No names or values in published files", "Wrong password reveals nothing"], ["security"]),
        s("Encryption at rest for portal files and database", B, 8, "user", "my files and data encrypted on the server", "a stolen disk reveals nothing", ["Per-user keys", "Key rotation"], ["security"]),
        s("Consent management and data export / delete (DPDP / GDPR)", B, 8, "user", "to download or delete all my data", "I control my data", ["One-click export", "Verified deletion including backups", "Consent records"], ["compliance"]),
        s("Security review and penetration test", B, 8, "maintainer", "an independent security test before real users", "known weaknesses are fixed", ["OWASP Top 10 checklist", "Rate limiting and lock-out", "Dependency scanning"], ["security"]),
        s("Regulatory assessment (clinical decision support)", B, 5, "maintainer", "to confirm whether AI insights count as a medical device", "we operate legally", ["Legal review for India / EU / US", "Required disclaimers and human review"], ["compliance"]),
    ],
    "8. Platform & delivery": [
        s("Automated API tests", D, 3, "maintainer", "tests for auth, import, access control and views", "changes do not break privacy rules", ["Ownership, sharing and revocation tested", "Import date rules tested", "4 tests passing"], ["quality"]),
        s("End-to-end browser tests", D, 3, "maintainer", "scripted browser tests of sign-up, upload, review, views and doctor portal", "UI regressions are caught",
          ["Onboarding with blank date blocked", "All views render with 0% chart distortion", "Doctor sees only shared patients"], ["quality"]),
        s("Shared project board and backlog on GitHub", D, 2, "team", "one shared board and issue backlog online", "the whole team can plan and track work together", ["Epics as labels, stories as issues with acceptance criteria", "Board columns: Backlog, Ready, In progress, Review / test, Done"], ["process"]),
        s("CI pipeline (tests, lint, build)", R, 3, "maintainer", "tests to run on every change", "main is always releasable", ["GitHub Actions", "Fails on test or lint errors"], ["devops"]),
        s("Docker image and one-command deployment", R, 3, "maintainer", "to run the portal with a single command", "self-hosting is easy", ["Dockerfile + compose", "Postgres option", "HTTPS reverse proxy"], ["devops"]),
        s("Migrate SQLite to PostgreSQL with migrations", B, 5, "maintainer", "a production database", "the app scales and upgrades safely", ["Alembic migrations", "Backups"], ["devops"]),
        s("Mobile app (installable PWA, then native)", B, 13, "user", "to use CareVault on my phone and scan with the camera", "records are always with me", ["Installable PWA", "Camera capture with page detection", "Offline read access"], ["mobile"]),
        s("Multi-language interface (Hindi first)", B, 8, "user", "the whole app in Hindi and other Indian languages", "my parents can use it", ["Translated UI and AI summaries", "Right fonts in print"], ["i18n"]),
        s("Accessibility (WCAG 2.2 AA)", B, 5, "user with low vision", "large text and screen-reader support", "I can use the app independently", ["Keyboard navigation", "Contrast checked", "Charts have text alternatives"], ["quality"]),
        s("Wearable and device integrations (Google Fit, glucometers)", B, 13, "user", "readings imported automatically", "no manual entry", ["Google Health Connect", "Bluetooth glucometer / BP cuff"], ["integrations"]),
        s("Pilot with 5 real families and a clinic", B, 5, "product owner", "feedback from real users", "we build what matters", ["Consent obtained", "Feedback sessions and a prioritised list"], ["product"]),
    ],
}
