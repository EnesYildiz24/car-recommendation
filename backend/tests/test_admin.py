import uuid

from fastapi.testclient import TestClient

from app.auth.email import MOCK_OUTBOX
from app.config import settings
from app.main import app


def _unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}@example.com"


def _register(client: TestClient, email: str, password: str = "testpassword123") -> dict:
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": email.split("@")[0],
            "first_name": "Test",
            "last_name": "User",
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _admin_client(client: TestClient, monkeypatch) -> str:
    email = _unique_email("admin")
    monkeypatch.setattr(settings, "admin_emails_raw", email)
    _register(client, email)
    client.post("/api/auth/login", json={"email": email, "password": "testpassword123"})
    client.headers["X-Imba-CSRF"] = "1"
    return email


def test_admin_email_bootstrap_auto_approved(monkeypatch):
    with TestClient(app) as client:
        email = _admin_client(client, monkeypatch)
        me = client.get("/api/auth/me").json()
        assert me["email"] == email
        assert me["is_admin"] is True
        # Admin-Bootstrap überspringt beide Hürden — sonst könnte sich der
        # Admin selbst aussperren, bevor überhaupt jemand freischalten kann.
        assert me["is_email_verified"] is True
        assert me["is_approved"] is True


def test_approve_requires_email_verified(monkeypatch):
    with TestClient(app) as client:
        _admin_client(client, monkeypatch)
        pending_email = _unique_email("pending")
        _register(client, pending_email)

        users = {u["email"]: u for u in client.get("/api/admin/users").json()}
        target_id = users[pending_email]["id"]

        response = client.post(f"/api/admin/users/{target_id}/approve")
        assert response.status_code == 400


def test_approve_flow_end_to_end(monkeypatch):
    with TestClient(app) as client:
        _admin_client(client, monkeypatch)
        target_email = _unique_email("toapprove")
        _register(client, target_email)

        token = next(m["token"] for m in MOCK_OUTBOX if m["to"] == target_email)
        assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200

        users = {u["email"]: u for u in client.get("/api/admin/users").json()}
        target_id = users[target_email]["id"]

        approve = client.post(f"/api/admin/users/{target_id}/approve")
        assert approve.status_code == 200
        body = approve.json()
        assert body["is_approved"] is True
        assert body["approved_at"] is not None


def test_revoke_invalidates_session(monkeypatch):
    target_email = _unique_email("revokeme")

    with TestClient(app) as setup_client:
        _admin_client(setup_client, monkeypatch)
        _register(setup_client, target_email)
        token = next(m["token"] for m in MOCK_OUTBOX if m["to"] == target_email)
        setup_client.post("/api/auth/verify-email", json={"token": token})
        users = {u["email"]: u for u in setup_client.get("/api/admin/users").json()}
        target_id = users[target_email]["id"]
        assert setup_client.post(f"/api/admin/users/{target_id}/approve").status_code == 200

    # Eigener Client für den betroffenen Nutzer, damit sein Cookie nicht
    # vom Admin-Client überschrieben wird.
    with TestClient(app) as user_client:
        user_client.post("/api/auth/login", json={"email": target_email, "password": "testpassword123"})
        assert user_client.get("/api/auth/me").status_code == 200

        with TestClient(app) as admin_client:
            _admin_client(admin_client, monkeypatch)
            users = {u["email"]: u for u in admin_client.get("/api/admin/users").json()}
            revoke = admin_client.post(f"/api/admin/users/{users[target_email]['id']}/revoke")
            assert revoke.status_code == 200
            assert revoke.json()["is_approved"] is False

        assert user_client.get("/api/auth/me").status_code == 401


def test_non_admin_gets_403_on_admin_routes(auth_client):
    response = auth_client.get("/api/admin/users")
    assert response.status_code == 403
