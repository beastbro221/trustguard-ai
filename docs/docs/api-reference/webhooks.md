---
sidebar_position: 3
---

# Webhooks API

Register HTTP endpoints to receive real-time security event notifications.

## Create Webhook

```http
POST /api/v1/webhooks
Authorization: Bearer TOKEN
Content-Type: application/json

{
  "url": "https://myapp.com/webhooks/trustguard",
  "event_types": "trust_score_changed,session_terminated,anomaly_detected"
}
```

### Response

```json
{
  "id": 1,
  "url": "https://myapp.com/webhooks/trustguard",
  "secret": "whsec_abc123...",
  "event_types": "trust_score_changed,session_terminated,anomaly_detected",
  "is_active": true
}
```

:::important
Save the `secret` — you'll need it to verify webhook signatures. It is only shown once.
:::

## Delivery & Retry Policy

- **Timeout:** 10 seconds per delivery attempt
- **Retries:** 5 attempts with exponential backoff (5m → 10m → 20m → 40m → 80m)
- **Auto-disable:** After 10 consecutive failures, the endpoint is automatically disabled
- **Signature:** Every delivery includes an `X-TrustGuard-Signature` header

## Verifying Signatures

Every webhook delivery includes an HMAC-SHA256 signature:

```
X-TrustGuard-Signature: sha256=a1b2c3d4...
```

Verify it server-side:

```python
import hmac, hashlib

def verify_webhook(payload: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(
        secret.encode(), payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)
```

## Event Types

| Event | Description |
|-------|-------------|
| `trust_score_changed` | Trust score updated (see [schema](/webhook-schemas/trust_score_changed)) |
| `session_terminated` | Session killed due to low trust (see [schema](/webhook-schemas/session_terminated)) |
| `anomaly_detected` | ML model flagged anomalous behavior (see [schema](/webhook-schemas/anomaly_detected)) |
| `mfa_triggered` | MFA challenge was issued |
| `*` | Subscribe to all events |

## List Webhooks

```http
GET /api/v1/webhooks
Authorization: Bearer TOKEN
```

## Test Webhook

```http
POST /api/v1/webhooks/{id}/test
Authorization: Bearer TOKEN
```

## Delete Webhook

```http
DELETE /api/v1/webhooks/{id}
Authorization: Bearer TOKEN
```
