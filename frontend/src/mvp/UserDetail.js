// mvp/UserDetail.js — A single user's trust score + risk history.
// Derives history from the admin-wide sessions/alerts already fetched.

import React from "react";

function scoreClass(score) {
  if (score > 75) return "s-low";
  if (score >= 50) return "s-med";
  return "s-high";
}
function fmt(ts) {
  if (!ts) return "—";
  try { return new Date(ts).toLocaleString(); } catch { return ts; }
}

export default function UserDetail({ username, sessions, alerts, onBack }) {
  const userSessions = sessions.filter(s => s.username === username);
  const userAlerts   = alerts.filter(a => a.username === username);
  const latest = userSessions[0];

  return (
    <div>
      <button className="link-btn" onClick={onBack}>← Back to dashboard</button>
      <h1 className="mvp-h1" style={{ marginTop: 12 }}>{username}</h1>
      <p className="mvp-sub">Trust score and risk history for this user.</p>

      <div className="mvp-grid" style={{ marginBottom: 24 }}>
        <div className="mvp-card">
          <h3>Latest Trust</h3>
          <div className={`gauge-score score-pill ${latest ? scoreClass(latest.trust_score) : "s-low"}`}>
            {latest ? latest.trust_score : "—"}
          </div>
        </div>
        <div className="mvp-card"><h3>Sessions</h3><div className="gauge-score">{userSessions.length}</div></div>
        <div className="mvp-card"><h3>Alerts</h3>
          <div className="gauge-score" style={{ color: userAlerts.length ? "#ffb020" : "#00e5a0" }}>{userAlerts.length}</div>
        </div>
      </div>

      <div className="mvp-card" style={{ marginBottom: 24 }}>
        <h3>Risk History (sessions)</h3>
        {userSessions.length === 0 ? <div className="mvp-empty">No sessions.</div> : (
          <table className="mvp-table">
            <thead><tr><th>Trust</th><th>Risk</th><th>Device</th><th>Country</th><th>IP</th><th>When</th></tr></thead>
            <tbody>
              {userSessions.map(s => (
                <tr key={s.id}>
                  <td><span className={`score-pill ${scoreClass(s.trust_score)}`}>{s.trust_score}</span></td>
                  <td><span className="risk-tag">{s.risk_level}</span></td>
                  <td>{s.device || "—"}</td>
                  <td>{s.country || "—"}</td>
                  <td>{s.ip_address || "—"}</td>
                  <td>{fmt(s.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="mvp-card">
        <h3>Alerts</h3>
        {userAlerts.length === 0 ? <div className="mvp-empty">No alerts.</div> : (
          <table className="mvp-table">
            <thead><tr><th>Type</th><th>Severity</th><th>Message</th><th>When</th></tr></thead>
            <tbody>
              {userAlerts.map(a => (
                <tr key={a.id}>
                  <td>{a.risk_type}</td>
                  <td><span className={`sev sev-${a.severity}`}>{a.severity}</span></td>
                  <td>{a.message}</td>
                  <td>{fmt(a.timestamp)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
