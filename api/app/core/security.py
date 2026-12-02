import hmac

from fastapi import Header, HTTPException, status

from app.core.config import get_settings


def require_api_key(x_api_key: str = Header(default="")) -> None:
    secret = get_settings().API_SHARED_SECRET
    if secret and not hmac.compare_digest(x_api_key, secret):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
