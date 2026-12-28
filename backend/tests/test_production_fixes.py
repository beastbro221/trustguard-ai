import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.oauth_app import OAuthApp
from app.models.user import User

client = TestClient(app, raise_server_exceptions=False)
PASSWORD = "correct horse battery"


def signup(name, password=PASSWORD):
    return client.post("/api/v1/auth/signup", json={
        "username": name, "email": f"{name}@example.com", "password": password,
        "org_name": f"{name} Inc", "accept_tos": True,
    })


def account(name):
    data = signup(name).json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["organization"]["id"]


def test_branding_stays_inside_the_workspace():
    victim, victim_org = account("brandvictim")
    attacker, _ = account("brandattacker")
    client.put("/api/v1/whitelabel/config", headers=attacker,
               json={"org_id": victim_org, "company_name": "HACKED"})
    assert client.get("/api/v1/whitelabel/config", headers=victim).json()["company_name"] != "HACKED"
    bad = client.put("/api/v1/whitelabel/config", headers=attacker, json={"custom_css": "body{}"})
    assert bad.status_code == 400


def test_logout_ends_only_that_sign_in():
    account("leaver")
    def token():
        body = {"username": "leaver", "password": PASSWORD}
        return client.post("/api/v1/auth/login", json=body).json()["access_token"]
    first = {"Authorization": f"Bearer {token()}"}
    second = {"Authorization": f"Bearer {token()}"}
    assert client.post("/api/v1/auth/logout", headers=first).status_code == 200
    assert client.get("/api/v1/user/profile", headers=first).status_code == 401
    assert client.get("/api/v1/user/profile", headers=second).status_code == 200


@pytest.mark.parametrize("path", ["apps", "billing/usage", "graph", "compliance/report"])
def test_pages_that_used_to_crash(path):
    headers, _ = account("pages" + path.replace("/", ""))
    assert client.get(f"/api/v1/{path}", headers=headers).status_code == 200


def test_apps_are_private_and_need_platform_approval():
    owner, _ = account("appowner")
    other, _ = account("appother")
    body = {"name": "demo", "redirect_uris": ["https://example.com/cb"]}
    created = client.post("/api/v1/apps", headers=owner, json=body).json()
    assert client.get(f"/api/v1/apps/{created['id']}", headers=other).status_code == 403
    assert client.post(f"/api/v1/apps/{created['id']}/approve", headers=owner).status_code == 403
    unsafe = {"name": "x", "redirect_uris": ["javascript:alert(1)"]}
    assert client.post("/api/v1/apps", headers=owner, json=unsafe).status_code == 400


def test_app_sign_in_obeys_quarantine_and_escapes_input():
    owner, _ = account("oauthuser")
    body = {"name": "demo2", "redirect_uris": ["https://example.com/cb"]}
    created = client.post("/api/v1/apps", headers=owner, json=body).json()
    with SessionLocal() as db:
        db.get(OAuthApp, created["id"]).approval_status = "approved"
        db.commit()
    form = {"client_id": created["client_id"], "redirect_uri": "https://example.com/cb",
            "username": "oauthuser", "password": PASSWORD}

    def sign_in():
        return client.post("/oauth/authorize", data=form, follow_redirects=False)

    ok = sign_in()
    assert ok.status_code in (200, 302)          # code issued, or MFA code page
    page = client.get("/oauth/authorize", params={**form, "state": '"><script>x</script>'})
    assert "<script>x" not in page.text
    with SessionLocal() as db:
        db.query(User).filter(User.username == "oauthuser").one().is_quarantined = True
        db.commit()
    blocked = sign_in()
    assert blocked.status_code == 303 and "code=" not in blocked.headers["location"]


@pytest.mark.parametrize("weak", ["password123", "aaaaaaaaaaaa", "weakperson99"])
def test_guessable_passwords_are_refused(weak):
    assert signup("weakperson", weak).status_code == 400
