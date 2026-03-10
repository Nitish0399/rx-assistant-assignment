from fastapi import APIRouter


router = APIRouter(tags=["auth"])


@router.get("/auth/google")
def auth_google():
    """
    Placeholder for Google OAuth2 initiation.

    In a real deployment this would redirect the user to Google's consent
    screen and later exchange the code for access/refresh tokens.
    """
    return {"auth_url": "https://accounts.google.com/o/oauth2/v2/auth"}

