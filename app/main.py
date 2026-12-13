"""CareVault API + static web app.  Run: uvicorn app.main:app --reload"""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app import account, admin, auth, db, doctor, exports, importer, oauth, patients, phone_auth, views

app = FastAPI(title="CareVault", version="0.1.0", description="Open-source family health-records portal")
app.add_middleware(SessionMiddleware, secret_key=auth.SECRET, same_site="lax")
for r in (auth.router, account.router, admin.router, phone_auth.router, oauth.router, patients.router, importer.router, views.router, doctor.router, exports.router):
    app.include_router(r)


db.conn()


@app.get("/api/health")
def health():
    return {"ok": True, "ai": bool(os.environ.get("GEMINI_API_KEY"))}


WEB = Path(__file__).resolve().parent.parent / "web"
if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html")
