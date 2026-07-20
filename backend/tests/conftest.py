import os
import tempfile
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["MOCK_LLM"] = "true"
os.environ["MOCK_EMAIL"] = "true"

from app.auth import rate_limit  # noqa: E402
from app.auth.email import MOCK_OUTBOX  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models_db import User  # noqa: E402
from app.schemas.requirements import UserRequirements  # noqa: E402
from app.scoring.policy import load_policy  # noqa: E402

# Festes Referenzdatum: hält Aktualitäts-Scores in Tests deterministisch.
REF_DATE = date(2026, 7, 1)

# Beispielprofil für Tests — vorher in app/llm/intake.py (dem inzwischen
# entfernten Chat-Intake, den das Formular-Frontend nicht mehr nutzt).
MOCK_REQUIREMENTS = UserRequirements(
    budget_max=18000,
    annual_km=15000,
    usage_city_percent=70,
    usage_highway_percent=30,
    passengers_min=5,
    body_types=["kompakt", "limousine"],
    fuel_preferences=["benzin", "hybrid"],
    gearbox_preferences=["automatik"],
    minimum_year=2015,
    maximum_mileage=100000,
    must_have_features=["sitzheizung"],
    excluded_features=["cabrio"],
    hard_constraints=["maximal 18.000 €", "mindestens fünf Sitzplätze", "Automatik"],
    priorities={"zuverlaessigkeit": 1, "sicherheit": 2, "laufende_kosten": 3},
    risk_tolerance="niedrig",
    planned_holding_years=6,
)


@pytest.fixture
def policy():
    return load_policy()


@pytest.fixture
def requirements():
    return MOCK_REQUIREMENTS.model_copy(deep=True)


@pytest.fixture(autouse=True)
def _clear_mock_outbox():
    MOCK_OUTBOX.clear()
    yield
    MOCK_OUTBOX.clear()


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    for limiter in (
        rate_limit.register_limiter,
        rate_limit.login_ip_limiter,
        rate_limit.login_email_limiter,
        rate_limit.resend_verification_limiter,
        rate_limit.verify_email_limiter,
    ):
        limiter.reset()


def _make_auth_client() -> TestClient:
    """Eingeloggter, verifizierter, freigeschalteter Nutzer mit CSRF-Header
    — für Tests, die einfach nur an gesperrte Endpunkte rankommen müssen,
    ohne den Registrierungs-/Freischalt-Flow selbst zu testen (dafür gibt
    es test_auth.py/test_admin.py). Eigene, per Aufruf eindeutige E-Mail,
    da die Test-SQLite-DB über die ganze Session hinweg geteilt wird."""
    email = f"user-{uuid.uuid4().hex[:12]}@example.com"
    password = "testpassword123"
    client = TestClient(app)
    client.__enter__()
    client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": email.split("@")[0],
            "first_name": "Test",
            "last_name": "User",
            "password": password,
        },
    )
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).one()
        user.is_email_verified = True
        user.is_approved = True
        db.commit()
    client.post("/api/auth/login", json={"email": email, "password": password})
    client.headers["X-Imba-CSRF"] = "1"
    return client


@pytest.fixture
def auth_client():
    client = _make_auth_client()
    yield client
    client.__exit__(None, None, None)


@pytest.fixture
def second_auth_client():
    """Ein zweiter, unabhängiger eingeloggter Nutzer — für Tests, die
    Isolation zwischen Nutzern prüfen (z. B. gespeicherte Runs sind nur
    für den Ersteller sichtbar)."""
    client = _make_auth_client()
    yield client
    client.__exit__(None, None, None)
