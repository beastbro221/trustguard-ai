// mvp/admin/ThreatIntel.js — Threat Intelligence Center.

import React, { useEffect, useState } from "react";
import { getThreatStats, getIOCs, checkIP } from "../../services/api";

function verdictTag(v) {
  if (v === "malicious") return <span className="sev sev-high">Malicious</span>;
  if (v === "suspicious") return <span className="sev sev-medium">Suspicious</span>;
  return <span className="sev sev-low">Clean</span>;
}

export default function ThreatIntel() {
  const [stats, setStats] = useState(null);
  const [iocs, setIocs]   = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [ip, setIp]       = useState("");
  const [result, setResult] = useState(null);

  useEffect(() => {
    Promise.all([getThreatStats(), getIOCs()])
      .then(([s, i]) => { setStats(s); setIocs(i); })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function lookup(e) {
    e.preventDefault();
    setError(""); setResult(null);
    try { setResult(await checkIP(ip.trim())); }
    catch (e) { setError(e.message); }
  }

  return (
    <div>
      <div className="admin-toolbar">
        <div><h3 style={{ margin: 0 }}>Threat Intelligence Center</h3>
          <p className="mvp-sub" style={{ margin: "4px 0 0" }}>Known attackers, threat feeds, IOC matches, Tor / VPN / proxy detection.</p></div>
      </div>

      {error && <div className="mvp-error">{error}</div>}

      <div className="mvp-grid" style={{ marginBottom: 16, gridTemplateColumns: "repeat(3,1fr)" }}>
        <div className="mvp-card"><h3>Indicators Loaded</h3><div className="gauge-score" style={{ color: "#ff2d55" }}>{stats?.total_ips ?? 0}</div></div>
        <div className="mvp-card"><h3>Active Feeds</h3><div className="gauge-score" style={{ color: "#00b4d8" }}>{stats?.feeds_count ?? 0}</div></div>
        <div className="mvp-card"><h3>Last Refresh</h3><div style={{ fontSize: "0.95rem", marginTop: 10 }} className="mono">{stats?.last_refresh_iso ? new Date(stats.last_refresh_iso).toLocaleString() : "seed data"}</div></div>
      </div>

      <div className="mvp-card" style={{ marginBottom: 16 }}>
        <h3>IP Reputation Lookup</h3>
        <form onSubmit={lookup} style={{ display: "flex", gap: 10 }}>
          <input className="input-inline" style={{ flex: 1 }} value={ip} onChange={e => setIp(e.target.value)}
                 placeholder="e.g. 185.220.101.1 (try a seeded IOC)" />
          <button className="admin-btn" type="submit">Check IP</button>
        </form>
        {result && (
          <div className="secret-box" style={{ borderColor: result.verdict === "clean" ? "rgba(0,229,160,0.3)" : "rgba(255,45,85,0.3)" }}>
            <div style={{ display: "flex", gap: 10, alignItems: "center", marginBottom: 8 }}>
              <span className="mono">{result.ip}</span> {verdictTag(result.verdict)}
            </div>
            <div className="kv"><span>Known threat</span><span>{result.is_known_threat ? "Yes" : "No"}</span></div>
            <div className="kv"><span>Tor exit</span><span>{result.is_tor ? "Yes" : "No"}</span></div>
            <div className="kv"><span>VPN</span><span>{result.is_vpn ? "Yes" : "No"}</span></div>
            <div className="kv"><span>Proxy</span><span>{result.is_proxy ? "Yes" : "No"}</span></div>
            <div className="kv"><span>Type / Source</span><span>{result.threat_type || "—"} / {result.source}</span></div>
            <div className="kv"><span>Risk</span><span>{Math.round(result.risk * 100)}%</span></div>
          </div>
        )}
      </div>

      <div className="mvp-card">
        <h3>Known Indicators (IOCs)</h3>
        {loading ? <div className="mvp-loading">Loading…</div>
          : iocs.length === 0 ? <div className="mvp-empty">No indicators loaded.</div>
          : (
          <table className="mvp-table">
            <thead><tr><th>IP Address</th><th>Type</th><th>Source</th></tr></thead>
            <tbody>
              {iocs.map((i, idx) => (
                <tr key={idx}><td className="mono">{i.ip}</td><td>{i.type}</td><td>{i.source}</td></tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
