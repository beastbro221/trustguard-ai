// mvp/TenantWizard.js — 5-step tenant creation / onboarding wizard.
//
// Step 1 Company Details → 2 Verify Domain → 3 Security Policies →
// 4 Invite Team → 5 Activate Workspace. Drives existing backend endpoints.

import PasswordInput from "./PasswordInput";
import React, { useState } from "react";
import {
  signup, getDomainChallenge, verifyDomain,
  updateTenantSettings, inviteOrgMember, getUserProfile,
} from "../services/api";

const STEP_LABELS = ["Company", "Verify Domain", "Security", "Invite Team", "Activate"];
const PLANS = [
  { id: "free", n: "Starter", p: "$0/mo" },
  { id: "pro", n: "Growth", p: "$99/mo" },
  { id: "enterprise", n: "Enterprise", p: "Custom" },
];

function Shield() {
  return (
    <svg viewBox="0 0 40 40" fill="none">
      <path d="M20 2L4 9v11c0 9.4 6.8 18.2 16 20.4C29.2 38.2 36 29.4 36 20V9L20 2z" fill="url(#wz)" />
      <path d="M14 20l4 4 8-8" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <defs><linearGradient id="wz" x1="4" y1="2" x2="36" y2="40">
        <stop offset="0%" stopColor="#00e5a0" /><stop offset="100%" stopColor="#00b4d8" /></linearGradient></defs>
    </svg>
  );
}

