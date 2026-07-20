from fastapi.testclient import TestClient

from app.auth.email import MOCK_OUTBOX
from app.main import app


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


def test_register_verify_login_me_flow():
    with TestClient(app) as client:
        _register(client, "flow@example.com")

        # Verifizierungstoken landet nur in MOCK_OUTBOX, nie im Klartext-Log.
        assert len(MOCK_OUTBOX) == 1
        assert MOCK_OUTBOX[0]["to"] == "flow@example.com"
        token = MOCK_OUTBOX[0]["token"]

        verify = client.post("/api/auth/verify-email", json={"token": token})
        assert verify.status_code == 200, verify.text

        login = client.post("/api/auth/login", json={"email": "flow@example.com", "password": "testpassword123"})
        assert login.status_code == 200, login.text
        assert "imba_session" in login.cookies

        me = client.get("/api/auth/me")
        assert me.status_code == 200
        body = me.json()
        assert body["email"] == "flow@example.com"
        assert body["is_email_verified"] is True
        # Verifiziert != freigeschaltet — das macht nur der Admin.
        assert body["is_approved"] is False


def test_duplicate_registration_rejected():
    with TestClient(app) as client:
        _register(client, "dupe@example.com")
        response = client.post(
            "/api/auth/register",
            json={
                "email": "dupe@example.com",
                "username": "someoneelse",
                "first_name": "Test",
                "last_name": "User",
                "password": "testpassword123",
            },
        )
        assert response.status_code == 409


def test_duplicate_username_rejected():
    with TestClient(app) as client:
        _register(client, "first@example.com")
        response = client.post(
            "/api/auth/register",
            json={
                "email": "second@example.com",
                "username": "first",
                "first_name": "Test",
                "last_name": "User",
                "password": "testpassword123",
            },
        )
        assert response.status_code == 409


def test_login_wrong_password_and_unknown_email_give_identical_message():
    with TestClient(app) as client:
        _register(client, "known@example.com")

        wrong_password = client.post("/api/auth/login", json={"email": "known@example.com", "password": "falschespasswort"})
        unknown_email = client.post("/api/auth/login", json={"email": "gibtsnicht@example.com", "password": "irgendwas123"})

        assert wrong_password.status_code == 401
        assert unknown_email.status_code == 401
        assert wrong_password.json()["detail"]["message"] == unknown_email.json()["detail"]["message"]


def test_logout_invalidates_session():
    with TestClient(app) as client:
        _register(client, "logout@example.com")
        client.post("/api/auth/login", json={"email": "logout@example.com", "password": "testpassword123"})
        assert client.get("/api/auth/me").status_code == 200

        logout = client.post("/api/auth/logout", headers={"X-Imba-CSRF": "1"})
        assert logout.status_code == 204

        assert client.get("/api/auth/me").status_code == 401


def test_logout_without_csrf_header_rejected():
    with TestClient(app) as client:
        _register(client, "csrf@example.com")
        client.post("/api/auth/login", json={"email": "csrf@example.com", "password": "testpassword123"})
        response = client.post("/api/auth/logout")
        assert response.status_code == 403


def test_me_without_session_returns_401():
    with TestClient(app) as client:
        assert client.get("/api/auth/me").status_code == 401


def test_invalid_verification_token_rejected():
    with TestClient(app) as client:
        response = client.post("/api/auth/verify-email", json={"token": "does-not-exist"})
        assert response.status_code == 400
