---
sidebar_position: 2
---

# session_terminated

Fired when a user session is automatically terminated due to critically low trust score.

## Payload

```json
{
  "event_type": "session_terminated",
  "delivery_id": "f6e5d4c3b2a1...",
  "timestamp": "2026-06-18T14:35:00Z",
  "data": {
    "user_id": 42,
    "username": "jdoe",
    "session_id": 15,
    "final_score": 22,
    "kill_threshold": 30,
    "reason": "trust_score_below_threshold",
    "anomaly_count": 3,
    "ip_address": "203.0.113.42",
    "session_duration_seconds": 1847
  }
}
```

## Fields

| Field | Type | Description |
|-------|------|-------------|
| `user_id` | integer | Numeric user ID |
| `session_id` | integer | Terminated session ID |
| `final_score` | integer | Trust score at termination |
| `kill_threshold` | integer | Configured kill threshold (default: 30) |
| `reason` | string | `trust_score_below_threshold` or `admin_terminated` |
| `anomaly_count` | integer | Number of anomalies detected during session |
| `session_duration_seconds` | integer | How long the session was active |

## Recommended Action

When receiving this event, you should:

1. **Invalidate the user's session** in your application
2. **Log the event** for security audit
3. **Notify the user** (optional) that their session was terminated due to suspicious activity
