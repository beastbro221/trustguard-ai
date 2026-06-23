// mvp/employee/MySessions.js — Current + past sessions, Logout Everywhere.

import React, { useEffect, useState } from "react";
import { getMvpSessions, logoutEverywhere } from "../../services/api";

function scoreClass(s) { return s > 75 ? "s-low" : s >= 50 ? "s-med" : "s-high"; }
function fmt(ts) { try { return new Date(ts).toLocaleString(); } catch { return ts || "—"; } }

export default function MySessions({ onLoggedOut }) {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading]   = useState(true);
  const [error, setError]       = useState("");
  const [busy, setBusy]         = useState(false);

  function load() {
    getMvpSessions().then(setSessions).catch(e => setError(e.message)).finally(() => setLoading(false));
  }
  useEffect(() => { load(); }, []);

  async function handleLogoutAll() {
    if (!window.confirm("Sign out of all sessions on every device? You'll need to log in again.")) return;
    setBusy(true); setError("");
    try {
      await logoutEverywhere();
      if (onLoggedOut) onLoggedOut();
    } catch (e) { setError(e.message); setBusy(false); }
  }

  const active = sessions.filter(s => s.is_active);
  const past   = sessions.filter(s => !s.is_active);

  return (
    <div>
      <div className="admin-toolbar">
        <div><h1 className="mvp-h1" style={{ marginBottom: 4 }}>My Sessions</h1>
          <p className="mvp-sub" style={{ margin: 0 }}>Where your account is currently signed in.</p></div>
        <button className="admin-btn admin-btn--danger" disabled={busy} onClick={handleLogoutAll}>
          {busy ? "Signing out…" : "Logout Everywhere"}
        </button>
      </div>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Current Sessions ({active.length})</h3>
        {loading ? <div className="mvp-loading">Loading…</div>
          : active.length === 0 ? <div className="mvp-empty">No active sessions.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>Trust</th><th>Device</th><th>Country</th><th>IP</th><th>Started</th></tr></thead>
            <tbody>
              {active.map(s => (
                <tr key={s.id}>
                  <td><span className={`score-pill ${scoreClass(s.trust_score)}`}>{s.trust_score}</span></td>
                  <td>{s.device || "—"}</td><td>{s.country || "—"}</td>
                  <td className="mono">{s.ip_address || "—"}</td><td className="mono">{fmt(s.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="mvp-card">
        <h3>Past Sessions ({past.length})</h3>
        {past.length === 0 ? <div className="mvp-empty">No past sessions.</div> : (
          <table className="mvp-table">
            <thead><tr><th>Trust</th><th>Device</th><th>Country</th><th>Ended</th></tr></thead>
            <tbody>
              {past.slice(0, 20).map(s => (
                <tr key={s.id}>
                  <td><span className={`score-pill ${scoreClass(s.trust_score)}`}>{s.trust_score}</span></td>
                  <td>{s.device || "—"}</td><td>{s.country || "—"}</td><td className="mono">{fmt(s.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
