# TrustGuard AI

**AI-Driven Zero Trust Identity Fabric** — continuous identity verification, behavioral analytics, and adaptive access control for enterprise security teams.

> _"Is the currently logged-in user still the legitimate user?"_  
> TrustGuard answers that question on every interaction, autonomously.

---

## What It Does

| Capability | How |
|---|---|
| **Continuous Trust Scoring** | 0-100 score computed from device, location, behavior, and AI signals — not just at login, but on every request. |
| **AI Anomaly Detection** | scikit-learn Isolation Forest detects off-baseline login times, impossible travel, credential stuffing, and session hijacking. |
| **Adaptive Response** | Score > 75 → Allow. 50-75 → Step-up MFA. < 50 → Terminate session. Thresholds are admin-configurable. |
| **Behavioral Biometrics** | Keystroke cadence and mouse dynamics are scored against a per-user baseline, catching bots and session takeover. |
| **Threat Intelligence** | IP reputation feeds (abuse.ch, Feodo Tracker) plus Tor/VPN/proxy classification, applied at login. |
| **Identity Trust Graph** | Interactive force-directed visualization of User ↔ Device ↔ Session ↔ Application relationships with risk propagation. |
| **Incident Response** | Alert triage workflow (assign / escalate / resolve / suppress / mark false-positive) for SOC teams. |
| **Multi-Tenant SaaS** | Workspace isolation, Stripe + Razorpay billing, usage enforcement (MAU/API limits), and a tenant kill switch. |

---

## Architecture

```
Frontend (React)  →  API Layer (FastAPI)  →  Risk Engine  →  PostgreSQL
                                                ↓
                                      Isolation Forest ML
                                                ↓
                                      Response Engine (Allow / MFA / Terminate)
```

**Backend:** FastAPI · SQLAlchemy · PostgreSQL · Redis · Celery  
**Frontend:** React · CSS (custom design system)  
**AI/ML:** scikit-learn Isolation Forest, behavioral biometrics scoring  
**Infra:** Docker Compose · Nginx · Caddy (HTTPS) · Alembic migrations

---

## Three Portals

### Marketing Website
- Hero with live identity trust graph
- Platform overview, competitive comparison, customer stories
- Pricing (Starter / Growth / Enterprise)
- Contact Sales form + Tenant Creation Wizard (5-step onboarding)

### Admin Console (Tenant Owner)
- **Risk Overview** — sessions, high-risk count, avg trust, alerts
- **Trust Graph Center** — interactive identity graph with risk propagation
- **Incidents** — full triage workflow with status tracking
- **Threat Intelligence** — IOC feed, IP reputation lookup (Tor/VPN/proxy)
- **AI Explainability** — for every decision: why, confidence, factors, recommended action
- **Team & Access** — invite, create accounts, revoke/offboard (instant JWT kill)
- **Groups** — organize members for policy scoping
- **API Keys** — generate/rotate/revoke `client_id` + `client_secret`
- **Developers** — SDK snippets (Python/Node/React), API reference, webhook schema
- **Webhooks** — register endpoints, HMAC signing, delivery health + test
- **Risk Policy** — MFA toggle, threshold sliders, geo-fencing, **Policy Simulator**
- **Audit Ledger** — paginated, filterable, immutable event trail
- **Reports** — compliance framework coverage (SOC2/ISO/HIPAA/NIST/GDPR/PCI), MTTD/MTTR, evidence export (CSV/JSON)
- **Billing** — usage bars, Stripe customer portal link

### SOC / Analyst Console
- **Real-time Threat Stream** — auto-refreshing live risk feed with trust distribution histogram
- **Incident Triage** — assign / escalate / resolve / suppress / false-positive (ML baseline feedback)
- **Forensics (AI Explainability)** — per-alert deep-dive
- **Threat Intel** — IOC table, IP classification tool
- **Tactical Mitigations** — Force MFA, Quarantine identity, Release

### Employee Portal (Self-Service)
- Personal trust score + risk badge
- My Devices (device registry with trust levels)
- My Sessions + "Logout Everywhere"
- MFA Center (TOTP, Email OTP, Recovery Codes, Passkeys/WebAuthn)
- Security Activity (filterable event history)
- Account Settings (profile, change password, preferences)

### Super Admin (Platform Owner — not visible to customers)
- Global dashboard (orgs, users, sessions, MRR, plan distribution)
- Tenant management (suspend / reactivate / impersonate)
- Platform user directory + global force-logout
- Sales leads from Contact form
- Platform settings (signups toggle, maintenance mode, announcement)

---

## Demo Accounts

| Username | Password | Portal |
|---|---|---|
| `admin` | `password123` | Admin Console + Super Admin (⬢ Platform tab) |
| `analyst` | `password123` | SOC / Analyst Console |
| `employee` | `password123` | Employee Portal |

Demo data (sessions, alerts, incidents) is seeded automatically on startup.

> **Note:** demo seeding is disabled by default. To enable it, add `DEMO_SEED=true`
> to `backend/.env` (local dev only — never in production).

---

## Quick Start (Docker)

