"""Setzt/löscht das httpOnly-Session-Cookie. Der Wert ist der rohe
Session-Token — nur sein Hash steht in der DB (siehe security.hash_token)."""

from fastapi import Response

from app.config import settings

SESSION_COOKIE_NAME = "imba_session"


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.session_ttl_days * 86400,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
