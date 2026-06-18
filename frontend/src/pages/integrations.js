// pages/integrations.js — Integrations Hub: webhooks, SIEM, EDR, event streaming.

import React, { useState, useEffect, useCallback } from "react";
import { listWebhooks, createWebhook, deleteWebhook, testWebhook } from "../services/api";

const SIEM_CONNECTORS = [
  { id: "splunk", name: "Splunk SIEM", icon: "📊", desc: "Forward events to Splunk via HEC", status: "available" },
  { id: "qradar", name: "IBM QRadar", icon: "🔷", desc: "LEEF/CEF event forwarding", status: "available" },
  { id: "sentinel", name: "Azure Sentinel", icon: "☁️", desc: "Microsoft Sentinel workspace integration", status: "available" },
  { id: "elastic", name: "Elastic SIEM", icon: "🔍", desc: "Elasticsearch event indexing", status: "available" },
];

const EDR_CONNECTORS = [
  { id: "crowdstrike", name: "CrowdStrike Falcon", icon: "🦅", desc: "Endpoint detection & response", status: "available" },
  { id: "paloalto", name: "Palo Alto Cortex XDR", icon: "🛡️", desc: "Extended detection & response", status: "available" },
  { id: "sentinelone", name: "SentinelOne", icon: "🤖", desc: "Autonomous endpoint protection", status: "available" },
];

const EVENT_TYPES = [
  { id: "trust_score_changed", label: "Trust Score Changed", desc: "When a user's trust score changes significantly" },
  { id: "session_terminated", label: "Session Terminated", desc: "When a session is automatically killed" },
  { id: "anomaly_detected", label: "Anomaly Detected", desc: "When the ML model flags anomalous behavior" },
  { id: "mfa_triggered", label: "MFA Triggered", desc: "When step-up MFA is required" },
];

