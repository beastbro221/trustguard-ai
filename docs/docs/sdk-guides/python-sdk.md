---
sidebar_position: 2
---

# Python SDK Guide

Integrate TrustGuard AI into your Python backend.

## Installation

```bash
pip install trustguard-sdk
```

:::note
The Python SDK is currently in development. Use the REST API directly with `requests` or `httpx`.
:::

## Direct API Integration

### Authentication

```python
import httpx

TRUSTGUARD_URL = "https://api.trustguard.ai/api/v1"

def login(username: str, password: str) -> dict:
    """Authenticate and get a JWT token."""
    response = httpx.post(
        f"{TRUSTGUARD_URL}/auth/login",
        json={"username": username, "password": password},
    )
    response.raise_for_status()
    return response.json()

# Usage
session = login("admin", "password123")
token = session["access_token"]
print(f"Trust Score: {session['trust_score']}")
```

### Trust Assessment

```python
def assess_trust(token: str, current_score: int) -> dict:
    """Get a trust assessment for the current session."""
    response = httpx.post(
        f"{TRUSTGUARD_URL}/risk/assess",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_score": current_score, "request_rate": 10},
    )
    response.raise_for_status()
    return response.json()
```

### Webhook Verification

```python
import hmac
import hashlib

def verify_webhook(payload: bytes, signature: str, secret: str) -> bool:
    """Verify a TrustGuard webhook signature."""
    expected = hmac.new(
        secret.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)

# Flask example
@app.route("/webhooks/trustguard", methods=["POST"])
def handle_webhook():
    payload = request.get_data()
    signature = request.headers.get("X-TrustGuard-Signature", "")

    if not verify_webhook(payload, signature, WEBHOOK_SECRET):
        abort(401)

    event = request.get_json()
    event_type = event["event_type"]

    if event_type == "session_terminated":
        user_id = event["data"]["user_id"]
        # Handle session termination
        revoke_local_session(user_id)

    return "", 200
```

### Django Middleware

```python
# middleware.py
class TrustGuardMiddleware:
    """Check trust score on every request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = request.session.get("trustguard_token")
        score = request.session.get("trust_score", 100)

        if token and score < 50:
            assessment = assess_trust(token, score)
            if assessment["session_terminated"]:
                request.session.flush()
                return redirect("/login?reason=trust_score")
            request.session["trust_score"] = assessment["trust_score"]

        return self.get_response(request)
```
