// components/Login.js — Login screen for TrustGuard AI.
// Handles form state, calls the API, surfaces errors, and passes the session
// object upward to App.js via onLoginSuccess().

import React, { useState } from "react";
import { login } from "../services/api";

export default function Login({ onSuccess: onLoginSuccess }) {
  const [username, setUsername]   = useState("");
  const [password, setPassword]   = useState("");
  const [loading, setLoading]     = useState(false);
  const [error, setError]         = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const session = await login(username, password);
      // Lift session data up — App.js will switch to Dashboard
      onLoginSuccess(session);
    } catch (err) {
      setError(err.message || "Login failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      {/* ── Branding ─────────────────────────────────────────────────────── */}
      <div className="login-brand">
        <div className="brand-icon">
          <svg viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M20 2L4 9v11c0 9.4 6.8 18.2 16 20.4C29.2 38.2 36 29.4 36 20V9L20 2z"
              fill="url(#shieldGrad)" />
            <path d="M14 20l4 4 8-8" stroke="#fff" strokeWidth="2.5"
              strokeLinecap="round" strokeLinejoin="round" />
            <defs>
              <linearGradient id="shieldGrad" x1="4" y1="2" x2="36" y2="40">
                <stop offset="0%" stopColor="#00e5a0" />
                <stop offset="100%" stopColor="#00b4d8" />
              </linearGradient>
            </defs>
          </svg>
        </div>
        <h1 className="brand-name">TrustGuard <span>AI</span></h1>
        <p className="brand-tagline">Zero Trust Identity Fabric</p>
      </div>

      {/* ── Login card ───────────────────────────────────────────────────── */}
      <div className="login-card">
        <h2 className="login-card-title">Secure Sign-In</h2>
        <p className="login-card-sub">
          Identity is validated continuously — not just at login.
        </p>

        <form onSubmit={handleSubmit} className="login-form">
          <div className="field-group">
            <label htmlFor="username" className="field-label">Username</label>
            <input
              id="username"
              type="text"
              className="field-input"
              placeholder="admin"
              value={username}
              onChange={e => setUsername(e.target.value)}
              required
              autoComplete="username"
            />
          </div>

          <div className="field-group">
            <label htmlFor="password" className="field-label">Password</label>
            <input
              id="password"
              type="password"
              className="field-input"
              placeholder="••••••••"
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
              autoComplete="current-password"
            />
          </div>

          {/* Error message */}
          {error && <div className="login-error">{error}</div>}

          <button
            type="submit"
            className={`btn btn--primary btn--full ${loading ? "btn--loading" : ""}`}
            disabled={loading}
          >
            {loading ? (
              <><span className="spinner" /> Authenticating…</>
            ) : (
              "Sign In →"
            )}
          </button>
        </form>

        {/* Demo hint */}
        <p className="login-hint">
          Demo credentials: <strong>admin</strong> / <strong>password123</strong>
        </p>
      </div>

      {/* ── Feature badges ───────────────────────────────────────────────── */}
      <div className="login-features">
        {["AI Anomaly Detection", "Dynamic Trust Score", "Continuous Validation"].map(f => (
          <span key={f} className="feature-chip">{f}</span>
        ))}
      </div>
    </div>
  );
}