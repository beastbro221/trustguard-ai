// mvp/admin/Incidents.js — Incident Response Center: triage workflow.

import React, { useEffect, useState } from "react";
import { getIncidents, getIncidentSummary, incidentAction } from "../../services/api";

function fmt(ts) { try { return new Date(ts).toLocaleString(); } catch { return ts || "—"; } }
function sevClass(s) { return s === "critical" || s === "high" ? "sev sev-high" : s === "medium" ? "sev sev-medium" : "sev sev-low"; }
function statusTag(s) {
  const map = { open: "sev sev-medium", assigned: "sev sev-low", escalated: "sev sev-high",
                resolved: "sev sev-low", suppressed: "risk-tag" };
  return <span className={map[s] || "risk-tag"}>{s}</span>;
}

const FILTERS = ["all", "open", "assigned", "escalated", "resolved", "suppressed"];

export default function Incidents() {
  const [items, setItems]   = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError]   = useState("");
  const [filter, setFilter] = useState("all");

  async function load() {
    try {
      const params = filter === "all" ? {} : { status: filter };
      const [list, sum] = await Promise.all([getIncidents(params), getIncidentSummary()]);
      setItems(list); setSummary(sum);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    setLoading(true);
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  async function act(id, action, body) {
    setError("");
    try { await incidentAction(id, action, body); load(); }
    catch (e) { setError(e.message); }
  }

  function resolve(id) {
    const note = window.prompt("Resolution note (optional):", "Investigated — no compromise");
    act(id, "resolve", { note: note || "" });
  }

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Incident Response Center</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Triage, assign, escalate, resolve, and suppress alerts.</p></div>
      </div>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-grid" style={{ marginBottom: 16, gridTemplateColumns: "repeat(4,1fr)" }}>
        <div className="mvp-card"><h3>Total</h3><div className="gauge-score">{summary?.total ?? 0}</div></div>
        <div className="mvp-card"><h3>Open</h3><div className="gauge-score" style={{ color: summary?.open ? "#ffb020" : "#00e5a0" }}>{summary?.open ?? 0}</div></div>
        <div className="mvp-card"><h3>Critical</h3><div className="gauge-score" style={{ color: (summary?.by_severity?.critical || summary?.by_severity?.high) ? "#ff2d55" : "#00e5a0" }}>{(summary?.by_severity?.critical || 0) + (summary?.by_severity?.high || 0)}</div></div>
        <div className="mvp-card"><h3>Resolved</h3><div className="gauge-score" style={{ color: "#00b4d8" }}>{summary?.by_status?.resolved ?? 0}</div></div>
      </div>

      <div className="admin-tabs" style={{ marginBottom: 16 }}>
        {FILTERS.map(f => (
          <button key={f} className={filter === f ? "active" : ""} onClick={() => setFilter(f)}>
            {f.charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>

      <div className="mvp-card">
        {loading ? <div className="mvp-loading">Loading…</div>
          : items.length === 0 ? <div className="mvp-empty">No incidents in this view.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>When</th><th>Type</th><th>Severity</th><th>Subject</th><th>Status</th><th>Assignee</th><th>Actions</th></tr></thead>
            <tbody>
              {items.map(it => (
                <tr key={it.id}>
                  <td className="mono">{fmt(it.timestamp)}</td>
                  <td>{it.risk_type?.replace("_", " ")}</td>
                  <td><span className={sevClass(it.severity)}>{it.severity}</span></td>
                  <td>{it.subject}</td>
                  <td>{statusTag(it.status)}</td>
                  <td>{it.assignee || "—"}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    {it.status !== "resolved" && it.status !== "suppressed" && (
                      <>
                        <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => act(it.id, "assign", {})}>Assign me</button>{" "}
                        <button className="admin-btn admin-btn--ghost admin-btn--sm" onClick={() => act(it.id, "escalate", {})}>Escalate</button>{" "}
                        <button className="admin-btn admin-btn--sm" onClick={() => resolve(it.id)}>Resolve</button>{" "}
                        <button className="admin-btn admin-btn--danger admin-btn--sm" onClick={() => act(it.id, "suppress", {})}>Suppress</button>
                      </>
                    )}
                    {(it.status === "resolved" || it.status === "suppressed") && it.resolution_note && (
                      <span className="mvp-sub">{it.resolution_note}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
