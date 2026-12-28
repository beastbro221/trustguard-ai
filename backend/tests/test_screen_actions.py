from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_passkey_registration_starts():
    token = client.post("/api/v1/auth/signup", json={
        "username": "keyowner", "email": "keyowner@example.com", "password": "eight8ch",
        "org_name": "Key Co", "accept_tos": True}).json()["access_token"]
    response = client.post("/api/v1/webauthn/register/begin", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200, response.text
    assert response.json()["challenge"]


def test_login_sends_webhook_events(monkeypatch):
    import threading

    from app.database import SessionLocal
    from app.models.webhook import WebhookEndpoint
    from app.services import login_events

    created = client.post("/api/v1/auth/signup", json={
        "username": "hookowner", "email": "hookowner@example.com", "password": "eight8ch",
        "org_name": "Hook Co", "accept_tos": True}).json()
    with SessionLocal() as db:
        db.add(WebhookEndpoint(org_id=created["organization"]["id"], user_id=created["user"]["id"],
                               url="https://example.com/hook", secret="s",
                               event_types="trust_score_changed"))
        db.commit()

    sent, done = [], threading.Event()

    def fake(event, data, endpoints):
        sent.append((event, data["username"]))
        done.set()

    monkeypatch.setattr(login_events, "dispatch_event", fake)
    # A separate address, so other tests' logins don't trip the rate limiter.
    other = TestClient(app, client=("203.0.113.9", 5000))
    other.post("/api/v1/auth/login", json={"username": "hookowner", "password": "eight8ch"})
    assert done.wait(5)
    assert ("trust_score_changed", "hookowner") in sent
