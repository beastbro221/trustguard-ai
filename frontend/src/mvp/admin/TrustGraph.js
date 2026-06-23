// mvp/admin/TrustGraph.js — Identity Trust Graph Center (signature screen).
//
// Renders an interactive force-directed graph of users ↔ devices ↔ sessions ↔
// applications with risk propagation. No external graph library — a compact
// force simulation runs in-browser. Click a node to inspect it.

import React, { useEffect, useMemo, useState } from "react";
import { getTrustGraph } from "../../services/api";

const W = 760, H = 460;

const TYPE_STYLE = {
  user:    { color: "#00e5a0", r: 18 },
  device:  { color: "#00b4d8", r: 12 },
  session: { color: "#9b8cff", r: 11 },
  app:     { color: "#ffb020", r: 12 },
};

function riskColor(node) {
  if (node.type === "user") {
    if (node.risk === "High") return "#ff2d55";
    if (node.propagated_risk) return "#ff7a1a";
    return node.risk === "Medium" ? "#ffb020" : "#00e5a0";
  }
  if (node.type === "session") return node.risk === "High" ? "#ff2d55" : "#9b8cff";
  if (node.type === "device" && node.shared) return "#ff2d55";
  return TYPE_STYLE[node.type]?.color || "#8ba5c5";
}

// Lightweight force-directed layout (computed once per data set).
function layout(nodes, edges) {
  const pos = {};
  const N = nodes.length || 1;
  nodes.forEach((n, i) => {
    const a = (2 * Math.PI * i) / N;
    pos[n.id] = { x: W / 2 + Math.cos(a) * 150 + (Math.random() - 0.5) * 30,
                  y: H / 2 + Math.sin(a) * 120 + (Math.random() - 0.5) * 30, vx: 0, vy: 0 };
  });
  const adj = edges.map(e => [e.source, e.target]);

  for (let iter = 0; iter < 280; iter++) {
    // Repulsion
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = pos[nodes[i].id], b = pos[nodes[j].id];
        let dx = a.x - b.x, dy = a.y - b.y;
        let d2 = dx * dx + dy * dy || 0.01;
        const f = 1400 / d2;
        const d = Math.sqrt(d2);
        const ux = dx / d, uy = dy / d;
        a.vx += ux * f; a.vy += uy * f;
        b.vx -= ux * f; b.vy -= uy * f;
      }
    }
    // Spring attraction along edges
    for (const [s, t] of adj) {
      const a = pos[s], b = pos[t];
      if (!a || !b) continue;
      const dx = b.x - a.x, dy = b.y - a.y;
      const d = Math.sqrt(dx * dx + dy * dy) || 0.01;
      const f = (d - 90) * 0.02;
      const ux = dx / d, uy = dy / d;
      a.vx += ux * f; a.vy += uy * f;
      b.vx -= ux * f; b.vy -= uy * f;
    }
    // Center gravity + integrate
    for (const n of nodes) {
      const p = pos[n.id];
      p.vx += (W / 2 - p.x) * 0.004;
      p.vy += (H / 2 - p.y) * 0.004;
      p.x += p.vx * 0.85; p.y += p.vy * 0.85;
      p.vx *= 0.85; p.vy *= 0.85;
      p.x = Math.max(24, Math.min(W - 24, p.x));
      p.y = Math.max(24, Math.min(H - 24, p.y));
    }
  }
  return pos;
}

