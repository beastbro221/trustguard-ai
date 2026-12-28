// mvp/employee/AccountSettings.js — Profile, password, preferences.

import PasswordInput from "../PasswordInput";
import React, { useEffect, useState } from "react";
import { getUserProfile, changePassword } from "../../services/api";

export default function AccountSettings({ onPasswordChanged }) {
  const [profile, setProfile] = useState(null);
  const [cur, setCur]   = useState("");
  const [nw, setNw]     = useState("");
  const [cf, setCf]     = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [lang, setLang] = useState(localStorage.getItem("tg_lang") || "en");

  useEffect(() => { getUserProfile().then(setProfile).catch(() => {}); }, []);

  async function submitPassword(e) {
    e.preventDefault();
    setError(""); setNotice("");
    if (nw !== cf) { setError("New passwords do not match."); return; }
    setBusy(true);
    try {
      await changePassword(cur, nw);
      setNotice("Password changed. Signing you out…");
      setTimeout(() => onPasswordChanged && onPasswordChanged(), 1200);
    } catch (e) { setError(e.message); setBusy(false); }
  }

  function saveLang(v) { setLang(v); localStorage.setItem("tg_lang", v); }

  return (
    <div>
      <h1 className="mvp-h1">Account Settings</h1>
      <p className="mvp-sub">Manage your profile, password, and preferences.</p>

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Profile</h3>
        <div className="kv"><span>Username</span><span>{profile?.username || "—"}</span></div>
        <div className="kv"><span>Email</span><span>{profile?.email || "—"}</span></div>
        <div className="kv"><span>Role</span><span>{profile?.role || "user"}</span></div>
        <div className="kv"><span>Status</span><span>{profile?.is_active ? "Active" : "Disabled"}</span></div>
      </div>

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Change Password</h3>
        {error  && <div className="mvp-error">{error}</div>}
        {notice && <div className="notice-ok">{notice}</div>}
        <form onSubmit={submitPassword} style={{ maxWidth: 380 }}>
          <div className="fld"><label>Current password</label>
            <PasswordInput className="input-inline" style={{ width: "100%" }} value={cur}
                   onChange={e => setCur(e.target.value)} required /></div>
          <div className="fld"><label>New password</label>
            <PasswordInput className="input-inline" style={{ width: "100%" }} value={nw}
                   onChange={e => setNw(e.target.value)} required /></div>
          <div className="fld"><label>Confirm new password</label>
            <PasswordInput className="input-inline" style={{ width: "100%" }} value={cf}
                   onChange={e => setCf(e.target.value)} required /></div>
          <button className="admin-btn" disabled={busy}>{busy ? "Saving…" : "Update Password"}</button>
        </form>
      </div>

      <div className="mvp-card">
        <h3>Preferences</h3>
        <div className="toggle-row">
          <div><div className="t-label">Language</div><div className="t-desc">Interface language preference.</div></div>
          <select className="input-inline" value={lang} onChange={e => saveLang(e.target.value)}>
            <option value="en">English</option>
            <option value="es">Español</option>
            <option value="fr">Français</option>
            <option value="de">Deutsch</option>
            <option value="hi">हिन्दी</option>
          </select>
        </div>
      </div>
    </div>
  );
}
