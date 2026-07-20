import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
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


class User(Base):
    """Nutzerkonto. is_email_verified und is_approved sind zwei getrennte
    Freischaltstufen — ein verifiziertes Konto darf noch lange nicht die
    kostenpflichtigen Endpunkte nutzen, das entscheidet erst der Admin
    manuell (siehe app/auth/dependencies.py: require_approved_user)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class UserSession(Base):
    """Serverseitige Session statt JWT — lässt sich sofort widerrufen (z. B.
    wenn der Admin eine Freigabe zurückzieht), ohne Signing-Key-Verwaltung.
    Absichtlich NICHT "Session" genannt — würde sqlalchemy.orm.Session
    überall dort verdecken, wo beide zusammen importiert werden.
    token_hash ist der SHA-256-Hash des Cookie-Werts — der rohe Token steht
    nur im Cookie selbst, nie in der DB (ein DB-Leak liefert keine gültigen
    Sitzungen)."""

    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SavedRun(Base):
    """Verknüpft einen Run mit dem Nutzer, der ihn markiert hat ("Stern"-
    Button) — bewusst eine eigene Tabelle statt einer user_id-Spalte auf
    Run selbst: Run existiert schon lange vor dem Auth-System, eine neue
    Spalte auf einer bestehenden Tabelle bräuchte eine echte Migration
    (Base.metadata.create_all() kann nur fehlende Tabellen anlegen, keine
    ALTER TABLEs). Eine neue, rein additive Tabelle kommt ohne Migration
    aus und bildet dieselbe Beziehung ab."""

    __tablename__ = "saved_runs"
    __table_args__ = (UniqueConstraint("user_id", "run_id", name="uq_saved_runs_user_run"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    # Optionaler Titel, den der Nutzer beim Speichern vergeben kann.
    label: Mapped[str | None] = mapped_column(String(200), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class EmailToken(Base):
    """Einmal-Tokens für E-Mail-Aktionen (aktuell nur Verifikation). purpose
    ist bewusst ein Feld statt einer eigenen Tabelle pro Zweck — ein
    späterer Passwort-Reset braucht dann nur purpose="password_reset",
    keine Schema-Änderung. token_hash statt Klartext, gleicher Grund wie
    bei UserSession."""

    __tablename__ = "email_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20), default="verify_email")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
