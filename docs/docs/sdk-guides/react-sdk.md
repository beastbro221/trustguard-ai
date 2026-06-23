---
sidebar_position: 1
---

# React SDK Guide

Integrate TrustGuard AI into your React application.

## Installation

```bash
npm install @trustguard/react-sdk
```

:::note
The React SDK is currently in development. In the meantime, use the REST API directly with `fetch()`.
:::

## Direct API Integration (Recommended)

### 1. Create an API Service

```javascript
// src/services/trustguard.js
const TRUSTGUARD_URL = "https://api.trustguard.ai/api/v1";

export async function loginWithTrustGuard(username, password) {
  const res = await fetch(`${TRUSTGUARD_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) throw new Error("Login failed");
  return res.json();
}

export async function assessTrust(token, currentScore) {
  const res = await fetch(`${TRUSTGUARD_URL}/risk/assess`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${token}`,
    },
    body: JSON.stringify({ current_score: currentScore, request_rate: 10 }),
  });
  return res.json();
}
```

### 2. Use in Components

```jsx
import { useState, useEffect } from "react";
import { loginWithTrustGuard, assessTrust } from "./services/trustguard";

function App() {
  const [session, setSession] = useState(null);

  async function handleLogin(username, password) {
    const data = await loginWithTrustGuard(username, password);
    setSession(data);
  }

  // Poll trust score every 30 seconds
  useEffect(() => {
    if (!session) return;
    const interval = setInterval(async () => {
      const assessment = await assessTrust(
        session.access_token,
        session.trust_score
      );
      if (assessment.session_terminated) {
        setSession(null); // Force re-login
      }
    }, 30000);
    return () => clearInterval(interval);
  }, [session]);

  return session ? <Dashboard /> : <LoginForm onLogin={handleLogin} />;
}
```

### 3. Behavioral Biometrics (Optional)

```javascript
// Track typing speed
let keyTimes = [];
document.addEventListener("keydown", () => {
  keyTimes.push(Date.now());
  if (keyTimes.length > 20) keyTimes.shift();
});

function getTypingSpeed() {
  if (keyTimes.length < 2) return 0;
  const intervals = keyTimes.slice(1).map((t, i) => t - keyTimes[i]);
  const avgInterval = intervals.reduce((a, b) => a + b) / intervals.length;
  return Math.round(60000 / avgInterval); // WPM
}
```