export default function TrustGraph() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    getTrustGraph().then(setData).catch(e => setError(e.message)).finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    if (!data) return { nodes: [], edges: [] };
    if (filter === "all") return data;
    const nodes = data.nodes.filter(n => n.type === filter || n.type === "user");
    const ids = new Set(nodes.map(n => n.id));
    const edges = data.edges.filter(e => ids.has(e.source) && ids.has(e.target));
    return { nodes, edges };
  }, [data, filter]);

  const pos = useMemo(
    () => filtered.nodes.length ? layout(filtered.nodes, filtered.edges) : {},
    [filtered]
  );

  if (loading) return <div className="mvp-loading">Building trust graph…</div>;
  if (error) return <div className="mvp-error">{error}</div>;

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Trust Graph Center</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>
            Users ↔ Devices ↔ Sessions ↔ Applications. Red = risk propagation.</p></div>
        <div className="admin-tabs" style={{ border: "none", margin: 0 }}>
          {["all", "device", "session", "app"].map(f => (
            <button key={f} className={filter === f ? "active" : ""} onClick={() => { setFilter(f); setSelected(null); }}>
              {f === "all" ? "All" : f.charAt(0).toUpperCase() + f.slice(1) + "s"}
            </button>
          ))}
        </div>
      </div>

      <div className="mvp-grid" style={{ marginBottom: 16, gridTemplateColumns: "repeat(4,1fr)" }}>
        <div className="mvp-card"><h3>Users</h3><div className="gauge-score">{data.stats.users}</div></div>
        <div className="mvp-card"><h3>Devices</h3><div className="gauge-score" style={{ color: "#00b4d8" }}>{data.stats.devices}</div></div>
        <div className="mvp-card"><h3>Shared Devices</h3><div className="gauge-score" style={{ color: data.stats.shared_devices ? "#ff2d55" : "#00e5a0" }}>{data.stats.shared_devices}</div></div>
        <div className="mvp-card"><h3>Propagated Risk</h3><div className="gauge-score" style={{ color: data.stats.propagated_risk_users ? "#ff7a1a" : "#00e5a0" }}>{data.stats.propagated_risk_users ?? 0}</div></div>
      </div>

      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <div className="mvp-card" style={{ flex: 1, minWidth: 480, padding: 10 }}>
          <svg width="100%" viewBox={`0 0 ${W} ${H}`} style={{ display: "block" }}>
            {filtered.edges.map((e, i) => {
              const a = pos[e.source], b = pos[e.target];
              if (!a || !b) return null;
              return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                stroke={e.risk ? "rgba(255,45,85,0.55)" : "rgba(0,180,216,0.25)"}
                strokeWidth={e.risk ? 2 : 1.2} strokeDasharray={e.risk ? "4 3" : "0"} />;
            })}
            {filtered.nodes.map(n => {
              const p = pos[n.id]; if (!p) return null;
              const st = TYPE_STYLE[n.type] || { r: 10 };
              const isSel = selected?.id === n.id;
              return (
                <g key={n.id} style={{ cursor: "pointer" }} onClick={() => setSelected(n)}>
                  <circle cx={p.x} cy={p.y} r={st.r + (isSel ? 4 : 0)}
                    fill={`${riskColor(n)}22`} stroke={riskColor(n)} strokeWidth={isSel ? 3 : 2} />
                  <text x={p.x} y={p.y + st.r + 11} textAnchor="middle"
                    fill="#8ba5c5" fontSize="9" fontFamily="JetBrains Mono, monospace">
                    {n.label.length > 16 ? n.label.slice(0, 15) + "…" : n.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        <div className="mvp-card" style={{ width: 280 }}>
          <h3>Node Inspector</h3>
          {!selected ? <div className="mvp-empty" style={{ padding: 20 }}>Click a node to inspect.</div> : (
            <>
              <div className="kv"><span>Type</span><span>{selected.type}</span></div>
              <div className="kv"><span>Label</span><span>{selected.label}</span></div>
              {selected.email && <div className="kv"><span>Email</span><span>{selected.email}</span></div>}
              {selected.trust != null && <div className="kv"><span>Trust</span><span>{selected.trust}</span></div>}
              {selected.risk && <div className="kv"><span>Risk</span><span>{selected.risk}</span></div>}
              {selected.alerts != null && <div className="kv"><span>Alerts</span><span>{selected.alerts}</span></div>}
              {selected.country && <div className="kv"><span>Country</span><span>{selected.country}</span></div>}
              {selected.status && <div className="kv"><span>Status</span><span>{selected.status}</span></div>}
              {selected.shared && <div className="kv"><span>⚠ Shared</span><span className="http-fail">multiple users</span></div>}
              {selected.propagated_risk && <div className="kv"><span>⚠ Propagated risk</span><span className="http-fail">via {selected.propagation_via}</span></div>}
            </>
          )}
          <div style={{ marginTop: 16, fontSize: "0.78rem", color: "#4d6480", lineHeight: 1.7 }}>
            <div><span style={{ color: "#00e5a0" }}>●</span> User &nbsp; <span style={{ color: "#00b4d8" }}>●</span> Device</div>
            <div><span style={{ color: "#9b8cff" }}>●</span> Session &nbsp; <span style={{ color: "#ffb020" }}>●</span> Application</div>
            <div><span style={{ color: "#ff2d55" }}>●</span> Risk / shared (lateral movement)</div>
          </div>
        </div>
      </div>
    </div>
  );
}
