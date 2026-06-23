// mvp/admin/Reports.js — Reports Center: compliance posture + evidence export.

import React, { useEffect, useState } from "react";
import { getComplianceReport2, downloadEvidence } from "../../services/api";

export default function Reports() {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    getComplianceReport2().then(setReport).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, []);

  async function exp(fmt) {
    setBusy(fmt); setError("");
    try { await downloadEvidence(fmt); }
    catch (e) { setError(e.message); }
    finally { setBusy(""); }
  }

  if (loading) return <div className="mvp-loading">Loading reports…</div>;

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Reports Center</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Compliance posture and immutable evidence export for auditors.</p></div>
        <div>
          <button className="admin-btn admin-btn--ghost" disabled={busy} onClick={() => exp("csv")}>{busy === "csv" ? "Exporting…" : "Export CSV"}</button>{" "}
          <button className="admin-btn" disabled={busy} onClick={() => exp("json")}>{busy === "json" ? "Exporting…" : "Export Evidence (JSON)"}</button>
        </div>
      </div>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-grid" style={{ marginBottom: 16, gridTemplateColumns: "repeat(4,1fr)" }}>
        <div className="mvp-card"><h3>Overall Coverage</h3><div className="gauge-score" style={{ color: "#00e5a0" }}>{report?.overall_pct ?? 0}%</div></div>
        <div className="mvp-card"><h3>Audit Events</h3><div className="gauge-score" style={{ color: "#00b4d8" }}>{report?.evidence?.audit_events ?? 0}</div></div>
        <div className="mvp-card"><h3>Risk Events</h3><div className="gauge-score" style={{ color: "#ffb020" }}>{report?.evidence?.risk_events ?? 0}</div></div>
        <div className="mvp-card"><h3>Sessions</h3><div className="gauge-score" style={{ color: "#9b8cff" }}>{report?.evidence?.sessions_recorded ?? 0}</div></div>
      </div>

      <div className="mvp-grid" style={{ marginBottom: 16, gridTemplateColumns: "repeat(2,1fr)" }}>
        <div className="mvp-card"><h3>Mean Time to Detect (MTTD)</h3><div className="gauge-score" style={{ color: "#00e5a0" }}>&lt; 1s</div><p className="mvp-sub" style={{ margin: "6px 0 0" }}>Detection is synchronous at login.</p></div>
        <div className="mvp-card"><h3>Mean Time to Respond (MTTR)</h3><div className="gauge-score" style={{ color: "#00b4d8" }}>{report?.evidence?.mttr_minutes != null ? `${report.evidence.mttr_minutes}m` : "—"}</div><p className="mvp-sub" style={{ margin: "6px 0 0" }}>Avg incident open→resolved time.</p></div>
      </div>

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Compliance Frameworks</h3>
        <table className="mvp-table">
          <thead><tr><th>Framework</th><th>Controls</th><th>Satisfied</th><th>Coverage</th></tr></thead>
          <tbody>
            {(report?.frameworks || []).map(f => (
              <tr key={f.id}>
                <td>{f.full_name}</td>
                <td>{f.controls}</td>
                <td>{f.satisfied}</td>
                <td style={{ minWidth: 160 }}>
                  <div className="progress"><div style={{ width: `${f.pct}%` }} /></div>
                  <span className="mvp-sub">{f.pct}%</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mvp-card">
        <h3>Report Types</h3>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {(report?.report_types || []).map(t => <span key={t} className="risk-tag" style={{ padding: "6px 12px" }}>{t} Report</span>)}
        </div>
        <p className="mvp-sub" style={{ marginTop: 14 }}>
          Evidence export produces an immutable audit bundle (every authentication and admin action,
          with timestamp, actor, IP, and detail) suitable for SOC 2 / ISO 27001 auditors.
        </p>
      </div>
    </div>
  );
}
