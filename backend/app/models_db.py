import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Run(Base):
    """Ein Recommendation Run inklusive aller Artefakte für die
    Nachvollziehbarkeit (Anforderungen, Kandidaten, Scores, Policy-Version)."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    # profil | kandidaten | recherche | scoring | ergebnis | fehler
    status: Mapped[str] = mapped_column(String(20), default="profil")
    error: Mapped[str | None] = mapped_column(Text, default=None)
    requirements: Mapped[dict] = mapped_column(JSON)
    candidates: Mapped[list | None] = mapped_column(JSON, default=None)
    prefilter_log: Mapped[list | None] = mapped_column(JSON, default=None)
    dossier_keys: Mapped[list | None] = mapped_column(JSON, default=None)
    result: Mapped[dict | None] = mapped_column(JSON, default=None)
    policy_version: Mapped[str | None] = mapped_column(String(20), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class DossierCache(Base):
    """Fahrzeugdossiers werden pro Variante gecacht und nur neu recherchiert,
    wenn sie fehlen oder älter als dossier_max_age_days sind."""

    __tablename__ = "dossiers"

    variant_key: Mapped[str] = mapped_column(String(200), primary_key=True)
    dossier: Mapped[dict] = mapped_column(JSON)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class CandidateCache(Base):
    """Kandidatenlisten werden pro Anforderungsprofil gecacht (Hash über die
    Requirements) — ein identisches Profil (Reload, "Neu starten", zweiter
    Versuch) kostet keinen erneuten Kandidatengenerierungs-Call."""

    __tablename__ = "candidate_cache"

    requirements_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    candidates: Mapped[list] = mapped_column(JSON)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
