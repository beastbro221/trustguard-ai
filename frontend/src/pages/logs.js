// pages/Logs.js — Audit log viewer page
import React, { useState, useEffect } from "react";
import { getAuditLogs } from "../services/api";

const SEV_COLOR = { info: "#00b4ff", warning: "#ffc107", critical: "#ff2d55" };

export default function Logs() {
  const [logs,    setLogs]    = useState([]);
  const [filter,  setFilter]  = useState("");
  const [loading, setLoading] = useState(false);

  async function load(sev = "") {
    setLoading(true);
    try {
      const data = await getAuditLogs(100, sev || null);
      setLogs(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, []);

  function handleFilter(sev) {
    setFilter(sev);
    load(sev);
  }

  return (
    <div className="dashboard-content">
      <div className="dash-header">
        <div>
          <h1 className="dash-title">Audit Log</h1>
          <p className="dash-sub">Immutable record of all security events</p>
        </div>
        <button className="btn-secondary btn-sm" onClick={() => load(filter)} disabled={loading}>
          {loading ? <span className="spin" /> : "↺"} Refresh
        </button>
      </div>

      {/* Severity filter */}
      <div className="filter-bar">
        {["", "info", "warning", "critical"].map(s => (
          <button key={s} className={`filter-btn ${filter === s ? "filter-btn--active" : ""}`}
            onClick={() => handleFilter(s)}>
            {s === "" ? "All" : s.charAt(0).toUpperCase() + s.slice(1)}
          </button>
        ))}
      </div>

      <div className="card">
        <div className="card-title">Events ({logs.length})</div>
        <div className="audit-table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Time</th><th>Severity</th><th>Event</th><th>Message</th><th>IP</th></tr>
            </thead>
            <tbody>
              {logs.map(l => (
                <tr key={l.id}>
                  <td className="td-ts">
                    {l.created_at ? new Date(l.created_at).toLocaleTimeString() : "—"}
                  </td>
                  <td>
                    <span className="sev-badge" style={{ color: SEV_COLOR[l.severity] || "#fff" }}>
                      {l.severity?.toUpperCase()}
                    </span>
                  </td>
                  <td className="td-event">{l.event_type}</td>
                  <td className="td-msg">{l.message}</td>
                  <td className="td-ip">{l.ip_address || "—"}</td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr><td colSpan={5} className="empty-msg">No audit events found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}