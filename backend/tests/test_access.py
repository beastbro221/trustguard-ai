from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database import SessionLocal
from app.main import app
from app.models.mfa import MFAEnrollment

client = TestClient(app, client=("203.0.113.80", 5000))


def account(name):
    d = client.post("/api/v1/auth/signup", json={
        "username": name, "email": f"{name}@example.com", "password": "eight8ch",
        "org_name": f"{name} Co", "accept_tos": True}).json()
    return {"Authorization": f"Bearer {d['access_token']}"}, d["organization"]["id"]


def test_roles_sessions_and_encrypted_secrets():
    boss, org = account("roleboss")
    other, _ = account("roleother")
    client.post(f"/api/v1/orgs/{org}/members", headers=boss, json={
        "username": "helper", "email": "helper@example.com", "password": "eight8ch"})
    helper_id = next(m["id"] for m in client.get("/api/v1/access/members", headers=boss).json()
                     if m["username"] == "helper")
    url = f"/api/v1/access/members/{helper_id}"
    assert client.put(url, headers=other, json={"role": "admin"}).status_code == 404
    assert client.put(url, headers=boss, json={"role": "analyst"}).status_code == 200

    import time
    time.sleep(1.1)          # the role change cuts off older tokens, to the second
    token = client.post("/api/v1/auth/login", json={"username": "helper", "password": "eight8ch"}).json()["access_token"]
    helper = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/access/members", headers=helper).status_code == 403

    session = next(s for s in client.get("/api/v1/access/sessions", headers=boss).json()
                   if s["username"] == "helper" and s["active"])
    assert client.post(f"/api/v1/access/sessions/{session['id']}/end", headers=other).status_code == 404
    assert client.post(f"/api/v1/access/sessions/{session['id']}/end", headers=boss).status_code == 200
    assert client.get("/api/v1/user/profile", headers=helper).status_code == 401

    assert client.post("/api/v1/mfa/enroll", headers=boss).status_code == 200
    with SessionLocal() as db:
        raw = db.execute(text("select totp_secret from mfa_enrollments order by id desc")).scalar()
        assert raw.startswith("enc:")
        assert not db.query(MFAEnrollment).order_by(MFAEnrollment.id.desc()).first().totp_secret.startswith("enc:")
        db.delete(db.query(MFAEnrollment).order_by(MFAEnrollment.id.desc()).first())
        db.commit()      # other tests expect only their own authenticator
