---
sidebar_position: 1
---

# trust_score_changed

Fired whenever a user's trust score changes by 5+ points.

## Payload

```json
{
  "event_type": "trust_score_changed",
  "delivery_id": "a1b2c3d4e5f6...",
  "timestamp": "2026-06-18T14:30:00Z",
  "data": {
    "user_id": 42,
    "username": "jdoe",
    "session_id": 15,
    "previous_score": 85,
    "new_score": 60,
    "risk_level": "Medium",
    "change_reason": "anomaly_detected",
    "anomaly_details": {
      "type": "unusual_login_hour",
      "confidence": 0.92,
      "login_hour_utc": 3
    },
    "access_policy": "step_up_auth"
  }
}
```

## Fields

| Field | Type | Description |
|-------|------|-------------|
| `user_id` | integer | Numeric user ID |
| `username` | string | User's login name |
| `session_id` | integer | Active session ID |
| `previous_score` | integer | Score before the change |
| `new_score` | integer | Score after the change |
| `risk_level` | string | `Low`, `Medium`, `High`, or `Critical` |
| `change_reason` | string | Why the score changed |
| `access_policy` | string | Current access policy |
