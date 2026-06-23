// pages/onboarding.js — Multi-step onboarding wizard for new users.

import React, { useState } from "react";
import { register, createOrg, verifyEmail } from "../services/api";

const STEPS = [
  { id: "signup", title: "Create Account", icon: "👤" },
  { id: "verify", title: "Verify Email", icon: "📧" },
  { id: "org", title: "Create Organization", icon: "🏢" },
  { id: "done", title: "Ready!", icon: "🚀" },
];

export default function Onboarding({ onComplete }) {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({ username: "", email: "", password: "", orgName: "", orgSlug: "" });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function update(field, value) {
    setForm(prev => ({ ...prev, [field]: value }));
    setError("");
  }

  // Step 1: Sign Up
  async function handleSignup(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await register(form.username, form.email, form.password);
      setStep(1);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  // Step 2: Verify Email (manual advance)
  function handleVerified() {
    setStep(2);
  }

  // Step 3: Create Organization
  async function handleCreateOrg(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await createOrg({ name: form.orgName, slug: form.orgSlug || undefined });
      setStep(3);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="onboarding-page">
      <div className="onboarding-container">
        {/* Progress Bar */}
        <div className="onboarding-progress">
          {STEPS.map((s, i) => (
            <div key={s.id} className={`onboarding-step ${i <= step ? "onboarding-step--active" : ""}`}>
              <div className="onboarding-step-icon">{i < step ? "✓" : s.icon}</div>
              <span className="onboarding-step-label">{s.title}</span>
            </div>
          ))}
        </div>

        <div className="onboarding-card">
          {/* Step 1: Sign Up */}
          {step === 0 && (
            <form onSubmit={handleSignup}>
              <h2 className="onboarding-title">Create your account</h2>
              <p className="onboarding-sub">Join TrustGuard AI and start protecting your applications.</p>

              {error && <div className="login-error">{error}</div>}

              <div className="login-form">
                <div className="field-group">
                  <label className="field-label">Username</label>
                  <input
                    className="field-input" type="text" required
                    value={form.username} onChange={e => update("username", e.target.value)}
                    placeholder="johndoe"
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Email</label>
                  <input
                    className="field-input" type="email" required
                    value={form.email} onChange={e => update("email", e.target.value)}
                    placeholder="john@company.com"
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Password</label>
                  <input
                    className="field-input" type="password" required minLength={8}
                    value={form.password} onChange={e => update("password", e.target.value)}
                    placeholder="Minimum 8 characters"
                  />
                </div>
                <button className="btn btn--primary btn--full btn--lg" disabled={loading}>
                  {loading ? <><span className="spinner" /> Creating…</> : "Create Account →"}
                </button>
              </div>
            </form>
          )}

          {/* Step 2: Verify Email */}
          {step === 1 && (
            <div className="onboarding-verify">
              <div className="onboarding-verify-icon">📧</div>
              <h2 className="onboarding-title">Check your inbox</h2>
              <p className="onboarding-sub">
                We've sent a verification email to <strong>{form.email}</strong>.
                Click the link in the email to verify your account.
              </p>
              <div className="onboarding-verify-tip">
                <p>Didn't receive the email? Check your spam folder or click below to resend.</p>
              </div>
              <button className="btn btn--primary btn--full btn--lg" onClick={handleVerified}>
                I've verified my email →
              </button>
              <button className="btn btn--ghost btn--full" style={{ marginTop: 12 }}>
                Resend Verification Email
              </button>
            </div>
          )}

          {/* Step 3: Create Organization */}
          {step === 2 && (
            <form onSubmit={handleCreateOrg}>
              <h2 className="onboarding-title">Create your organization</h2>
              <p className="onboarding-sub">
                Organizations are your billing and team management unit.
              </p>

              {error && <div className="login-error">{error}</div>}

              <div className="login-form">
                <div className="field-group">
                  <label className="field-label">Organization Name</label>
                  <input
                    className="field-input" type="text" required
                    value={form.orgName} onChange={e => update("orgName", e.target.value)}
                    placeholder="Acme Corporation"
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Slug (URL-friendly)</label>
                  <input
                    className="field-input" type="text"
                    value={form.orgSlug} onChange={e => update("orgSlug", e.target.value)}
                    placeholder="acme-corp (auto-generated if blank)"
                  />
                </div>
                <button className="btn btn--primary btn--full btn--lg" disabled={loading}>
                  {loading ? <><span className="spinner" /> Creating…</> : "Create Organization →"}
                </button>
                <button type="button" className="btn btn--ghost btn--full" onClick={() => setStep(3)}>
                  Skip for now
                </button>
              </div>
            </form>
          )}

          {/* Step 4: Done */}
          {step === 3 && (
            <div className="onboarding-done">
              <div className="onboarding-done-icon">🚀</div>
              <h2 className="onboarding-title">You're all set!</h2>
              <p className="onboarding-sub">
                Your account is ready. Log in to access your TrustGuard AI dashboard.
              </p>
              <button
                className="btn btn--primary btn--full btn--lg"
                onClick={() => onComplete && onComplete()}
              >
                Go to Dashboard →
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
