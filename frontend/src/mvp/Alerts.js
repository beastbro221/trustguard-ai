// mvp/Alerts.js — Alerts feed: suspicious logins, new devices, new countries.

import React, { useEffect, useState } from "react";
import { getMvpAlerts } from "../services/api";

const LABELS = {
  suspicious_login: "Suspicious Login",
  new_device: "New Device",
  new_country: "New Country",
};

function fmt(ts) {
  if (!ts) return "—";
  try { return new Date(ts).toLocaleString(); } catch { return ts; }
}

export default function Alerts({ isAdmin }) {
  const [alerts, setAlerts]   = useState([]);
  const [error, setError]     = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getMvpAlerts()
      .then(setAlerts)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="mvp-page">
      <h1 className="mvp-h1">Alerts</h1>
      <p className="mvp-sub">
        {isAdmin ? "Risk events raised across all users." : "Risk events raised on your account."}
      </p>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-card">
        {loading ? (
          <div className="mvp-loading">Loading alerts…</div>
        ) : alerts.length === 0 ? (
          <div className="mvp-empty">No alerts. All clear. ✓</div>
        ) : (
          <table className="mvp-table">
            <thead>
              <tr>
                {isAdmin && <th>User</th>}
                <th>Type</th><th>Severity</th><th>Message</th><th>Trust</th><th>When</th>
              </tr>
            </thead>
            <tbody>
              {alerts.map(a => (
                <tr key={a.id}>
                  {isAdmin && <td>{a.username}</td>}
                  <td>{LABELS[a.risk_type] || a.risk_type}</td>
                  <td><span className={`sev sev-${a.severity}`}>{a.severity}</span></td>
                  <td>{a.message}</td>
                  <td>{a.trust_score ?? "—"}</td>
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
