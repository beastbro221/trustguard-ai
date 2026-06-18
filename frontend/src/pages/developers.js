// pages/developers.js — Developer Hub: SDKs, API reference, SAML/SCIM guides.

import React, { useState, useEffect } from "react";
import { getSAMLMetadata, getSCIMStatus, getQuantumStatus } from "../services/api";

const SDK_SNIPPETS = {
  Python: `# pip install trustguard-sdk
from trustguard import TrustGuardClient

client = TrustGuardClient(
    client_id="YOUR_CLIENT_ID",
    client_secret="YOUR_CLIENT_SECRET",
    base_url="https://auth.trustguard.ai"
)

# Get authorization URL
auth_url = client.get_auth_url(
    redirect_uri="https://yourapp.com/callback",
    scopes=["openid", "profile", "trust_score"]
)

# Exchange code for tokens
tokens = client.exchange_code(code, redirect_uri)
# tokens.access_token, tokens.trust_score, tokens.risk_level

# Continuous trust monitoring middleware
@app.middleware("http")
async def trust_check(request, call_next):
    introspection = client.introspect(request.session.access_token)
    if not introspection.active or introspection.trust_score < 30:
        return JSONResponse(status_code=401, content={"error": "Trust too low"})
    request.state.trust_score = introspection.trust_score
    return await call_next(request)`,

  "Node.js": `// npm install @trustguard/sdk
const { TrustGuardClient } = require("@trustguard/sdk");

const client = new TrustGuardClient({
  clientId: "YOUR_CLIENT_ID",
  clientSecret: "YOUR_CLIENT_SECRET",
  baseUrl: "https://auth.trustguard.ai",
});

// Get authorization URL
const authUrl = client.getAuthUrl({
  redirectUri: "https://yourapp.com/callback",
  scopes: ["openid", "profile", "trust_score"],
});

// Exchange code for tokens
const tokens = await client.exchangeCode(code, redirectUri);
// tokens.accessToken, tokens.trustScore, tokens.riskLevel

// Express middleware for continuous trust verification
const trustMiddleware = async (req, res, next) => {
  const result = await client.introspect(req.session.accessToken);
  if (!result.active || result.trustScore < 30) {
    return res.status(401).json({ error: "Trust score too low" });
  }
  req.trustScore = result.trustScore;
  next();
};

app.use("/protected", trustMiddleware);`,

  Java: `// Maven: ai.trustguard:sdk:1.0.0
import ai.trustguard.TrustGuardClient;
import ai.trustguard.model.*;

TrustGuardClient client = TrustGuardClient.builder()
    .clientId("YOUR_CLIENT_ID")
    .clientSecret("YOUR_CLIENT_SECRET")
    .baseUrl("https://auth.trustguard.ai")
    .build();

// Get authorization URL
String authUrl = client.getAuthUrl(AuthRequest.builder()
    .redirectUri("https://yourapp.com/callback")
    .scopes(List.of("openid", "profile", "trust_score"))
    .build());

// Exchange code for tokens
TokenResponse tokens = client.exchangeCode(code, redirectUri);
// tokens.getAccessToken(), tokens.getTrustScore()

// Spring Security filter for trust verification
@Component
public class TrustFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest req,
            HttpServletResponse res, FilterChain chain) {
        String token = extractToken(req);
        IntrospectionResult result = client.introspect(token);
        if (!result.isActive() || result.getTrustScore() < 30) {
            res.setStatus(401);
            return;
        }
        req.setAttribute("trustScore", result.getTrustScore());
        chain.doFilter(req, res);
    }
}`,

  Go: `// go get github.com/trustguard-ai/sdk-go
package main

import (
    "github.com/trustguard-ai/sdk-go/trustguard"
    "net/http"
)

client := trustguard.NewClient(trustguard.Config{
    ClientID:     "YOUR_CLIENT_ID",
    ClientSecret: "YOUR_CLIENT_SECRET",
    BaseURL:      "https://auth.trustguard.ai",
})

// Get authorization URL
authURL := client.GetAuthURL(trustguard.AuthRequest{
    RedirectURI: "https://yourapp.com/callback",
    Scopes:      []string{"openid", "profile", "trust_score"},
})

// Exchange code for tokens
tokens, err := client.ExchangeCode(code, redirectURI)
// tokens.AccessToken, tokens.TrustScore, tokens.RiskLevel

// Middleware for trust verification
func TrustMiddleware(next http.Handler) http.Handler {
    return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
        token := extractToken(r)
        result, err := client.Introspect(token)
        if err != nil || !result.Active || result.TrustScore < 30 {
            http.Error(w, "Trust too low", 401)
            return
        }
        ctx := context.WithValue(r.Context(), "trustScore", result.TrustScore)
        next.ServeHTTP(w, r.WithContext(ctx))
    })
}`,
};

