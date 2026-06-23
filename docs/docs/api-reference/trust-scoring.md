---
sidebar_position: 2
---

# Trust Scoring API

The trust scoring API provides real-time risk assessment for user sessions.

## Assess Trust

Evaluate the current trust level of a session.

```http
POST /api/v1/risk/assess
Authorization: Bearer TOKEN
Content-Type: application/json

{
  "current_score": 85,
  "request_rate": 10
}
```

### Response

```json
{
  "trust_score": 78,
  "risk_level": "Medium",
  "anomaly_detected": true,
  "session_terminated": false,
  "access_policy": "step_up_auth"
}
```

### Trust Score Ranges

| Score Range | Risk Level | Access Policy |
|-------------|-----------|---------------|
| 80-100 | Low | `full_access` |
| 50-79 | Medium | `step_up_auth` — MFA may be required |
| 30-49 | High | `restricted` — Limited API access |
| 0-29 | Critical | `session_terminated` — Session killed |

## Simulate Suspicious Activity

Test how the system responds to anomalous behavior.

```http
POST /api/v1/risk/simulate-suspicious
Authorization: Bearer TOKEN
Content-Type: application/json

{
  "current_score": 85,
  "request_rate": 10
}
```

## Get Risk Thresholds

```http
GET /api/v1/risk/thresholds
Authorization: Bearer TOKEN
```

### Response

```json
{
  "session_kill_threshold": 30,
  "anomaly_penalty": 25,
  "suspicious_penalty": 15,
  "initial_trust_score": 100
}
```

## Submit Behavioral Biometrics

Send behavioral telemetry for continuous trust evaluation.

```http
POST /api/v1/risk/biometrics
Authorization: Bearer TOKEN
Content-Type: application/json

{
  "typing_speed_wpm": 65,
  "mouse_movement_pattern": "normal",
  "idle_time_seconds": 30,
  "device_fingerprint": "abc123..."
}
```

:::tip
Submit biometrics every 30-60 seconds for optimal trust score accuracy. More frequent submissions improve anomaly detection but increase API usage.
:::
