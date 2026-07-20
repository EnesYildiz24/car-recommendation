"""Registrierung, Login, Logout, E-Mail-Verifikation. Freischaltung durch
den Admin läuft über admin_routes.py — Login allein reicht bewusst nicht,
um die kostenpflichtigen Endpunkte zu nutzen (siehe
app.auth.dependencies.require_approved_user)."""

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.auth.cookies import clear_session_cookie, set_session_cookie
from app.auth.csrf import require_csrf_header
from app.auth.dependencies import get_current_user
from app.auth.email import send_verification_email
from app.auth.rate_limit import (
    client_ip,
    login_email_limiter,
    login_ip_limiter,
    register_limiter,
    resend_verification_limiter,
    verify_email_limiter,
)
from app.auth.security import generate_token, hash_password, hash_token, verify_password_or_dummy
from app.config import settings
from app.db import get_db
from app.models_db import EmailToken, User, UserSession
from app.schemas.auth import LoginRequest, MessageResponse, RegisterRequest, UserPublic, VerifyEmailRequest

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth")


def _create_email_token(db: Session, user: User) -> str:
    token = generate_token()
    db.add(
        EmailToken(
            token_hash=hash_token(token),
            user_id=user.id,
            purpose="verify_email",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.email_token_ttl_hours),
        )
    )
    db.commit()
    return token


def _create_session(db: Session, response: Response, user: User) -> None:
    token = generate_token()
    db.add(
        UserSession(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.session_ttl_days),
        )
    )
    db.commit()
    set_session_cookie(response, token)


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> MessageResponse:
    register_limiter.check(client_ip(request))

    email = payload.email.lower()
    username = payload.username.lower()
    if db.query(User).filter_by(email=email).one_or_none() is not None:
        raise HTTPException(status_code=409, detail="Diese E-Mail-Adresse ist bereits registriert.")
    if db.query(User).filter_by(username=username).one_or_none() is not None:
        raise HTTPException(status_code=409, detail="Dieser Benutzername ist bereits vergeben.")

    is_admin = email in settings.admin_emails
    user = User(
        email=email,
        username=username,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        password_hash=hash_password(payload.password),
        is_admin=is_admin,
        # Admin-Bootstrap: die in ADMIN_EMAILS gelistete Adresse ist sofort
        # verifiziert UND freigeschaltet, sonst gäbe es niemanden, der sie
        # freischalten könnte — und ein Link-Klick auf die eigene, in der
        # .env selbst eingetragene Adresse wäre ohnehin nur Formsache.
        is_email_verified=is_admin,
        is_approved=is_admin,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = _create_email_token(db, user)
    send_verification_email(user.email, token)

    logger.info("Registriert: %s (admin=%s)", user.email, is_admin)
    return MessageResponse(message="Registrierung erfolgreich — bitte E-Mail-Adresse bestätigen.")


@router.post("/login")
def login(
    payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)
) -> UserPublic:
    email = payload.email.lower()
    login_ip_limiter.check(client_ip(request))
    login_email_limiter.check(email)

    user = db.query(User).filter_by(email=email).one_or_none()
    password_hash = user.password_hash if user is not None else None
    if not verify_password_or_dummy(password_hash, payload.password):
        raise HTTPException(
            status_code=401,
            detail={"reason": "invalid_credentials", "message": "E-Mail oder Passwort ist falsch."},
        )

    _create_session(db, response, user)
    logger.info("Login: %s", user.email)
    return UserPublic.model_validate(user)


@router.post("/logout", status_code=204, dependencies=[Depends(require_csrf_header)])
def logout(
    response: Response,
    db: Session = Depends(get_db),
    imba_session: str | None = Cookie(default=None),
) -> None:
    if imba_session is not None:
        db.query(UserSession).filter_by(token_hash=hash_token(imba_session)).delete()
        db.commit()
    clear_session_cookie(response)


@router.get("/me")
def me(user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.model_validate(user)


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, request: Request, db: Session = Depends(get_db)) -> MessageResponse:
    verify_email_limiter.check(client_ip(request))

    token_hash = hash_token(payload.token)
    email_token = db.query(EmailToken).filter_by(token_hash=token_hash, purpose="verify_email").one_or_none()

    invalid = HTTPException(status_code=400, detail="Der Bestätigungslink ist ungültig oder abgelaufen.")
    if email_token is None or email_token.used_at is not None:
        raise invalid

    expires_at = email_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise invalid

    user = db.get(User, email_token.user_id)
    if user is None:
        raise invalid

    user.is_email_verified = True
    email_token.used_at = datetime.now(timezone.utc)
    db.commit()

    logger.info("E-Mail verifiziert: %s", user.email)
    return MessageResponse(message="E-Mail-Adresse bestätigt.")


@router.post("/resend-verification")
def resend_verification(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> MessageResponse:
    resend_verification_limiter.check(f"user:{user.id}")
    resend_verification_limiter.check(f"ip:{client_ip(request)}")

    if user.is_email_verified:
        return MessageResponse(message="E-Mail-Adresse ist bereits bestätigt.")

    token = _create_email_token(db, user)
    send_verification_email(user.email, token)
    return MessageResponse(message="Bestätigungs-E-Mail erneut versendet.")
