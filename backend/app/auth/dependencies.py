"""FastAPI-Dependencies für die drei Freischaltstufen: eingeloggt ->
E-Mail-verifiziert -> vom Admin freigeschaltet. Jede Stufe baut auf der
vorherigen auf und liefert einen eigenen reason-Code im 401/403-Body,
damit das Frontend gezielt reagieren kann statt deutschen Text zu parsen."""

from datetime import datetime, timezone

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.cookies import SESSION_COOKIE_NAME
from app.auth.security import hash_token
from app.db import get_db
from app.models_db import User, UserSession


def get_current_user(
    imba_session: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> User:
    if imba_session is None:
        raise HTTPException(status_code=401, detail={"reason": "not_authenticated"})

    token_hash = hash_token(imba_session)
    session = db.query(UserSession).filter_by(token_hash=token_hash).one_or_none()
    if session is None:
        raise HTTPException(status_code=401, detail={"reason": "not_authenticated"})

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail={"reason": "not_authenticated"})

    user = db.get(User, session.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail={"reason": "not_authenticated"})

    session.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    return user


def require_approved_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_email_verified:
        raise HTTPException(status_code=403, detail={"reason": "email_not_verified"})
    if not user.is_approved:
        raise HTTPException(status_code=403, detail={"reason": "not_approved"})
    return user


def require_admin(user: User = Depends(require_approved_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail={"reason": "admin_only"})
    return user
