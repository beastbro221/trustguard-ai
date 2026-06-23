// mvp/AdminDashboard.js — Admin overview: metrics, sessions, drill into a user.

import React, { useEffect, useState } from "react";
import { getMvpSessions, getMvpAlerts } from "../services/api";
import UserDetail from "./UserDetail";

function scoreClass(score) {
  if (score > 75) return "s-low";
  if (score >= 50) return "s-med";
  return "s-high";
}

function fmt(ts) {
  if (!ts) return "—";
  try { return new Date(ts).toLocaleString(); } catch { return ts; }
}

export default function AdminDashboard() {
  const [sessions, setSessions] = useState([]);
  const [alerts, setAlerts]     = useState([]);
  const [error, setError]       = useState("");
  const [loading, setLoading]   = useState(true);
  const [selected, setSelected] = useState(null); // username

  async function load() {
    try {
      const [s, a] = await Promise.all([getMvpSessions(), getMvpAlerts()]);
      setSessions(s); setAlerts(a);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  if (selected) {
    return <UserDetail username={selected} sessions={sessions} alerts={alerts} onBack={() => setSelected(null)} />;
  }

  if (loading) return <div className="mvp-loading">Loading…</div>;

  const active = sessions.filter(s => s.is_active).length;
  const highRisk = sessions.filter(s => s.trust_score < 50).length;
  const avg = sessions.length
    ? Math.round(sessions.reduce((sum, s) => sum + s.trust_score, 0) / sessions.length)
    : 100;

  return (
    <div>
      <h1 className="mvp-h1">Admin Dashboard</h1>
      <p className="mvp-sub">Trust posture across your workspace members.</p>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-grid" style={{ marginBottom: 24 }}>
        <div className="mvp-card"><h3>Active Sessions</h3><div className="gauge-score">{active}</div></div>
        <div className="mvp-card"><h3>High Risk</h3><div className="gauge-score" style={{ color: highRisk ? "#ff2d55" : "#00e5a0" }}>{highRisk}</div></div>
        <div className="mvp-card"><h3>Avg Trust</h3><div className="gauge-score" style={{ color: "#00b4d8" }}>{avg}</div></div>
        <div className="mvp-card"><h3>Open Alerts</h3><div className="gauge-score" style={{ color: alerts.length ? "#ffb020" : "#00e5a0" }}>{alerts.length}</div></div>
      </div>

      <div className="mvp-card">
        <h3>Sessions</h3>
        {sessions.length === 0 ? (
          <div className="mvp-empty">No sessions recorded yet.</div>
        ) : (
          <table className="mvp-table">
            <thead>
              <tr><th>User</th><th>Trust</th><th>Risk</th><th>Device</th><th>Country</th><th>IP</th><th>When</th></tr>
            </thead>
            <tbody>
              {sessions.map(s => (
                <tr key={s.id} className="clickable" onClick={() => setSelected(s.username)}>
                  <td><button className="link-btn">{s.username}</button></td>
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
    </div>
  );
}
