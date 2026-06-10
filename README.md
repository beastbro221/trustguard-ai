<div align="center">

# 🛡 TrustGuard AI

### Zero Trust Identity Fabric

AI-driven continuous identity validation · Never trust, always verify

[![FastAPI](https://img.shields.io/badge/FastAPI-0.135-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.2-61DAFB?style=flat-square&logo=react)](https://react.dev)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql)](https://postgresql.org)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python)](https://python.org)

</div>

---

## Overview

TrustGuard AI implements a **Zero Trust security model** where identity is never implicitly trusted — not even after login. An Isolation Forest ML model continuously evaluates session behaviour and adjusts a real-time trust score. When the score falls below the threshold, the session is automatically terminated.

```
Login ──► Anomaly Check ──► Trust Score Assigned
                                    │
                    ┌───────────────┘
                    ▼
            Dashboard polls every 30s
                    │
          ┌─────────┴──────────┐
          │                    │
       Normal              Suspicious
      (hold score)       (−15 to −25 pts)
          │                    │
          └─────────┬──────────┘
                    ▼
              Score < 30?
             /           \
           No             Yes
        (continue)    (terminate session)
```

---

## Tech Stack

| Layer      | Technology                        | Version   |
|------------|-----------------------------------|-----------|
| Backend    | FastAPI + Uvicorn                 | 0.135.1   |
| Database   | PostgreSQL + SQLAlchemy           | 16 / 2.0  |
| DB Driver  | psycopg (psycopg3 binary)         | ≥ 3.2.10  |
| ML Engine  | scikit-learn Isolation Forest     | 1.8.0     |
| Auth       | PyJWT + passlib bcrypt            | 2.11.0    |
| Validation | Pydantic v2 + pydantic-settings   | 2.12.5    |
| Frontend   | React 18 + Create React App       | 18.2.0    |
| Container  | Docker + Docker Compose           | —         |
| Web Server | nginx (production frontend)       | alpine    |

---

## Quick Start

### Option A — Docker Compose *(recommended — zero setup)*

```bash
git clone https://github.com/beastbro221/trustguard-ai.git
cd trustguard-ai

# Build images and start all three services (PostgreSQL + Backend + Frontend)
docker-compose -f docker_compose.yml up --build
```

| Service  | URL                        |
|----------|----------------------------|
| App      | http://localhost:3000      |
| API      | http://localhost:8000      |
| Swagger  | http://localhost:8000/docs |
| Postgres | localhost:5432             |

**Demo login:** `admin` / `password123` *(seeded automatically on first boot)*

```bash
# Stop containers (keeps database volume)
docker-compose -f docker_compose.yml down

# Stop containers AND wipe all database data
docker-compose -f docker_compose.yml down -v

# Rebuild after code changes
docker-compose -f docker_compose.yml up --build

# View live logs
docker-compose -f docker_compose.yml logs -f backend
docker-compose -f docker_compose.yml logs -f frontend
docker-compose -f docker_compose.yml logs -f postgres

# Run in background (detached)
docker-compose -f docker_compose.yml up --build -d

# Check running containers
docker-compose -f docker_compose.yml ps
```

---

### Option B — Local Development

#### Prerequisites
- Python 3.10+
- Node.js 18+
- PostgreSQL 16 running locally

#### 1 — Create the PostgreSQL database

```bash
psql -U postgres
```
```sql
CREATE USER trustguard_user WITH PASSWORD 'trustguard_pass';
CREATE DATABASE trustguard_db OWNER trustguard_user;
\q
```

#### 2 — Backend setup

```bash
cd backend

# Copy the environment template
cp .env.example .env

# Edit .env — switch DATABASE_URL to the local line:
# DATABASE_URL=postgresql+psycopg://trustguard_user:trustguard_pass@localhost:5432/trustguard_db

# Create virtual environment and install dependencies
python -m venv venv

# Activate (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Activate (macOS / Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the API server (tables created + admin user seeded automatically)
uvicorn app.main:app --reload
```

API available at **http://localhost:8000** · Swagger at **http://localhost:8000/docs**

#### 3 — Frontend *(new terminal)*

```bash
cd frontend
npm install
npm start
```

App opens at **http://localhost:3000**

---

## Demo Credentials

| Username | Password      | Role  |
|----------|---------------|-------|
| `admin`  | `password123` | Admin |

> The default admin user is seeded automatically on first startup. No manual DB script needed.

---

## How Zero Trust Works Here

### 1. Login & Initial Score
- Credentials verified against PostgreSQL
- Current UTC hour evaluated by the **Isolation Forest** model
- Off-hours login (nights, weekends) → **−25 trust points**
- Session starts at 100, JWT issued with embedded score

### 2. Continuous Reassessment
- Dashboard polls `/api/v1/risk/assess` every **30 seconds**
- Model re-evaluates on each poll — score can decrease over time
- Score never increases (trust can only degrade, never recover)

### 3. Suspicious Activity Simulation
- Clicking "Simulate" calls `/api/v1/risk/simulate-suspicious`
- Applies **−15 points** + re-runs anomaly model
- Mimics real signals: geo-velocity, bulk download, privilege escalation

### 4. Automatic Session Kill
- Score drops below **30** → session immediately terminated
- Frontend shows locked screen, token cleared
- User must re-authenticate

---

## Risk Level Bands

| Score  | Level    | Color       | Access Policy                       |
|--------|----------|-------------|-------------------------------------|
| 75–100 | Low      | 🟢 Green   | Full access granted                 |
| 50–74  | Medium   | 🟡 Amber   | Access granted — monitoring active  |
| 30–49  | High     | 🟠 Orange  | Restricted — step-up auth required  |
| 0–29   | Critical | 🔴 Red     | Access denied — session terminated  |

---

## API Reference

### Auth

| Method | Endpoint                           | Auth | Description                    |
|--------|------------------------------------|------|--------------------------------|
| GET    | `/`                                | No   | Service info                   |
| GET    | `/health`                          | No   | Health + DB status check       |
| POST   | `/api/v1/auth/login`               | No   | Authenticate + get trust score |
| POST   | `/api/v1/auth/register`            | No   | Create a new user              |
| GET    | `/api/v1/auth/me`                  | Yes  | Get current user profile       |

### Risk Engine

| Method | Endpoint                              | Auth | Description                  |
|--------|---------------------------------------|------|------------------------------|
| POST   | `/api/v1/risk/assess`                 | Yes  | Reassess trust score         |
| POST   | `/api/v1/risk/simulate-suspicious`    | Yes  | Simulate suspicious activity |
| GET    | `/api/v1/risk/thresholds`             | Yes  | Get risk band configuration  |

### Admin / SOC *(admin or analyst role required)*

| Method | Endpoint                                      | Auth  | Description                      |
|--------|-----------------------------------------------|-------|----------------------------------|
| GET    | `/api/v1/admin/sessions`                      | Admin | List all active sessions         |
| GET    | `/api/v1/admin/high-risk`                     | Admin | Sessions with trust score < 50   |
| POST   | `/api/v1/admin/sessions/{id}/terminate`       | Admin | Force-terminate a session        |
| GET    | `/api/v1/admin/users`                         | Admin | List all registered users        |
| GET    | `/api/v1/admin/audit-logs`                    | Admin | Fetch audit log entries          |
| GET    | `/api/v1/admin/analytics`                     | Admin | SOC summary metrics              |

### Example — Login

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "password123"}'
```

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "username": "admin",
  "trust_score": 100,
  "risk_level": "Low",
  "anomaly_detected": false,
  "session_terminated": false,
  "access_policy": "Full access granted"
}
```

---

## Project Structure

```
trustguard-ai/
│
├── docker_compose.yml              ← PostgreSQL + Backend + Frontend
├── .gitignore
├── README.md
│
├── backend/
│   ├── .env                        ← runtime config (git-ignored)
│   ├── .env.example                ← config template (commit this)
│   ├── requirements.txt            ← Python dependencies
│   ├── Dockerfile
│   │
│   ├── app/
│   │   ├── main.py                 ← FastAPI app, CORS, DB wait + seed
│   │   ├── config.py               ← all settings via pydantic-settings
│   │   ├── database.py             ← SQLAlchemy engine + connection pool
│   │   │
│   │   ├── models/
│   │   │   └── user.py             ← User, ActiveSession, AuditLog ORM models
│   │   │
│   │   ├── routes/
│   │   │   ├── auth.py             ← /auth/login  /auth/register  /auth/me
│   │   │   ├── risk.py             ← /risk/assess  /risk/simulate-suspicious
│   │   │   └── admin.py            ← /admin/sessions  /admin/users  /admin/audit-logs
│   │   │
│   │   ├── services/
│   │   │   ├── anomaly_model.py    ← Isolation Forest (login hour detection)
│   │   │   ├── risk_engine.py      ← score math, risk bands, access policy
│   │   │   └── audit_logger.py     ← structured security event logging
│   │   │
│   │   └── utils/
│   │       └── security.py         ← JWT encode/decode, get_current_user, require_role
│   │
│   └── scripts/
│       ├── init_db.py              ← create tables + seed users
│       ├── reset_db.py             ← drop + recreate + reseed (dev only)
│       └── check_db.py             ← print DB + user summary
│
└── frontend/
    ├── package.json                ← React 18, proxy → localhost:8000
    ├── Dockerfile                  ← multi-stage: node build → nginx
    ├── nginx.conf                  ← SPA routing + /api/ reverse proxy
    │
    ├── public/
    │   ├── index.html
    │   └── manifest.json
    │
    └── src/
        ├── index.js                ← React entry point
        ├── index.css               ← global resets
        ├── App.js                  ← root component, session routing
        ├── App.css                 ← design system (Sora + JetBrains Mono)
        │
        ├── components/
        │   ├── login.js            ← sign-in form
        │   ├── dashboard.js        ← trust monitor, 30s poll, activity log
        │   ├── adminpanel.js       ← SOC panel: sessions, users, audit logs
        │   ├── trustbar.js         ← animated score bar with threshold markers
        │   └── Sidebar.js          ← navigation sidebar
        │
        ├── pages/
        │   ├── home.js             ← dashboard page wrapper
        │   ├── admin.js            ← admin page wrapper
        │   └── logs.js             ← logs page wrapper
        │
        └── services/
            └── api.js              ← all fetch() calls + TokenStore
```

---

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and update the values.

| Variable                      | Default                                                                   | Description                          |
|-------------------------------|---------------------------------------------------------------------------|--------------------------------------|
| `DATABASE_URL`                | `postgresql+psycopg://trustguard_user:trustguard_pass@postgres:5432/...` | PostgreSQL connection string (psycopg3) |
| `SECRET_KEY`                  | *(dev placeholder)*                                                       | JWT signing secret — **change this** |
| `ALGORITHM`                   | `HS256`                                                                   | JWT algorithm                        |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60`                                                                      | JWT lifetime in minutes              |
| `INITIAL_TRUST_SCORE`         | `100`                                                                     | Starting score for every session     |
| `SESSION_KILL_THRESHOLD`      | `30`                                                                      | Score below which session is killed  |
| `ANOMALY_PENALTY`             | `25`                                                                      | Points deducted on anomaly detection |
| `SUSPICIOUS_PENALTY`          | `15`                                                                      | Points deducted on simulation        |
| `ALLOWED_ORIGINS`             | `http://localhost:3000,http://127.0.0.1:3000`                             | CORS allowed origins (comma-separated) |

---

## Production Checklist

- [ ] Generate a strong `SECRET_KEY`:
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```
- [ ] Set `DEBUG=false` in `.env`
- [ ] Set `ALLOWED_ORIGINS` to your real domain only
- [ ] Use a strong PostgreSQL password — not `trustguard_pass`
- [ ] Put the backend behind HTTPS (nginx, Caddy, or a load balancer)
- [ ] Remove or restrict the `/api/v1/auth/register` endpoint
- [ ] Never commit `.env` — it is in `.gitignore`

---

<div align="center">

Built with FastAPI · PostgreSQL · psycopg3 · React · Isolation Forest

</div>