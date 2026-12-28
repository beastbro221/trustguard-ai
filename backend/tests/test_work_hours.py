from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.services.work_schedule import is_unusual_login

client = TestClient(app)
NOON_IN_INDIA = datetime(2027, 1, 4, 6, 30, tzinfo=timezone.utc)


def hours(start, end):
    return SimpleNamespace(timezone="Asia/Kolkata", start_time=start, end_time=end)


def test_allowed_hours_use_the_region_time():
    assert not is_unusual_login(hours("09:00", "18:00"), NOON_IN_INDIA, "Asia/Calcutta")
    assert is_unusual_login(hours("13:00", "18:00"), NOON_IN_INDIA, "Asia/Kolkata")
    assert is_unusual_login(hours("09:00", "18:00"), NOON_IN_INDIA, "Europe/London")
    assert not is_unusual_login(hours("22:00", "13:00"), NOON_IN_INDIA, None)   # night shift


def test_only_own_workspace_can_be_scheduled():
    def account(name):
        d = client.post("/api/v1/auth/signup", json={
            "username": name, "email": f"{name}@example.com", "password": "eight8ch",
            "org_name": f"{name} Inc", "accept_tos": True}).json()
        return {"Authorization": f"Bearer {d['access_token']}"}, d["user"]["id"]

    mine, my_id = account("shiftboss")
    _, other_id = account("elsewhere")
    body = {"timezone": "Asia/Kolkata", "start_time": "09:00", "end_time": "18:00"}
    assert client.put(f"/api/v1/soc/schedules/{my_id}", headers=mine, json=body).status_code == 200
    assert client.put(f"/api/v1/soc/schedules/{other_id}", headers=mine, json=body).status_code == 404
    bad = {**body, "timezone": "Mars/Base"}
    assert client.put(f"/api/v1/soc/schedules/{my_id}", headers=mine, json=bad).status_code == 400
