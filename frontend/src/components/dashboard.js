// components/Dashboard.js — Main session dashboard for TrustGuard AI.
//
// Responsibilities:
//   • Polls /risk/assess every 30 s to detect time-based anomalies
//   • Handles "Simulate Suspicious Activity" button
//   • Triggers session-kill UI when trust < 30
//   • Keeps an activity log for visibility

import React, { useState, useEffect, useRef, useCallback } from "react";
import trustbar from "./trustbar";
import { assessTrust, simulateSuspicious } from "../services/api";

// How often (ms) the dashboard re-evaluates the trust score automatically
const POLL_INTERVAL_MS = 30_000;

export default function Dashboard({ session, onLogout }) {
  // ── State ──────────────────────────────────────────────────────────────────
  const [trustScore, setTrustScore]           = useState(session.trust_score);
  const [riskLevel, setRiskLevel]             = useState(session.risk_level);
  const [anomalyDetected, setAnomalyDetected] = useState(session.anomaly_detected);
  const [sessionKilled, setSessionKilled]     = useState(session.session_terminated);
  const [activityLog, setActivityLog]         = useState([
    { time: new Date(), message: `Session started — initial score: ${session.trust_score}`, type: "info" },
    ...(session.anomaly_detected
      ? [{ time: new Date(), message: "⚠ Anomaly detected at login (off-hours access)", type: "warn" }]
      : []),
  ]);
  const [simulating, setSimulating]   = useState(false);
  const [assessing, setAssessing]     = useState(false);

  const latestScore = useRef(trustScore); // ref so timers always read current value

  // ── Log helper ─────────────────────────────────────────────────────────────
  const addLog = useCallback((message, type = "info") => {
    setActivityLog(prev => [{ time: new Date(), message, type }, ...prev].slice(0, 20));
  }, []);

  // ── Apply an assessment response to state ──────────────────────────────────
  const applyAssessment = useCallback((data, source) => {
    setTrustScore(data.trust_score);
    setRiskLevel(data.risk_level);
    setAnomalyDetected(data.anomaly_detected);
    latestScore.current = data.trust_score;

    if (data.anomaly_detected) {
      addLog(`⚠ Anomaly re-detected during ${source} — score reduced to ${data.trust_score}`, "warn");
    } else {
      addLog(`${source} — trust score: ${data.trust_score} (${data.risk_level} Risk)`, "info");
    }

    if (data.session_terminated) {
      setSessionKilled(true);
      addLog("🔴 SESSION TERMINATED — trust score below threshold", "critical");
    }
  }, [addLog]);

  // ── Periodic polling ───────────────────────────────────────────────────────
  useEffect(() => {
    if (sessionKilled) return; // stop polling on terminated sessions

    const timer = setInterval(async () => {
      try {
        const data = await assessTrust(session.access_token, latestScore.current);
        applyAssessment(data, "Periodic assessment");
      } catch (err) {
        addLog(`Assessment error: ${err.message}`, "error");
      }
    }, POLL_INTERVAL_MS);

    return () => clearInterval(timer); // cleanup on unmount
  }, [sessionKilled, session.access_token, applyAssessment, addLog]);

  // ── Simulate suspicious activity ──────────────────────────────────────────
  async function handleSimulate() {
    if (sessionKilled || simulating) return;
    setSimulating(true);
    addLog("🔶 Suspicious activity simulated — evaluating…", "warn");

    try {
      const data = await simulateSuspicious(session.access_token, latestScore.current);
      applyAssessment(data, "Suspicious activity simulation");
    } catch (err) {
      addLog(`Simulation error: ${err.message}`, "error");
    } finally {
      setSimulating(false);
    }
  }

  // ── Manual reassess ───────────────────────────────────────────────────────
  async function handleReassess() {
    if (sessionKilled || assessing) return;
    setAssessing(true);

    try {
      const data = await assessTrust(session.access_token, latestScore.current);
      applyAssessment(data, "Manual assessment");
    } catch (err) {
      addLog(`Assessment error: ${err.message}`, "error");
    } finally {
      setAssessing(false);
    }
  }

  // ── Timestamp formatter ───────────────────────────────────────────────────
  function fmt(date) {
    return date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  // ── Session terminated overlay ────────────────────────────────────────────
  if (sessionKilled) {
    return (
      <div className="session-kill-overlay">
        <div className="kill-card">
          <div className="kill-icon">🔒</div>
          <h2 className="kill-title">Session Terminated</h2>
          <p className="kill-body">
            Your trust score dropped below the minimum threshold of <strong>30</strong>.
            <br />
            This session has been automatically revoked for security reasons.
          </p>
          <div className="kill-score">{trustScore} / 100</div>
          <button className="btn btn--primary" onClick={onLogout}>
            Return to Login
          </button>
        </div>
      </div>
    );
  }

  // ── Main dashboard ────────────────────────────────────────────────────────
  return (
    <div className="dashboard">
      {/* ── Top Nav ──────────────────────────────────────────────────────── */}
      <header className="dashboard-nav">
        <div className="nav-brand">
          <span className="nav-shield">🛡</span>
          <span className="nav-title">TrustGuard <span className="accent">AI</span></span>
        </div>
        <div className="nav-right">
          <span className="nav-user">👤 {session.username}</span>
          <button className="btn btn--ghost btn--sm" onClick={onLogout}>
            Sign Out
          </button>
        </div>
      </header>

      <main className="dashboard-body">
        {/* ── Trust Score Panel ──────────────────────────────────────────── */}
        <section className="panel panel--hero">
          <trustbar
            trustScore={trustScore}
            riskLevel={riskLevel}
            anomalyDetected={anomalyDetected}
          />
          <p className="poll-note">
            Auto-reassessed every 30 s · Next check in background
          </p>
        </section>

        {/* ── Action Buttons ─────────────────────────────────────────────── */}
        <section className="panel panel--actions">
          <h3 className="panel-title">Session Controls</h3>
          <div className="action-grid">
            <button
              className={`btn btn--danger btn--lg ${simulating ? "btn--loading" : ""}`}
              onClick={handleSimulate}
              disabled={simulating}
            >
              {simulating ? <><span className="spinner" /> Simulating…</> : "⚡ Simulate Suspicious Activity"}
            </button>
            <button
              className={`btn btn--secondary btn--lg ${assessing ? "btn--loading" : ""}`}
              onClick={handleReassess}
              disabled={assessing}
            >
              {assessing ? <><span className="spinner" /> Assessing…</> : "🔄 Reassess Now"}
            </button>
          </div>
          <p className="action-note">
            Each suspicious-activity simulation deducts <strong>15</strong> trust points.
            Session terminates below <strong>30</strong>.
          </p>
        </section>

        {/* ── Risk Bands ─────────────────────────────────────────────────── */}
        <section className="panel panel--bands">
          <h3 className="panel-title">Risk Thresholds</h3>
          <div className="band-grid">
            {[
              { label: "Low",      range: "75 – 100", color: "#00e5a0", active: riskLevel === "Low" },
              { label: "Medium",   range: "50 – 74",  color: "#f5a623", active: riskLevel === "Medium" },
              { label: "High",     range: "30 – 49",  color: "#ff6b35", active: riskLevel === "High" },
              { label: "Critical", range: "0 – 29",   color: "#ff2d55", active: riskLevel === "Critical" },
            ].map(b => (
              <div key={b.label}
                className={`band-card ${b.active ? "band-card--active" : ""}`}
                style={{ borderColor: b.active ? b.color : undefined }}>
                <div className="band-dot" style={{ background: b.color }} />
                <div className="band-label">{b.label}</div>
                <div className="band-range">{b.range}</div>
              </div>
            ))}
          </div>
        </section>

        {/* ── Activity Log ───────────────────────────────────────────────── */}
        <section className="panel panel--log">
          <h3 className="panel-title">Activity Log</h3>
          <div className="log-list">
            {activityLog.map((entry, i) => (
              <div key={i} className={`log-entry log-entry--${entry.type}`}>
                <span className="log-time">{fmt(entry.time)}</span>
                <span className="log-message">{entry.message}</span>
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}