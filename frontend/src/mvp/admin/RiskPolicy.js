// mvp/admin/RiskPolicy.js — Dynamic risk config: MFA enforcement, policy builder, geo-fencing.

import React, { useEffect, useState } from "react";
import { getTenantSettings, updateTenantSettings, simulatePolicy } from "../../services/api";

const COMMON_COUNTRIES = ["US", "CA", "GB", "DE", "FR", "IN", "AU", "JP", "BR", "SG", "NL", "AE"];

export default function RiskPolicy({ orgId }) {
  const [s, setS]         = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);
  // Policy simulator
  const [sim, setSim] = useState({ new_device: true, new_country: false, anomaly: false,
                                    unusual_time: false, threat_intel: false, impossible_travel: false });
  const [simResult, setSimResult] = useState(null);

  useEffect(() => {
    if (!orgId) return;
    getTenantSettings(orgId)
      .then(setS)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, [orgId]);

  function set(field, value) { setS(prev => ({ ...prev, [field]: value })); }

  async function runSim() {
    setError("");
    try { setSimResult(await simulatePolicy(orgId, sim)); }
    catch (e) { setError(e.message); }
  }
  function toggleSim(k) { setSim(prev => ({ ...prev, [k]: !prev[k] })); }

  function toggleCountry(code) {
    setS(prev => {
      const list = prev.geo_countries || [];
      return { ...prev, geo_countries: list.includes(code) ? list.filter(c => c !== code) : [...list, code] };
    });
  }

  async function save() {
    setSaving(true); setError(""); setNotice("");
    try {
      const updated = await updateTenantSettings(orgId, {
        require_mfa: s.require_mfa,
        mfa_threshold: s.mfa_threshold,
        block_threshold: s.block_threshold,
        geo_mode: s.geo_mode,
        geo_countries: s.geo_countries,
      });
      setS(updated);
      setNotice("Risk policy saved.");
    } catch (e) { setError(e.message); }
    finally { setSaving(false); }
  }

  if (loading) return <div className="mvp-loading">Loading policy…</div>;
  if (!s) return <div className="mvp-error">{error || "Unable to load settings."}</div>;

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Risk Configuration</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Define how the ML engine penalizes your users.</p></div>
        <button className="admin-btn" disabled={saving} onClick={save}>{saving ? "Saving…" : "Save Policy"}</button>
      </div>

      {error  && <div className="mvp-error">{error}</div>}
      {notice && <div className="notice-ok">{notice}</div>}

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>MFA Governance</h3>
        <div className="toggle-row">
          <div>
            <div className="t-label">Require strict MFA workspace-wide</div>
            <div className="t-desc">Prevents any member from logging in with just a password.</div>
          </div>
          <label className="switch">
            <input type="checkbox" checked={!!s.require_mfa} onChange={e => set("require_mfa", e.target.checked)} />
            <span className="slider" />
          </label>
        </div>
      </div>

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Policy Builder</h3>
        <div className="range-row">
          <label>If Trust Score is below <b>{s.mfa_threshold}</b> → trigger step-up MFA</label>
          <input type="range" min="0" max="100" value={s.mfa_threshold}
                 onChange={e => set("mfa_threshold", Number(e.target.value))} />
        </div>
        <div className="range-row">
          <label>If Trust Score is below <b>{s.block_threshold}</b> → terminate session</label>
          <input type="range" min="0" max="100" value={s.block_threshold}
                 onChange={e => set("block_threshold", Number(e.target.value))} />
        </div>
        <p className="mvp-sub" style={{ margin: 0 }}>
          Above {s.mfa_threshold}: allow · {s.block_threshold}–{s.mfa_threshold}: step-up MFA · below {s.block_threshold}: terminate.
        </p>
      </div>

      <div className="mvp-card">
        <h3>Geo-Fencing</h3>
        <div style={{ display: "flex", gap: 8, marginBottom: 14 }}>
          {["off", "allow", "block"].map(mode => (
            <button key={mode}
              className={`admin-btn ${s.geo_mode === mode ? "" : "admin-btn--ghost"} admin-btn--sm`}
              onClick={() => set("geo_mode", mode)}>
              {mode === "off" ? "Disabled" : mode === "allow" ? "Allowlist" : "Blocklist"}
            </button>
          ))}
        </div>
        {s.geo_mode !== "off" && (
          <>
            <p className="mvp-sub" style={{ marginTop: 0 }}>
              {s.geo_mode === "allow"
                ? "Only allow logins from these countries:"
                : "Block logins from these countries:"}
            </p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              {COMMON_COUNTRIES.map(c => (
                <button key={c}
                  className={`admin-btn ${(s.geo_countries || []).includes(c) ? "" : "admin-btn--ghost"} admin-btn--sm`}
                  onClick={() => toggleCountry(c)}>{c}</button>
              ))}
            </div>
          </>
        )}
      </div>

      <div className="mvp-card" style={{ marginTop: 16 }}>
        <h3>Policy Simulator</h3>
        <p className="mvp-sub" style={{ marginTop: 0 }}>Test the policy against a hypothetical login before deploying.</p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 14 }}>
          {[["new_device","New Device"],["new_country","New Country"],["anomaly","Anomaly"],
            ["unusual_time","Unusual Time"],["threat_intel","Threat Intel"],["impossible_travel","Impossible Travel"]].map(([k, label]) => (
            <button key={k} className={`admin-btn ${sim[k] ? "" : "admin-btn--ghost"} admin-btn--sm`} onClick={() => toggleSim(k)}>{label}</button>
          ))}
        </div>
        <button className="admin-btn" onClick={runSim}>Run Simulation</button>
        {simResult && (
          <div className="secret-box" style={{ borderColor: simResult.action === "terminate" ? "rgba(255,45,85,0.3)" : "rgba(0,229,160,0.3)" }}>
            <div className="kv"><span>Resulting trust score</span><span style={{ fontWeight: 700 }}>{simResult.trust_score}</span></div>
            <div className="kv"><span>Risk level</span><span>{simResult.risk_level}</span></div>
            <div className="kv"><span>Policy action</span><span style={{ fontWeight: 700, color: simResult.action === "terminate" ? "#ff2d55" : simResult.action === "mfa" ? "#ffb020" : "#00e5a0" }}>{simResult.action.toUpperCase()}</span></div>
            {simResult.breakdown.length > 0 && (
              <div style={{ marginTop: 8 }} className="mvp-sub">
                {simResult.breakdown.map((b, i) => <div key={i}>{b.factor}: {b.penalty}</div>)}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
