// mvp/admin/Developers.js — SDK snippets, API reference, webhook schema.

import React, { useState } from "react";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1";

const SDKS = {
  python: `# pip install requests
import requests

BASE = "${BASE || "https://api.trustguard.ai/api/v1"}"

def login(username, password):
    r = requests.post(f"{BASE}/auth/login",
                      json={"username": username, "password": password})
    r.raise_for_status()
    data = r.json()
    print("trust_score:", data["trust_score"], "->", data["access_policy"])
    return data["access_token"]

token = login("user@acme.com", "••••••••")
me = requests.get(f"{BASE}/user/profile",
                  headers={"Authorization": f"Bearer {token}"}).json()
print(me)`,

  node: `// npm i node-fetch
const BASE = "${BASE || "https://api.trustguard.ai/api/v1"}";

async function login(username, password) {
  const res = await fetch(\`\${BASE}/auth/login\`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  const data = await res.json();
  console.log("trust_score:", data.trust_score, "->", data.access_policy);
  return data.access_token;
}

const token = await login("user@acme.com", "••••••••");`,

  react: `import { useState } from "react";

const BASE = "${BASE || "https://api.trustguard.ai/api/v1"}";

export function useTrustGuard() {
  const [token, setToken] = useState(null);
  async function login(username, password) {
    const res = await fetch(\`\${BASE}/auth/login\`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json();
    setToken(data.access_token);
    return data; // { trust_score, risk_level, access_policy, ... }
  }
  return { token, login };
}`,
};

const ENDPOINTS = [
  ["POST", "/auth/login", "Authenticate; returns JWT + trust assessment"],
  ["POST", "/auth/signup", "Atomic workspace + admin onboarding"],
  ["GET", "/user/profile", "Current user profile + device context"],
  ["GET", "/trust-score", "Current trust score + risk level + decision"],
  ["GET", "/sessions", "Sessions (own; workspace for admins/analysts)"],
  ["GET", "/alerts", "Risk events / alerts"],
  ["POST", "/mfa/verify", "Verify a TOTP step-up challenge"],
  ["GET", "/audit-logs", "Immutable audit trail"],
  ["POST", "/webhooks", "Register a webhook endpoint"],
];

const WEBHOOK_SCHEMA = `{
  "event_type": "trust_score_changed",
  "delivery_id": "evt_8f2a...",
  "timestamp": "2026-06-22T09:00:00Z",
  "data": {
    "user": "user@acme.com",
    "trust_score": 48,
    "risk_level": "High",
    "decision": "terminate",
    "factors": ["New Country", "Impossible Travel"]
  }
}
// Verify: HMAC-SHA256(body, your_signing_secret)
// Header: X-TrustGuard-Signature: sha256=<hex>`;

function Code({ text }) {
  const [copied, setCopied] = useState(false);
  function copy() {
    navigator.clipboard?.writeText(text).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); });
  }
  return (
    <div style={{ position: "relative" }}>
      <button className="admin-btn admin-btn--ghost admin-btn--sm" style={{ position: "absolute", top: 8, right: 8 }}
              onClick={copy}>{copied ? "Copied ✓" : "Copy"}</button>
      <pre style={{ background: "#07101f", border: "1px solid var(--border)", borderRadius: 10, padding: 16,
                    overflowX: "auto", fontSize: "0.8rem", color: "#c7d8ee", fontFamily: "JetBrains Mono, monospace" }}>
        {text}
      </pre>
    </div>
  );
}

export default function Developers() {
  const [lang, setLang] = useState("python");
  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Developers</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>SDK snippets, API reference, and webhook schema.</p></div>
      </div>

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Quickstart SDK</h3>
        <div className="admin-tabs" style={{ marginBottom: 14 }}>
          {["python", "node", "react"].map(l => (
            <button key={l} className={lang === l ? "active" : ""} onClick={() => setLang(l)}>
              {l === "node" ? "Node.js" : l.charAt(0).toUpperCase() + l.slice(1)}
            </button>
          ))}
        </div>
        <Code text={SDKS[lang]} />
      </div>

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>API Reference</h3>
        <table className="mvp-table">
          <thead><tr><th>Method</th><th>Endpoint</th><th>Description</th></tr></thead>
          <tbody>
            {ENDPOINTS.map(([m, p, d]) => (
              <tr key={p}>
                <td><span className="risk-tag">{m}</span></td>
                <td className="mono">{p}</td>
                <td>{d}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mvp-sub" style={{ marginTop: 10 }}>Base URL: <span className="mono">{BASE || "/api/v1"}</span> · full docs site available via Docusaurus (<span className="mono">/docs</span>).</p>
      </div>

      <div className="mvp-card">
        <h3>Webhook Payload Schema</h3>
        <Code text={WEBHOOK_SCHEMA} />
      </div>
    </div>
  );
}
