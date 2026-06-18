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
  const res  = await fetch(`${BASE}/auth/login`, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify({ username, password }),
  });
  const data = await handleResponse(res);
  // ✅ Persist the JWT so all subsequent authenticated calls work
  if (data.access_token) TokenStore.set(data.access_token);
  return data;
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


// ── OAuth Applications ────────────────────────────────────────────────────────

export async function listApps() {
  const res = await fetch(`${BASE}/apps`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function registerApp(body) {
  const res = await fetch(`${BASE}/apps`, {
    method:  "POST",
    headers: authHeaders(),
    body:    JSON.stringify(body),
  });
  return handleResponse(res);
}

export async function deleteApp(id) {
  const res = await fetch(`${BASE}/apps/${id}`, {
    method:  "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
}

export async function rotateSecret(id) {
  const res = await fetch(`${BASE}/apps/${id}/rotate-secret`, {
    method:  "POST",
    headers: authHeaders(),
  });
  return handleResponse(res);
}

export async function approveApp(id) {
  const res = await fetch(`${BASE}/apps/${id}/approve`, {
    method:  "POST",
    headers: authHeaders(),
  });
  return handleResponse(res);
}

export async function rejectApp(id) {
  const res = await fetch(`${BASE}/apps/${id}/reject`, {
    method:  "POST",
    headers: authHeaders(),
  });
  return handleResponse(res);
}

export async function getAppAnalytics(id) {
  const res = await fetch(`${BASE}/apps/${id}/analytics`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getAppSessions(id) {
  const res = await fetch(`${BASE}/apps/${id}/sessions`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── MFA ───────────────────────────────────────────────────────────────────────

export async function enrollMFA() {
  const res = await fetch(`${BASE}/mfa/enroll`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}

export async function verifyMFA(code) {
  const res = await fetch(`${BASE}/mfa/verify`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ code }),
  });
  return handleResponse(res);
}

export async function getMFAStatus() {
  const res = await fetch(`${BASE}/mfa/status`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function disableMFA() {
  const res = await fetch(`${BASE}/mfa/disable`, { method: "DELETE", headers: authHeaders() });
  return handleResponse(res);
}


// ── Organizations ─────────────────────────────────────────────────────────────

export async function createOrg(body) {
  const res = await fetch(`${BASE}/orgs`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify(body),
  });
  return handleResponse(res);
}

export async function listOrgs() {
  const res = await fetch(`${BASE}/orgs`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getOrg(id) {
  const res = await fetch(`${BASE}/orgs/${id}`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getOrgMembers(id) {
  const res = await fetch(`${BASE}/orgs/${id}/members`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function inviteOrgMember(id, username, role) {
  const res = await fetch(`${BASE}/orgs/${id}/invite`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ username, role }),
  });
  return handleResponse(res);
}

export async function getOrgUsage(id) {
  const res = await fetch(`${BASE}/orgs/${id}/usage`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Webhooks ──────────────────────────────────────────────────────────────────

export async function createWebhook(body) {
  const res = await fetch(`${BASE}/webhooks`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify(body),
  });
  return handleResponse(res);
}

export async function listWebhooks() {
  const res = await fetch(`${BASE}/webhooks`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function deleteWebhook(id) {
  const res = await fetch(`${BASE}/webhooks/${id}`, { method: "DELETE", headers: authHeaders() });
  if (!res.ok) { const d = await res.json().catch(() => ({})); throw new Error(d.detail || `HTTP ${res.status}`); }
}

export async function testWebhook(id) {
  const res = await fetch(`${BASE}/webhooks/${id}/test`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}


// ── Compliance ────────────────────────────────────────────────────────────────

export async function listFrameworks() {
  const res = await fetch(`${BASE}/compliance/frameworks`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getFrameworkDetail(id) {
  const res = await fetch(`${BASE}/compliance/frameworks/${id}`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getComplianceReport() {
  const res = await fetch(`${BASE}/compliance/report`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Biometrics ────────────────────────────────────────────────────────────────

export async function submitBiometrics(data) {
  const res = await fetch(`${BASE}/risk/biometrics`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify(data),
  });
  return handleResponse(res);
}

// ── Threat Intel ──────────────────────────────────────────────────────────────

export async function getThreatIntelStats() {
  const res = await fetch(`${BASE}/risk/threat-intel`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Enterprise ────────────────────────────────────────────────────────────────

export async function getSAMLMetadata() {
  const res = await fetch(`${BASE}/enterprise/saml/metadata`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getSCIMStatus() {
  const res = await fetch(`${BASE}/enterprise/scim/status`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getIdentityProviders() {
  const res = await fetch(`${BASE}/enterprise/identity-providers`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getQuantumStatus() {
  const res = await fetch(`${BASE}/enterprise/quantum/status`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getKafkaStatus() {
  const res = await fetch(`${BASE}/enterprise/kafka/status`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getCloudStatus() {
  const res = await fetch(`${BASE}/enterprise/cloud/status`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Billing ───────────────────────────────────────────────────────────────────

export async function getBillingPlans() {
  const res = await fetch(`${BASE}/billing/plans`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getBillingUsage() {
  const res = await fetch(`${BASE}/billing/usage`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getBillingInvoices() {
  const res = await fetch(`${BASE}/billing/invoices`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function upgradePlan() {
  const res = await fetch(`${BASE}/billing/upgrade`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}


// ── Whitelabel ────────────────────────────────────────────────────────────────

export async function getWhitelabelConfig() {
  const res = await fetch(`${BASE}/whitelabel/config`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function updateWhitelabelConfig(config) {
  const res = await fetch(`${BASE}/whitelabel/config`, {
    method: "PUT", headers: authHeaders(), body: JSON.stringify(config),
  });
  return handleResponse(res);
}

export async function resetWhitelabelConfig() {
  const res = await fetch(`${BASE}/whitelabel/reset`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}
