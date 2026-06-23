// mvp/UserDashboard.js — End-user view: trust score, risk, last login, device.

import React, { useEffect, useState } from "react";
import { getTrustScore, getUserProfile } from "../services/api";

export function riskClass(level) {
  if (level === "Low") return "low";
  if (level === "Medium") return "med";
  return "high";
}

function gaugeColor(level) {
  if (level === "Low") return "#00e5a0";
  if (level === "Medium") return "#ffb020";
  return "#ff2d55";
}

function TrustGauge({ score, level }) {
  const r = 78, c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score)) / 100;
  const color = gaugeColor(level);
  return (
    <div className="gauge">
      <svg width="180" height="180" viewBox="0 0 180 180">
        <circle cx="90" cy="90" r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="12" />
        <circle cx="90" cy="90" r={r} fill="none" stroke={color} strokeWidth="12"
          strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - pct)} />
      </svg>
      <div className="gauge-center">
        <div className="gauge-score" style={{ color }}>{score}</div>
        <div className="gauge-of">/ 100</div>
      </div>
    </div>
  );
}

function fmt(ts) {
  if (!ts) return "—";
  try { return new Date(ts).toLocaleString(); } catch { return ts; }
}

export default function UserDashboard({ session }) {
  const [trust, setTrust]     = useState(null);
  const [profile, setProfile] = useState(null);
  const [error, setError]     = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    async function load() {
      try {
        const [t, p] = await Promise.all([getTrustScore(), getUserProfile()]);
        if (!alive) return;
        setTrust(t); setProfile(p);
      } catch (e) {
        if (alive) setError(e.message);
      } finally {
        if (alive) setLoading(false);
      }
    }
    load();
    const id = setInterval(load, 30000); // continuous re-assessment cadence
    return () => { alive = false; clearInterval(id); };
  }, []);

  if (loading) return <div className="mvp-page"><div className="mvp-loading">Assessing trust…</div></div>;

  const level = trust?.risk_level || "Low";
  const score = trust?.trust_score ?? 100;
  const decision = trust?.decision || "allow";
  const policy = decision === "allow" ? "Full access granted"
    : decision === "mfa" ? "Step-up MFA required" : "Session terminated";

  return (
    <div className="mvp-page">
      <h1 className="mvp-h1">Your Security Standing</h1>
      <p className="mvp-sub">Is the currently logged-in user still legitimate? Re-checked every 30 seconds.</p>

      {error && <div className="mvp-error">{error}</div>}

      {session?.session_terminated && (
        <div className="mvp-banner mvp-banner--block">⛔ Your last login scored below 50 — access would be terminated in production.</div>
      )}
      {!session?.session_terminated && session?.access_policy === "Step-up MFA required" && (
        <div className="mvp-banner mvp-banner--mfa">⚠ Medium risk — step-up MFA would be required in production.</div>
      )}

      <div className="mvp-grid">
        <div className="mvp-card" style={{ gridColumn: "span 2" }}>
          <h3>Current Trust Score</h3>
          <div className="gauge-wrap">
            <TrustGauge score={score} level={level} />
            <div className="gauge-meta">
              <span className={`badge badge--${riskClass(level)}`}>{level} Risk</span>
              <p className="policy-line"><strong>Response:</strong> {policy}</p>
              <p className="policy-line">Trust is computed from device, location, login time and AI anomaly signals.</p>
            </div>
          </div>
        </div>

        <div className="mvp-card">
          <h3>Session</h3>
          <div className="kv"><span>Last login</span><span>{fmt(trust?.last_login || profile?.last_login)}</span></div>
          <div className="kv"><span>Device</span><span>{profile?.device || "—"}</span></div>
          <div className="kv"><span>Country</span><span>{profile?.country || "—"}</span></div>
          <div className="kv"><span>IP address</span><span>{profile?.ip_address || "—"}</span></div>
        </div>

        <div className="mvp-card">
          <h3>Account</h3>
          <div className="kv"><span>Username</span><span>{profile?.username || session?.username}</span></div>
          <div className="kv"><span>Email</span><span>{profile?.email || "—"}</span></div>
          <div className="kv"><span>Role</span><span>{profile?.role || "user"}</span></div>
          <div className="kv"><span>Status</span><span>{profile?.is_active ? "Active" : "Disabled"}</span></div>
        </div>
      </div>
    </div>
  );
}
