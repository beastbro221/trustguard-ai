// mvp/employee/EmployeeDashboard.js — Personal trust, risk, recent activity, notifications.

import React, { useEffect, useState } from "react";
import { getTrustScore, getUserProfile, getMvpAuditLogs, getMvpAlerts } from "../../services/api";

function gaugeColor(level) {
  return level === "Low" ? "#00e5a0" : level === "Medium" ? "#ffb020" : "#ff2d55";
}
function riskClass(level) { return level === "Low" ? "low" : level === "Medium" ? "med" : "high"; }
function fmt(ts) { try { return new Date(ts).toLocaleString(); } catch { return ts || "—"; } }

function Gauge({ score, level }) {
  const r = 70, c = 2 * Math.PI * r, pct = Math.max(0, Math.min(100, score)) / 100, color = gaugeColor(level);
  return (
    <div className="gauge" style={{ width: 164, height: 164 }}>
      <svg width="164" height="164" viewBox="0 0 164 164">
        <circle cx="82" cy="82" r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="11" />
        <circle cx="82" cy="82" r={r} fill="none" stroke={color} strokeWidth="11" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)} transform="rotate(-90 82 82)" />
      </svg>
      <div className="gauge-center"><div className="gauge-score" style={{ color }}>{score}</div><div className="gauge-of">/ 100</div></div>
    </div>
  );
}

export default function EmployeeDashboard() {
  const [trust, setTrust]     = useState(null);
  const [profile, setProfile] = useState(null);
  const [logs, setLogs]       = useState([]);
  const [alerts, setAlerts]   = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([getTrustScore(), getUserProfile(), getMvpAuditLogs(), getMvpAlerts()])
      .then(([t, p, l, a]) => { setTrust(t); setProfile(p); setLogs(l); setAlerts(a); })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="mvp-loading">Loading…</div>;

  const level = trust?.risk_level || "Low";
  const score = trust?.trust_score ?? 100;

  return (
    <div>
      <h1 className="mvp-h1">My Security</h1>
      <p className="mvp-sub">Your personal trust standing and recent activity.</p>

      <div className="mvp-grid">
        <div className="mvp-card" style={{ gridColumn: "span 2" }}>
          <h3>Personal Trust Score</h3>
          <div className="gauge-wrap">
            <Gauge score={score} level={level} />
            <div className="gauge-meta">
              <span className={`badge badge--${riskClass(level)}`}>{level} Risk</span>
              <p className="policy-line">Last login: <strong>{fmt(trust?.last_login || profile?.last_login)}</strong></p>
              <p className="policy-line">Device: <strong>{profile?.device || "—"}</strong> · {profile?.country || "—"}</p>
            </div>
          </div>
        </div>

        <div className="mvp-card">
          <h3>Notifications</h3>
          {alerts.length === 0 ? <div className="mvp-empty" style={{ padding: 20 }}>No alerts. ✓</div> : (
            alerts.slice(0, 4).map(a => (
              <div key={a.id} className="kv">
                <span>{a.risk_type?.replace("_", " ")}</span>
                <span><span className={`sev sev-${a.severity}`}>{a.severity}</span></span>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="mvp-card" style={{ marginTop: 16 }}>
        <h3>Recent Activity</h3>
        {logs.length === 0 ? <div className="mvp-empty">No recent activity.</div> : (
          <table className="mvp-table">
            <thead><tr><th>When</th><th>Event</th><th>Detail</th></tr></thead>
            <tbody>
              {logs.slice(0, 8).map(l => (
                <tr key={l.id}><td className="mono">{fmt(l.created_at)}</td><td>{l.event_type}</td><td>{l.message}</td></tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
