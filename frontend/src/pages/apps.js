// pages/Apps.js — OAuth Application Management Panel
// SaaS-style panel: register apps, get credentials, view analytics, manage sessions.

import React, { useState, useEffect, useCallback } from "react";
import {
  listApps, registerApp, deleteApp, rotateSecret,
  approveApp, rejectApp, getAppAnalytics,
} from "../services/api";

const TABS = ["Overview", "Integration", "Analytics", "Controls"];

const LANG_TABS = ["Python", "Node.js", "Java", "cURL"];

function integrationSnippet(lang, clientId, clientSecret, baseUrl) {
  const b = baseUrl || "http://localhost:8000";
  switch (lang) {
    case "Python": return `# pip install requests
import requests

CLIENT_ID     = "${clientId}"
CLIENT_SECRET = "${clientSecret}"
TRUSTGUARD    = "${b}"

# 1. Redirect user to TrustGuard login
def get_auth_url(redirect_uri, state=""):
    params = {
        "client_id":     CLIENT_ID,
        "redirect_uri":  redirect_uri,
        "response_type": "code",
        "scope":         "openid profile trust_score",
        "state":         state,
    }
    from urllib.parse import urlencode
    return f"{TRUSTGUARD}/oauth/authorize?" + urlencode(params)

# 2. Exchange code for tokens
def exchange_code(code, redirect_uri):
    resp = requests.post(f"{TRUSTGUARD}/oauth/token", data={
        "grant_type":    "authorization_code",
        "code":          code,
        "client_id":     CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "redirect_uri":  redirect_uri,
    })
    return resp.json()
    # Returns: { access_token, id_token, trust_score, risk_level }

# 3. Continuous monitoring — call on every request
def check_trust(access_token):
    resp = requests.post(f"{TRUSTGUARD}/oauth/introspect", data={
        "token":         access_token,
        "client_id":     CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    })
    data = resp.json()
    if not data.get("active") or data.get("trust_score", 0) < 30:
        raise PermissionError("Session trust too low — revoke access")
    return data`;

    case "Node.js": return `// npm install axios
const axios = require("axios");

const CLIENT_ID     = "${clientId}";
const CLIENT_SECRET = "${clientSecret}";
const TRUSTGUARD    = "${b}";

// 1. Build authorization URL
function getAuthUrl(redirectUri, state = "") {
  const params = new URLSearchParams({
    client_id:     CLIENT_ID,
    redirect_uri:  redirectUri,
    response_type: "code",
    scope:         "openid profile trust_score",
    state,
  });
  return \`\${TRUSTGUARD}/oauth/authorize?\${params}\`;
}

// 2. Exchange code for tokens
async function exchangeCode(code, redirectUri) {
  const { data } = await axios.post(\`\${TRUSTGUARD}/oauth/token\`,
    new URLSearchParams({
      grant_type:    "authorization_code",
      code, client_id: CLIENT_ID,
      client_secret: CLIENT_SECRET,
      redirect_uri:  redirectUri,
    })
  );
  return data; // { access_token, id_token, trust_score, risk_level }
}

// 3. Middleware: check trust on every request
async function trustMiddleware(req, res, next) {
  const token = req.session?.access_token;
  const { data } = await axios.post(\`\${TRUSTGUARD}/oauth/introspect\`,
    new URLSearchParams({ token, client_id: CLIENT_ID, client_secret: CLIENT_SECRET })
  );
  if (!data.active || data.trust_score < 30) {
    return res.status(401).json({ error: "Trust score too low" });
  }
  req.trustScore = data.trust_score;
  next();
}`;

    case "Java": return `// Maven: com.squareup.okhttp3:okhttp:4.12.0
import okhttp3.*;
import java.io.IOException;

public class TrustGuardClient {
    static final String CLIENT_ID     = "${clientId}";
    static final String CLIENT_SECRET = "${clientSecret}";
    static final String TRUSTGUARD    = "${b}";
    static final OkHttpClient client  = new OkHttpClient();

    // 1. Build authorization URL
    public static String getAuthUrl(String redirectUri) {
        return TRUSTGUARD + "/oauth/authorize"
            + "?client_id=" + CLIENT_ID
            + "&redirect_uri=" + redirectUri
            + "&response_type=code"
            + "&scope=openid+profile+trust_score";
    }

    // 2. Exchange code for tokens
    public static String exchangeCode(String code, String redirectUri) throws IOException {
        RequestBody body = new FormBody.Builder()
            .add("grant_type",    "authorization_code")
            .add("code",          code)
            .add("client_id",     CLIENT_ID)
            .add("client_secret", CLIENT_SECRET)
            .add("redirect_uri",  redirectUri).build();
        Request req = new Request.Builder()
            .url(TRUSTGUARD + "/oauth/token").post(body).build();
        try (Response resp = client.newCall(req).execute()) {
            return resp.body().string(); // JSON with trust_score
        }
    }

    // 3. Continuous monitoring
    public static boolean checkTrust(String accessToken) throws IOException {
        RequestBody body = new FormBody.Builder()
            .add("token",         accessToken)
            .add("client_id",     CLIENT_ID)
            .add("client_secret", CLIENT_SECRET).build();
        Request req = new Request.Builder()
            .url(TRUSTGUARD + "/oauth/introspect").post(body).build();
        try (Response resp = client.newCall(req).execute()) {
            String json = resp.body().string();
            // Parse trust_score from json, return false if < 30
            return json.contains("\\"active\\":true") && !json.contains("\\"trust_score\\":0");
        }
    }
}`;

    case "cURL": return `# 1. Open this URL in a browser to get an auth code:
${b}/oauth/authorize \\
  ?client_id=${clientId} \\
  &redirect_uri=http://localhost:3001/callback \\
  &response_type=code \\
  &scope=openid+profile+trust_score

# 2. Exchange the code for tokens:
curl -X POST ${b}/oauth/token \\
  -d "grant_type=authorization_code" \\
  -d "code=CODE_FROM_STEP_1" \\
  -d "client_id=${clientId}" \\
  -d "client_secret=${clientSecret}" \\
  -d "redirect_uri=http://localhost:3001/callback"

# 3. Continuous trust check (call on every request):
curl -X POST ${b}/oauth/introspect \\
  -d "token=ACCESS_TOKEN" \\
  -d "client_id=${clientId}" \\
  -d "client_secret=${clientSecret}"
# Returns: { active, trust_score, risk_level, allow_access }

# 4. OIDC user info:
curl ${b}/oauth/userinfo \\
  -H "Authorization: Bearer ACCESS_TOKEN"

# 5. OIDC discovery (for auto-config in libraries):
curl ${b}/oauth/.well-known/openid-configuration`;

    default: return "";
  }
}

