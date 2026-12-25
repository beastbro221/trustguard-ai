// pages/security.js — Security Settings: MFA enrollment, device trust, active defense status.

import React, { useState, useEffect } from "react";
import { enrollMFA, verifyMFA, getMFAStatus, disableMFA } from "../services/api";

export default function Security() {
  const [mfa, setMfa] = useState(null);
  const [qrData, setQrData] = useState(null);
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => { loadMFA(); }, []);

  async function loadMFA() {
    try { setMfa(await getMFAStatus()); } catch (_) {}
    setLoading(false);
  }

  async function handleEnroll() {
    setErr(""); setMsg("");
    try {
      const data = await enrollMFA();
      setQrData(data.provisioning_uri);
      setMsg("Scan QR with your authenticator app, then enter the code below.");
      loadMFA();
    } catch (e) { setErr(e.message); }
  }

  async function handleVerify() {
    setErr(""); setMsg("");
    try {
      await verifyMFA(code);
      setMsg("✓ MFA verified and enabled!");
      setQrData(null); setCode("");
      loadMFA();
    } catch (e) { setErr(e.message); }
  }

  async function handleDisable() {
    const confirmCode = window.prompt("Enter your current TOTP code to confirm:");
    if (!confirmCode) return;
    try { await disableMFA(confirmCode.trim()); setMsg("MFA disabled."); loadMFA(); } catch (e) { setErr(e.message); }
  }

  if (loading) return <div className="page-loading">Loading security settings…</div>;

  return (
    <div className="security-page">
      <div className="page-header">
        <h1 className="page-title">Security Settings</h1>
        <p className="page-subtitle">Manage MFA, device trust, and active defense controls.</p>
      </div>

      {/* MFA Section */}
      <div className="sec-section">
        <div className="sec-section-header">
          <div className="sec-section-icon">🔐</div>
          <div>
            <h2 className="sec-section-title">Multi-Factor Authentication</h2>
            <p className="sec-section-sub">Add TOTP-based step-up authentication for enhanced security.</p>
          </div>
          <div className="sec-status" style={{ color: mfa?.verified ? "#00e5a0" : "#f5a623" }}>
            {mfa?.verified ? "● Enabled" : "● Not Enabled"}
          </div>
        </div>

        {!mfa?.verified && !qrData && (
          <button className="btn btn--primary" onClick={handleEnroll}>Enable MFA →</button>
        )}

        {qrData && (
          <div className="mfa-enroll">
            <div className="mfa-qr-section">
              <div className="mfa-qr-placeholder">
                <div className="mfa-qr-icon">📱</div>
                <p className="mfa-qr-text">Scan with Authenticator</p>
                <code className="mfa-uri">{qrData}</code>
              </div>
              <div className="mfa-verify-form">
                <label className="field-label">Verification Code</label>
                <input className="field-input" value={code} onChange={e => setCode(e.target.value)}
                  placeholder="000000" maxLength={6} style={{ fontFamily: "var(--font-mono)", fontSize: "1.5rem", textAlign: "center", letterSpacing: "0.3em" }} />
                <button className="btn btn--primary btn--full" onClick={handleVerify} style={{ marginTop: 12 }}>
                  Verify & Enable
                </button>
              </div>
            </div>
          </div>
        )}

        {mfa?.verified && (
          <div className="mfa-enabled-info">
            <div className="mfa-info-grid">
              <div className="mfa-info-item">
                <span className="app-label">Status</span>
                <span className="mfa-status-on">✓ Active</span>
              </div>
              <div className="mfa-info-item">
                <span className="app-label">Enrolled</span>
                <span className="app-value">{mfa.enrolled_at ? new Date(mfa.enrolled_at).toLocaleDateString() : "—"}</span>
              </div>
              <div className="mfa-info-item">
                <span className="app-label">Last Used</span>
                <span className="app-value">{mfa.last_used ? new Date(mfa.last_used).toLocaleString() : "Never"}</span>
              </div>
            </div>
            <button className="btn btn--danger" onClick={handleDisable} style={{ marginTop: 16 }}>Disable MFA</button>
          </div>
        )}

        {msg && <div className="sec-msg sec-msg--ok">{msg}</div>}
        {err && <div className="sec-msg sec-msg--err">{err}</div>}
      </div>

      {/* Active Defense Status */}
      <div className="sec-section">
        <div className="sec-section-header">
          <div className="sec-section-icon">🛡️</div>
          <div>
            <h2 className="sec-section-title">Active Defense Status</h2>
            <p className="sec-section-sub">Real-time automated threat response capabilities.</p>
          </div>
        </div>
        <div className="defense-grid">
          {[
            { label: "Rate Limiting", desc: "Progressive request throttling", status: "Active", color: "#00e5a0", icon: "⚡" },
            { label: "Tarpitting", desc: "Artificial delay on suspicious IPs", status: "Active", color: "#00e5a0", icon: "🐌" },
            { label: "Step-Up MFA", desc: "Auto-trigger on medium risk", status: mfa?.verified ? "Armed" : "Unarmed", color: mfa?.verified ? "#00e5a0" : "#f5a623", icon: "🔑" },
            { label: "Session Kill", desc: "Auto-terminate critical risk", status: "Active", color: "#00e5a0", icon: "💀" },
            { label: "Geo-Velocity", desc: "Impossible travel detection", status: "Active", color: "#00e5a0", icon: "🌍" },
            { label: "Threat Intel", desc: "IP blocklist matching", status: "Active", color: "#00e5a0", icon: "🔍" },
          ].map(d => (
            <div className="defense-card" key={d.label}>
              <div className="defense-icon">{d.icon}</div>
              <div className="defense-info">
                <h4 className="defense-name">{d.label}</h4>
                <p className="defense-desc">{d.desc}</p>
              </div>
              <span className="defense-status" style={{ color: d.color }}>● {d.status}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Risk Scoring Weights */}
      <div className="sec-section">
        <div className="sec-section-header">
          <div className="sec-section-icon">⚖️</div>
          <div>
            <h2 className="sec-section-title">Trust Score Penalties</h2>
            <p className="sec-section-sub">Weighted factors that reduce the trust score.</p>
          </div>
        </div>
        <div className="penalty-list">
          {[
            { factor: "Headless Browser", penalty: -40, severity: "critical" },
            { factor: "Threat Intel Match", penalty: -35, severity: "critical" },
            { factor: "Impossible Travel", penalty: -30, severity: "critical" },
            { factor: "Anomaly Detected", penalty: -25, severity: "high" },
            { factor: "Geo-Velocity Risk", penalty: -20, severity: "high" },
            { factor: "Suspicious Action", penalty: -15, severity: "medium" },
            { factor: "Biometric Mismatch", penalty: -15, severity: "medium" },
            { factor: "Keystroke Cadence Anomaly", penalty: -12, severity: "medium" },
            { factor: "New Device", penalty: -10, severity: "low" },
            { factor: "VPN/Proxy/Tor", penalty: -10, severity: "low" },
            { factor: "Failed Attempt", penalty: -5, severity: "low" },
          ].map(p => (
            <div className="penalty-row" key={p.factor}>
              <span className="penalty-factor">{p.factor}</span>
              <span className={`penalty-sev penalty-sev--${p.severity}`}>{p.severity}</span>
              <span className="penalty-value">{p.penalty}</span>
              <div className="penalty-bar">
                <div className="penalty-fill" style={{ width: `${Math.abs(p.penalty) * 2.5}%`, background: p.severity === "critical" ? "#ff2d55" : p.severity === "high" ? "#ff6b35" : p.severity === "medium" ? "#f5a623" : "#00b4d8" }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Quantum-Ready Cryptography */}
      <div className="sec-section">
        <div className="sec-section-header">
          <div className="sec-section-icon">⚛️</div>
          <div>
            <h2 className="sec-section-title">Quantum-Ready Cryptography</h2>
            <p className="sec-section-sub">Post-quantum algorithm migration status — modular crypto architecture.</p>
          </div>
          <div className="sec-status" style={{ color: "#00e5a0" }}>
            ● Architecture Ready
          </div>
        </div>
        <div className="defense-grid">
          {[
            { label: "ML-KEM (Kyber)", desc: "Lattice-based key encapsulation for TLS", status: "Ready", pct: 100, standard: "FIPS 203" },
            { label: "ML-DSA (Dilithium)", desc: "Lattice signatures for JWT tokens", status: "Ready", pct: 100, standard: "FIPS 204" },
            { label: "SLH-DSA (SPHINCS+)", desc: "Hash-based signatures for certificates", status: "Available", pct: 75, standard: "FIPS 205" },
            { label: "FN-DSA (FALCON)", desc: "Compact lattice sigs for IoT", status: "Planned", pct: 30, standard: "Draft" },
          ].map(a => (
            <div className="defense-card" key={a.label}>
              <div className="defense-info" style={{ flex: 1 }}>
                <h4 className="defense-name">{a.label}</h4>
                <p className="defense-desc">{a.desc}</p>
                <div className="posture-bar" style={{ marginTop: 8 }}>
                  <div className="posture-fill" style={{ width: `${a.pct}%`, background: a.pct === 100 ? "#00e5a0" : a.pct >= 50 ? "#f5a623" : "#ff6b35" }} />
                </div>
              </div>
              <div style={{ textAlign: "right" }}>
                <span className="defense-status" style={{ color: a.status === "Ready" ? "#00e5a0" : a.status === "Available" ? "#f5a623" : "#ff6b35" }}>● {a.status}</span>
                <div style={{ fontSize: "0.68rem", color: "var(--text-muted)", marginTop: 4 }}>{a.standard}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Enterprise Identity Protocols */}
      <div className="sec-section">
        <div className="sec-section-header">
          <div className="sec-section-icon">🏢</div>
          <div>
            <h2 className="sec-section-title">Enterprise Identity Protocols</h2>
            <p className="sec-section-sub">SAML 2.0, OIDC, and SCIM directory sync for enterprise IdP integration.</p>
          </div>
        </div>
        <div className="defense-grid">
          {[
            { label: "SAML 2.0", desc: "SSO via Security Assertion Markup Language", status: "Ready", icon: "🔐" },
            { label: "OpenID Connect", desc: "OAuth 2.0 identity layer for modern apps", status: "Active", icon: "🆔" },
            { label: "SCIM 2.0", desc: "Automated user provisioning & deprovisioning", status: "Ready", icon: "📁" },
            { label: "PBAC/ABAC Engine", desc: "Policy & attribute-based access control", status: "Active", icon: "⚖️" },
          ].map(d => (
            <div className="defense-card" key={d.label}>
              <div className="defense-icon">{d.icon}</div>
              <div className="defense-info">
                <h4 className="defense-name">{d.label}</h4>
                <p className="defense-desc">{d.desc}</p>
              </div>
              <span className="defense-status" style={{ color: d.status === "Active" ? "#00e5a0" : "#00b4d8" }}>● {d.status}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