const API_ENDPOINTS = [
  { method: "POST", path: "/oauth/authorize", desc: "Redirect users for authentication", category: "OAuth 2.0" },
  { method: "POST", path: "/oauth/token", desc: "Exchange auth code for tokens", category: "OAuth 2.0" },
  { method: "POST", path: "/oauth/introspect", desc: "Validate token & get trust score", category: "OAuth 2.0" },
  { method: "GET", path: "/oauth/userinfo", desc: "Get authenticated user profile", category: "OAuth 2.0" },
  { method: "GET", path: "/oauth/.well-known/openid-configuration", desc: "OIDC discovery document", category: "OAuth 2.0" },
  { method: "POST", path: "/api/v1/risk/assess", desc: "Real-time trust assessment", category: "Risk Engine" },
  { method: "POST", path: "/api/v1/risk/biometrics", desc: "Submit behavioral biometrics", category: "Risk Engine" },
  { method: "GET", path: "/api/v1/risk/threat-intel", desc: "Threat intelligence status", category: "Risk Engine" },
  { method: "POST", path: "/api/v1/mfa/enroll", desc: "Enroll TOTP-based MFA", category: "MFA" },
  { method: "POST", path: "/api/v1/mfa/verify", desc: "Verify MFA code", category: "MFA" },
  { method: "GET", path: "/api/v1/enterprise/saml/metadata", desc: "SAML 2.0 SP metadata", category: "Enterprise" },
  { method: "GET", path: "/api/v1/enterprise/scim/status", desc: "SCIM directory sync status", category: "Enterprise" },
  { method: "GET", path: "/api/v1/enterprise/quantum/status", desc: "Post-quantum crypto readiness", category: "Enterprise" },
];

const WEBHOOK_EVENTS = [
  { event: "trust_score_changed", desc: "Fired when a user's trust score changes by ≥10 points", schema: '{ "user_id": "string", "old_score": 85, "new_score": 62, "risk_level": "Medium" }' },
  { event: "session_terminated", desc: "Fired when a session is auto-terminated for low trust", schema: '{ "user_id": "string", "session_id": "string", "trust_score": 22, "reason": "critical_risk" }' },
  { event: "anomaly_detected", desc: "Fired when ML model flags anomalous behavior", schema: '{ "user_id": "string", "anomaly_type": "isolation_forest", "confidence": 0.94 }' },
  { event: "mfa_triggered", desc: "Fired when step-up MFA is triggered by medium risk", schema: '{ "user_id": "string", "trigger_reason": "trust_score_medium", "mfa_type": "totp" }' },
];

