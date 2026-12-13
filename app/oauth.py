"""Google / Facebook sign-in (OAuth 2.0 / OIDC via authlib). Enabled only when the client id env vars are set."""
import os
import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from app import db
from app.auth import set_session

router = APIRouter(prefix="/api/auth", tags=["oauth"])


def _client(provider):
    from authlib.integrations.starlette_client import OAuth
    o = OAuth()
    if provider == "google":
        o.register("google", client_id=os.environ["GOOGLE_CLIENT_ID"], client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
                   server_metadata_url="https://accounts.google.com/.well-known/openid-configuration", client_kwargs={"scope": "openid email profile"})
    else:
        o.register("facebook", client_id=os.environ["FACEBOOK_CLIENT_ID"], client_secret=os.environ.get("FACEBOOK_CLIENT_SECRET", ""),
                   access_token_url="https://graph.facebook.com/v19.0/oauth/access_token", authorize_url="https://www.facebook.com/v19.0/dialog/oauth",
                   api_base_url="https://graph.facebook.com/v19.0/", client_kwargs={"scope": "email public_profile"})
    return o.create_client(provider)


def configured(provider):
    return provider in ("google", "facebook") and bool(os.environ.get(provider.upper() + "_CLIENT_ID"))


@router.get("/providers")
def providers():
    return {"google": configured("google"), "facebook": configured("facebook")}


@router.get("/login/{provider}")
async def oauth_login(provider: str, request: Request):
    if not configured(provider):
        raise HTTPException(501, f"{provider.title()} sign-in is not configured on this server (set {provider.upper()}_CLIENT_ID and {provider.upper()}_CLIENT_SECRET)")
    role = request.query_params.get("role", "patient")
    request.session["signup_role"] = role if role in ("patient", "doctor") else "patient"        # only used if this turns out to be a NEW account
    return await _client(provider).authorize_redirect(request, str(request.url_for("oauth_cb", provider=provider)))


@router.get("/callback/{provider}", name="oauth_cb")
async def oauth_cb(provider: str, request: Request):
    if not configured(provider):
        raise HTTPException(501, "Provider not configured")
    cli = _client(provider)
    tok = await cli.authorize_access_token(request)
    if provider == "google":
        info = tok.get("userinfo") or await cli.userinfo(token=tok)
    else:
        info = (await cli.get("me?fields=id,name,email", token=tok)).json()
    email = (info.get("email") or "").lower()
    if not email:
        raise HTTPException(400, "The provider did not share an email address")
    u = db.one("SELECT * FROM users WHERE email=?", (email,))
    role = request.session.pop("signup_role", "patient")
    uid = u["id"] if u else db.insert("users", email=email, name=info.get("name", ""), provider=provider, role=role if role in ("patient", "doctor") else "patient", verified=0, created=time.time())
    r = RedirectResponse("/#complete" if (not u and role == "doctor") else "/")        # new doctors must still give a registration number
    set_session(r, uid)
    return r
