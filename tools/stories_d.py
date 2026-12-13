"""Stories added after the first board seed (work done since, and follow-ups found while doing it)."""
from stories import B, D, R, s

EXTRA = {
    "2. Upload & AI extraction": [
        s("Clean images before AI analysis (crop, straighten, de-shadow, brighten)", D, 8, "user", "every uploaded photo to be cleaned like a real scan before the AI reads it", "the AI reads a clear page and I get a clean copy",
          ["Browser version for the static site and OpenCV version for the portal", "AI receives only the cleaned image", "Undecodable images fall back to the plain photo and are reported", "Measured: shadow variation 26% to 5% on the discharge page"], ["images", "ai"]),
        s("Show the cleaned copy in every view, export and sync", D, 3, "user", "the cleaned scan, not the raw photo, in timeline, PDF export and GitHub sync", "everything looks consistent and printable",
          ["Cleaned copy stored and served (portal test checks it is byte-identical to what the AI saw)", "Original photo kept separately"], ["images"]),
        s("Visually review cleaned scans and tune the cleaner", R, 3, "maintainer", "a person to look at cleaned outputs on a sample of real photos", "numeric metrics are not enough",
          ["Review X-ray report and echo letterhead where the page edge is unclear", "Fix thin dark edges (ultrasound and X-ray report about 11% dark edge)", "Add a regression image set"], ["images", "quality"]),
        s("Clean pages of uploaded PDFs (scanned PDFs)", B, 5, "user", "scanned PDFs to get the same clean-up as photos", "all documents look consistent", ["Render each page, clean it, keep the text layer where present"], ["images"]),
        s("Let the user adjust the crop manually when auto-detect is wrong", B, 5, "user", "to drag the page corners", "a bad auto-crop is easy to fix", ["Corner handles on the review step", "Re-run clean-up with the new corners"], ["images", "upload"]),
    ],
    "1. Accounts & access": [
        s("Set Google and Facebook OAuth credentials and test sign-in end to end", R, 3, "product owner", "real OAuth client keys configured", "social sign-in actually works",
          ["Create Google and Facebook developer apps", "Set GOOGLE_CLIENT_ID/SECRET and FACEBOOK_CLIENT_ID/SECRET", "Sign in with each and confirm account creation"], ["auth", "needs-keys"]),
    ],
    "7. Privacy, security & compliance": [
        s("Remove the old plain-text repository history", R, 1, "family", "the earlier plain-text records repository deleted", "no plain-text records remain on GitHub", ["Delete it in GitHub settings (the API token lacks delete rights)", "Confirm it returns 404"], ["security"]),
        s("Longer passphrase for the encrypted static site", R, 1, "family", "a strong passphrase instead of an 8-digit date", "offline password guessing is infeasible", ["Rebuild with the new passphrase", "Share it safely"], ["security"]),
    ],
    "8. Platform & delivery": [
        s("Host the portal publicly (HTTPS, domain, process manager)", B, 5, "product owner", "the portal reachable online", "family and doctors can use it from anywhere", ["Container image", "TLS", "Backups", "Secrets from environment"], ["devops"]),
        s("Link board stories to commits and releases", B, 2, "maintainer", "each story to reference its commit", "progress is traceable", ["Story IDs in commit messages", "Release notes from Done stories"], ["process"]),
    ],
}
