"""Authentication utilities."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .config import Settings

_security = HTTPBearer(auto_error=False)
_admin_security = HTTPBearer(auto_error=False)
_SETTINGS: Settings
_ADMIN_SERIALIZER: URLSafeTimedSerializer
_ADMIN_SESSION_TTL: int


def _get_settings() -> Settings:
    return _SETTINGS


def get_api_key(
    credentials: HTTPAuthorizationCredentials = Security(_security),
    settings: Settings = Depends(_get_settings),
) -> str:
    """Retrieve and validate the API key from the Authorization header."""

    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing credentials")

    scheme = credentials.scheme.lower()
    if scheme != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid auth scheme")

    token = credentials.credentials
    if token != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")

    return token


def authenticate_admin(username: str, password: str) -> bool:
    settings = _get_settings()
    return username == settings.admin.username and password == settings.admin.password


def _validate_admin_token(token: str) -> Dict[str, Any]:
    try:
        data = _ADMIN_SERIALIZER.loads(token, max_age=_ADMIN_SESSION_TTL)
    except SignatureExpired as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired") from exc
    except BadSignature as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc

    if not isinstance(data, dict):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    return data


def create_admin_token(username: str) -> str:
    return _ADMIN_SERIALIZER.dumps({"sub": username})


def get_admin_session(
    credentials: HTTPAuthorizationCredentials = Security(_admin_security),
) -> str:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing credentials")

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid auth scheme")

    data = _validate_admin_token(credentials.credentials)
    username = data.get("sub")
    if username != _SETTINGS.admin.username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    return username


def init_auth(settings: Settings) -> None:
    """Initialise module-level state for dependency injection."""

    global _SETTINGS
    _SETTINGS = settings
    secret = settings.admin.token_secret or settings.api_key
    global _ADMIN_SERIALIZER, _ADMIN_SESSION_TTL
    _ADMIN_SERIALIZER = URLSafeTimedSerializer(secret, salt="admin-session")
    _ADMIN_SESSION_TTL = settings.admin.session_timeout_seconds
