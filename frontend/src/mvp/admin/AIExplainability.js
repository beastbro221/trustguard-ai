// mvp/admin/AIExplainability.js — Why each trust decision was made.

import React, { useEffect, useState } from "react";
import { getExplainability } from "../../services/api";

function fmt(ts) { try { return new Date(ts).toLocaleString(); } catch { return ts || "—"; } }
function decisionTag(d) {
  if (d === "allow") return <span className="sev sev-low">Allow</span>;
  if (d === "mfa") return <span className="sev sev-medium">Step-up MFA</span>;
  return <span className="sev sev-high">Terminate</span>;
}

function Sparkline({ points }) {
  if (!points || points.length < 2) return <span className="mono" style={{ color: "#4d6480" }}>n/a</span>;
  const W = 180, H = 38, max = 100, min = 0;
  const step = W / (points.length - 1);
  const path = points.map((p, i) => {
    const x = i * step;
    const y = H - ((p.score - min) / (max - min)) * H;
    return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  const last = points[points.length - 1].score;
  const color = last > 75 ? "#00e5a0" : last >= 50 ? "#ffb020" : "#ff2d55";
  return (
    <svg width={W} height={H}>
      <path d={path} fill="none" stroke={color} strokeWidth="2" />
      {points.map((p, i) => (
        <circle key={i} cx={i * step} cy={H - ((p.score - min) / (max - min)) * H} r="2" fill={color} />
      ))}
    </svg>
  );
}

export default function AIExplainability() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(null);

  useEffect(() => {
    getExplainability().then(setItems).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>AI Explainability Center</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>
            Every trust decision, explained: why it triggered, confidence, and the recommended action.</p></div>
      </div>

      {error && <div className="mvp-error">{error}</div>}

      {loading ? <div className="mvp-loading">Analyzing decisions…</div>
        : items.length === 0 ? <div className="mvp-card"><div className="mvp-empty">No risk decisions to explain yet. All recent logins were clean.</div></div>
        : items.map(it => (
          <div className="mvp-card" key={it.session_id} style={{ marginBottom: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <strong>{it.username}</strong> {decisionTag(it.decision)}
                  <span className="risk-tag">Trust {it.trust_score}</span>
                </div>
                <div className="mvp-sub" style={{ margin: "6px 0 0" }}>{it.why}</div>
                <div className="mono" style={{ color: "#4d6480", fontSize: "0.78rem", marginTop: 4 }}>{fmt(it.created_at)} · Session #{it.session_id}</div>
              </div>
              <div style={{ textAlign: "right", minWidth: 160 }}>
                <div className="u-head"><span style={{ color: "#8ba5c5", fontSize: "0.8rem" }}>Confidence</span><span style={{ fontWeight: 700 }}>{it.confidence}%</span></div>
                <div className="progress" style={{ width: 160 }}><div style={{ width: `${it.confidence}%` }} /></div>
                <button className="link-btn" style={{ marginTop: 8 }}
                        onClick={() => setOpen(open === it.session_id ? null : it.session_id)}>
                  {open === it.session_id ? "Hide details" : "Explain ▾"}
                </button>
              </div>
            </div>

            {open === it.session_id && (
              <div style={{ marginTop: 16, borderTop: "1px solid rgba(255,255,255,0.05)", paddingTop: 16 }}>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
                  <div>
                    <div className="wiz-step-label">Contributing Factors</div>
                    {it.factors.length === 0 ? <p className="mvp-sub">No penalties applied.</p> : (
                      <table className="mvp-table"><tbody>
                        {it.factors.map((f, i) => (
                          <tr key={i}><td>{f.factor}</td><td className="http-fail" style={{ textAlign: "right" }}>{f.penalty}</td></tr>
                        ))}
                      </tbody></table>
                    )}
                    <div className="kv" style={{ marginTop: 8 }}><span>Model anomaly score</span><span className="mono">{it.anomaly_score}</span></div>
                  </div>
                  <div>
                    <div className="wiz-step-label">Risk Timeline</div>
                    <Sparkline points={it.timeline} />
                    <div className="notice-ok" style={{ marginTop: 14, background: "rgba(0,180,216,0.08)", borderColor: "rgba(0,180,216,0.3)", color: "#8ba5c5" }}>
                      <strong style={{ color: "#00b4d8" }}>Recommended:</strong> {it.recommended_action}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        ))}
    </div>
  );
}