export default function TenantWizard({ onComplete, onBack }) {
  const [step, setStep]   = useState(1);
  const [error, setError] = useState("");
  const [busy, setBusy]   = useState(false);

  // step 1
  const [company, setCompany]   = useState("");
  const [domain, setDomain]     = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail]       = useState("");
  const [password, setPassword] = useState("");
  const [plan, setPlan]         = useState("free");
  const [tos, setTos]           = useState(false);

  // created context
  const [org, setOrg]       = useState(null);
  const [session, setSession] = useState(null);
  const [dns, setDns]       = useState(null);

  // step 3
  const [requireMfa, setRequireMfa] = useState(false);
  const [mfaThreshold, setMfaThreshold] = useState(75);
  const [blockThreshold, setBlockThreshold] = useState(50);

  // step 4
  const [invites, setInvites] = useState([{ email: "", role: "member" }]);

  async function doStep1(e) {
    e.preventDefault();
    if (!tos) { setError("Please accept the Terms of Service."); return; }
    setBusy(true); setError("");
    try {
      const res = await signup({ username, email, password, org_name: company, domain, plan, accept_tos: true });
      setOrg(res.organization);
      const profile = await getUserProfile().catch(() => ({}));
      setSession({ ...res, ...profile });
      const ch = await getDomainChallenge(res.organization.id).catch(() => null);
      setDns(ch?.dns_record || null);
      setStep(2);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function doVerifyDomain() {
    setBusy(true); setError("");
    try { await verifyDomain(org.id, domain); setStep(3); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function doPolicies() {
    setBusy(true); setError("");
    try {
      await updateTenantSettings(org.id, {
        require_mfa: requireMfa, mfa_threshold: mfaThreshold, block_threshold: blockThreshold,
      });
      setStep(4);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function doInvites() {
    setBusy(true); setError("");
    try {
      for (const inv of invites) {
        if (inv.email.trim()) await inviteOrgMember(org.id, inv.email.trim(), inv.role).catch(() => {});
      }
      setStep(5);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="mvp-root wiz-root">
      <div className="wiz-card">
        <div className="wiz-brand"><Shield /> TrustGuard <span>AI</span></div>
        <div className="wiz-steps">
          {STEP_LABELS.map((_, i) => (
            <div key={i} className={`s ${step > i + 1 ? "done" : step === i + 1 ? "active" : ""}`} />
          ))}
        </div>
        <div className="wiz-step-label">Step {Math.min(step, 5)} of 5 · {STEP_LABELS[Math.min(step, 5) - 1]}</div>

        {error && <div className="mvp-error" style={{ marginTop: 12 }}>{error}</div>}

        {/* Step 1 — Company details */}
        {step === 1 && (
          <form onSubmit={doStep1}>
            <h2 className="wiz-h">Create your workspace</h2>
            <p className="wiz-sub">Tell us about your company and create the admin account.</p>
            <div className="fld"><label>Company name</label>
              <input className="input-inline" style={{ width: "100%" }} value={company} onChange={e => setCompany(e.target.value)} placeholder="Acme Corp" required /></div>
            <div className="fld"><label>Company domain</label>
              <input className="input-inline" style={{ width: "100%" }} value={domain} onChange={e => setDomain(e.target.value)} placeholder="acme.com" /></div>
            <div className="fld"><label>Admin username</label>
              <input className="input-inline" style={{ width: "100%" }} value={username} onChange={e => setUsername(e.target.value)} placeholder="jane" required /></div>
            <div className="fld"><label>Admin email</label>
              <input className="input-inline" style={{ width: "100%" }} type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="jane@acme.com" required /></div>
            <div className="fld"><label>Password</label>
              <PasswordInput className="input-inline" style={{ width: "100%" }} value={password} onChange={e => setPassword(e.target.value)} placeholder="At least 8 characters" required /></div>
            <div className="fld"><label>Plan</label>
              <div className="wiz-plan-grid">
                {PLANS.map(pl => (
                  <div key={pl.id} className={`wiz-plan ${plan === pl.id ? "sel" : ""}`} onClick={() => setPlan(pl.id)}>
                    <div className="n">{pl.n}</div><div className="p">{pl.p}</div>
                  </div>
                ))}
              </div>
            </div>
            <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: "0.85rem", color: "#8ba5c5" }}>
              <input type="checkbox" checked={tos} onChange={e => setTos(e.target.checked)} /> I accept the Terms of Service
            </label>
            <div className="wiz-actions">
              <button type="button" className="admin-btn admin-btn--ghost" onClick={onBack}>← Cancel</button>
              <button type="submit" className="admin-btn" disabled={busy}>{busy ? "Creating…" : "Continue →"}</button>
            </div>
          </form>
        )}

        {/* Step 2 — Verify domain */}
        {step === 2 && (
          <div>
            <h2 className="wiz-h">Verify your domain</h2>
            <p className="wiz-sub">Add this DNS TXT record to prove you own <b>{domain || "your domain"}</b>.</p>
            {dns ? (
              <div className="wiz-dns">
                <div>Type: <b>{dns.type}</b></div>
                <div>Host: <b>{dns.host}</b></div>
                <div>Value: <b>{dns.value}</b></div>
              </div>
            ) : <p className="wiz-sub">No domain provided — you can verify later from Settings.</p>}
            <div className="wiz-actions">
              <button className="admin-btn admin-btn--ghost" onClick={() => setStep(3)}>Skip for now</button>
              <button className="admin-btn" disabled={busy || !domain} onClick={doVerifyDomain}>
                {busy ? "Verifying…" : "Verify & Continue →"}
              </button>
            </div>
          </div>
        )}

        {/* Step 3 — Security policies */}
        {step === 3 && (
          <div>
            <h2 className="wiz-h">Security policies</h2>
            <p className="wiz-sub">Set your workspace's baseline. You can change these anytime.</p>
            <div className="toggle-row">
              <div><div className="t-label">Require strict MFA</div><div className="t-desc">Block password-only logins workspace-wide.</div></div>
              <label className="switch"><input type="checkbox" checked={requireMfa} onChange={e => setRequireMfa(e.target.checked)} /><span className="slider" /></label>
            </div>
            <div className="range-row"><label>Step-up MFA below trust <b>{mfaThreshold}</b></label>
              <input type="range" min="0" max="100" value={mfaThreshold} onChange={e => setMfaThreshold(Number(e.target.value))} /></div>
            <div className="range-row"><label>Terminate session below trust <b>{blockThreshold}</b></label>
              <input type="range" min="0" max="100" value={blockThreshold} onChange={e => setBlockThreshold(Number(e.target.value))} /></div>
            <div className="wiz-actions">
              <button className="admin-btn admin-btn--ghost" onClick={() => setStep(4)}>Skip</button>
              <button className="admin-btn" disabled={busy} onClick={doPolicies}>{busy ? "Saving…" : "Continue →"}</button>
            </div>
          </div>
        )}

        {/* Step 4 — Invite team */}
        {step === 4 && (
          <div>
            <h2 className="wiz-h">Invite your team</h2>
            <p className="wiz-sub">Send secure, time-expiring invite links. Optional — add later anytime.</p>
            {invites.map((inv, i) => (
              <div className="wiz-invite-row" key={i}>
                <input className="input-inline" style={{ flex: 1 }} type="email" placeholder="teammate@acme.com"
                       value={inv.email} onChange={e => { const c = [...invites]; c[i].email = e.target.value; setInvites(c); }} />
                <select className="input-inline" value={inv.role} onChange={e => { const c = [...invites]; c[i].role = e.target.value; setInvites(c); }}>
                  <option value="member">Member</option><option value="admin">Admin</option>
                </select>
              </div>
            ))}
            <button className="link-btn" onClick={() => setInvites([...invites, { email: "", role: "member" }])}>+ Add another</button>
            <div className="wiz-actions">
              <button className="admin-btn admin-btn--ghost" onClick={() => setStep(5)}>Skip</button>
              <button className="admin-btn" disabled={busy} onClick={doInvites}>{busy ? "Sending…" : "Continue →"}</button>
            </div>
          </div>
        )}

        {/* Step 5 — Activate */}
        {step === 5 && (
          <div className="wiz-success">
            <div className="check">✓</div>
            <h2 className="wiz-h">Workspace activated</h2>
            <p className="wiz-sub">{org?.name} is ready. You're all set to start protecting your team.</p>
            <button className="admin-btn admin-btn--lg" style={{ padding: "13px 26px" }}
                    onClick={() => onComplete(session)}>Enter Console →</button>
          </div>
        )}
      </div>
    </div>
  );
}
