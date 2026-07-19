"""CSRF-Schutz für Cookie-authentifizierte, zustandsändernde Requests.

Mechanismus: ein Pflicht-Header (kein Token, kein Rotieren nötig). Die
Sicherheit kommt nicht aus der Unerratbarkeit des Werts, sondern daraus,
dass ein Cross-Site-Angreifer diesen Header serverseitig gar nicht erst
gesetzt bekommt — ein Browser schickt bei einem Custom-Header einen
CORS-Preflight (OPTIONS), und der schlägt fehl, weil settings.cors_origins
nur unsere eigene Frontend-Origin erlaubt. Ein klassisches HTML-<form>
(der Standard-CSRF-Vektor) kann überhaupt keine Custom-Header setzen.
"""

from fastapi import Header, HTTPException

CSRF_HEADER_NAME = "x-imba-csrf"


def require_csrf_header(x_imba_csrf: str | None = Header(default=None)) -> None:
    if x_imba_csrf is None:
        raise HTTPException(status_code=403, detail="CSRF-Header fehlt")
