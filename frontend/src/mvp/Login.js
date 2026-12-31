// mvp/Login.js — MVP login + register screen.

import { passkeyLogin } from "../services/passkey";
import { resendVerification } from "../services/verify";
import { listProviders, startUrl, completeSso } from "../services/sso";
import PasswordInput from "./PasswordInput";
import React, { useState, useEffect, useRef } from "react";
import { login, register, getUserProfile, submitBiometrics, verifyLoginCode } from "../services/api";
import { createBiometricsCollector } from "./biometrics";

function Shield() {
  return (
    <svg viewBox="0 0 40 40" fill="none">
      <path d="M20 2L4 9v11c0 9.4 6.8 18.2 16 20.4C29.2 38.2 36 29.4 36 20V9L20 2z" fill="url(#sg)" />
      <path d="M14 20l4 4 8-8" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <defs>
        <linearGradient id="sg" x1="4" y1="2" x2="36" y2="40">
          <stop offset="0%" stopColor="#00e5a0" />
          <stop offset="100%" stopColor="#00b4d8" />
        </linearGradient>
      </defs>
    </svg>
  );
}

export default function Login({ onSuccess, onBack, initialMode = "login" }) {
  const [mode, setMode]         = useState(initialMode); // login | register
  const [username, setUsername] = useState("");
  const [email, setEmail]       = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading]   = useState(false);
  const [error, setError]       = useState("");
  const [notice, setNotice]     = useState("");
  const [pending, setPending]   = useState(""); // token waiting for a code
  const [code, setCode]         = useState("");
  const bio = useRef(createBiometricsCollector());
  const [methods, setMethods] = useState([]);   // second steps this account has

  async function handlePasskey() {
    setError("");
    if (!username.trim()) { setError("Type your username first, then use your passkey."); return; }
    setLoading(true);
    try {
      const assessment = await passkeyLogin(username.trim());
      let profile = {};
      try { profile = await getUserProfile(); } catch (_) {}
      onSuccess({ ...assessment, ...profile });
    } catch (err) {
      setError(err.message || "Passkey sign-in failed.");
    } finally {
      setLoading(false);
    }
  }

  async function askSecondStep(assessment) {
    setPending(assessment.access_token);
    setUsername(assessment.username);
    const ways = assessment.mfa_methods || [];
    setMethods(ways);
    if (ways.includes("passkey")) {
      setNotice(ways.includes("totp") ? "Use your passkey, or enter your authenticator code."
                                      : "Use your passkey to finish signing in.");
    } else {
      setNotice(ways.includes("totp") ? "Enter your authenticator code. A backup code also works."
                                      : "Enter the code we emailed you.");
    }
    if (ways.includes("passkey")) {                 // ask for it straight away
      try {
        const done = await passkeyLogin(assessment.username);
        let profile = {};
        try { profile = await getUserProfile(); } catch (_) {}
        onSuccess({ ...done, ...profile });
      } catch (err) { setError(err.message); }
    }
  }

  const [providers, setProviders] = useState([]);
  useEffect(() => {
    listProviders().then(setProviders);
    const query = new URLSearchParams(window.location.search);
    const ticket = query.get("sso");
    if (query.get("sso_error")) setError(query.get("sso_error"));
    if (ticket || query.get("sso_error")) window.history.replaceState({}, "", "/");
    if (!ticket) return;
    (async () => {
      try {
        const assessment = await completeSso(ticket);
        if (assessment.mfa_pending) { await askSecondStep(assessment); return; }
        let profile = {};
        try { profile = await getUserProfile(); } catch (_) {}
        onSuccess({ ...assessment, ...profile });
      } catch (err) { setError(err.message); }
    })();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function resendLink() {
    try {
      const reply = await resendVerification(username, password);
      setError(""); setNotice(reply.message);
    } catch (err) { setError(err.message); }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError(""); setNotice(""); setLoading(true);
    try {
      if (mode === "register") {
        await register(username, email, password);
        setNotice("Account created. If email verification is enabled, verify before logging in.");
        setMode("login");
      } else {
        let assessment;
        if (pending) {
          assessment = await verifyLoginCode(pending, code);
        } else {
          assessment = await login(username, password);
          if (assessment.mfa_pending) { await askSecondStep(assessment); return; }
        }
        // Submit behavioral biometrics captured during the login (best-effort).
        if (bio.current.hasData()) {
          submitBiometrics(bio.current.payload()).catch(() => {});
        }
        // Fetch role/profile so the shell can gate the admin views.
        let profile = {};
        try { profile = await getUserProfile(); } catch (_) {}
        onSuccess({ ...assessment, ...profile });
      }
    } catch (err) {
      setError(err.message || "Request failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mvp-root mvp-login">
      <div className="brand">
        <Shield />
        <h1>TrustGuard <span>AI</span></h1>
        <p>Zero Trust Identity · MVP</p>
      </div>

      <div className="login-card">
        <h2>{mode === "login" ? "Secure Sign-In" : "Create Account"}</h2>
        <p className="sub">Identity is validated continuously — not just at login.</p>

        <form onSubmit={handleSubmit}
              onKeyDown={e => bio.current.onKeyDown(e)}
              onKeyUp={e => bio.current.onKeyUp(e)}
              onMouseMove={e => bio.current.onMouseMove(e)}
              onClick={() => bio.current.onClick()}>
          <div className="fld">
            <label>{mode === "login" ? "Username or Email" : "Username"}</label>
            <input value={username} onChange={e => setUsername(e.target.value)}
                   placeholder="admin" required autoComplete="username" />
          </div>

          {mode === "register" && (
            <div className="fld">
              <label>Email</label>
              <input type="email" value={email} onChange={e => setEmail(e.target.value)}
                     placeholder="you@company.com" required autoComplete="email" />
            </div>
          )}

          <div className="fld">
            <label>Password</label>
            <PasswordInput value={password} onChange={e => setPassword(e.target.value)}
                   placeholder="••••••••" required
                   autoComplete={mode === "login" ? "current-password" : "new-password"} />
          </div>

          {mode === "login" && !pending && (
            <p className="login-hint"><a href="/forgot-password">Forgot password?</a></p>
          )}

          {pending && (
            <div className="fld">
              <label>Verification code</label>
              <input value={code} onChange={e => setCode(e.target.value)}
                     maxLength={9} required autoComplete="one-time-code" />
            </div>
          )}

          {error  && <div className="mvp-error">{error}</div>}
          {error.startsWith("Email not verified") && (
            <button type="button" className="admin-btn admin-btn--ghost" onClick={resendLink}>
              Send the verification link again
            </button>
          )}
          {notice && <div className="mvp-banner mvp-banner--mfa">{notice}</div>}

          <button className="btn-primary" disabled={loading}>
            {loading ? "Please wait…" : pending ? "Verify →" : mode === "login" ? "Sign In →" : "Create Account →"}
          </button>
          {mode === "login" && !pending && providers.map(name => (
            <a key={name} className="admin-btn admin-btn--ghost" href={startUrl(name)}
               style={{ display: "block", textAlign: "center", marginTop: 10, textDecoration: "none" }}>
              Sign in with {name === "google" ? "Google" : "Microsoft"}
            </a>
          ))}

          {mode === "login" && (!pending || methods.includes("passkey")) && (
            <button type="button" className="admin-btn admin-btn--ghost" disabled={loading}
                    onClick={handlePasskey} style={{ width: "100%", marginTop: 10 }}>
              Sign in with a passkey
            </button>
          )}
        </form>

        <div className="login-toggle">
          {mode === "login" ? (
            <>No account? <button className="link-btn" onClick={() => { setMode("register"); setError(""); }}>Register</button></>
          ) : (
            <>Have an account? <button className="link-btn" onClick={() => { setMode("login"); setError(""); }}>Sign in</button></>
          )}
        </div>

        {mode === "login" && process.env.REACT_APP_SHOW_DEMO === "true" && (
          <p className="login-hint">
            Demo accounts (password <strong>password123</strong>):<br />
            <strong>admin</strong> · <strong>analyst</strong> · <strong>employee</strong>
          </p>
        )}

        {onBack && (
          <p className="login-hint"><button className="link-btn" onClick={onBack}>← Back to home</button></p>
        )}
      </div>
    </div>
  );
}
