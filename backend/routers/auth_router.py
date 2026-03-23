from fastapi import APIRouter, Query, HTTPException, Request
from auth import (
    GOOGLE_CLIENT_ID, ALLOWED_DOMAINS,
    exchange_google_code, create_jwt, get_current_user,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.get("/config")
def auth_config():
    """Return Google OAuth client ID for frontend."""
    return {
        "google_client_id": GOOGLE_CLIENT_ID,
        "allowed_domains": ALLOWED_DOMAINS,
    }


@router.post("/google")
async def google_callback(
    code: str = Query(..., description="Google authorization code"),
    redirect_uri: str = Query(..., description="Redirect URI used in the OAuth flow"),
):
    """Exchange Google auth code for a JWT."""
    user_info = await exchange_google_code(code, redirect_uri)

    email = user_info.get("email", "")
    domain = email.split("@")[-1] if "@" in email else ""

    # Domain restriction
    if ALLOWED_DOMAINS and domain not in ALLOWED_DOMAINS:
        raise HTTPException(403, f"Access restricted to {', '.join(ALLOWED_DOMAINS)} accounts")

    token = create_jwt(user_info)

    return {
        "token": token,
        "user": {
            "email": email,
            "name": user_info.get("name", ""),
            "picture": user_info.get("picture", ""),
        },
    }


@router.get("/me")
def get_me(request: Request):
    """Verify token and return current user info."""
    user = get_current_user(request)
    return {
        "email": user["email"],
        "name": user["name"],
        "picture": user.get("picture", ""),
    }
