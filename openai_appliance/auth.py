"""Authentication utilities."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings

_security = HTTPBearer(auto_error=False)
_SETTINGS: Settings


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


def init_auth(settings: Settings) -> None:
    """Initialise module-level state for dependency injection."""

    global _SETTINGS
    _SETTINGS = settings
