from typing import List
from uuid import UUID

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from .config import get_settings
from .models import User


def get_user_credentials(db: Session, user_id: UUID, scopes: List[str]) -> Credentials:
    user = db.query(User).filter(User.id == user_id).one_or_none()
    if user is None:
        raise RuntimeError(f"User {user_id} not found.")
    if not user.google_access_token or not user.google_refresh_token:
        raise RuntimeError(f"User {user_id} is not connected to Google.")

    settings = get_settings()

    return Credentials(
        token=user.google_access_token,
        refresh_token=user.google_refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=scopes,
    )


def build_gmail_service(creds: Credentials):
    return build("gmail", "v1", credentials=creds)


def build_calendar_service(creds: Credentials):
    return build("calendar", "v3", credentials=creds)


def build_drive_service(creds: Credentials):
    return build("drive", "v3", credentials=creds)