// ─── App Card ────────────────────────────────────────────────────────────────

function AppCard({ app, isAdmin, onSelect, onApprove, onReject, onDelete }) {
  const statusColor = {
    approved: "#00e5a0",
    pending:  "#f5a623",
    rejected: "#ff2d55",
  }[app.approval_status] || "#8ba5c5";

  return (
    <div className="app-card" onClick={() => onSelect(app)}>
      <div className="app-card-header">
        <div className="app-card-icon">{app.name[0].toUpperCase()}</div>
        <div className="app-card-meta">
          <h3 className="app-card-name">{app.name}</h3>
          <span className="app-status-badge" style={{ color: statusColor, borderColor: statusColor + "44", background: statusColor + "11" }}>
            ● {app.approval_status}
          </span>
        </div>
      </div>

      <div className="app-card-client-id">
        <span className="app-label">Client ID</span>
        <code className="app-client-id-value">{app.client_id}</code>
      </div>

      {app.redirect_uris?.length > 0 && (
        <div className="app-redirect-uris">
          {app.redirect_uris.slice(0, 2).map(u => (
            <span key={u} className="app-uri-chip">{u}</span>
          ))}
          {app.redirect_uris.length > 2 && (
            <span className="app-uri-chip app-uri-more">+{app.redirect_uris.length - 2} more</span>
          )}
        </div>
      )}

      <div className="app-card-footer">
        <span className="app-created">
          {app.created_at ? new Date(app.created_at).toLocaleDateString() : "—"}
        </span>
        <div className="app-card-actions" onClick={e => e.stopPropagation()}>
          {isAdmin && app.approval_status === "pending" && (
            <>
              <button className="app-btn app-btn--approve" onClick={() => onApprove(app.id)}>✓ Approve</button>
              <button className="app-btn app-btn--reject"  onClick={() => onReject(app.id)}>✗ Reject</button>
            </>
          )}
          <button className="app-btn app-btn--danger" onClick={() => onDelete(app.id, app.name)}>Delete</button>
        </div>
      </div>
    </div>
  );
}

