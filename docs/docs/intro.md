---
slug: /
sidebar_position: 1
---

# TrustGuard AI Documentation

Welcome to the **TrustGuard AI** developer documentation. TrustGuard AI is an AI-driven Zero Trust Identity Fabric that provides continuous identity validation, behavioral biometrics, and adaptive access control.

## What is TrustGuard AI?

TrustGuard AI replaces the traditional "login once, trust forever" model with **continuous trust scoring**. Every user session receives a dynamic trust score (0-100) that adjusts in real-time based on:

- 🕐 **Login time anomaly detection** — Isolation Forest ML model flags unusual login hours
- 📍 **Geo-velocity analysis** — Impossible travel detection between logins
- 🖐️ **Behavioral biometrics** — Typing patterns, mouse movements, device fingerprinting
- 🔒 **Multi-factor authentication** — TOTP-based MFA with trust score boost

When a session's trust score drops below the kill threshold (default: 30), the session is **automatically terminated**.

## Key Features

| Feature | Free | Pro ($99/mo) | Enterprise ($499/mo) |
|---------|------|-------------|---------------------|
| Trust Scoring | ✅ | ✅ | ✅ |
| Behavioral Biometrics | — | ✅ | ✅ |
| MFA | — | ✅ | ✅ |
| Webhooks | 1 | 10 | Unlimited |
| SAML SSO | — | — | ✅ |
| Whitelabel | — | — | ✅ |
| SLA | Best effort | Priority | 99.99% |

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  React SPA  │────▶│  FastAPI      │────▶│  PostgreSQL  │
│  (Frontend) │     │  (Backend)    │     │  (Database)  │
└─────────────┘     └──────┬───────┘     └─────────────┘
                           │
                    ┌──────┴───────┐
                    │    Redis     │
                    │  (Rate Limit │
                    │   + Celery)  │
                    └──────────────┘
```

## Getting Started

Head to the [Quick Start Guide](/quickstart) to set up your first integration in under 5 minutes.
