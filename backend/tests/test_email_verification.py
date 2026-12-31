import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.user import User
from app.services.email_service import _create_email_token

client = TestClient(app, client=("203.0.113.95", 5000))


@pytest.mark.parametrize("kind", ["password_reset", "email_verify"])
def test_email_links_are_not_logins(kind):
    token = _create_email_token({"sub": "admin", "type": kind})
    reply = client.get("/api/v1/superadmin/users", headers={"Authorization": f"Bearer {token}"})
    assert reply.status_code == 401


def test_signup_needs_a_verified_email(monkeypatch):
    monkeypatch.setattr(settings, "REQUIRE_EMAIL_VERIFICATION", True)
    body = {"username": "unverified", "password": "eight8ch"}
    client.post("/api/v1/auth/signup", json={**body, "email": "unverified@example.com",
                                             "org_name": "V Co", "accept_tos": True})
    assert client.post("/api/v1/auth/login", json=body).status_code == 403
    with SessionLocal() as db:
        link = db.query(User).filter_by(username="unverified").one().email_verify_token
    assert client.get("/api/v1/auth/verify-email", params={"token": link}).status_code == 200
    assert client.post("/api/v1/auth/login", json=body).status_code == 200
