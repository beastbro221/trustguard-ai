// components/Dashboard.js — Main session dashboard for TrustGuard AI.
//
// Bugs fixed:
//   1. assessTrust / simulateSuspicious were called with (token, score)
//      but signatures are (score) — token comes from TokenStore internally.
//   2. trustbar was imported as lowercase (not a valid React component tag).
//   3. onLogout prop name mismatch with home.js (was onSessionKilled).

import React, { useState, useEffect, useRef, useCallback } from "react";
import TrustBar from "./trustbar";
import { assessTrust, simulateSuspicious } from "../services/api";

const POLL_INTERVAL_MS = 30_000;

export default function Dashboard({ session, onLogout, onSessionKilled }) {
  // Prefer onLogout; fall back to onSessionKilled for compatibility
  const handleLogout = onLogout || onSessionKilled;

  const [trustScore, setTrustScore]           = useState(session.trust_score ?? 100);
  const [riskLevel, setRiskLevel]             = useState(session.risk_level   ?? "Low");
  const [anomalyDetected, setAnomalyDetected] = useState(session.anomaly_detected ?? false);
  const [sessionKilled, setSessionKilled]     = useState(session.session_terminated ?? false);
  const [activityLog, setActivityLog]         = useState([
    { time: new Date(), message: `Session started — initial score: ${session.trust_score}`, type: "info" },
    ...(session.anomaly_detected
      ? [{ time: new Date(), message: "⚠ Anomaly detected at login (off-hours access)", type: "warn" }]
      : []),
  ]);
  const [simulating, setSimulating] = useState(false);
  const [assessing,  setAssessing]  = useState(false);
  const [countdown,  setCountdown]  = useState(30);

  const latestScore = useRef(trustScore);

  // ── Log helper ─────────────────────────────────────────────────────────────
  const addLog = useCallback((message, type = "info") => {
    setActivityLog(prev => [{ time: new Date(), message, type }, ...prev].slice(0, 30));
  }, []);

  // ── Apply assessment response ──────────────────────────────────────────────
  const applyAssessment = useCallback((data, source) => {
    setTrustScore(data.trust_score);
    setRiskLevel(data.risk_level);
    setAnomalyDetected(data.anomaly_detected);
    latestScore.current = data.trust_score;

    if (data.anomaly_detected) {
      addLog(`⚠ Anomaly re-detected during ${source} — score: ${data.trust_score}`, "warn");
    } else {
      addLog(`✓ ${source} — trust score: ${data.trust_score} (${data.risk_level} Risk)`, "info");
    }

    if (data.session_terminated) {
      setSessionKilled(true);
      addLog("🔴 SESSION TERMINATED — trust score below threshold", "critical");
    }
  }, [addLog]);

  // ── Countdown + periodic polling ───────────────────────────────────────────
  useEffect(() => {
    if (sessionKilled) return;

    // Countdown ticker
    const tick = setInterval(() => {
      setCountdown(c => {
        if (c <= 1) return 30;
        return c - 1;
      });
    }, 1000);

    // Actual poll
    const poll = setInterval(async () => {
      setCountdown(30);
      try {
        const data = await assessTrust(latestScore.current);
        applyAssessment(data, "Periodic assessment");
      } catch (err) {
        addLog(`Assessment error: ${err.message}`, "error");
      }
    }, POLL_INTERVAL_MS);

    return () => { clearInterval(tick); clearInterval(poll); };
  }, [sessionKilled, applyAssessment, addLog]);

  // ── Simulate suspicious ────────────────────────────────────────────────────
  async function handleSimulate() {
    if (sessionKilled || simulating) return;
    setSimulating(true);
    addLog("🔶 Suspicious activity simulated — evaluating…", "warn");
    try {
      const data = await simulateSuspicious(latestScore.current);
      applyAssessment(data, "Suspicious activity simulation");
    } catch (err) {
      addLog(`Simulation error: ${err.message}`, "error");
    } finally {
      setSimulating(false);
    }
  }

  // ── Manual reassess ────────────────────────────────────────────────────────
  async function handleReassess() {
    if (sessionKilled || assessing) return;
    setAssessing(true);
    try {
      const data = await assessTrust(latestScore.current);
      applyAssessment(data, "Manual assessment");
    } catch (err) {
      addLog(`Assessment error: ${err.message}`, "error");
    } finally {
      setAssessing(false);
    }
  }

  function fmt(date) {
    return date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  // ── Session terminated overlay ─────────────────────────────────────────────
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
          <button className="btn btn--primary" onClick={handleLogout}>
            Return to Login
          </button>
        </div>
      </div>
    );
  }

  // ── Main dashboard ─────────────────────────────────────────────────────────
  return (
    <div className="dashboard">
      {/* ── Top Nav ────────────────────────────────────────────────────────── */}
      <header className="dashboard-nav">
        <div className="nav-brand">
          <span className="nav-shield">🛡</span>
          <span className="nav-title">TrustGuard <span className="accent">AI</span></span>
        </div>
        <div className="nav-right">
          <span className="nav-user">👤 {session.username}</span>
          <button className="btn btn--ghost btn--sm" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </header>

      <main className="dashboard-body">
        {/* ── Trust Score Panel ─────────────────────────────────────────────── */}
        <section className="panel panel--hero">
          <TrustBar
            trustScore={trustScore}
            riskLevel={riskLevel}
            anomalyDetected={anomalyDetected}
          />
          <p className="poll-note">
            Auto-reassessed every 30 s · Next check in <strong>{countdown}s</strong>
          </p>
        </section>

        {/* ── Action Buttons ────────────────────────────────────────────────── */}
        <section className="panel panel--actions">
          <h3 className="panel-title">Session Controls</h3>
          <div className="action-grid">
            <button
              className={`btn btn--danger btn--lg ${simulating ? "btn--loading" : ""}`}
              onClick={handleSimulate}
              disabled={simulating || assessing}
            >
              {simulating ? <><span className="spinner" /> Simulating…</> : "⚡ Simulate Suspicious Activity"}
            </button>
            <button
              className={`btn btn--secondary btn--lg ${assessing ? "btn--loading" : ""}`}
              onClick={handleReassess}
              disabled={simulating || assessing}
            >
              {assessing ? <><span className="spinner" /> Assessing…</> : "🔄 Reassess Now"}
            </button>
          </div>
          <p className="action-note">
            Each suspicious-activity simulation deducts <strong>15</strong> trust points.
            Session terminates below <strong>30</strong>.
          </p>
        </section>

        {/* ── Risk Bands ──────────────────────────────────────────────────────── */}
        <section className="panel panel--bands">
          <h3 className="panel-title">Risk Thresholds</h3>
          <div className="band-grid">
            {[
              { label: "Low",      range: "75 – 100", color: "#00e5a0", active: riskLevel === "Low" },
              { label: "Medium",   range: "50 – 74",  color: "#f5a623", active: riskLevel === "Medium" },
              { label: "High",     range: "30 – 49",  color: "#ff6b35", active: riskLevel === "High" },
              { label: "Critical", range: "0 – 29",   color: "#ff2d55", active: riskLevel === "Critical" },
            ].map(b => (
              <div
                key={b.label}
                className={`band-card ${b.active ? "band-card--active" : ""}`}
                style={{ borderColor: b.active ? b.color : undefined }}
              >
                <div className="band-dot" style={{ background: b.color }} />
                <div className="band-label">{b.label}</div>
                <div className="band-range">{b.range}</div>
              </div>
            ))}
          </div>
        </section>

        {/* ── Activity Log ─────────────────────────────────────────────────── */}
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