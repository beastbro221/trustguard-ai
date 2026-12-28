// services/api.js — Centralised API layer for TrustGuard AI
// All fetch() calls live here. Components stay clean and business-logic free.

// ── Configurable API base URL ─────────────────────────────────────────────────
// In production (Vercel): set REACT_APP_API_URL=https://api.trustguard.ai
// In Docker Compose: proxied via nginx, so "" (relative) works
import { currentLocation } from "./geo";

const BASE = (process.env.REACT_APP_API_URL || "") + "/api/v1";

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
  if (!res.ok) {
    // An expired or ended sign-in: go back to the start instead of showing errors everywhere.
    if (res.status === 401 && TokenStore.get() && !/\/auth\/(login|mfa-verify|change-password)/.test(res.url)) {
      TokenStore.clear();
      window.location.reload();
    }
    const d = data.detail;
    const message = Array.isArray(d) ? d.map(e => e.msg).join(". ") : d?.message || d;
    throw new Error(message || `HTTP ${res.status}`);
  }
  return data;
}


// ── Auth ──────────────────────────────────────────────────────────────────────

export async function login(username, password) {
  const send = location => fetch(`${BASE}/auth/login`, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify({ username, password, location, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone }),
  });
  let res = await send();
  if (res.status === 428) {                 // this account has a work boundary
    const location = await currentLocation();
    if (location) res = await send(location);
  }
  const data = await handleResponse(res);
  // ✅ Persist the JWT so all subsequent authenticated calls work
  // A pending MFA token is not a login, so don't store it.
  if (data.access_token && !data.mfa_pending) TokenStore.set(data.access_token);
  return data;
}

