// services/api.js — Centralised API layer for TrustGuard AI
// All fetch() calls live here. Components stay clean and business-logic free.

const BASE = "/api/v1";

// ── Token management ──────────────────────────────────────────────────────────

export const TokenStore = {
  get:    ()      => sessionStorage.getItem("tg_token"),
  set:    (token) => sessionStorage.setItem("tg_token", token),
  clear:  ()      => sessionStorage.removeItem("tg_token"),
};

function authHeaders() {
  return {
    "Content-Type":  "application/json",
    "Authorization": `Bearer ${TokenStore.get()}`,
  };
}

async function handleResponse(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}


// ── Auth ──────────────────────────────────────────────────────────────────────

export async function login(username, password) {
  const res = await fetch(`${BASE}/auth/login`, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify({ username, password }),
  });
  return handleResponse(res);
}

export async function logout() {
  const res = await fetch(`${BASE}/auth/logout`, {
    method:  "POST",
    headers: authHeaders(),
  });
  TokenStore.clear();
  return handleResponse(res);
}

export async function getMe() {
  const res = await fetch(`${BASE}/auth/me`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Risk Engine ───────────────────────────────────────────────────────────────

export async function assessTrust(currentScore, requestRate = 10) {
  const res = await fetch(`${BASE}/risk/assess`, {
    method:  "POST",
    headers: authHeaders(),
    body:    JSON.stringify({ current_score: currentScore, request_rate: requestRate }),
  });
  return handleResponse(res);
}

export async function simulateSuspicious(currentScore) {
  const res = await fetch(`${BASE}/risk/simulate-suspicious`, {
    method:  "POST",
    headers: authHeaders(),
    body:    JSON.stringify({ current_score: currentScore, request_rate: 10 }),
  });
  return handleResponse(res);
}

export async function getRiskThresholds() {
  const res = await fetch(`${BASE}/risk/thresholds`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Admin / SOC ───────────────────────────────────────────────────────────────

export async function getActiveSessions() {
  const res = await fetch(`${BASE}/admin/sessions`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getHighRiskUsers() {
  const res = await fetch(`${BASE}/admin/high-risk`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function terminateSession(sessionId) {
  const res = await fetch(`${BASE}/admin/sessions/${sessionId}/terminate`, {
    method:  "POST",
    headers: authHeaders(),
  });
  return handleResponse(res);
}

export async function getAuditLogs(limit = 50, severity = null) {
  const params = new URLSearchParams({ limit });
  if (severity) params.set("severity", severity);
  const res = await fetch(`${BASE}/admin/audit-logs?${params}`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getAnalytics() {
  const res = await fetch(`${BASE}/admin/analytics`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function listUsers() {
  const res = await fetch(`${BASE}/admin/users`, { headers: authHeaders() });
  return handleResponse(res);
}