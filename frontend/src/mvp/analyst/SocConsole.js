// mvp/analyst/SocConsole.js — SOC dashboard: live risk feed + trust distribution + mitigation.

import React, { useEffect, useState, useCallback } from "react";
import { getSocFeed, getSocDistribution, socAction } from "../../services/api";

function scoreClass(s) { return s >= 80 ? "s-low" : s >= 50 ? "s-med" : "s-high"; }
function fmt(ts) { try { return new Date(ts).toLocaleTimeString(); } catch { return ts || "—"; } }

function Histogram({ bands, total }) {
  const max = Math.max(1, ...bands.map(b => b.count));
  return (
    <div style={{ display: "flex", gap: 16, alignItems: "flex-end", height: 160, padding: "10px 0" }}>
      {bands.map(b => (
        <div key={b.id} style={{ flex: 1, textAlign: "center" }}>
          <div style={{ height: 120, display: "flex", alignItems: "flex-end", justifyContent: "center" }}>
            <div title={`${b.count} users`} style={{
              width: "70%", height: `${(b.count / max) * 100}%`, minHeight: 4,
              background: b.color, borderRadius: "6px 6px 0 0",
            }} />
          </div>
          <div style={{ fontWeight: 700, marginTop: 6 }}>{b.count}</div>
          <div style={{ fontSize: "0.68rem", color: "#8ba5c5", marginTop: 2 }}>{b.label}</div>
        </div>
      ))}
    </div>
  );
}

export default function SocConsole() {
  const [feed, setFeed] = useState([]);
  const [dist, setDist] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const [f, d] = await Promise.all([getSocFeed(), getSocDistribution()]);
      setFeed(f); setDist(d);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 15000); // auto-refresh stream
    return () => clearInterval(id);
  }, [load]);

  async function act(path, label) {
    setError(""); setNotice("");
    try { const r = await socAction(path); setNotice(r.message || label); load(); }
    catch (e) { setError(e.message); }
  }

  if (loading) return <div className="mvp-loading">Loading SOC stream…</div>;

  return (
    <div>
      <h1 className="mvp-h1">SOC — Real-Time Threat Stream</h1>
      <p className="mvp-sub">Live identity verifications across the organization. Auto-refreshing every 15s.</p>

      {error && <div className="mvp-error">{error}</div>}
      {notice && <div className="notice-ok">{notice}</div>}

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>Trust Distribution</h3>
        {dist && <Histogram bands={dist.bands} total={dist.total} />}
      </div>

      <div className="mvp-card">
        <div className="admin-toolbar">
          <h3 style={{ margin: 0 }}>Live Risk Feed</h3>
          <span className="mvp-user"><span className="live-dot" /> {feed.length} events</span>
        </div>
        {feed.length === 0 ? <div className="mvp-empty">No live sessions.</div> : (
          <table className="mvp-table">
            <thead><tr><th>Time</th><th>User</th><th>Trust</th><th>Risk</th><th>Device</th><th>Country</th><th>Mitigation</th></tr></thead>
            <tbody>
              {feed.map(s => (
                <tr key={s.session_id}>
                  <td className="mono">{fmt(s.created_at)}</td>
                  <td>{s.username}{s.quarantined && <span className="sev sev-high" style={{ marginLeft: 6 }}>quarantined</span>}</td>
                  <td><span className={`score-pill ${scoreClass(s.trust_score)}`}>{s.trust_score}</span></td>
                  <td><span className="risk-tag">{s.risk_level}</span></td>
                  <td>{s.device || "—"}</td>
                  <td>{s.country || "—"}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button className="admin-btn admin-btn--ghost admin-btn--sm"
                            onClick={() => act(`users/${s.user_id}/force-mfa`, `Forced step-up MFA on ${s.username}`)}>Force MFA</button>{" "}
                    {s.quarantined ? (
                      <button className="admin-btn admin-btn--ghost admin-btn--sm"
                              onClick={() => act(`users/${s.user_id}/release`, `Released ${s.username}`)}>Release</button>
                    ) : (
                      <button className="admin-btn admin-btn--danger admin-btn--sm"
                              onClick={() => act(`users/${s.user_id}/quarantine`, `Quarantined ${s.username}`)}>Quarantine</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="mvp-sub" style={{ marginTop: 12 }}>
          Mitigations act on the user behind each session: <strong>Force MFA</strong> drops their
          sessions so they must re-authenticate; <strong>Quarantine</strong> isolates the identity
          into a low-trust sandbox until released.
        </p>
      </div>
    </div>
  );
}
