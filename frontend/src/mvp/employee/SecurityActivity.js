// mvp/employee/SecurityActivity.js — Personal security event history.

import React, { useEffect, useMemo, useState } from "react";
import { getMvpAuditLogs } from "../../services/api";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "LOGIN", label: "Logins" },
  { id: "PASSWORD_CHANGED", label: "Password" },
  { id: "MFA_TRIGGERED", label: "MFA" },
  { id: "SESSION_BLOCKED", label: "Blocked" },
];

function fmt(ts) { try { return new Date(ts).toLocaleString(); } catch { return ts || "—"; } }
function sevClass(s) { return s === "critical" ? "sev sev-high" : s === "warning" ? "sev sev-medium" : "sev sev-low"; }

export default function SecurityActivity() {
  const [logs, setLogs]   = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    getMvpAuditLogs().then(setLogs).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, []);

  const shown = useMemo(
    () => filter === "all" ? logs : logs.filter(l => l.event_type === filter),
    [logs, filter]
  );

  return (
    <div>
      <h1 className="mvp-h1">Security Activity</h1>
      <p className="mvp-sub">Logins, password changes, and security events on your account.</p>

      <div className="admin-tabs" style={{ marginBottom: 16 }}>
        {FILTERS.map(f => (
          <button key={f.id} className={filter === f.id ? "active" : ""} onClick={() => setFilter(f.id)}>{f.label}</button>
        ))}
      </div>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-card">
        {loading ? <div className="mvp-loading">Loading…</div>
          : shown.length === 0 ? <div className="mvp-empty">No events.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>When</th><th>Event</th><th>Severity</th><th>IP</th><th>Detail</th></tr></thead>
            <tbody>
              {shown.map(l => (
                <tr key={l.id}>
                  <td className="mono">{fmt(l.created_at)}</td>
                  <td>{l.event_type}</td>
                  <td><span className={sevClass(l.severity)}>{l.severity}</span></td>
                  <td className="mono">{l.ip_address || "—"}</td>
                  <td>{l.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