export async function verifyLoginCode(pendingToken, code) {
  const res = await fetch(`${BASE}/auth/mfa-verify`, {
    method:  "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${pendingToken}` },
    body:    JSON.stringify({ code }),
  });
  const data = await handleResponse(res);
  TokenStore.set(data.access_token);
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

export async function register(username, email, password) {
  const res = await fetch(`${BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, email, password }),
  });
  return handleResponse(res);
}

export async function verifyEmail(token) {
  const res = await fetch(`${BASE}/auth/verify-email?token=${encodeURIComponent(token)}`);
  return handleResponse(res);
}

export async function resendVerification(username, password) {
  const res = await fetch(`${BASE}/auth/resend-verification`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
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

export async function disableMFA(code) {
  const res = await fetch(`${BASE}/mfa/disable-confirm`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ code }),
  });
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

export async function inviteOrgMember(id, email, role) {
  const res = await fetch(`${BASE}/orgs/${id}/invite`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ email, role }),
  });
  return handleResponse(res);
}

export async function acceptOrgInvite(token, username, password) {
  const res = await fetch(`${BASE}/orgs/accept-invite`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, username, password }),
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

export async function createCheckoutSession(orgId, priceId) {
  const res = await fetch(`${BASE}/billing/create-checkout-session`, {
    method: "POST", headers: authHeaders(),
    body: JSON.stringify({ org_id: orgId, price_id: priceId }),
  });
  return handleResponse(res);
}

export async function createPortalSession(orgId) {
  const res = await fetch(`${BASE}/billing/create-portal-session`, {
    method: "POST", headers: authHeaders(),
    body: JSON.stringify({ org_id: orgId }),
  });
  return handleResponse(res);
}

export async function getSubscription() {
  const res = await fetch(`${BASE}/billing/subscription`, { headers: authHeaders() });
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

export async function uploadLogo(file) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${BASE}/whitelabel/upload-logo`, {
    method: "POST",
    headers: { "Authorization": `Bearer ${TokenStore.get()}` },
    body: formData,
  });
  return handleResponse(res);
}


// ── MVP (Zero Trust core) ───────────────────────────────────────────────────
// Endpoints that power the focused MVP screens.

export async function getUserProfile() {
  const res = await fetch(`${BASE}/user/profile`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getTrustScore() {
  const res = await fetch(`${BASE}/trust-score`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getMvpSessions() {
  const res = await fetch(`${BASE}/sessions`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getMvpAlerts() {
  const res = await fetch(`${BASE}/alerts`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function getMvpAuditLogs() {
  const res = await fetch(`${BASE}/audit-logs`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Admin: offboarding + tenant settings ────────────────────────────────────

export async function offboardMember(orgId, userId) {
  const res = await fetch(`${BASE}/orgs/${orgId}/members/${userId}`, {
    method: "DELETE", headers: authHeaders(),
  });
  return handleResponse(res);
}

export async function getTenantSettings(orgId) {
  const res = await fetch(`${BASE}/orgs/${orgId}/settings`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function updateTenantSettings(orgId, settings) {
  const res = await fetch(`${BASE}/orgs/${orgId}/settings`, {
    method: "PUT", headers: authHeaders(), body: JSON.stringify(settings),
  });
  return handleResponse(res);
}


// ── Employee portal ─────────────────────────────────────────────────────────

export async function changePassword(currentPassword, newPassword) {
  const res = await fetch(`${BASE}/auth/change-password`, {
    method: "POST", headers: authHeaders(),
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  return handleResponse(res);
}

export async function logoutEverywhere() {
  const res = await fetch(`${BASE}/sessions/logout-all`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}

export async function getMyDevices() {
  const res = await fetch(`${BASE}/devices`, { headers: authHeaders() });
  return handleResponse(res);
}

// MFA — backup recovery codes
export async function generateBackupCodes() {
  const res = await fetch(`${BASE}/mfa/backup-codes/generate`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}
export async function getBackupCodesStatus() {
  const res = await fetch(`${BASE}/mfa/backup-codes/status`, { headers: authHeaders() });
  return handleResponse(res);
}

// WebAuthn / Passkeys
export async function listPasskeys() {
  const res = await fetch(`${BASE}/webauthn/credentials`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function webauthnRegisterBegin() {
  const res = await fetch(`${BASE}/webauthn/register/begin`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}
export async function webauthnRegisterComplete(credential, deviceLabel) {
  const res = await fetch(`${BASE}/webauthn/register/complete`, {
    method: "POST", headers: authHeaders(),
    body: JSON.stringify({ credential, device_label: deviceLabel }),
  });
  return handleResponse(res);
}
export async function deletePasskey(id) {
  const res = await fetch(`${BASE}/webauthn/credentials/${id}`, { method: "DELETE", headers: authHeaders() });
  return handleResponse(res);
}


// ── Trust Graph ─────────────────────────────────────────────────────────────
export async function getTrustGraph() {
  const res = await fetch(`${BASE}/graph`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Onboarding wizard ───────────────────────────────────────────────────────

export async function signup(body) {
  const res = await fetch(`${BASE}/auth/signup`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await handleResponse(res);
  if (data.access_token) TokenStore.set(data.access_token);
  return data;
}

export async function getDomainChallenge(orgId) {
  const res = await fetch(`${BASE}/orgs/${orgId}/domain`, { headers: authHeaders() });
  return handleResponse(res);
}

export async function verifyDomain(orgId, domain) {
  const res = await fetch(`${BASE}/orgs/${orgId}/verify-domain`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ domain }),
  });
  return handleResponse(res);
}


// ── AI Explainability ───────────────────────────────────────────────────────
export async function getExplainability() {
  const res = await fetch(`${BASE}/explainability`, { headers: authHeaders() });
  return handleResponse(res);
}


// ── Incident Response ───────────────────────────────────────────────────────
export async function getIncidents(params = {}) {
  const qs = new URLSearchParams(params).toString();
  const res = await fetch(`${BASE}/incidents${qs ? "?" + qs : ""}`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function getIncidentSummary() {
  const res = await fetch(`${BASE}/incidents/summary`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function incidentAction(id, action, body = {}) {
  const res = await fetch(`${BASE}/incidents/${id}/${action}`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify(body),
  });
  return handleResponse(res);
}

// ── Threat Intelligence ─────────────────────────────────────────────────────
export async function getThreatStats() {
  const res = await fetch(`${BASE}/threat-intel/stats`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function getIOCs() {
  const res = await fetch(`${BASE}/threat-intel/iocs`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function checkIP(ip) {
  const res = await fetch(`${BASE}/threat-intel/check`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ ip }),
  });
  return handleResponse(res);
}

// ── Reports / Compliance ────────────────────────────────────────────────────
export async function getComplianceReport2() {
  const res = await fetch(`${BASE}/reports/compliance`, { headers: authHeaders() });
  return handleResponse(res);
}
export function exportEvidenceUrl(format) {
  return `${BASE}/reports/export?format=${format}`;
}
export async function downloadEvidence(format) {
  const res = await fetch(`${BASE}/reports/export?format=${format}`, { headers: authHeaders() });
  if (!res.ok) throw new Error(`Export failed: HTTP ${res.status}`);
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `trustguard_evidence.${format}`;
  document.body.appendChild(a); a.click(); a.remove();
  window.URL.revokeObjectURL(url);
}


// ── SOC / Analyst ───────────────────────────────────────────────────────────
export async function getSocFeed() {
  const res = await fetch(`${BASE}/soc/feed`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function getSocDistribution() {
  const res = await fetch(`${BASE}/soc/distribution`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function socAction(path) {
  const res = await fetch(`${BASE}/soc/${path}`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}

// ── Admin: member management ────────────────────────────────────────────────
export async function createMember(orgId, body) {
  const res = await fetch(`${BASE}/orgs/${orgId}/members`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify(body),
  });
  return handleResponse(res);
}

// ── Super Admin ─────────────────────────────────────────────────────────────
export async function saMetrics() {
  const res = await fetch(`${BASE}/superadmin/metrics`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function saOrgs() {
  const res = await fetch(`${BASE}/superadmin/orgs`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function saUsers() {
  const res = await fetch(`${BASE}/superadmin/users`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function saSuspend(orgId, reason) {
  const res = await fetch(`${BASE}/superadmin/orgs/${orgId}/suspend`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ reason }),
  });
  return handleResponse(res);
}
export async function saReactivate(orgId) {
  const res = await fetch(`${BASE}/superadmin/orgs/${orgId}/reactivate`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}
export async function saImpersonate(orgId) {
  const res = await fetch(`${BASE}/superadmin/impersonate/${orgId}`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}
export async function saForceLogout(userId) {
  const res = await fetch(`${BASE}/superadmin/users/${userId}/force-logout`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}


// ── Phase 2: Email OTP ──────────────────────────────────────────────────────
export async function sendEmailOtp() {
  const res = await fetch(`${BASE}/mfa/email/send`, { method: "POST", headers: authHeaders() });
  return handleResponse(res);
}
export async function verifyEmailOtp(code) {
  const res = await fetch(`${BASE}/mfa/email/verify`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ code }),
  });
  return handleResponse(res);
}

// ── Phase 2: Policy Simulator ───────────────────────────────────────────────
export async function simulatePolicy(orgId, factors) {
  const res = await fetch(`${BASE}/orgs/${orgId}/policy/simulate`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify(factors),
  });
  return handleResponse(res);
}

// ── Phase 0: Groups ─────────────────────────────────────────────────────────
export async function listGroups(orgId) {
  const res = await fetch(`${BASE}/orgs/${orgId}/groups`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function createGroup(orgId, body) {
  const res = await fetch(`${BASE}/orgs/${orgId}/groups`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify(body),
  });
  return handleResponse(res);
}
export async function deleteGroup(orgId, groupId) {
  const res = await fetch(`${BASE}/orgs/${orgId}/groups/${groupId}`, { method: "DELETE", headers: authHeaders() });
  return handleResponse(res);
}
export async function addGroupMember(orgId, groupId, userId) {
  const res = await fetch(`${BASE}/orgs/${orgId}/groups/${groupId}/members`, {
    method: "POST", headers: authHeaders(), body: JSON.stringify({ user_id: userId }),
  });
  return handleResponse(res);
}

// ── Phase 0: Super admin tenant detail / settings / leads ───────────────────
export async function saTenantDetail(orgId) {
  const res = await fetch(`${BASE}/superadmin/orgs/${orgId}`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function saGetSettings() {
  const res = await fetch(`${BASE}/superadmin/settings`, { headers: authHeaders() });
  return handleResponse(res);
}
export async function saUpdateSettings(body) {
  const res = await fetch(`${BASE}/superadmin/settings`, {
    method: "PUT", headers: authHeaders(), body: JSON.stringify(body),
  });
  return handleResponse(res);
}
export async function saLeads() {
  const res = await fetch(`${BASE}/superadmin/leads`, { headers: authHeaders() });
  return handleResponse(res);
}

// ── Phase 0: Public contact ─────────────────────────────────────────────────
export async function contactSales(body) {
  const res = await fetch(`${BASE}/public/contact`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  return handleResponse(res);
}

export async function getSchedules() {
  return handleResponse(await fetch(`${BASE}/soc/schedules`, { headers: authHeaders() }));
}

export async function saveSchedule(userId, schedule) {
  return handleResponse(await fetch(`${BASE}/soc/schedules/${userId}`, {
    method: "PUT", headers: authHeaders(), body: JSON.stringify(schedule),
  }));
}
