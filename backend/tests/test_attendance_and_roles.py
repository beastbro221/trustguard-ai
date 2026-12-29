from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, client=("203.0.113.60", 5000))


def signed_in(name):
    r = client.post("/api/v1/auth/login", headers={"user-agent": "roles-test"},
                    json={"username": name, "password": "password123"}).json()
    return {"Authorization": f"Bearer {r['access_token']}"}


def test_analyst_cannot_administer_and_attendance_works():
    from app.database import SessionLocal
    from app.models.user import ActiveSession
    with SessionLocal() as db:
        db.query(ActiveSession).delete()
        db.commit()
    analyst, employee = signed_in("analyst"), signed_in("employee")
    org = client.get("/api/v1/orgs", headers=analyst).json()[0]["id"]
    for method, path in [("POST", f"/orgs/{org}/invite"), ("PUT", f"/orgs/{org}/settings"),
                         ("POST", "/billing/upgrade"), ("POST", "/webhooks")]:
        assert client.request(method, "/api/v1" + path, headers=analyst, json={}).status_code == 403

    def clock(action):
        return client.post("/api/v1/work/clock", headers=employee, json={"action": action}).status_code

    assert [clock(a) for a in ("in", "in", "break", "resume", "out")] == [200, 409, 200, 200, 200]
    ask = {"kind": "leave", "day_from": "2027-01-04", "day_to": "2027-01-05", "note": "family"}
    assert client.post("/api/v1/work/requests", headers=employee, json=ask).status_code == 201
    assert client.get("/api/v1/work/team", headers=employee).status_code == 403
    pending = client.get("/api/v1/work/requests", headers=analyst).json()[0]
    assert client.post(f"/api/v1/work/requests/{pending['id']}", headers=analyst,
                       json={"approve": True}).status_code == 200
    assert "employee" in client.get("/api/v1/work/timesheet.csv", headers=analyst).text