export default function Developers() {
  const [activeLang, setActiveLang] = useState("Python");
  const [activeSection, setActiveSection] = useState("sdks");
  const [saml, setSaml] = useState(null);
  const [scim, setScim] = useState(null);

  useEffect(() => {
    async function load() {
      try {
        const [s, sc] = await Promise.all([
          getSAMLMetadata().catch(() => null),
          getSCIMStatus().catch(() => null),
        ]);
        setSaml(s); setScim(sc);
      } catch (_) {}
    }
    load();
  }, []);

  const SECTIONS = [
    { id: "sdks", label: "SDKs", icon: "📦" },
    { id: "api", label: "API Reference", icon: "📡" },
    { id: "webhooks", label: "Webhook Events", icon: "🔗" },
    { id: "saml", label: "SAML / SCIM", icon: "🔐" },
  ];

  return (
    <div className="developers-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Developer Hub</h1>
          <p className="page-subtitle">SDKs, API reference, and integration guides for TrustGuard AI.</p>
        </div>
      </div>

      {/* Section tabs */}
      <div className="dev-tabs">
        {SECTIONS.map(s => (
          <button key={s.id}
            className={`dev-tab ${activeSection === s.id ? "dev-tab--active" : ""}`}
            onClick={() => setActiveSection(s.id)}
          >
            <span>{s.icon}</span> {s.label}
          </button>
        ))}
      </div>

      {/* SDKs */}
      {activeSection === "sdks" && (
        <div className="dev-section">
          <h2 className="dev-section-title">SDK Integration</h2>
          <p className="dev-section-sub">Plug-and-play code for your stack. Each SDK handles OAuth flow, token management, and continuous trust monitoring.</p>

          <div className="lang-tabs">
            {Object.keys(SDK_SNIPPETS).map(l => (
              <button key={l}
                className={`lang-tab ${activeLang === l ? "lang-tab--active" : ""}`}
                onClick={() => setActiveLang(l)}
              >
                {l}
              </button>
            ))}
          </div>
          <div className="code-block-wrapper">
            <pre className="code-block"><code>{SDK_SNIPPETS[activeLang]}</code></pre>
          </div>

          <div className="dev-sdk-cards">
            {[
              { lang: "Python", pkg: "pip install trustguard-sdk", icon: "🐍", version: "1.2.0" },
              { lang: "Node.js", pkg: "npm install @trustguard/sdk", icon: "🟢", version: "1.1.4" },
              { lang: "Java", pkg: "ai.trustguard:sdk:1.0.0", icon: "☕", version: "1.0.0" },
              { lang: "Go", pkg: "go get github.com/trustguard-ai/sdk-go", icon: "🔵", version: "0.9.0" },
            ].map(s => (
              <div className="dev-sdk-card" key={s.lang}>
                <div className="dev-sdk-icon">{s.icon}</div>
                <h4 className="dev-sdk-name">{s.lang} SDK</h4>
                <code className="dev-sdk-pkg">{s.pkg}</code>
                <span className="dev-sdk-version">v{s.version}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* API Reference */}
      {activeSection === "api" && (
        <div className="dev-section">
          <h2 className="dev-section-title">API Reference</h2>
          <p className="dev-section-sub">All available REST API endpoints. Base URL: <code>https://auth.trustguard.ai</code></p>

          {["OAuth 2.0", "Risk Engine", "MFA", "Enterprise"].map(cat => (
            <div className="dev-api-category" key={cat}>
              <h3 className="dev-api-cat-title">{cat}</h3>
              <div className="dev-api-list">
                {API_ENDPOINTS.filter(e => e.category === cat).map(ep => (
                  <div className="dev-api-row" key={ep.path}>
                    <span className={`dev-api-method dev-api-method--${ep.method.toLowerCase()}`}>
                      {ep.method}
                    </span>
                    <code className="dev-api-path">{ep.path}</code>
                    <span className="dev-api-desc">{ep.desc}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Webhook Events */}
      {activeSection === "webhooks" && (
        <div className="dev-section">
          <h2 className="dev-section-title">Webhook Event Reference</h2>
          <p className="dev-section-sub">Events dispatched to your configured webhook endpoints.</p>

          <div className="dev-webhook-list">
            {WEBHOOK_EVENTS.map(ev => (
              <div className="dev-webhook-card" key={ev.event}>
                <div className="dev-webhook-header">
                  <code className="dev-webhook-name">{ev.event}</code>
                </div>
                <p className="dev-webhook-desc">{ev.desc}</p>
                <div className="dev-webhook-schema">
                  <span className="dev-schema-label">Payload Schema</span>
                  <pre className="dev-schema-code">{ev.schema}</pre>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* SAML / SCIM */}
      {activeSection === "saml" && (
        <div className="dev-section">
          <h2 className="dev-section-title">Enterprise Identity Protocols</h2>
          <p className="dev-section-sub">Configure SAML 2.0 SSO and SCIM 2.0 directory sync for your organisation.</p>

          {/* SAML */}
          <div className="sec-section">
            <div className="sec-section-header">
              <div className="sec-section-icon">🔐</div>
              <div>
                <h3 className="sec-section-title">SAML 2.0 Service Provider</h3>
                <p className="sec-section-sub">Single Sign-On for enterprise identity providers.</p>
              </div>
              <span className="defense-status" style={{ color: "#00e5a0" }}>● {saml?.status || "ready"}</span>
            </div>
            {saml && (
              <div className="dev-saml-details">
                {[
                  { label: "Entity ID", value: saml.entity_id },
                  { label: "ACS URL", value: saml.endpoints?.acs_url },
                  { label: "SLO URL", value: saml.endpoints?.slo_url },
                  { label: "Metadata URL", value: saml.endpoints?.metadata_url },
                  { label: "Signing Algorithm", value: saml.signing_algorithm },
                ].map(r => (
                  <div className="dev-config-row" key={r.label}>
                    <span className="app-label">{r.label}</span>
                    <code className="app-cred-code" style={{ fontSize: "0.78rem" }}>{r.value}</code>
                  </div>
                ))}
                <div className="dev-config-row">
                  <span className="app-label">Supported Bindings</span>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    {saml.supported_bindings?.map(b => (
                      <span className="scope-pill" key={b}>{b.split(":").pop()}</span>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* SCIM */}
          <div className="sec-section" style={{ marginTop: 20 }}>
            <div className="sec-section-header">
              <div className="sec-section-icon">📁</div>
              <div>
                <h3 className="sec-section-title">SCIM 2.0 Directory Sync</h3>
                <p className="sec-section-sub">Automated user provisioning and deprovisioning.</p>
              </div>
              <span className="defense-status" style={{ color: "#00e5a0" }}>● {scim?.status || "ready"}</span>
            </div>
            {scim && (
              <div className="dev-saml-details">
                {[
                  { label: "Base URL", value: scim.base_url },
                  { label: "Users Endpoint", value: scim.endpoints?.users },
                  { label: "Groups Endpoint", value: scim.endpoints?.groups },
                  { label: "Authentication", value: scim.authentication },
                  { label: "Sync Frequency", value: scim.sync_stats?.sync_frequency },
                ].map(r => (
                  <div className="dev-config-row" key={r.label}>
                    <span className="app-label">{r.label}</span>
                    <code className="app-cred-code" style={{ fontSize: "0.78rem" }}>{r.value}</code>
                  </div>
                ))}
                <div className="dev-config-row">
                  <span className="app-label">Supported Operations</span>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                    {scim.supported_operations?.map(op => (
                      <span className="scope-pill" key={op}>{op}</span>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
