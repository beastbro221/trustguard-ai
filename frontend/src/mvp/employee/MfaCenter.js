// mvp/employee/MfaCenter.js — TOTP authenticator, recovery codes, passkeys (WebAuthn).

import React, { useEffect, useState } from "react";
import {
  enrollMFA, verifyMFA, getMFAStatus, disableMFA,
  generateBackupCodes, getBackupCodesStatus,
  listPasskeys, webauthnRegisterBegin, webauthnRegisterComplete, deletePasskey,
  sendEmailOtp, verifyEmailOtp,
} from "../../services/api";

// ── base64url <-> ArrayBuffer helpers (for WebAuthn) ─────────────────────────
function b64uToBuf(b64u) {
  const pad = "=".repeat((4 - (b64u.length % 4)) % 4);
  const b64 = (b64u + pad).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(b64);
  const buf = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) buf[i] = raw.charCodeAt(i);
  return buf.buffer;
}
function bufToB64u(buf) {
  const bytes = new Uint8Array(buf);
  let s = "";
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function secretFromUri(uri) {
  try { return new URL(uri).searchParams.get("secret"); } catch { return null; }
}

export default function MfaCenter() {
  const [status, setStatus]   = useState(null);
  const [enroll, setEnroll]   = useState(null);  // { provisioning_uri }
  const [code, setCode]       = useState("");
  const [error, setError]     = useState("");
  const [notice, setNotice]   = useState("");
  const [codes, setCodes]     = useState(null);  // recovery codes (shown once)
  const [codesStatus, setCodesStatus] = useState(null);
  const [passkeys, setPasskeys] = useState([]);
  const [pkError, setPkError]   = useState("");
  // Email OTP
  const [otpSent, setOtpSent]   = useState(false);
  const [otpCode, setOtpCode]   = useState("");

  async function refresh() {
    try { setStatus(await getMFAStatus()); } catch (_) {}
    try { setCodesStatus(await getBackupCodesStatus()); } catch (_) {}
    try { setPasskeys(await listPasskeys()); } catch (_) { /* may 401 if none */ }
  }
  useEffect(() => { refresh(); }, []);

  async function startEnroll() {
    setError(""); setNotice("");
    try { setEnroll(await enrollMFA()); } catch (e) { setError(e.message); }
  }
  async function confirmEnroll() {
    setError(""); setNotice("");
    try { await verifyMFA(code); setNotice("Authenticator verified and enabled."); setEnroll(null); setCode(""); refresh(); }
    catch (e) { setError(e.message); }
  }
  async function turnOff() {
    const confirmCode = window.prompt("Enter your current TOTP code to disable MFA:");
    if (!confirmCode) return;
    try { await disableMFA(confirmCode.trim()); setNotice("MFA disabled."); refresh(); } catch (e) { setError(e.message); }
  }
  async function makeCodes() {
    setError("");
    try { const r = await generateBackupCodes(); setCodes(r.codes); refresh(); } catch (e) { setError(e.message); }
  }

  async function addPasskey() {
    setPkError("");
    try {
      const options = await webauthnRegisterBegin();
      // Convert server options to the shape navigator.credentials.create expects.
      const publicKey = {
        ...options,
        challenge: b64uToBuf(options.challenge),
        user: { ...options.user, id: b64uToBuf(options.user.id) },
        excludeCredentials: (options.excludeCredentials || []).map(c => ({ ...c, id: b64uToBuf(c.id) })),
      };
      const cred = await navigator.credentials.create({ publicKey });
      const payload = {
        id: cred.id,
        rawId: bufToB64u(cred.rawId),
        type: cred.type,
        response: {
          clientDataJSON: bufToB64u(cred.response.clientDataJSON),
          attestationObject: bufToB64u(cred.response.attestationObject),
        },
      };
      await webauthnRegisterComplete(payload, "Passkey");
      setNotice("Passkey registered.");
      refresh();
    } catch (e) {
      setPkError(e.message || "Passkey registration is unavailable on this server/browser.");
    }
  }

  async function removePasskey(id) {
    try { await deletePasskey(id); refresh(); } catch (e) { setPkError(e.message); }
  }

  async function emailSend() {
    setError(""); setNotice("");
    try { const r = await sendEmailOtp(); setOtpSent(true); setNotice(r.message); }
    catch (e) { setError(e.message); }
  }
  async function emailVerify() {
    setError(""); setNotice("");
    try { await verifyEmailOtp(otpCode); setNotice("Email code verified."); setOtpSent(false); setOtpCode(""); }
    catch (e) { setError(e.message); }
  }

  return (
    <div>
      <h1 className="mvp-h1">MFA Center</h1>
      <p className="mvp-sub">Add extra layers so a password alone can't unlock your account.</p>

      {error  && <div className="mvp-error">{error}</div>}
      {notice && <div className="notice-ok">{notice}</div>}

      {/* Authenticator */}
      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Authenticator App (TOTP)</h3>
        {status?.verified ? (
          <>
            <div className="kv"><span>Status</span><span className="http-ok">● Enabled</span></div>
            <button className="admin-btn admin-btn--danger admin-btn--sm" style={{ marginTop: 12 }} onClick={turnOff}>Disable</button>
          </>
        ) : enroll ? (
          <>
            <p className="mvp-sub" style={{ marginTop: 0 }}>Add this secret to Google Authenticator / 1Password, then enter a code.</p>
            <div className="secret-box">
              <div className="lbl">Secret</div>
              <div className="val">{secretFromUri(enroll.provisioning_uri) || enroll.qr_data}</div>
            </div>
            <div style={{ display: "flex", gap: 10, marginTop: 10 }}>
              <input className="input-inline" placeholder="6-digit code" value={code} onChange={e => setCode(e.target.value)} />
              <button className="admin-btn" onClick={confirmEnroll}>Verify & Enable</button>
            </div>
          </>
        ) : (
          <button className="admin-btn" onClick={startEnroll}>Set up Authenticator</button>
        )}
      </div>

      {/* Recovery codes */}
      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Recovery Codes</h3>
        {codes ? (
          <div className="secret-box">
            <div className="lbl">Your single-use recovery codes</div>
            <div className="val" style={{ lineHeight: 1.8 }}>{codes.join("   ")}</div>
            <div className="secret-warn">⚠ Save these now — each works once and won't be shown again.</div>
          </div>
        ) : (
          <>
            <div className="kv"><span>Unused codes remaining</span><span>{codesStatus?.remaining ?? 0}</span></div>
            <button className="admin-btn admin-btn--ghost admin-btn--sm" style={{ marginTop: 12 }}
                    onClick={makeCodes} disabled={!status?.verified}>
              {codesStatus?.generated ? "Regenerate Codes" : "Generate Codes"}
            </button>
            {!status?.verified && <p className="mvp-sub" style={{ margin: "8px 0 0" }}>Enable the authenticator first.</p>}
          </>
        )}
      </div>

      {/* Email OTP */}
      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Email One-Time Codes</h3>
        <p className="mvp-sub" style={{ marginTop: 0 }}>Receive a 6-digit code by email as a fallback factor.</p>
        {!otpSent ? (
          <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={emailSend}>Send me a code</button>
        ) : (
          <div style={{ display: "flex", gap: 10 }}>
            <input className="input-inline" placeholder="6-digit code" value={otpCode} onChange={e => setOtpCode(e.target.value)} />
            <button className="admin-btn" onClick={emailVerify}>Verify</button>
          </div>
        )}
      </div>

      {/* Passkeys */}
      <div className="mvp-card">
        <h3>Passkeys (FIDO2 / WebAuthn)</h3>
        {pkError && <div className="mvp-error">{pkError}</div>}
        {passkeys.length === 0 ? <div className="mvp-empty" style={{ padding: 16 }}>No passkeys registered.</div> : (
          <table className="mvp-table">
            <thead><tr><th>Device</th><th>Added</th><th></th></tr></thead>
            <tbody>
              {passkeys.map(p => (
                <tr key={p.id}>
                  <td>{p.device_label}</td>
                  <td className="mono">{p.created_at ? new Date(p.created_at).toLocaleDateString() : "—"}</td>
                  <td style={{ textAlign: "right" }}>
                    <button className="admin-btn admin-btn--danger admin-btn--sm" onClick={() => removePasskey(p.id)}>Remove</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <button className="admin-btn" style={{ marginTop: 12 }} onClick={addPasskey}>+ Add Passkey</button>
      </div>
    </div>
  );
}
