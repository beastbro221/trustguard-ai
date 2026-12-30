import base64
import hashlib
import json
import os
import struct

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.user import User

client = TestClient(app, client=("203.0.113.70", 5000))


def b64(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def test_passkey_sign_in_refuses_unknown_and_forged():
    begin = client.post("/api/v1/webauthn/login/begin", json={"username": "nobody-here"})
    assert begin.status_code == 200 and begin.json()["userVerification"] == "required"
    forged = client.post("/api/v1/webauthn/login/complete",
                         json={"username": "admin", "credential": {"id": "forged"}})
    assert forged.status_code == 401 and "access_token" not in forged.json()


class SoftwarePasskey:
    """A minimal authenticator: real P-256 signatures, like a phone or security key."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id = os.urandom(32)
        self.count = 0

    def _client(self, kind, challenge):
        return json.dumps({"type": kind, "challenge": challenge, "origin": settings.WEBAUTHN_ORIGIN}).encode()

    def _auth_data(self, flags, extra=b""):
        self.count += 1
        rp = hashlib.sha256(settings.WEBAUTHN_RP_ID.encode()).digest()
        return rp + bytes([flags]) + struct.pack(">I", self.count) + extra

    def register(self, challenge):
        n = self.key.public_key().public_numbers()
        cose = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")})
        data = self._auth_data(0x45, bytes(16) + struct.pack(">H", len(self.id)) + self.id + cose)
        return {"id": b64(self.id), "rawId": b64(self.id), "type": "public-key", "response": {
            "clientDataJSON": b64(self._client("webauthn.create", challenge)),
            "attestationObject": b64(cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": data}))}}

    def sign(self, challenge, verified=True):
        client_data = self._client("webauthn.get", challenge)
        data = self._auth_data(0x05 if verified else 0x01)      # 0x04 = fingerprint or PIN checked
        signature = self.key.sign(data + hashlib.sha256(client_data).digest(), ec.ECDSA(hashes.SHA256()))
        return {"id": b64(self.id), "rawId": b64(self.id), "type": "public-key", "response": {
            "clientDataJSON": b64(client_data), "authenticatorData": b64(data), "signature": b64(signature)}}


def test_register_then_sign_in_without_password():
    created = client.post("/api/v1/auth/signup", json={
        "username": "keyuser", "email": "keyuser@example.com", "password": "eight8ch",
        "org_name": "Passkey Co", "accept_tos": True}).json()
    headers = {"Authorization": f"Bearer {created['access_token']}"}
    passkey = SoftwarePasskey()
    options = client.post("/api/v1/webauthn/register/begin", headers=headers).json()
    done = client.post("/api/v1/webauthn/register/complete", headers=headers,
                       json={"credential": passkey.register(options["challenge"])})
    assert done.status_code == 200, done.text

    def sign_in(**how):
        challenge = client.post("/api/v1/webauthn/login/begin", json={"username": "keyuser"}).json()["challenge"]
        answer = passkey.sign(challenge, **how)
        body = {"username": "keyuser", "credential": answer}
        return body, client.post("/api/v1/webauthn/login/complete", json=body)

    body, ok = sign_in()
    assert ok.status_code == 200 and not ok.json()["mfa_pending"], ok.text
    token = {"Authorization": f"Bearer {ok.json()['access_token']}"}
    assert client.get("/api/v1/user/profile", headers=token).status_code == 200
    assert client.post("/api/v1/webauthn/login/complete", json=body).status_code == 401   # replay
    assert sign_in(verified=False)[1].status_code == 401                                  # no PIN or finger

    with SessionLocal() as db:
        db.query(User).filter_by(username="keyuser").one().is_quarantined = True
        db.commit()
    assert sign_in()[1].status_code == 403


def test_second_step_follows_what_is_set_up(monkeypatch):
    monkeypatch.setattr(settings, "STEP_UP_WITHOUT_MFA", False)     # the real default
    here = TestClient(app, client=("203.0.113.71", 5000))
    created = here.post("/api/v1/auth/signup", json={
        "username": "plain", "email": "plain@example.com", "password": "eight8ch",
        "org_name": "Plain Co", "accept_tos": True}).json()
    headers = {"Authorization": f"Bearer {created['access_token']}"}

    def password_login(agent):
        return here.post("/api/v1/auth/login", headers={"user-agent": agent},
                         json={"username": "plain", "password": "eight8ch"}).json()

    password_login("Chrome Windows")
    assert not password_login("Firefox Linux")["mfa_pending"]        # new device, nothing set up

    options = here.post("/api/v1/webauthn/register/begin", headers=headers).json()
    passkey = SoftwarePasskey()
    assert here.post("/api/v1/webauthn/register/complete", headers=headers,
                     json={"credential": passkey.register(options["challenge"])}).status_code == 200
    asked = password_login("Chrome Windows")
    assert asked["mfa_pending"] and asked["mfa_methods"] == ["passkey"]
    blocked = {"Authorization": f"Bearer {asked['access_token']}"}
    assert here.get("/api/v1/user/profile", headers=blocked).status_code == 401
