<div align="center">

# 🛡 TrustGuard AI

### Zero Trust Identity Fabric

AI-Driven continuous identity validation · FastAPI + React + Isolation Forest

---

## Quick Start

### 1 — Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python scripts/init_db.py       # creates DB + seeds demo user
uvicorn app.main:app --reload
```

→ API: http://localhost:8000  
→ Docs: http://localhost:8000/docs

### 2 — Frontend *(new terminal)*

```bash
cd frontend
npm install
npm start
```

App opens at **http://localhost:3000**

---

## Demo Credentials

| Username | Password      |
|----------|---------------|
| `admin`  | `password123` |

---

## One-command Setup

```bash
cd backend && bash scripts/setup.sh
# then in a new terminal:
cd frontend && npm install && npm start
```

---

## Docker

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
│   │   ├── main.py             ← FastAPI app + CORS
│   │   ├── config.py           ← settings (pydantic-settings)
│   │   ├── database.py         ← SQLAlchemy engine + get_db()
│   │   ├── models/user.py      ← User ORM model
│   │   ├── routes/
│   │   │   ├── auth.py         ← POST /auth/login  GET /auth/me
│   │   │   └── risk.py         ← POST /risk/assess  /risk/simulate-suspicious
│   │   ├── services/
│   │   │   ├── anomaly_model.py  ← Isolation Forest
│   │   │   └── risk_engine.py    ← score math + risk levels
│   │   └── utils/security.py   ← bcrypt helpers
│   └── scripts/
│       ├── setup.sh            ← one-command setup
│       ├── init_db.py          ← create tables + seed users
│       ├── reset_db.py         ← drop + recreate + reseed
│       └── check_db.py         ← print DB state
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
        │   ├── Login.js        ← sign-in form
        │   ├── Dashboard.js    ← trust monitoring + log
        │   └── TrustBar.js     ← animated score bar
        └── services/api.js     ← all fetch() calls
```