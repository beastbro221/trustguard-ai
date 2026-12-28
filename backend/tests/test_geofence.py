from fastapi.testclient import TestClient

from app.main import app
from app.services.geofence import inside

SQUARE = [[31.33, 76.75], [31.33, 76.76], [31.34, 76.76], [31.34, 76.75]]
IN = {"latitude": 31.335, "longitude": 76.755, "accuracy": 10}
OUT = {"latitude": 31.40, "longitude": 76.755, "accuracy": 10}


def test_point_in_polygon():
    assert inside(SQUARE, IN["latitude"], IN["longitude"])
    assert not inside(SQUARE, OUT["latitude"], OUT["longitude"])


def test_outside_is_signed_out_until_the_analyst_approves():
    here = TestClient(app, client=("203.0.113.30", 5000))
    boss = here.post("/api/v1/auth/signup", json={
        "username": "geoboss", "email": "geoboss@example.com", "password": "eight8ch",
        "org_name": "Geo Co", "accept_tos": True}).json()
    admin = {"Authorization": f"Bearer {boss['access_token']}"}
    org = boss["organization"]["id"]
    worker = here.post(f"/api/v1/orgs/{org}/members", headers=admin, json={
        "username": "geoworker", "email": "geoworker@example.com", "password": "eight8ch"})
    assert worker.status_code < 300, worker.text
    worker_id = next(r["user_id"] for r in here.get("/api/v1/geo/assignments", headers=admin).json()
                     if r["username"] == "geoworker")

    fence = here.post("/api/v1/geo/fences", headers=admin, json={"name": "Office", "points": SQUARE}).json()
    assert here.put(f"/api/v1/geo/assignments/{worker_id}", headers=admin,
                    json={"fence_ids": [fence["id"]]}).status_code == 200

    def login(location=None):
        return here.post("/api/v1/auth/login", json={
            "username": "geoworker", "password": "eight8ch", "location": location})

    assert login().status_code == 428
    assert login(OUT).status_code == 403
    token = login(IN).json()["access_token"]
    worker_headers = {"Authorization": f"Bearer {token}"}
    assert here.post("/api/v1/geo/ping", headers=worker_headers, json={"location": OUT}).json() == {"inside": False}
    assert here.get("/api/v1/user/profile", headers=worker_headers).status_code == 401

    request = here.get("/api/v1/geo/requests", headers=admin).json()[0]
    assert here.post(f"/api/v1/geo/requests/{request['id']}", headers=admin,
                     json={"approve": True, "hours": 1}).status_code == 200
    import time
    time.sleep(1.1)      # the sign-out cutoff is to the second
    assert login(OUT).status_code == 200

    other = here.post("/api/v1/auth/signup", json={
        "username": "geoother", "email": "geoother@example.com", "password": "eight8ch",
        "org_name": "Other Co", "accept_tos": True}).json()
    stranger = {"Authorization": f"Bearer {other['access_token']}"}
    assert here.delete(f"/api/v1/geo/fences/{fence['id']}", headers=stranger).status_code == 404
    assert here.put(f"/api/v1/geo/assignments/{worker_id}", headers=stranger,
                    json={"fence_ids": []}).status_code == 404
