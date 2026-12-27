import os
import subprocess
import sys
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.mfa import MFABackupCode
from app.models.tenant_settings import TenantSettings
from app.services.mfa import generate_backup_codes

client = TestClient(app)


def signup_and_require_mfa(name):
    created = client.post("/api/v1/auth/signup", json={
        "username": name, "email": f"{name}@example.com", "password": "p4ssword!",
        "org_name": f"{name} Inc", "accept_tos": True,
    }).json()
    with SessionLocal() as db:
        db.add(TenantSettings(org_id=created["organization"]["id"], require_mfa=True))
        db.commit()
    return created["user"]["id"]


def login(name):
    return client.post("/api/v1/auth/login", json={"username": name, "password": "p4ssword!"}).json()


def test_workspace_require_mfa():
    signup_and_require_mfa("policyowner")
    assert login("policyowner")["mfa_pending"]


def test_backup_code_works_once():
    user_id = signup_and_require_mfa("lostphone")
    code = generate_backup_codes(1)[0]
    with SessionLocal() as db:
        db.add(MFABackupCode(user_id=user_id, code_hash=code["hash"]))
        db.commit()

    def use():
        token = login("lostphone")["access_token"]
        return client.post("/api/v1/auth/mfa-verify", json={"code": code["code"].lower()},
                           headers={"Authorization": f"Bearer {token}"}).status_code

    assert use() == 200
    assert use() == 401


@pytest.mark.parametrize("key", ["CHANGE-THIS-TO-A-RANDOM-64-CHAR-STRING", "short"])
def test_weak_secret_is_refused(key):
    result = subprocess.run(
        [sys.executable, "-c", "import app.config"],
        cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "DEBUG": "false", "SECRET_KEY": key},
        capture_output=True,
    )
    assert result.returncode != 0