export default function Integrations() {
  const [webhooks, setWebhooks] = useState([]);
  const [showAdd, setShowAdd] = useState(false);
  const [url, setUrl] = useState("");
  const [events, setEvents] = useState(["trust_score_changed", "session_terminated"]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [secret, setSecret] = useState(null);
  const [testing, setTesting] = useState(null);

  const load = useCallback(async () => {
    try { setWebhooks(await listWebhooks()); } catch (_) {}
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  async function handleCreate(e) {
    e.preventDefault();
    try {
      const data = await createWebhook({ url, event_types: events.join(",") });
      setSecret(data.secret);
      setShowAdd(false); setUrl(""); load();
    } catch (e) { setMsg(e.message); }
  }

  async function handleDelete(id) {
    if (!window.confirm("Delete this webhook?")) return;
    try { await deleteWebhook(id); load(); } catch (e) { setMsg(e.message); }
  }

  async function handleTest(id) {
    setTesting(id);
    try {
      const result = await testWebhook(id);
      setMsg(result.success ? "✓ Test event delivered!" : "✗ Delivery failed");
    } catch (e) { setMsg(e.message); }
    setTesting(null);
  }

  function toggleEvent(eid) {
    setEvents(prev => prev.includes(eid) ? prev.filter(e => e !== eid) : [...prev, eid]);
  }

  return (
    <div className="integrations-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Integrations Hub</h1>
          <p className="page-subtitle">Connect TrustGuard to your security stack with webhooks, SIEM, and EDR/XDR.</p>
        </div>
      </div>

      {/* Secret Reveal */}
      {secret && (
        <div className="modal-overlay" onClick={() => setSecret(null)}>
          <div className="modal-card modal-card--cred" onClick={e => e.stopPropagation()}>
            <div className="cred-header">
              <div className="cred-icon">🔑</div>
              <h2 className="cred-title">Webhook Created!</h2>
              <p className="cred-subtitle">Save the signing secret — it won't be shown again.</p>
            </div>
            <div className="cred-field">
              <label className="field-label">Signing Secret</label>
              <div className="cred-value-row">
                <code className="cred-value">{secret}</code>
              </div>
            </div>
            <button className="btn btn--primary btn--full" onClick={() => setSecret(null)} style={{ marginTop: 16 }}>I've saved it →</button>
          </div>
        </div>
      )}

      {/* Webhooks */}
      <div className="int-section">
        <div className="int-section-header">
          <div>
            <h2 className="int-section-title">🔗 Webhooks</h2>
            <p className="int-section-sub">Real-time HTTP notifications when trust events occur.</p>
          </div>
          <button className="btn btn--primary" onClick={() => setShowAdd(true)}>+ Add Webhook</button>
        </div>

        {showAdd && (
          <div className="modal-overlay" onClick={() => setShowAdd(false)}>
            <div className="modal-card" onClick={e => e.stopPropagation()}>
              <div className="modal-header"><h2 className="modal-title">New Webhook</h2><button className="modal-close" onClick={() => setShowAdd(false)}>✕</button></div>
              <form onSubmit={handleCreate} className="modal-form">
                <div className="field-group">
                  <label className="field-label">Endpoint URL</label>
                  <input className="field-input" value={url} onChange={e => setUrl(e.target.value)} placeholder="https://your-server.com/webhook" required />
                </div>
                <div className="field-group">
                  <label className="field-label">Event Types</label>
                  <div className="event-type-grid">
                    {EVENT_TYPES.map(et => (
                      <label className={`event-type-item ${events.includes(et.id) ? "event-type--active" : ""}`} key={et.id}>
                        <input type="checkbox" checked={events.includes(et.id)} onChange={() => toggleEvent(et.id)} style={{ display: "none" }} />
                        <span className="event-type-check">{events.includes(et.id) ? "✓" : "○"}</span>
                        <div>
                          <div className="event-type-label">{et.label}</div>
                          <div className="event-type-desc">{et.desc}</div>
                        </div>
                      </label>
                    ))}
                  </div>
                </div>
                <div className="modal-footer">
                  <button type="button" className="btn btn--ghost" onClick={() => setShowAdd(false)}>Cancel</button>
                  <button type="submit" className="btn btn--primary">Create Webhook →</button>
                </div>
              </form>
            </div>
          </div>
        )}

        {loading && <div className="page-loading">Loading…</div>}
        {!loading && webhooks.length === 0 && (
          <div className="int-empty">No webhooks configured. Add one to start receiving real-time events.</div>
        )}
        <div className="webhook-list">
          {webhooks.map(wh => (
            <div className="webhook-card" key={wh.id}>
              <div className="webhook-url-row">
                <code className="webhook-url">{wh.url}</code>
                <span className={`webhook-status ${wh.is_active ? "webhook-status--on" : "webhook-status--off"}`}>
                  {wh.is_active ? "● Active" : "● Inactive"}
                </span>
              </div>
              <div className="webhook-events">
                {(wh.event_types || []).map(et => <span className="scope-pill" key={et}>{et}</span>)}
              </div>
              <div className="webhook-footer">
                <span className="webhook-meta">
                  {wh.failure_count > 0 ? `⚠ ${wh.failure_count} failures` : "✓ Healthy"}
                  {wh.last_triggered ? ` · Last: ${new Date(wh.last_triggered).toLocaleString()}` : ""}
                </span>
                <div className="webhook-actions">
                  <button className={`btn btn--secondary ${testing === wh.id ? "btn--loading" : ""}`}
                    onClick={() => handleTest(wh.id)} disabled={testing === wh.id}>
                    {testing === wh.id ? "Testing…" : "🧪 Test"}
                  </button>
                  <button className="btn btn--danger" onClick={() => handleDelete(wh.id)}>Delete</button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* SIEM Connectors */}
      <div className="int-section">
        <h2 className="int-section-title">📡 SIEM Connectors</h2>
        <p className="int-section-sub">Push security events to your SIEM platform for centralized monitoring.</p>
        <div className="connector-grid">
          {SIEM_CONNECTORS.map(c => (
            <div className="connector-card" key={c.id}>
              <div className="connector-icon">{c.icon}</div>
              <h4 className="connector-name">{c.name}</h4>
              <p className="connector-desc">{c.desc}</p>
              <span className="connector-status">Available</span>
            </div>
          ))}
        </div>
      </div>

      {/* EDR/XDR Connectors */}
      <div className="int-section">
        <h2 className="int-section-title">🔒 EDR / XDR Connectors</h2>
        <p className="int-section-sub">Endpoint detection and extended response integrations.</p>
        <div className="connector-grid">
          {EDR_CONNECTORS.map(c => (
            <div className="connector-card" key={c.id}>
              <div className="connector-icon">{c.icon}</div>
              <h4 className="connector-name">{c.name}</h4>
              <p className="connector-desc">{c.desc}</p>
              <span className="connector-status">Available</span>
            </div>
          ))}
        </div>
      </div>

      {/* PAM Connectors */}
      <div className="int-section">
        <h2 className="int-section-title">🔑 PAM Connectors</h2>
        <p className="int-section-sub">Privileged Access Management integrations for securing critical accounts.</p>
        <div className="connector-grid">
          {[
            { id: "cyberark", name: "CyberArk", icon: "🏦", desc: "Privileged credential vault & session monitoring", status: "available" },
            { id: "beyondtrust", name: "BeyondTrust", icon: "🛡️", desc: "Privileged remote access & password management", status: "available" },
            { id: "hashicorp", name: "HashiCorp Vault", icon: "🔐", desc: "Secrets management & data encryption", status: "available" },
            { id: "delinea", name: "Delinea", icon: "🔓", desc: "Privileged access security & least privilege", status: "available" },
          ].map(c => (
            <div className="connector-card" key={c.id}>
              <div className="connector-icon">{c.icon}</div>
              <h4 className="connector-name">{c.name}</h4>
              <p className="connector-desc">{c.desc}</p>
              <span className="connector-status">Available</span>
            </div>
          ))}
        </div>
      </div>

      {/* IAM Connectors */}
      <div className="int-section">
        <h2 className="int-section-title">👤 IAM Connectors</h2>
        <p className="int-section-sub">Identity & Access Management integrations for enterprise SSO and directory sync.</p>
        <div className="connector-grid">
          {[
            { id: "okta", name: "Okta", icon: "🅾️", desc: "Enterprise SSO with SAML 2.0 & SCIM provisioning", status: "available" },
            { id: "azure_ad", name: "Azure AD / Entra ID", icon: "🔷", desc: "Microsoft identity platform with conditional access", status: "available" },
            { id: "ping", name: "Ping Identity", icon: "🏓", desc: "Intelligent identity platform with adaptive MFA", status: "available" },
            { id: "onelogin", name: "OneLogin", icon: "1️⃣", desc: "Unified access management with real-time sync", status: "available" },
          ].map(c => (
            <div className="connector-card" key={c.id}>
              <div className="connector-icon">{c.icon}</div>
              <h4 className="connector-name">{c.name}</h4>
              <p className="connector-desc">{c.desc}</p>
              <span className="connector-status">Available</span>
            </div>
          ))}
        </div>
      </div>

      {/* Multi-Cloud Deployment */}
      <div className="int-section">
        <h2 className="int-section-title">☁️ Multi-Cloud Deployment</h2>
        <p className="int-section-sub">Cloud-agnostic architecture ready for deployment across major providers.</p>
        <div className="connector-grid">
          {[
            { id: "aws", name: "Amazon Web Services", icon: "☁️", desc: "EKS, RDS, ElastiCache, MSK, CloudWatch", status: "ready", regions: "4 regions" },
            { id: "azure", name: "Microsoft Azure", icon: "🔷", desc: "AKS, Azure SQL, Redis Cache, Event Hubs", status: "ready", regions: "3 regions" },
            { id: "gcp", name: "Google Cloud Platform", icon: "🌐", desc: "GKE, Cloud SQL, Memorystore, Pub/Sub", status: "ready", regions: "3 regions" },
          ].map(c => (
            <div className="connector-card" key={c.id}>
              <div className="connector-icon">{c.icon}</div>
              <h4 className="connector-name">{c.name}</h4>
              <p className="connector-desc">{c.desc}</p>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 4 }}>
                <span className="connector-status" style={{ color: "#00e5a0" }}>● {c.status}</span>
                <span style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>{c.regions}</span>
              </div>
            </div>
          ))}
        </div>
        <div className="int-infra-row" style={{ marginTop: 16, display: "flex", gap: 12, flexWrap: "wrap" }}>
          {["Docker + Kubernetes", "Terraform + Pulumi", "Helm Charts", "GitHub Actions + ArgoCD", "Prometheus + Grafana"].map(t => (
            <span className="scope-pill" key={t}>✓ {t}</span>
          ))}
        </div>
      </div>

      {/* Event Streaming */}
      <div className="int-section">
        <h2 className="int-section-title">⚡ Event Streaming</h2>
        <p className="int-section-sub">High-availability encrypted telemetry infrastructure.</p>
        <div className="connector-grid">
          <div className="connector-card">
            <div className="connector-icon">📦</div>
            <h4 className="connector-name">Apache Kafka</h4>
            <p className="connector-desc">Publish all trust events to Kafka topics for real-time stream processing.</p>
            <span className="connector-status" style={{ color: "#00e5a0" }}>Architecture Ready</span>
          </div>
          <div className="connector-card">
            <div className="connector-icon">🌐</div>
            <h4 className="connector-name">WebSocket Feed</h4>
            <p className="connector-desc">Live WebSocket stream of trust score changes and anomaly alerts.</p>
            <span className="connector-status" style={{ color: "#00e5a0" }}>Architecture Ready</span>
          </div>
        </div>
      </div>

      {msg && <div className="sec-msg sec-msg--ok" style={{ marginTop: 16 }}>{msg}</div>}
    </div>
  );
}

