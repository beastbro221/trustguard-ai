# TrustGuard AI — Zero Trust Identity Fabric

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

→ App: http://localhost:3000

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
docker-compose up --build
```

---

## How It Works

| Step | What happens |
|------|-------------|
| Login | Credentials verified against DB |
| Anomaly check | UTC login hour tested against Isolation Forest |
| Trust score | Starts at 100 · anomaly deducts 25 pts |
| Continuous polling | Dashboard re-assesses every 30 s |
| Simulation | "Simulate" button deducts 15 pts |
| Session kill | Score < 30 → session terminated automatically |

## Risk Levels

| Score | Level | Access |
|-------|-------|--------|
| 75–100 | Low | Full access |
| 50–74 | Medium | Monitored |
| 30–49 | High | Restricted |
| 0–29 | Critical | Terminated |

---

## Project Structure

```
trustguard-ai/
├── .gitignore
├── docker-compose.yml
├── README.md
│
├── backend/
│   ├── .env                    ← runtime config (git-ignored)
│   ├── .env.example            ← config template
│   ├── requirements.txt
│   ├── Dockerfile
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
    ├── package.json
    ├── Dockerfile
    ├── nginx.conf
    ├── public/
    │   ├── index.html
    │   └── manifest.json
    └── src/
        ├── index.js            ← React entry point
        ├── index.css           ← global resets
        ├── App.js              ← root component
        ├── App.css             ← complete design system
        ├── components/
        │   ├── Login.js        ← sign-in form
        │   ├── Dashboard.js    ← trust monitoring + log
        │   └── TrustBar.js     ← animated score bar
        └── services/api.js     ← all fetch() calls
```