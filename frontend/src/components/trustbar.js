// components/TrustBar.js — Animated trust-score progress bar with risk colouring.
import React from "react";

const RISK_COLOUR = {
  Low:      "#00e5a0",
  Medium:   "#f5a623",
  High:     "#ff6b35",
  Critical: "#ff2d55",
};

export default function TrustBar({ trustScore, riskLevel, anomalyDetected }) {
  const colour = RISK_COLOUR[riskLevel] || "#00e5a0";
  const pct    = Math.max(0, Math.min(100, trustScore));

  return (
    <div className="trust-bar-container">
      {/* Header row */}
      <div className="trust-bar-header">
        <span className="trust-bar-label">Trust Score</span>
        <div className="trust-bar-meta">
          {anomalyDetected && (
            <span className="anomaly-pill">⚠ Anomaly Detected</span>
          )}
          <span className={`badge badge--${riskLevel?.toLowerCase()}`}>
            {riskLevel} Risk
          </span>
        </div>
      </div>

      {/* Big number */}
      <div className="trust-score-number" style={{ color: colour }}>
        {trustScore}
        <span className="trust-score-max"> / 100</span>
      </div>

      {/* Progress bar */}
      <div className="trust-bar-track">
        <div
          className="trust-bar-fill"
          style={{
            width:     `${pct}%`,
            background: colour,
            boxShadow: `0 0 12px ${colour}66`,
          }}
        />
      </div>

      {/* Threshold markers */}
      <div className="trust-bar-markers">
        {[
          { pct: 75, label: "75" },
          { pct: 50, label: "50" },
          { pct: 30, label: "30", kill: true },
        ].map(m => (
          <span
            key={m.pct}
            className={`marker ${m.kill ? "marker--kill" : ""}`}
            style={{ left: `${m.pct}%` }}
          >
            {m.label}
          </span>
        ))}
      </div>
    </div>
  );
}