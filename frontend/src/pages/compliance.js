// pages/compliance.js — Compliance Dashboard: framework mapping & audit coverage.

import React, { useState, useEffect } from "react";
import { listFrameworks, getFrameworkDetail, getComplianceReport } from "../services/api";

export default function Compliance() {
  const [frameworks, setFrameworks] = useState([]);
  const [report, setReport] = useState(null);
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [f, r] = await Promise.all([listFrameworks(), getComplianceReport()]);
        setFrameworks(f); setReport(r);
      } catch (_) {}
      setLoading(false);
    }
    load();
  }, []);

  async function selectFramework(fw) {
    setSelected(fw);
    try { setDetail(await getFrameworkDetail(fw.id)); } catch (_) {}
  }

  if (loading) return <div className="page-loading">Loading compliance data…</div>;

  if (selected && detail) {
    return (
      <div className="compliance-page">
        <button className="app-back-btn" onClick={() => { setSelected(null); setDetail(null); }}>← Back to Frameworks</button>
        <div className="comp-detail-header">
          <h1 className="comp-detail-name">{detail.id.replace(/_/g, " ")}</h1>
          <p className="comp-detail-full">{detail.full_name}</p>
          <div className="comp-detail-score">
            <span className="comp-pct" style={{ color: detail.summary.compliance_pct === 100 ? "#00e5a0" : "#f5a623" }}>
              {detail.summary.compliance_pct}%
            </span>
            <span className="comp-pct-label">Compliance</span>
          </div>
        </div>

        <div className="comp-controls-list">
          {detail.controls.map(c => (
            <div className={`comp-control comp-control--${c.status}`} key={c.id}>
              <div className="comp-control-header">
                <code className="comp-control-id">{c.id}</code>
                <h4 className="comp-control-name">{c.name}</h4>
                <span className={`comp-control-status comp-status--${c.status}`}>
                  {c.status === "satisfied" ? "✓ Satisfied" : "○ Pending"}
                </span>
              </div>
              <p className="comp-control-desc">{c.description}</p>
              <div className="comp-control-feature">
                <span className="comp-feature-label">TrustGuard Coverage:</span>
                <span className="comp-feature-value">{c.trustguard_feature}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="compliance-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Compliance Dashboard</h1>
          <p className="page-subtitle">Regulatory framework mapping with full audit trail coverage.</p>
        </div>
      </div>

      {/* Overall Score */}
      {report && (
        <div className="comp-overview">
          <div className="comp-score-ring">
            <div className="comp-score-value" style={{ color: report.overall_compliance_pct >= 90 ? "#00e5a0" : "#f5a623" }}>
              {report.overall_compliance_pct}%
            </div>
            <div className="comp-score-label">Overall Compliance</div>
          </div>
          <div className="comp-overview-stats">
            <div className="comp-ov-stat">
              <span className="comp-ov-value">{report.total_controls}</span>
              <span className="comp-ov-label">Total Controls</span>
            </div>
            <div className="comp-ov-stat">
              <span className="comp-ov-value" style={{ color: "#00e5a0" }}>{report.total_satisfied}</span>
              <span className="comp-ov-label">Satisfied</span>
            </div>
            <div className="comp-ov-stat">
              <span className="comp-ov-value">{report.frameworks?.length || 0}</span>
              <span className="comp-ov-label">Frameworks</span>
            </div>
            <div className="comp-ov-stat">
              <span className="comp-ov-value" style={{ color: "#00e5a0" }}>100%</span>
              <span className="comp-ov-label">Audit Coverage</span>
            </div>
          </div>
        </div>
      )}

      {/* Framework Cards */}
      <div className="comp-frameworks-grid">
        {frameworks.map(fw => (
          <div className="comp-fw-card" key={fw.id} onClick={() => selectFramework(fw)}>
            <div className="comp-fw-header">
              <h3 className="comp-fw-name">{fw.name}</h3>
              <div className="comp-fw-pct" style={{ color: fw.compliance_pct === 100 ? "#00e5a0" : "#f5a623" }}>
                {fw.compliance_pct}%
              </div>
            </div>
            <p className="comp-fw-full">{fw.full_name}</p>
            <div className="comp-fw-bar">
              <div className="comp-fw-fill" style={{ width: `${fw.compliance_pct}%`, background: fw.compliance_pct === 100 ? "#00e5a0" : "#f5a623" }} />
            </div>
            <div className="comp-fw-footer">
              <span>{fw.satisfied_count}/{fw.controls_count} controls satisfied</span>
              <span className="comp-fw-view">View Details →</span>
            </div>
          </div>
        ))}
      </div>

      {/* Capabilities */}
      {report && (
        <div className="sec-section" style={{ marginTop: 24 }}>
          <h3 className="sec-section-title" style={{ margin: "0 0 16px" }}>🔒 Security Capabilities</h3>
          <div className="capabilities-grid">
            {(report.capabilities || []).map(cap => (
              <div className="cap-pill" key={cap}>✓ {cap}</div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
