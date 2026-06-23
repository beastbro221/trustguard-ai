---
sidebar_position: 1
---

# Authentication API

All API endpoints (except public health checks and Stripe webhooks) require authentication via Bearer token.

## Login

```http
POST /api/v1/auth/login
Content-Type: application/json

{
  "username": "admin",
  "password": "password123"
}
```

### Response

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "username": "admin",
  "trust_score": 100,
  "risk_level": "Low",
  "anomaly_detected": false,
  "session_terminated": false,
  "access_policy": "full_access"
}
```

The `access_token` is a JWT valid for 60 minutes (configurable). Include it in subsequent requests:

```
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

## Register

```http
POST /api/v1/auth/register
Content-Type: application/json

{
  "username": "newuser",
  "email": "user@example.com",
  "password": "secureP@ssw0rd"
}
```

### Response

```json
{
  "message": "User 'newuser' created. Please check your email to verify your account.",
  "email_sent": true
}
```

:::note
New users must verify their email before they can log in. A verification email is sent automatically on registration.
:::

## Verify Email

```http
GET /api/v1/auth/verify-email?token=JWT_TOKEN
```

## Get Current User

```http
GET /api/v1/auth/me
Authorization: Bearer TOKEN
```

### Response

```json
{
  "id": 1,
  "username": "admin",
  "email": "admin@trustguard.ai",
  "is_active": true,
  "email_verified": true,
  "last_login": "2026-06-18T10:30:00+00:00"
}
```

## Error Codes

| Status | Meaning |
|--------|---------|
| 401 | Invalid credentials or expired token |
| 403 | Account disabled or email not verified |
| 409 | Username or email already taken (registration) |
| 429 | Rate limited (max 10 login attempts/minute) |
