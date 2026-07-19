"""Passwort-Hashing (Argon2id) und Token-Erzeugung/-Hashing für Sessions
und E-Mail-Verifikation. Rohe Tokens landen nie in der DB — nur ihr
SHA-256-Hash (siehe UserSession/EmailToken in models_db.py)."""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()

# Fester Dummy-Hash für Timing-neutrale Login-Fehlschläge bei unbekannter
# E-Mail — ohne das würde eine Antwort für "E-Mail existiert nicht" (kein
# Argon2-Verify nötig) messbar schneller sein als für "falsches Passwort"
# (echter Verify), was Kontenexistenz per Timing verraten würde.
_DUMMY_HASH = _hasher.hash("dummy-password-für-timing-neutrale-fehlschläge")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def verify_password_or_dummy(password_hash: str | None, password: str) -> bool:
    """Für den Login-Endpunkt: läuft IMMER einen Argon2-Verify, auch wenn
    die E-Mail gar nicht existiert (password_hash=None) — sonst wäre eine
    Antwort für "unbekannte E-Mail" messbar schneller als für "falsches
    Passwort" und würde damit verraten, welche E-Mails registriert sind."""
    if password_hash is None:
        verify_password(_DUMMY_HASH, password)
        return False
    return verify_password(password_hash, password)


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
