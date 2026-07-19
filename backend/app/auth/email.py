"""Versand von Verifizierungs-E-Mails über Gmail-SMTP. Im Mock-Modus
(settings.mock_email, Standard in Tests) wird nichts wirklich verschickt —
der Token landet nur in MOCK_OUTBOX, nie im Log (Tokens sind Geheimnisse)."""

import logging
import smtplib
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger(__name__)

# Nur im Mock-Modus befüllt — Tests lesen den Token direkt hier heraus,
# statt Log-Zeilen zu parsen (in denen Tokens ohnehin nie stehen dürfen).
MOCK_OUTBOX: list[dict] = []


def _send(msg: EmailMessage, *, to: str, token: str, kind: str) -> None:
    if settings.mock_email:
        MOCK_OUTBOX.append({"to": to, "token": token, "kind": kind})
        logger.info("MOCK_EMAIL aktiv — E-Mail an %s nicht versendet (Betreff: %s)", to, msg["Subject"])
        return
    try:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        logger.info("E-Mail versendet an %s (Betreff: %s)", to, msg["Subject"])
    except Exception:
        # E-Mail-Versand darf die Registrierung nicht scheitern lassen —
        # der Nutzer kann die Verifizierung später über /resend-verification
        # erneut anstoßen. Fehler landet sichtbar im Log (ohne Token).
        logger.exception("E-Mail-Versand an %s fehlgeschlagen", to)


def send_verification_email(to: str, token: str) -> None:
    link = f"{settings.frontend_base_url}/verify-email?token={token}"
    msg = EmailMessage()
    msg["Subject"] = "Bestätige deine E-Mail-Adresse — Imba Recommender"
    msg["From"] = settings.smtp_user or "noreply@imba-recommender.local"
    msg["To"] = to
    msg.set_content(
        "Willkommen beim Imba Recommender!\n\n"
        f"Bitte bestätige deine E-Mail-Adresse über diesen Link:\n{link}\n\n"
        "Der Link ist 24 Stunden gültig. Nach der Bestätigung muss dein "
        "Konto noch vom Admin freigeschaltet werden, bevor du die "
        "Empfehlungen nutzen kannst.\n\n"
        "Hast du dich nicht selbst registriert, ignoriere diese E-Mail."
    )
    _send(msg, to=to, token=token, kind="verify_email")
