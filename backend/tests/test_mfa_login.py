import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mkdtemp().replace("\\", "/") + "/t.db"
os.environ["SECRET_KEY"] = "test-only-key-0123456789-0123456789"
os.environ["DEBUG"] = "true"
os.environ["DEMO_SEED"] = "true"
os.environ["RESEND_API_KEY"] = ""

import jwt
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.mfa import MFAEnrollment
from app.services import behavioral
from app.services.mfa import _totp
from app.routes.auth import _email_code

client = TestClient(app)


def login(agent):
    return client.post("/api/v1/auth/login", headers={"user-agent": agent},
                       json={"username": "admin", "password": "password123"}).json()


def verify(token, code):
    return client.post("/api/v1/auth/mfa-verify", json={"code": code},
                       headers={"Authorization": f"Bearer {token}"})


def test_mfa_login():
    login("Windows Chrome")
    first = login("Linux Firefox")
    assert first["mfa_pending"]
    pending = first["access_token"]
    header = {"Authorization": f"Bearer {pending}"}
    assert client.get("/api/v1/admin/users", headers=header).status_code == 401

    code = _email_code(jwt.decode(pending, options={"verify_signature": False})["jti"])
    wrong = "000000" if code != "000000" else "111111"
    assert verify(pending, wrong).status_code == 401

    done = verify(pending, code)
    assert done.status_code == 200
    real = {"Authorization": f"Bearer {done.json()['access_token']}"}
    assert client.get("/api/v1/admin/users", headers=real).status_code == 200
    assert verify(pending, code).status_code == 401          # one use only
    with SessionLocal() as db:                              # device now trusted
        assert not behavioral.is_new_device(db, 1, "Firefox on Linux")

    again = login("Macintosh Safari")
    for _ in range(5):
        verify(again["access_token"], "abc")
    assert verify(again["access_token"], "abc").status_code == 429


def test_authenticator_app_enrollment_and_login():
    analyst = {"username": "analyst", "password": "password123"}
    first = client.post("/api/v1/auth/login", json=analyst, headers={"user-agent": "Windows Chrome"}).json()
    token = first["access_token"]
    if first["mfa_pending"]:
        jti = jwt.decode(token, options={"verify_signature": False})["jti"]
        token = verify(token, _email_code(jti)).json()["access_token"]
    header = {"Authorization": f"Bearer {token}"}
    enrolled = client.post("/api/v1/mfa/enroll", headers=header)
    assert enrolled.status_code == 200, enrolled.text

    with SessionLocal() as db:
        secret = db.query(MFAEnrollment).one().totp_secret
    assert client.post("/api/v1/mfa/verify", headers=header, json={"code": _totp(secret)}).status_code == 200
    second = client.post("/api/v1/auth/login", json=analyst, headers={"user-agent": "Linux Firefox"}).json()
    assert second["mfa_pending"]
    assert verify(second["access_token"], _totp(secret)).status_code == 200
