# TrustGuard AI — Zero Trust Identity Fabric

AI-Driven continuous identity validation platform built with FastAPI + React + Isolation Forest.

---

## Quick Start

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API available at: http://localhost:8000  
Swagger docs: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
npm start
```

App available at: http://localhost:3000

---

## Demo Credentials

| Field    | Value         |
|----------|---------------|
| Username | `admin`       |
| Password | `password123` |

---

## How It Works

1. **Login** — FastAPI verifies credentials and checks the current UTC hour against an Isolation Forest model trained on normal business-hours logins.
2. **Trust Score** — Session starts at 100. Anomalous login hours reduce it by 25 points.
3. **Continuous Assessment** — Dashboard polls `/risk/assess` every 30 seconds.
4. **Suspicious Activity** — Clicking "Simulate" calls `/risk/simulate-suspicious`, deducting 15 points.
5. **Session Kill** — If trust score drops below 30, the session is automatically terminated.

---

## Project Structure

```
trustguard-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app + CORS + router registration
│   │   ├── config.py            # All configurable constants (Settings class)
│   │   ├── database.py          # SQLAlchemy engine + session factory
│   │   ├── models/user.py       # User ORM model
│   │   ├── routes/auth.py       # POST /auth/login
│   │   ├── routes/risk.py       # POST /risk/assess, /risk/simulate-suspicious
│   │   ├── services/anomaly_model.py  # Isolation Forest wrapper
│   │   └── services/risk_engine.py   # Score calculation helpers
│   └── requirements.txt
└── frontend/
    └── src/
        ├── App.js               # Root component — session routing
        ├── App.css              # Complete design system
        ├── components/
        │   ├── Login.js         # Login screen
        │   ├── Dashboard.js     # Main session dashboard
        │   └── TrustBar.js      # Animated trust score bar
        └── services/api.js      # All fetch calls to the backend
```

---

## Risk Level Thresholds

| Score   | Level    | Access Policy          |
|---------|----------|------------------------|
| 75–100  | Low      | Full access            |
| 50–74   | Medium   | Full access (monitored)|
| 30–49   | High     | Restricted access      |
| 0–29    | Critical | Session terminated      |