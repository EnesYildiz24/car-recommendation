"""Nutzerverwaltung für den Admin: Liste, Freischalten, Sperren. Die ganze
Router-Ebene hängt an require_admin — kein Einzel-Route-Gate nötig."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.csrf import require_csrf_header
from app.auth.dependencies import require_admin
from app.db import get_db
from app.models_db import User, UserSession
from app.schemas.auth import AdminUserView

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])


@router.get("/users")
def list_users(db: Session = Depends(get_db)) -> list[AdminUserView]:
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [AdminUserView.model_validate(u) for u in users]


@router.post("/users/{user_id}/approve", dependencies=[Depends(require_csrf_header)])
def approve_user(user_id: str, db: Session = Depends(get_db)) -> AdminUserView:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Nutzer nicht gefunden")
    if not user.is_email_verified:
        raise HTTPException(status_code=400, detail="E-Mail-Adresse ist noch nicht bestätigt.")

    user.is_approved = True
    user.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    logger.info("Nutzer freigeschaltet: %s", user.email)
    return AdminUserView.model_validate(user)


@router.post("/users/{user_id}/revoke", dependencies=[Depends(require_csrf_header)])
def revoke_user(user_id: str, db: Session = Depends(get_db)) -> AdminUserView:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Nutzer nicht gefunden")

    user.is_approved = False
    # Sofortiger Logout, statt bis zum natürlichen Ablauf der Session-TTL
    # zu warten — der ganze Sinn von DB-Sessions statt JWT.
    db.query(UserSession).filter_by(user_id=user.id).delete()
    db.commit()
    db.refresh(user)
    logger.info("Freigabe entzogen: %s", user.email)
    return AdminUserView.model_validate(user)
