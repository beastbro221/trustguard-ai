from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, client=("203.0.113.97", 5000))


def account(name):
    d = client.post("/api/v1/auth/signup", json={
        "username": name, "email": f"{name}@example.com", "password": "eight8ch",
        "org_name": f"{name} Co", "accept_tos": True}).json()
    return {"Authorization": f"Bearer {d['access_token']}"}


def test_summary_counts_only_your_own_company():
    mine, theirs = account("sumone"), account("sumtwo")
    client.post("/api/v1/auth/login", json={"username": "sumone", "password": "wrong-password"})

    def wrong(headers):
        data = client.get("/api/v1/summary", headers=headers, params={"days": 7}).json()
        return next(t["count"] for t in data["totals"] if t["label"] == "Wrong passwords")

    assert wrong(mine) == 1
    assert wrong(theirs) == 0
    assert client.get("/api/v1/summary/export.csv", headers=mine).text.startswith("section,item,count")
    assert client.get("/api/v1/summary").status_code == 401
    assert client.get("/api/v1/summary", headers=mine, params={"days": 9999}).status_code == 422
