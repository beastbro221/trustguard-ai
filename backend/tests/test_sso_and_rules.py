from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.routes import sso

client = TestClient(app, client=("203.0.113.90", 5000), base_url="http://localhost:3000")


def account(name, domain="corp.test"):
    d = client.post("/api/v1/auth/signup", json={
        "username": name, "email": f"{name}@{domain}", "password": "eight8ch",
        "org_name": f"{name} Co", "accept_tos": True}).json()
    return {"Authorization": f"Bearer {d['access_token']}"}, d["organization"]["id"]


def test_rules_block_and_require_mfa():
    boss, org = account("ruleboss")
    client.post(f"/api/v1/orgs/{org}/members", headers=boss, json={
        "username": "ruled", "email": "ruled@corp.test", "password": "eight8ch"})

    def login(name):
        return client.post("/api/v1/auth/login", json={"username": name, "password": "eight8ch"})

    rule = {"name": "staff", "condition": "role_is", "value": "user", "action": "require_mfa"}
    assert client.post("/api/v1/access/rules", headers=boss, json=rule).status_code == 201
    assert login("ruled").json()["mfa_pending"]
    client.post("/api/v1/access/rules", headers=boss, json={**rule, "action": "block"})
    assert login("ruled").status_code == 403
    client.post("/api/v1/access/rules", headers=boss, json={**rule, "value": "admin", "action": "block"})
    assert login("ruleboss").status_code == 200            # the owner is never locked out


def test_sso_needs_the_same_browser_and_works_once(monkeypatch):
    assert client.get("/api/v1/sso/providers").json() == []
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "id")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "secret")
    monkeypatch.setattr(settings, "SSO_ALLOWED_DOMAINS", "corp.test")
    monkeypatch.setattr(sso, "verified_email", lambda name, code, nonce: "ssouser@corp.test")
    account("ssouser")

    start = client.get("/api/v1/sso/google/start", follow_redirects=False)
    state = start.headers["location"].split("state=")[1].split("&")[0]
    wrong = client.get("/api/v1/sso/google/callback?code=c&state=forged", follow_redirects=False)
    assert "sso_error" in wrong.headers["location"]
    back = client.get(f"/api/v1/sso/google/callback?code=c&state={state}", follow_redirects=False)
    ticket = back.headers["location"].split("sso=")[1]

    stranger = TestClient(app, client=("203.0.113.91", 5000))
    assert stranger.post("/api/v1/sso/complete", json={"ticket": ticket}).status_code == 401
    done = client.post("/api/v1/sso/complete", json={"ticket": ticket})
    assert done.status_code == 200 and done.json()["username"] == "ssouser", done.text
    assert client.post("/api/v1/sso/complete", json={"ticket": ticket}).status_code == 401
