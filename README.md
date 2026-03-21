<div align="center">

# 🛡 TrustGuard AI

### Zero Trust Identity Fabric

AI-driven continuous identity validation · Never trust, always verify

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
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

| Layer      | Technology                        | Version  |
|------------|-----------------------------------|----------|
| Backend    | FastAPI + Uvicorn                 | 0.111.0  |
| Database   | PostgreSQL + SQLAlchemy           | 16 / 2.0 |
| DB Driver  | psycopg2-binary                   | 2.9.9    |
| ML Engine  | scikit-learn Isolation Forest     | 1.4.2    |
| Auth       | PyJWT + passlib bcrypt            | 2.8.0    |
| Validation | Pydantic v2 + pydantic-settings   | 2.7.1    |
| Frontend   | React 18 + Create React App       | 18.2.0   |
| Container  | Docker + Docker Compose           | —        |
| Web Server | nginx (production frontend)       | alpine   |

---

## Quick Start

### Option A — Docker Compose *(recommended — zero setup)*

```bash
git clone https://github.com/beastbro221/trustguard-ai.git
cd trustguard-ai
docker-compose up --build
```

| Service  | URL                        |
|----------|----------------------------|
| App      | http://localhost:3000      |
| API      | http://localhost:8000      |
| Swagger  | http://localhost:8000/docs |
| Postgres | localhost:5432             |

Stop everything:
```bash
docker-compose down          # keep DB data
docker-compose down -v       # wipe DB data too
```

---

### Option B — Local Development

#### Prerequisites
- Python 3.10+
- Node.js 18+
- PostgreSQL 14+ running locally

#### 1 — Create the PostgreSQL database

```bash
psql -U postgres
```
```sql
CREATE USER trustguard_user WITH PASSWORD 'trustguard_pass';
CREATE DATABASE trustguard_db OWNER trustguard_user;
\q
```

#### 2 — Backend

```bash
cd backend

# One-command setup (venv + pip + .env + DB init)
bash scripts/setup.sh

# Start the API server
source venv/bin/activate
uvicorn app.main:app --reload
```

#### 3 — Frontend *(new terminal)*

```bash
cd frontend
npm install
npm start
```

App opens at **http://localhost:3000**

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
- Frontend shows locked screen, token invalidated
- User must re-authenticate

---

## Risk Level Bands

| Score  | Level    | Color  | Access Policy                       |
|--------|----------|--------|-------------------------------------|
| 75–100 | Low      | 🟢 Green  | Full access granted                 |
| 50–74  | Medium   | 🟡 Amber  | Access granted — monitoring active  |
| 30–49  | High     | 🟠 Orange | Restricted — step-up auth required  |
| 0–29   | Critical | 🔴 Red    | Access denied — session terminated  |

---

## API Reference

| Method | Endpoint                              | Auth | Description                     |
|--------|---------------------------------------|------|---------------------------------|
| GET    | `/`                                   | No   | Service info                    |
| GET    | `/health`                             | No   | Health + DB status check        |
| POST   | `/api/v1/auth/login`                  | No   | Authenticate + get trust score  |
| POST   | `/api/v1/auth/register`               | No   | Create a new user               |
| GET    | `/api/v1/auth/me`                     | Yes  | Get current user profile        |
| POST   | `/api/v1/risk/assess`                 | Yes  | Reassess trust score            |
| POST   | `/api/v1/risk/simulate-suspicious`    | Yes  | Simulate suspicious activity    |
| GET    | `/api/v1/risk/thresholds`             | Yes  | Get risk band configuration     |

### Login example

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
├── docker-compose.yml              ← PostgreSQL + Backend + Frontend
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
│   │   │   └── user.py             ← User ORM model
│   │   │
│   │   ├── routes/
│   │   │   ├── auth.py             ← /auth/login  /auth/register  /auth/me
│   │   │   └── risk.py             ← /risk/assess  /risk/simulate-suspicious
│   │   │
│   │   ├── services/
│   │   │   ├── anomaly_model.py    ← Isolation Forest (login hour detection)
│   │   │   └── risk_engine.py      ← score math, risk bands, access policy
│   │   │
│   │   └── utils/
│   │       └── security.py         ← hash_password, verify_password (bcrypt)
│   │
│   └── scripts/
│       ├── setup.sh                ← one-command local setup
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
        │   ├── Login.js            ← sign-in form
        │   ├── Dashboard.js        ← trust monitor, 30s poll, activity log
        │   └── TrustBar.js         ← animated score bar with threshold markers
        │
        └── services/
            └── api.js              ← all fetch() calls + TokenStore
```

---

## Environment Variables

Edit `backend/.env` to configure the application.

| Variable                    | Default                                                           | Description                        |
|-----------------------------|-------------------------------------------------------------------|------------------------------------|
| `DATABASE_URL`              | `postgresql://trustguard_user:trustguard_pass@localhost:5432/...`| PostgreSQL connection string        |
| `SECRET_KEY`                | *(dev placeholder)*                                               | JWT signing secret — **change this** |
| `ALGORITHM`                 | `HS256`                                                           | JWT algorithm                      |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60`                                                            | JWT lifetime in minutes            |
| `INITIAL_TRUST_SCORE`       | `100`                                                             | Starting score for every session   |
| `SESSION_KILL_THRESHOLD`    | `30`                                                              | Score below which session is killed |
| `ANOMALY_PENALTY`           | `25`                                                              | Points deducted on anomaly         |
| `SUSPICIOUS_PENALTY`        | `15`                                                              | Points deducted on simulation      |
| `ALLOWED_ORIGINS`           | `http://localhost:3000`                                           | CORS allowed origins               |

---

## Database Scripts

Run from `backend/` with venv active:

```bash
# Initialise tables + seed demo user
python scripts/init_db.py

# Print current DB state
python scripts/check_db.py

# ⚠ Wipe and reset (dev only)
python scripts/reset_db.py
```

---

## Production Checklist

- [ ] Generate a strong `SECRET_KEY`:
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```
- [ ] Set `DEBUG=false` in `.env`
- [ ] Set `ALLOWED_ORIGINS` to your real domain
- [ ] Use a strong PostgreSQL password — not `trustguard_pass`
- [ ] Put the backend behind HTTPS (nginx, Caddy, or a load balancer)
- [ ] Remove or restrict the `/auth/register` endpoint
- [ ] Never commit `.env` — it is in `.gitignore`

---

<div align="center">

Built with FastAPI · PostgreSQL · React · Isolation Forest

</div>