// ─── Register Modal ──────────────────────────────────────────────────────────

function RegisterModal({ onClose, onSubmit }) {
  const [name, setName]         = useState("");
  const [desc, setDesc]         = useState("");
  const [uris, setUris]         = useState("");
  const [scopes, setScopes]     = useState("openid profile trust_score");
  const [loading, setLoading]   = useState(false);
  const [error, setError]       = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    const redirectUris = uris.split("\n").map(u => u.trim()).filter(Boolean);
    if (!redirectUris.length) return setError("Enter at least one redirect URI");
    setLoading(true);
    try {
      await onSubmit({ name, description: desc, redirect_uris: redirectUris, scopes });
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-card" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <h2 className="modal-title">Register New Application</h2>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>
        <form onSubmit={handleSubmit} className="modal-form">
          <div className="field-group">
            <label className="field-label">Application Name *</label>
            <input className="field-input" value={name} onChange={e => setName(e.target.value)}
              placeholder="My Web App" required />
          </div>
          <div className="field-group">
            <label className="field-label">Description</label>
            <input className="field-input" value={desc} onChange={e => setDesc(e.target.value)}
              placeholder="Brief description of your application" />
          </div>
          <div className="field-group">
            <label className="field-label">Redirect URIs * <span className="field-hint">(one per line)</span></label>
            <textarea className="field-input field-textarea" value={uris} onChange={e => setUris(e.target.value)}
              placeholder={"https://yourapp.com/callback\nhttp://localhost:3001/callback"}
              rows={3} required />
          </div>
          <div className="field-group">
            <label className="field-label">Scopes</label>
            <input className="field-input" value={scopes} onChange={e => setScopes(e.target.value)} />
          </div>
          {error && <div className="login-error">{error}</div>}
          <div className="modal-footer">
            <button type="button" className="btn btn--ghost" onClick={onClose}>Cancel</button>
            <button type="submit" className={`btn btn--primary ${loading ? "btn--loading" : ""}`} disabled={loading}>
              {loading ? <><span className="spinner" /> Registering…</> : "Register App →"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ─── Credential Reveal Modal ─────────────────────────────────────────────────

function CredentialModal({ data, onClose }) {
  const [copied, setCopied] = useState(null);

  const copy = async (text, key) => {
    await navigator.clipboard.writeText(text);
    setCopied(key);
    setTimeout(() => setCopied(null), 2000);
  };

  return (
    <div className="modal-overlay">
      <div className="modal-card modal-card--cred">
        <div className="cred-header">
          <div className="cred-icon">🔑</div>
          <h2 className="cred-title">Application Registered!</h2>
          <p className="cred-subtitle">
            Save your <strong>Client Secret</strong> now — it will never be shown again.
          </p>
        </div>
        <div className="cred-warning">
          ⚠ Your app is <strong>pending admin approval</strong>. You'll receive credentials
          to use once approved. Copy them now for safekeeping.
        </div>
        {[
          { label: "Client ID", value: data.client_id, key: "id" },
          { label: "Client Secret", value: data.client_secret, key: "secret", mono: true },
        ].map(f => (
          <div className="cred-field" key={f.key}>
            <label className="field-label">{f.label}</label>
            <div className="cred-value-row">
              <code className="cred-value">{f.value}</code>
              <button className="cred-copy-btn" onClick={() => copy(f.value, f.key)}>
                {copied === f.key ? "✓ Copied!" : "Copy"}
              </button>
            </div>
          </div>
        ))}
        <button className="btn btn--primary btn--full" style={{ marginTop: 24 }} onClick={onClose}>
          I've saved my credentials →
        </button>
      </div>
    </div>
  );
}

// ─── App Detail View ─────────────────────────────────────────────────────────

function AppDetail({ app, isAdmin, onBack, onRotate, onDelete }) {
  const [activeTab,  setActiveTab]  = useState("Overview");
  const [activeLang, setActiveLang] = useState("Python");
  const [analytics,  setAnalytics]  = useState(null);
  const [rotating,   setRotating]   = useState(false);
  const [newSecret,  setNewSecret]  = useState(null);
  const [copied,     setCopied]     = useState(null);

  useEffect(() => {
    if (activeTab === "Analytics") {
      getAppAnalytics(app.id).then(setAnalytics).catch(() => {});
    }
  }, [activeTab, app.id]);

  const copy = async (text, key) => {
    await navigator.clipboard.writeText(text);
    setCopied(key);
    setTimeout(() => setCopied(null), 2000);
  };

  const handleRotate = async () => {
    if (!window.confirm("Rotate secret? Your current secret will stop working immediately.")) return;
    setRotating(true);
    try {
      const data = await onRotate(app.id);
      setNewSecret(data.client_secret);
    } catch (_) {}
    setRotating(false);
  };

  const statusColor = { approved: "#00e5a0", pending: "#f5a623", rejected: "#ff2d55" }[app.approval_status] || "#8ba5c5";
  const BASE_URL    = window.location.origin.replace("3000", "8000");

  return (
    <div className="app-detail">
      {/* Header */}
      <div className="app-detail-header">
        <button className="app-back-btn" onClick={onBack}>← Back to Apps</button>
        <div className="app-detail-title-row">
          <div className="app-detail-icon">{app.name[0].toUpperCase()}</div>
          <div>
            <h1 className="app-detail-name">{app.name}</h1>
            {app.description && <p className="app-detail-desc">{app.description}</p>}
          </div>
          <span className="app-status-badge" style={{ color: statusColor, borderColor: statusColor + "44", background: statusColor + "11", marginLeft: "auto" }}>
            ● {app.approval_status}
          </span>
        </div>
        {/* Tab bar */}
        <div className="app-detail-tabs">
          {TABS.map(t => (
            <button key={t} className={`app-tab ${activeTab === t ? "app-tab--active" : ""}`}
              onClick={() => setActiveTab(t)}>
              {t}
            </button>
          ))}
        </div>
      </div>

      {/* ── Overview tab ────────────────────────────────────────────────────── */}
      {activeTab === "Overview" && (
        <div className="app-tab-content">
          <div className="app-section">
            <h3 className="app-section-title">Credentials</h3>
            <div className="app-cred-grid">
              <div className="app-cred-row">
                <span className="app-label">Client ID</span>
                <div className="app-cred-value-row">
                  <code className="app-cred-code">{app.client_id}</code>
                  <button className="app-copy-btn" onClick={() => copy(app.client_id, "cid")}>
                    {copied === "cid" ? "✓" : "Copy"}
                  </button>
                </div>
              </div>
              <div className="app-cred-row">
                <span className="app-label">Client Secret</span>
                <div className="app-cred-value-row">
                  <code className="app-cred-code app-secret-masked">
                    {newSecret ? newSecret : "tgs_••••••••••••••••••••••••••••••••"}
                  </code>
                  {newSecret && (
                    <button className="app-copy-btn" onClick={() => copy(newSecret, "sec")}>
                      {copied === "sec" ? "✓" : "Copy"}
                    </button>
                  )}
                </div>
                {newSecret && (
                  <p className="app-secret-warning">⚠ Copy this now — it won't be shown again</p>
                )}
              </div>
            </div>
          </div>

          <div className="app-section">
            <h3 className="app-section-title">Configuration</h3>
            <div className="app-config-grid">
              <div className="app-config-item">
                <span className="app-label">Redirect URIs</span>
                <div className="app-uri-list">
                  {app.redirect_uris?.map(u => <code key={u} className="app-uri">{u}</code>)}
                </div>
              </div>
              <div className="app-config-item">
                <span className="app-label">Scopes</span>
                <div className="app-scopes">
                  {app.scopes?.split(" ").map(s => <span key={s} className="scope-pill">{s}</span>)}
                </div>
              </div>
              <div className="app-config-item">
                <span className="app-label">Registered</span>
                <span className="app-value">{app.created_at ? new Date(app.created_at).toLocaleString() : "—"}</span>
              </div>
            </div>
          </div>

          <div className="app-section">
            <h3 className="app-section-title">OAuth Endpoints</h3>
            <div className="app-endpoints">
              {[
                { label: "Authorization",  path: "/oauth/authorize" },
                { label: "Token",          path: "/oauth/token" },
                { label: "Introspection",  path: "/oauth/introspect" },
                { label: "UserInfo",       path: "/oauth/userinfo" },
                { label: "OIDC Discovery", path: "/oauth/.well-known/openid-configuration" },
              ].map(ep => (
                <div key={ep.path} className="app-endpoint-row">
                  <span className="app-endpoint-label">{ep.label}</span>
                  <div className="app-cred-value-row">
                    <code className="app-endpoint-url">{BASE_URL}{ep.path}</code>
                    <button className="app-copy-btn" onClick={() => copy(`${BASE_URL}${ep.path}`, ep.path)}>
                      {copied === ep.path ? "✓" : "Copy"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* ── Integration tab ──────────────────────────────────────────────────── */}
      {activeTab === "Integration" && (
        <div className="app-tab-content">
          <div className="app-section">
            <h3 className="app-section-title">SDK Integration Guide</h3>
            <p className="app-section-sub">
              Copy the snippet for your stack. Replace <code>YOUR_REDIRECT_URI</code> with your actual callback URL.
            </p>
            <div className="lang-tabs">
              {LANG_TABS.map(l => (
                <button key={l} className={`lang-tab ${activeLang === l ? "lang-tab--active" : ""}`}
                  onClick={() => setActiveLang(l)}>
                  {l}
                </button>
              ))}
            </div>
            <div className="code-block-wrapper">
              <button className="code-copy-btn" onClick={() => copy(integrationSnippet(activeLang, app.client_id, "tgs_YOUR_SECRET", BASE_URL), "snippet")}>
                {copied === "snippet" ? "✓ Copied!" : "Copy Code"}
              </button>
              <pre className="code-block"><code>{integrationSnippet(activeLang, app.client_id, "tgs_YOUR_SECRET", BASE_URL)}</code></pre>
            </div>
          </div>
        </div>
      )}

      {/* ── Analytics tab ────────────────────────────────────────────────────── */}
      {activeTab === "Analytics" && (
        <div className="app-tab-content">
          {!analytics ? (
            <div className="app-loading">Loading analytics…</div>
          ) : (
            <div className="app-section">
              <h3 className="app-section-title">Usage Statistics</h3>
              <div className="analytics-grid">
                {[
                  { label: "Total Logins",   value: analytics.total_logins,  icon: "🔑" },
                  { label: "Last 24 Hours",  value: analytics.logins_24h,    icon: "📅" },
                  { label: "Last 7 Days",    value: analytics.logins_7d,     icon: "📆" },
                  { label: "Last 30 Days",   value: analytics.logins_30d,    icon: "📊" },
                  { label: "Unique Users",   value: analytics.unique_users,  icon: "👥" },
                ].map(stat => (
                  <div className="analytics-card" key={stat.label}>
                    <div className="analytics-icon">{stat.icon}</div>
                    <div className="analytics-value">{stat.value ?? "—"}</div>
                    <div className="analytics-label">{stat.label}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Controls tab ─────────────────────────────────────────────────────── */}
      {activeTab === "Controls" && (
        <div className="app-tab-content">
          <div className="app-section">
            <h3 className="app-section-title">Security Controls</h3>
            <div className="controls-list">
              <div className="control-item">
                <div className="control-info">
                  <h4 className="control-name">Rotate Client Secret</h4>
                  <p className="control-desc">Generate a new secret. The current secret is immediately invalidated.</p>
                </div>
                <button className={`btn btn--secondary ${rotating ? "btn--loading" : ""}`}
                  onClick={handleRotate} disabled={rotating}>
                  {rotating ? <><span className="spinner" /> Rotating…</> : "🔄 Rotate Secret"}
                </button>
              </div>

              <div className="control-item control-item--danger">
                <div className="control-info">
                  <h4 className="control-name">Delete Application</h4>
                  <p className="control-desc">Permanently remove this app. All issued tokens will stop working immediately.</p>
                </div>
                <button className="btn btn--danger"
                  onClick={() => onDelete(app.id, app.name)}>
                  🗑 Delete App
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Main Apps Page ───────────────────────────────────────────────────────────

export default function Apps({ session }) {
  const isAdmin   = session?.role === "admin";
  const [apps,    setApps]    = useState([]);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState(null);
  const [showReg, setShowReg] = useState(false);
  const [creds,   setCreds]   = useState(null);
  const [selected, setSelected] = useState(null);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      setApps(await listApps());
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleRegister = async (body) => {
    const data = await registerApp(body);
    setCreds(data);
    setShowReg(false);
    load();
  };

  const handleDelete = async (id, name) => {
    if (!window.confirm(`Delete "${name}"? This cannot be undone.`)) return;
    await deleteApp(id);
    setSelected(null);
    load();
  };

  const handleApprove = async (id) => { await approveApp(id); load(); };
  const handleReject  = async (id) => { await rejectApp(id);  load(); };
  const handleRotate  = async (id)  => rotateSecret(id);

  // ── Detail view ─────────────────────────────────────────────────────────────
  if (selected) {
    return (
      <AppDetail
        app={selected}
        isAdmin={isAdmin}
        onBack={() => setSelected(null)}
        onRotate={handleRotate}
        onDelete={async (id, name) => { await handleDelete(id, name); }}
      />
    );
  }

  const pending  = apps.filter(a => a.approval_status === "pending");
  const approved = apps.filter(a => a.approval_status === "approved");
  const rejected = apps.filter(a => a.approval_status === "rejected");

  return (
    <div className="apps-page">
      {/* Modals */}
      {showReg && <RegisterModal onClose={() => setShowReg(false)} onSubmit={handleRegister} />}
      {creds   && <CredentialModal data={creds} onClose={() => setCreds(null)} />}

      {/* Header */}
      <div className="apps-header">
        <div>
          <h1 className="apps-title">Connected Applications</h1>
          <p className="apps-subtitle">
            Register your website or app to use TrustGuard AI as a Zero Trust OAuth provider.
          </p>
        </div>
        <button className="btn btn--primary" onClick={() => setShowReg(true)}>
          + Register App
        </button>
      </div>

      {/* Stats row */}
      <div className="apps-stats-row">
        {[
          { label: "Total Apps",     value: apps.length,    color: "#00b4d8" },
          { label: "Approved",       value: approved.length, color: "#00e5a0" },
          { label: "Pending Review", value: pending.length,  color: "#f5a623" },
          { label: "Rejected",       value: rejected.length, color: "#ff2d55" },
        ].map(s => (
          <div className="apps-stat" key={s.label}>
            <div className="apps-stat-value" style={{ color: s.color }}>{s.value}</div>
            <div className="apps-stat-label">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Content */}
      {loading && <div className="apps-loading">Loading applications…</div>}
      {error   && <div className="login-error">{error}</div>}

      {!loading && apps.length === 0 && (
        <div className="apps-empty">
          <div className="apps-empty-icon">🔌</div>
          <h2 className="apps-empty-title">No applications yet</h2>
          <p className="apps-empty-sub">Register your first app to start using TrustGuard as your OAuth provider.</p>
          <button className="btn btn--primary" onClick={() => setShowReg(true)}>Register Your First App →</button>
        </div>
      )}

      {/* Pending (admin sees first) */}
      {isAdmin && pending.length > 0 && (
        <div className="apps-section">
          <h2 className="apps-section-title">⏳ Pending Approval <span className="apps-count">{pending.length}</span></h2>
          <div className="apps-grid">
            {pending.map(a => (
              <AppCard key={a.id} app={a} isAdmin={isAdmin}
                onSelect={setSelected} onApprove={handleApprove}
                onReject={handleReject} onDelete={handleDelete} />
            ))}
          </div>
        </div>
      )}

      {/* Approved */}
      {approved.length > 0 && (
        <div className="apps-section">
          <h2 className="apps-section-title">✅ Active Applications <span className="apps-count">{approved.length}</span></h2>
          <div className="apps-grid">
            {approved.map(a => (
              <AppCard key={a.id} app={a} isAdmin={isAdmin}
                onSelect={setSelected} onApprove={handleApprove}
                onReject={handleReject} onDelete={handleDelete} />
            ))}
          </div>
        </div>
      )}

      {/* My pending (non-admin users) */}
      {!isAdmin && pending.length > 0 && (
        <div className="apps-section">
          <h2 className="apps-section-title">⏳ Awaiting Approval <span className="apps-count">{pending.length}</span></h2>
          <div className="apps-grid">
            {pending.map(a => (
              <AppCard key={a.id} app={a} isAdmin={false}
                onSelect={setSelected} onApprove={() => {}} onReject={() => {}} onDelete={handleDelete} />
            ))}
          </div>
        </div>
      )}

      {/* Rejected */}
      {rejected.length > 0 && (
        <div className="apps-section">
          <h2 className="apps-section-title">❌ Rejected <span className="apps-count">{rejected.length}</span></h2>
          <div className="apps-grid">
            {rejected.map(a => (
              <AppCard key={a.id} app={a} isAdmin={isAdmin}
                onSelect={setSelected} onApprove={handleApprove}
                onReject={handleReject} onDelete={handleDelete} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
