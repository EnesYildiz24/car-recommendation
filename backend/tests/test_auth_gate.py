"""Deckt alle drei Freischaltstufen an einem gesperrten Endpunkt ab:
nicht eingeloggt -> nicht verifiziert -> nicht freigeschaltet -> erlaubt.
Jede Stufe muss ihren eigenen reason-Code liefern (siehe
app/auth/dependencies.py), damit das Frontend gezielt reagieren kann."""

from fastapi.testclient import TestClient

from app.auth.email import MOCK_OUTBOX
from app.db import SessionLocal
from app.main import app
from app.models_db import User

REQ_BODY = {
    "requirements": {
        "budget_max": 15000,
        "annual_km": 15000,
        "usage_city_percent": 50,
        "usage_highway_percent": 50,
        "passengers_min": 4,
    }
}


def test_gate_progression_through_all_three_stages():
    with TestClient(app) as client:
        # Stufe 0: nicht eingeloggt.
        assert client.post("/api/runs", json=REQ_BODY).status_code == 401

        client.post(
            "/api/auth/register",
            json={
                "email": "gate@example.com",
                "username": "gate",
                "first_name": "Test",
                "last_name": "User",
                "password": "testpassword123",
            },
        )
        client.post("/api/auth/login", json={"email": "gate@example.com", "password": "testpassword123"})
        client.headers["X-Imba-CSRF"] = "1"

        # Stufe 1: eingeloggt, aber E-Mail nicht verifiziert.
        response = client.post("/api/runs", json=REQ_BODY)
        assert response.status_code == 403
        assert response.json()["detail"]["reason"] == "email_not_verified"

        token = next(m["token"] for m in MOCK_OUTBOX if m["to"] == "gate@example.com")
        client.post("/api/auth/verify-email", json={"token": token})

        # Stufe 2: verifiziert, aber noch nicht vom Admin freigeschaltet.
        response = client.post("/api/runs", json=REQ_BODY)
        assert response.status_code == 403
        assert response.json()["detail"]["reason"] == "not_approved"

        with SessionLocal() as db:
            user = db.query(User).filter_by(email="gate@example.com").one()
            user.is_approved = True
            db.commit()

        # Stufe 3: freigeschaltet -> Endpunkt funktioniert.
        response = client.post("/api/runs", json=REQ_BODY)
        assert response.status_code == 201


def test_gate_without_csrf_header_rejected():
    with TestClient(app) as client:
        client.post(
            "/api/auth/register",
            json={
                "email": "nocsrf@example.com",
                "username": "nocsrf",
                "first_name": "Test",
                "last_name": "User",
                "password": "testpassword123",
            },
        )
        with SessionLocal() as db:
            user = db.query(User).filter_by(email="nocsrf@example.com").one()
            user.is_email_verified = True
            user.is_approved = True
            db.commit()
        client.post("/api/auth/login", json={"email": "nocsrf@example.com", "password": "testpassword123"})

        response = client.post("/api/runs", json=REQ_BODY)
        assert response.status_code == 403
