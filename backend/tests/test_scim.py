from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.organization import Organization

client = TestClient(app, client=("203.0.113.96", 5000))


def account(name):
    d = client.post("/api/v1/auth/signup", json={
        "username": name, "email": f"{name}@{name}.test", "password": "eight8ch",
        "org_name": f"{name} Co", "accept_tos": True}).json()
    return {"Authorization": f"Bearer {d['access_token']}"}, d["organization"]["id"]


def sync_headers(admin):
    token = client.post("/api/v1/access/scim-token", headers=admin).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_directory_sync_lifecycle():
    boss, org = account("scimco")
    other, _ = account("scimother")
    sync, stranger = sync_headers(boss), sync_headers(other)
    url = "/api/v1/scim/v2/Users"
    joiner = {"userName": "joiner@scimco.test", "emails": [{"value": "joiner@scimco.test"}]}
    assert client.get(url).status_code == 401
    assert client.post(url, headers=sync, json=joiner).status_code == 403     # domain unproven
    with SessionLocal() as db:
        row = db.get(Organization, org)
        row.domain, row.domain_verified = "scimco.test", True
        db.commit()
    made = client.post(url, headers=sync, json=joiner)
    assert made.status_code == 201, made.text
    one = f"{url}/{made.json()['id']}"
    assert client.get(one, headers=stranger).status_code == 404
    assert client.get(url, headers=sync, params={"filter": 'userName eq "joiner@scimco.test"'}).json()["totalResults"] == 1
    off = {"Operations": [{"op": "Replace", "path": "active", "value": "False"}]}
    assert client.patch(one, headers=sync, json=off).json()["active"] is False
    on = {"Operations": [{"op": "replace", "value": {"active": True}}]}
    assert client.patch(one, headers=sync, json=on).json()["active"] is True
    assert client.delete(one, headers=sync).status_code == 204
    assert client.get(one, headers=sync).json()["active"] is False