```bash
git clone https://github.com/your-org/trustguard-ai.git
cd trustguard-ai
cp backend/.env.example backend/.env   # edit keys as needed
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| Caddy (HTTPS proxy) | https://localhost |

### Without Docker (dev)

```bash
# Backend
cd backend
python -m venv venv && venv\Scripts\activate
pip install -r requirements.txt
export DATABASE_URL=sqlite:///./trustguard.db
python -m script.seed_demo   # create demo accounts
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install && npm start
```

Set `REACT_APP_API_URL=http://localhost:8000` in the frontend `.env` for dev proxy.

---

## API Surface (key endpoints)

```
POST /api/v1/auth/login          — authenticate + trust assessment
POST /api/v1/auth/signup         — atomic workspace onboarding
GET  /api/v1/trust-score         — current trust + risk level
GET  /api/v1/sessions            — session list (workspace-scoped)
GET  /api/v1/alerts              — risk events / alerts
GET  /api/v1/graph               — identity trust graph (nodes + edges)
GET  /api/v1/explainability      — AI decision explanations
GET  /api/v1/audit-logs          — immutable audit trail
POST /api/v1/risk/biometrics     — ingest behavioral telemetry
GET  /api/v1/incidents           — incident queue
POST /api/v1/incidents/{id}/resolve
GET  /api/v1/threat-intel/stats  — threat feed statistics
POST /api/v1/threat-intel/check  — IP reputation lookup
GET  /api/v1/reports/compliance  — framework coverage + MTTD/MTTR
GET  /api/v1/reports/export      — evidence download (CSV/JSON)
POST /api/v1/soc/users/{id}/quarantine  — isolate identity
POST /api/v1/orgs/{id}/policy/simulate  — test policy before deploy
```

Full OpenAPI schema at `/docs` when the backend is running.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, CSS custom design system |
| Backend | FastAPI, Pydantic, PyJWT |
| Database | PostgreSQL 16 (SQLAlchemy ORM) |
| AI/ML | scikit-learn (Isolation Forest), behavioral biometrics |
| Task Queue | Celery + Redis |
| Billing | Stripe, Razorpay |
| Email | Resend |
| Storage | AWS S3 |
| Migrations | Alembic |
| Monitoring | Sentry, Prometheus |
| Deployment | Docker Compose, Nginx, Caddy |
| Docs | Docusaurus |

---

## Project Structure

```
trustguard-ai/
├── backend/
│   ├── app/
│   │   ├── models/        — SQLAlchemy ORM (users, sessions, risk_events, orgs, devices, ...)
│   │   ├── routes/        — FastAPI routers (auth, mvp, soc, incidents, threat, reports, ...)
│   │   ├── services/      — Business logic (trust engine, anomaly model, biometrics, threat intel, ...)
│   │   ├── middleware/    — Rate limiter, usage enforcement
│   │   ├── tasks/         — Celery workers (webhooks, ML retraining, GDPR nuke)
│   │   └── utils/         — JWT, password hashing, RBAC dependencies
│   ├── migrations/        — Alembic version scripts
│   ├── script/            — seed_demo.py, backup, init/reset DB
│   └── Dockerfile
├── frontend/
│   ├── src/mvp/           — The focused MVP screens
│   │   ├── landing/       — Marketing site
│   │   ├── admin/         — Tenant Admin console (14 tabs)
│   │   ├── analyst/       — SOC console
│   │   ├── employee/      — Employee self-service (6 tabs)
│   │   ├── superadmin/    — Platform owner portal
│   │   └── legal/         — Terms, Privacy, DPA
│   └── Dockerfile
├── docs/                  — Docusaurus API documentation site
├── docker-compose.yml     — Full stack (Postgres, Redis, Backend, Celery, Frontend, Caddy, Backup)
└── Caddyfile              — Reverse proxy + automatic HTTPS
```

---

## Security Features Implemented

- ✅ Continuous identity validation (not just login-time)
- ✅ Dynamic trust scoring (0-100, four risk bands)
- ✅ Isolation Forest anomaly detection + automated retraining (Celery Beat)
- ✅ Device fingerprinting (hash-based registry)
- ✅ Geo-velocity / impossible travel detection
- ✅ Behavioral biometrics (keystroke + mouse dynamics)
- ✅ Brute force / credential stuffing / password spraying detection
- ✅ Session hijacking detection (concurrent device heuristic)
- ✅ Threat intelligence feed matching (Tor, VPN, proxy, botnet C2)
- ✅ Phishing-resistant MFA (TOTP, Email OTP, WebAuthn/Passkeys, Recovery Codes)
- ✅ Adaptive step-up MFA / session termination
- ✅ SOC quarantine (identity isolation sandbox)
- ✅ Immutable audit logging
- ✅ Tenant workspace isolation (row-level scoping)
- ✅ Token revocation (offboarding, logout-everywhere, password change)
- ✅ Distributed rate limiting (Redis-backed)
- ✅ Subscription enforcement (402 Payment Required)

---

## License

Proprietary. All rights reserved.

---

## Contributing

Internal team only. See the onboarding docs in `docs/`.
