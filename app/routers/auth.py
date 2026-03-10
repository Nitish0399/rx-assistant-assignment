from urllib.parse import urlencode
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Query

from ..config import get_settings
from ..db import get_db
from ..models import User


router = APIRouter(tags=["auth"])


@router.get("/auth/google")
def auth_google(user_id: UUID):
    """
    Build a Google OAuth2 authorization URL with the correct scopes.
    The frontend can redirect the user to this URL.
    """
    settings = get_settings()

    base_url = "https://accounts.google.com/o/oauth2/v2/auth"

    scopes = [
        "openid",
        "https://www.googleapis.com/auth/userinfo.email",
        "https://www.googleapis.com/auth/userinfo.profile",
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/calendar",
        "https://www.googleapis.com/auth/drive.readonly",
    ]

    query = {
        "client_id": settings.google_client_id,
        "redirect_uri": str(settings.google_redirect_uri),
        "response_type": "code",
        "access_type": "offline",
        "prompt": "consent",
        "scope": " ".join(scopes),
        # Pass user_id through OAuth flow so we can persist tokens for that user in callback
        "state": str(user_id),
    }

    auth_url = f"{base_url}?{urlencode(query)}"
    return {"auth_url": auth_url}


@router.get("/auth/google/callback")
def auth_google_callback(
    code: str = Query(...),
    state: UUID = Query(..., description="user_id encoded as OAuth state"),
    scope: str | None = None,
    authuser: str | None = None,
    prompt: str | None = None,
    db=Depends(get_db),
):
    """
    Callback handler: exchange authorization code for tokens and store
    them on the User identified by `state` (user_id).
    """
    settings = get_settings()

    token_resp = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": str(settings.google_redirect_uri),
            "grant_type": "authorization_code",
        },
        timeout=10,
    )
    token_resp.raise_for_status()
    tokens = token_resp.json()

    user = db.query(User).filter(User.id == state).one_or_none()
    if user is None:
        user = User(id=state, email="")
        db.add(user)

    user.google_access_token = tokens.get("access_token")
    refresh_token = tokens.get("refresh_token")
    if refresh_token:
        user.google_refresh_token = refresh_token

    db.commit()

    return "Success"
