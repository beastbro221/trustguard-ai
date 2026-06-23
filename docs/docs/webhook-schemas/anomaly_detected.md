---
sidebar_position: 3
---

# anomaly_detected

Fired when the Isolation Forest ML model detects anomalous behavior in a user session.

## Payload

```json
{
  "event_type": "anomaly_detected",
  "delivery_id": "c3d4e5f6a1b2...",
  "timestamp": "2026-06-18T03:15:00Z",
  "data": {
    "user_id": 42,
    "username": "jdoe",
    "session_id": 15,
    "anomaly_type": "unusual_login_hour",
    "confidence": 0.94,
    "trust_score_impact": -25,
    "details": {
      "login_hour_utc": 3,
      "typical_range": "08:00-19:00 UTC",
      "model_version": "isolation_forest_v2",
      "ip_address": "203.0.113.42",
      "device_fingerprint": "d3v1c3..."
    },
    "recommended_action": "step_up_auth"
  }
}
```

## Anomaly Types

| Type | Description |
|------|-------------|
| `unusual_login_hour` | Login outside typical hours |
| `impossible_travel` | Login from geographically impossible location |
| `new_device` | Unrecognized device fingerprint |
| `high_request_rate` | Abnormally high API request rate |
| `behavioral_deviation` | Typing/mouse patterns don't match baseline |

## Fields

| Field | Type | Description |
|-------|------|-------------|
| `anomaly_type` | string | Category of anomaly detected |
| `confidence` | float | Model confidence (0.0 to 1.0) |
| `trust_score_impact` | integer | Points deducted from trust score |
| `recommended_action` | string | `step_up_auth`, `restrict`, or `terminate` |

## Recommended Actions

| Confidence | Suggested Response |
|------------|-------------------|
| < 0.7 | Log and monitor |
| 0.7 - 0.9 | Prompt for MFA |
| > 0.9 | Restrict access or terminate session |
